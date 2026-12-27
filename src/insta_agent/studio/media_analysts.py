"""Layer 1: Parallel Media Intelligence Analysts (Agents 1-4) and report consolidator.

All deterministic measurements use real OpenCV, PIL, FFmpeg PCM decode, and NumPy/SciPy DSP.
No fake/hardcoded durations, BPMs, scenes, or quality scores are ever emitted.
"""

from __future__ import annotations

import logging
import math
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import cv2
import imageio_ffmpeg
import numpy as np
from PIL import Image
from pydantic import BaseModel, Field
from scipy import signal

from insta_agent.studio.agent_base import BaseAgent, UsageAccumulator
from insta_agent.studio.project_store import ProjectStore
from insta_agent.studio.providers import ModelProvider
from insta_agent.studio.schemas import (
    AssetRecord,
    AssetType,
    AudioAnalysis,
    ImageAnalysis,
    MediaIntelligenceReport,
    MusicSection,
    SoundEvent,
    SpeechSegment,
    TechnicalAssetReport,
    VideoAnalysis,
    VideoEditOpportunity,
    VideoMoment,
)

logger = logging.getLogger(__name__)


def get_ffmpeg_exe() -> str:
    return imageio_ffmpeg.get_ffmpeg_exe()


def _estimate_focal_centroid(gray: np.ndarray) -> tuple[float, float]:
    """Estimate normalized saliency/edge focal centroid for active-speaker/subject framing."""
    if gray.size == 0:
        return (0.5, 0.5)
    edges = cv2.Canny(gray, 60, 160).astype(np.float32)
    h, w = edges.shape
    total = float(edges.sum())
    if total < 10.0:
        return (0.5, 0.5)
    ys, xs = np.mgrid[0:h, 0:w].astype(np.float32)
    cx = float((xs * edges).sum() / total) / max(1.0, float(w))
    cy = float((ys * edges).sum() / total) / max(1.0, float(h))
    return (round(max(0.15, min(0.85, cx)), 3), round(max(0.15, min(0.85, cy)), 3))


def _compute_take_cluster_hash(bgr: np.ndarray) -> str:
    """Coarse perceptual fingerprint used by Gate 2 to consolidate near-duplicate retakes."""
    if bgr.size == 0:
        return ""
    tiny = cv2.resize(bgr, (8, 8), interpolation=cv2.INTER_AREA)
    gray = cv2.cvtColor(tiny, cv2.COLOR_BGR2GRAY)
    avg = float(gray.mean())
    bits = "".join("1" if v >= avg else "0" for v in gray.flatten())
    hsv = cv2.cvtColor(tiny, cv2.COLOR_BGR2HSV)
    hue_bin = int(round(float(hsv[..., 0].mean()) / 15.0))
    return f"{hue_bin:02d}_{int(bits, 2):016x}"


def _aspect_label(w: int, h: int) -> str:
    if w <= 0 or h <= 0:
        return "unknown"
    r = w / h
    if abs(r - 9 / 16) < 0.08:
        return "9:16"
    if abs(r - 16 / 9) < 0.08:
        return "16:9"
    if abs(r - 1.0) < 0.08:
        return "1:1"
    if abs(r - 4 / 5) < 0.08:
        return "4:5"
    return f"{w}:{h}"


def _dominant_hex_colors(bgr: np.ndarray, k: int = 3) -> list[str]:
    if bgr.size == 0:
        return []
    small = cv2.resize(bgr, (48, 48), interpolation=cv2.INTER_AREA)
    pixels = small.reshape(-1, 3).astype(np.float32)
    try:
        criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 10, 1.0)
        _, labels, centers = cv2.kmeans(pixels, k, None, criteria, 3, cv2.KMEANS_PP_CENTERS)
        counts = np.bincount(labels.flatten(), minlength=k)
        order = np.argsort(-counts)
        colors: list[str] = []
        for idx in order:
            b, g, r = [int(max(0, min(255, round(v)))) for v in centers[idx]]
            colors.append(f"#{r:02X}{g:02X}{b:02X}")
        return colors
    except Exception:
        b, g, r = [int(max(0, min(255, round(v)))) for v in pixels.mean(axis=0)]
        return [f"#{r:02X}{g:02X}{b:02X}"]


def probe_media_ffmpeg(path: Path) -> dict[str, Any]:
    """Probe container, codecs, duration, fps, audio stream, and rotation using bundled FFmpeg."""
    ffmpeg = get_ffmpeg_exe()
    proc = subprocess.run(
        [ffmpeg, "-hide_banner", "-i", str(path)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=25,
    )
    stderr = proc.stderr or ""
    info: dict[str, Any] = {
        "stderr": stderr,
        "duration_sec": 0.0,
        "video_codec": "",
        "audio_codec": "",
        "width": 0,
        "height": 0,
        "fps": 0.0,
        "tbr": 0.0,
        "sample_rate": 0,
        "channels": 0,
        "has_video": False,
        "has_audio": False,
        "rotation_deg": 0,
        "container": path.suffix.lstrip(".").lower(),
    }

    m_dur = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", stderr)
    if m_dur:
        hh, mm, ss = int(m_dur.group(1)), int(m_dur.group(2)), float(m_dur.group(3))
        info["duration_sec"] = round(hh * 3600 + mm * 60 + ss, 3)

    m_vid = re.search(r"Stream #\d+:\d+[^:]*:\s*Video:\s*([^,\s]+).*?,\s*(\d{2,5})x(\d{2,5})", stderr)
    if m_vid:
        info["has_video"] = True
        info["video_codec"] = m_vid.group(1).strip()
        info["width"] = int(m_vid.group(2))
        info["height"] = int(m_vid.group(3))
        line_match = re.search(r"Stream #\d+:\d+[^:]*:\s*Video:.*", stderr)
        if line_match:
            vline = line_match.group(0)
            m_fps = re.search(r"(\d+(?:\.\d+)?)\s*fps", vline)
            m_tbr = re.search(r"(\d+(?:\.\d+)?)\s*tbr", vline)
            if m_fps:
                info["fps"] = float(m_fps.group(1))
            if m_tbr:
                info["tbr"] = float(m_tbr.group(1))
            if info["fps"] <= 0 and info["tbr"] > 0:
                info["fps"] = info["tbr"]

    m_rot = re.search(r"rotation of\s*(-?\d+(?:\.\d+)?)\s*degrees|rotate\s*:\s*(-?\d+)", stderr, re.IGNORECASE)
    if m_rot:
        raw = m_rot.group(1) or m_rot.group(2)
        deg = int(round(float(raw))) % 360
        info["rotation_deg"] = deg

    m_aud = re.search(r"Stream #\d+:\d+[^:]*:\s*Audio:\s*([^,\s]+).*?,\s*(\d+)\s*Hz,\s*([^,\n]+)", stderr)
    if m_aud:
        info["has_audio"] = True
        info["audio_codec"] = m_aud.group(1).strip()
        info["sample_rate"] = int(m_aud.group(2))
        ch_desc = m_aud.group(3).lower()
        if "mono" in ch_desc:
            info["channels"] = 1
        elif "stereo" in ch_desc:
            info["channels"] = 2
        elif "5.1" in ch_desc:
            info["channels"] = 6
        else:
            info["channels"] = 2
    return info


def decode_audio_pcm(path: Path, sample_rate: int = 16000, max_sec: float = 180.0) -> tuple[np.ndarray | None, str]:
    """Decode audio (standalone or video track) to mono float32 PCM via FFmpeg."""
    ffmpeg = get_ffmpeg_exe()
    cmd = [
        ffmpeg,
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        str(path),
        "-t",
        str(max_sec),
        "-vn",
        "-ac",
        "1",
        "-ar",
        str(sample_rate),
        "-f",
        "f32le",
        "-",
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, timeout=40)
    except Exception as exc:
        return None, str(exc)
    if proc.returncode != 0 or not proc.stdout:
        err = (proc.stderr or b"").decode("utf-8", errors="replace").strip()
        return None, err or f"ffmpeg exit {proc.returncode}"
    samples = np.frombuffer(proc.stdout, dtype=np.float32)
    if samples.size == 0:
        return None, "empty decoded PCM"
    return samples, ""


# ---------------------------------------------------------------------------
# Vision enrichment schemas (used only when GeminiProvider is active)
# ---------------------------------------------------------------------------

class _VisionVideoSummary(BaseModel):
    subject: str = ""
    objects: list[str] = Field(default_factory=list)
    main_actions: list[str] = Field(default_factory=list)
    camera_movement: str = "steady"
    shot_size: str = "medium"
    background: str = ""
    environment: str = ""
    emotional_tone: str = "neutral"
    storytelling_value: float = Field(default=0.7, ge=0.0, le=1.0)


class _VisionImageSummary(BaseModel):
    subject: str = ""
    background: str = ""
    composition: str = "balanced"
    perspective: str = "straight"
    visual_mood: str = "neutral"


# ---------------------------------------------------------------------------
# Agent 4: Technical Media Analyst
# ---------------------------------------------------------------------------

class TechnicalAgentInput(BaseModel):
    assets: list[AssetRecord]


class TechnicalAgentOutput(BaseModel):
    reports: list[TechnicalAssetReport] = Field(default_factory=list)


class TechnicalMediaAnalyst(BaseAgent[TechnicalAgentInput, TechnicalAgentOutput]):
    agent_id = "technical_media_analyst"
    name = "Technical Media Analyst"
    description = "Validates file types, codecs, dimensions, fps, VFR, audio streams, rotation, and corruption."
    responsibilities = (
        "Inspect every asset deterministically via FFmpeg/OpenCV/PIL",
        "Detect corrupted/unreadable files and quarantine safely",
        "Flag normalization needs for resolution, fps, rotation, and audio",
    )
    input_schema = TechnicalAgentInput
    output_schema = TechnicalAgentOutput
    tools = ("ffmpeg_probe", "opencv_capture", "pil_image")
    max_retries = 1

    def _inspect_one(self, asset: AssetRecord) -> TechnicalAssetReport:
        p = Path(asset.path)
        if not p.exists() or p.stat().st_size == 0:
            return TechnicalAssetReport(
                asset_id=asset.asset_id,
                asset_type=asset.asset_type,
                file_type=p.suffix.lstrip(".").lower(),
                is_corrupted=True,
                render_compatible=False,
                error_detail="File missing or zero bytes.",
            )

        if asset.asset_type == AssetType.IMAGE:
            try:
                with Image.open(p) as im:
                    im.verify()
                with Image.open(p) as im:
                    w, h = im.size
                    fmt = (im.format or p.suffix.lstrip(".")).lower()
                if w <= 0 or h <= 0:
                    raise ValueError("Invalid image dimensions")
                return TechnicalAssetReport(
                    asset_id=asset.asset_id,
                    asset_type=AssetType.IMAGE,
                    file_type=fmt,
                    container=fmt,
                    width=w,
                    height=h,
                    aspect_ratio=_aspect_label(w, h),
                    render_compatible=True,
                    normalization_notes=[] if w >= 720 and h >= 720 else ["Low resolution image; upscale carefully"],
                )
            except Exception as exc:
                return TechnicalAssetReport(
                    asset_id=asset.asset_id,
                    asset_type=AssetType.IMAGE,
                    file_type=p.suffix.lstrip(".").lower(),
                    is_corrupted=True,
                    render_compatible=False,
                    error_detail=f"Image decode failed: {exc}",
                )

        # Video or Audio via FFmpeg probe
        info = probe_media_ffmpeg(p)
        warnings: list[str] = []
        norm: list[str] = []

        if asset.asset_type == AssetType.AUDIO:
            pcm, err = decode_audio_pcm(p, sample_rate=16000, max_sec=10.0)
            if not info["has_audio"] or pcm is None:
                return TechnicalAssetReport(
                    asset_id=asset.asset_id,
                    asset_type=AssetType.AUDIO,
                    file_type=p.suffix.lstrip(".").lower(),
                    container=info["container"],
                    is_corrupted=True,
                    render_compatible=False,
                    error_detail=f"Audio decode failed: {err or 'no audio stream'}",
                )
            dur = info["duration_sec"] or round(pcm.size / 16000.0, 3)
            return TechnicalAssetReport(
                asset_id=asset.asset_id,
                asset_type=AssetType.AUDIO,
                file_type=p.suffix.lstrip(".").lower(),
                container=info["container"],
                audio_codec=info["audio_codec"],
                duration_sec=dur,
                sample_rate=info["sample_rate"],
                channels=info["channels"],
                has_audio=True,
                render_compatible=True,
                warnings=warnings,
                normalization_notes=["Resample to 48kHz stereo AAC at render"] if info["sample_rate"] != 48000 else [],
            )

        # Video inspection
        cap = cv2.VideoCapture(str(p))
        ok_open = cap.isOpened()
        frame_ok = False
        cv_w = cv_h = 0
        cv_fps = 0.0
        cv_dur = 0.0
        if ok_open:
            ret, _ = cap.read()
            frame_ok = bool(ret)
            cv_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
            cv_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
            cv_fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
            fcount = float(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0.0)
            if cv_fps > 0 and fcount > 0:
                cv_dur = fcount / cv_fps
        cap.release()

        if not ok_open or not frame_ok:
            return TechnicalAssetReport(
                asset_id=asset.asset_id,
                asset_type=AssetType.VIDEO,
                file_type=p.suffix.lstrip(".").lower(),
                container=info["container"],
                is_corrupted=True,
                render_compatible=False,
                error_detail="Video failed OpenCV frame decode.",
            )

        width = info["width"] or cv_w
        height = info["height"] or cv_h
        fps = info["fps"] or cv_fps
        duration = info["duration_sec"] or round(cv_dur, 3)
        is_vfr = bool(info["fps"] > 0 and info["tbr"] > 0 and abs(info["fps"] - info["tbr"]) > 1.5)
        if is_vfr:
            warnings.append(f"Possible VFR detected (fps={info['fps']:.2f}, tbr={info['tbr']:.2f})")
            norm.append("Normalize to constant frame rate during render")
        if info["rotation_deg"] % 360 != 0:
            norm.append(f"Apply rotation metadata ({info['rotation_deg']} deg)")
        if not info["has_audio"]:
            warnings.append("Video has no embedded audio track")

        # Validate embedded audio stream isn't corrupt if declared
        if info["has_audio"]:
            pcm, aerr = decode_audio_pcm(p, sample_rate=16000, max_sec=3.0)
            if pcm is None:
                warnings.append(f"Embedded audio track unreadable ({aerr}); will ignore audio track")
                info["has_audio"] = False

        return TechnicalAssetReport(
            asset_id=asset.asset_id,
            asset_type=AssetType.VIDEO,
            file_type=p.suffix.lstrip(".").lower(),
            container=info["container"],
            video_codec=info["video_codec"],
            audio_codec=info["audio_codec"] if info["has_audio"] else "",
            width=width,
            height=height,
            fps=round(fps, 3),
            duration_sec=round(duration, 3),
            sample_rate=info["sample_rate"] if info["has_audio"] else 0,
            channels=info["channels"] if info["has_audio"] else 0,
            aspect_ratio=_aspect_label(width, height),
            rotation_deg=info["rotation_deg"],
            has_audio=bool(info["has_audio"]),
            is_vfr=is_vfr,
            is_corrupted=False,
            render_compatible=True,
            warnings=warnings,
            normalization_notes=norm,
        )

    def _execute(self, payload: TechnicalAgentInput, usage: UsageAccumulator) -> TechnicalAgentOutput:
        reports = [self._inspect_one(a) for a in payload.assets]
        return TechnicalAgentOutput(reports=reports)


# ---------------------------------------------------------------------------
# Agent 1: Video Intelligence Analyst
# ---------------------------------------------------------------------------

class VideoAgentInput(BaseModel):
    assets: list[AssetRecord]
    technical_map: dict[str, TechnicalAssetReport]


class VideoAgentOutput(BaseModel):
    analyses: list[VideoAnalysis] = Field(default_factory=list)


class VideoIntelligenceAnalyst(BaseAgent[VideoAgentInput, VideoAgentOutput]):
    agent_id = "video_intelligence_analyst"
    name = "Video Intelligence Analyst"
    description = "Extracts scenes, shot boundaries, motion, shakiness, blur, lighting, colors, and edit opportunities."
    input_schema = VideoAgentInput
    output_schema = VideoAgentOutput
    tools = ("opencv_scene_detect", "laplacian_blur", "optical_motion", "vision_keyframes")
    max_retries = 1

    def __init__(self, provider: ModelProvider | None = None, store: ProjectStore | None = None) -> None:
        super().__init__(provider=provider)
        self.store = store

    def _analyze_one(
        self,
        asset: AssetRecord,
        tech: TechnicalAssetReport,
        usage: UsageAccumulator,
    ) -> VideoAnalysis:
        if self.store and asset.sha256:
            cached = self.store.get_cached_analysis(asset.sha256, "video_v2")
            if cached:
                cached["asset_id"] = asset.asset_id
                return VideoAnalysis.model_validate(cached)

        cap = cv2.VideoCapture(asset.path)
        duration = max(0.1, tech.duration_sec)
        fps = tech.fps if tech.fps > 0 else 24.0
        total_frames = max(1, int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or round(duration * fps)))
        sample_count = min(18, max(5, int(round(duration * 2.0))))
        sample_indices = sorted({int(round(i * (total_frames - 1) / max(1, sample_count - 1))) for i in range(sample_count)})

        prev_hist = None
        prev_gray = None
        scene_changes: list[float] = []
        brightness_vals: list[float] = []
        contrast_vals: list[float] = []
        blur_vals: list[float] = []
        motion_vals: list[float] = []
        sample_records: list[tuple[float, float, float, float]] = []
        keyframes_bgr: list[tuple[float, np.ndarray]] = []
        mid_frame_bgr: np.ndarray | None = None

        for idx in sample_indices:
            cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
            ok, frame = cap.read()
            if not ok or frame is None:
                continue
            t_sec = round(min(duration, idx / max(1.0, fps)), 3)
            small = cv2.resize(frame, (320, 180), interpolation=cv2.INTER_AREA)
            gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
            hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)

            b_mean = float(gray.mean() / 255.0)
            c_std = float(gray.std() / 255.0)
            lap_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())

            brightness_vals.append(b_mean)
            contrast_vals.append(c_std)
            blur_vals.append(lap_var)

            mot = 0.0
            if prev_gray is not None:
                diff = cv2.absdiff(gray, prev_gray)
                mot = float(diff.mean() / 255.0)
                motion_vals.append(mot)
            prev_gray = gray

            hist = cv2.calcHist([hsv], [0, 1], None, [24, 24], [0, 180, 0, 256])
            cv2.normalize(hist, hist, 0, 1, cv2.NORM_MINMAX)
            if prev_hist is not None:
                corr = float(cv2.compareHist(prev_hist, hist, cv2.HISTCMP_CORREL))
                if corr < 0.62 and (not scene_changes or (t_sec - scene_changes[-1]) >= 0.6):
                    scene_changes.append(t_sec)
            prev_hist = hist

            sample_records.append((t_sec, mot, lap_var, b_mean))
            if mid_frame_bgr is None or abs(t_sec - duration * 0.5) < duration * 0.25:
                mid_frame_bgr = small.copy()
            if len(keyframes_bgr) < 3 and (not keyframes_bgr or (t_sec - keyframes_bgr[-1][0]) >= duration / 3.2):
                keyframes_bgr.append((t_sec, small.copy()))
        cap.release()

        avg_b = float(np.mean(brightness_vals)) if brightness_vals else 0.5
        avg_c = float(np.mean(contrast_vals)) if contrast_vals else 0.15
        avg_blur = float(np.mean(blur_vals)) if blur_vals else 0.0
        avg_motion = float(np.mean(motion_vals)) if motion_vals else 0.0
        shakiness = float(np.std(motion_vals)) if len(motion_vals) >= 2 else 0.0

        # Quality score grounded strictly in sharpness, exposure, and contrast
        sharp_norm = min(1.0, avg_blur / 180.0)
        exp_norm = 1.0 - min(1.0, abs(avg_b - 0.48) / 0.48)
        contrast_norm = min(1.0, avg_c / 0.22)
        quality_score = round((0.45 * sharp_norm + 0.35 * exp_norm + 0.20 * contrast_norm) * 100.0, 1)
        is_poor = quality_score < 38.0 or avg_b < 0.16 or avg_blur < 25.0

        if avg_b < 0.25:
            lighting = "low_light_dark"
        elif avg_b > 0.78:
            lighting = "overexposed_bright"
        else:
            lighting = "balanced"

        cam_move = "dynamic" if avg_motion > 0.10 else ("gentle" if avg_motion > 0.025 else "static")
        dom_colors = _dominant_hex_colors(mid_frame_bgr) if mid_frame_bgr is not None else []
        focal_xy = _estimate_focal_centroid(cv2.cvtColor(mid_frame_bgr, cv2.COLOR_BGR2GRAY)) if mid_frame_bgr is not None else (0.5, 0.5)
        take_hash = _compute_take_cluster_hash(mid_frame_bgr) if mid_frame_bgr is not None else ""
        high_fps_ok = tech.fps >= 55.0

        # Save cached keyframe thumbnails
        kf_paths: list[str] = []
        if self.store and asset.sha256:
            kf_dir = self.store.cache_dir / asset.sha256[:16]
            kf_dir.mkdir(parents=True, exist_ok=True)
            for idx, (ts, img) in enumerate(keyframes_bgr):
                out_kf = kf_dir / f"kf_{idx}_{int(ts*100)}.jpg"
                if not out_kf.exists():
                    cv2.imwrite(str(out_kf), img, [cv2.IMWRITE_JPEG_QUALITY, 82])
                kf_paths.append(str(out_kf))

        # Shot boundaries from scene changes
        cuts = [0.0] + [c for c in scene_changes if 0.2 < c < duration - 0.2] + [round(duration, 3)]
        shot_boundaries = [(cuts[i], cuts[i + 1]) for i in range(len(cuts) - 1) if cuts[i + 1] - cuts[i] >= 0.25]

        # Sliding-window moment scoring (~1.5-2.0s windows) so long clips always expose peak windows
        moments: list[VideoMoment] = []
        opportunities: list[VideoEditOpportunity] = []
        if duration >= 4.0 and len(sample_records) >= 4:
            win_len = min(2.4, max(1.2, duration / 6.0))
            step = max(0.8, (duration - win_len) / 7.0)
            w_t = 0.0
            win_idx = 0
            while w_t + 0.8 <= duration and win_idx < 10:
                w_end = min(duration, w_t + win_len)
                seg_samples = [r for r in sample_records if w_t <= r[0] <= w_end]
                if seg_samples:
                    seg_mot = float(np.mean([r[1] for r in seg_samples]))
                    seg_sharp = float(np.mean([r[2] for r in seg_samples]))
                    seg_b = float(np.mean([r[3] for r in seg_samples]))
                    # Penalize first 0.5s dead camera start slightly when longer clips exist
                    start_penalty = 0.88 if (w_t < 0.25 and duration > 6.5) else 1.0
                    exp_ok = 1.0 - min(1.0, abs(seg_b - 0.46) / 0.46)
                    energy = min(1.0, (0.45 * min(1.0, seg_mot * 5.2) + 0.30 * min(1.0, seg_sharp / 180.0) + 0.25 * exp_ok) * start_penalty)
                    label = "action_peak" if seg_mot > 0.11 else ("establishing_shot" if win_idx == 0 else "moment_select")
                    moments.append(
                        VideoMoment(
                            start_time=round(w_t, 3),
                            end_time=round(w_end, 3),
                            label=label,
                            description=f"{label.replace('_', ' ')} (motion={seg_mot:.3f}, sharpness={seg_sharp:.1f}, luma={seg_b:.2f})",
                            motion_score=round(seg_mot, 4),
                            sharpness_score=round(seg_sharp, 1),
                            brightness_mean=round(seg_b, 3),
                            energy_score=round(energy, 3),
                            confidence=0.84,
                        )
                    )
                    if seg_mot > 0.08 and quality_score >= 45.0:
                        opportunities.append(
                            VideoEditOpportunity(
                                start_time=round(w_t, 3),
                                end_time=round(w_end, 3),
                                opportunity_type="speed_ramp",
                                reason=f"High motion ({seg_mot:.3f}) with acceptable quality ({quality_score})",
                                confidence=0.78,
                            )
                        )
                w_t += step
                win_idx += 1
        else:
            for s_idx, (st, en) in enumerate(shot_boundaries):
                seg_samples = [r for r in sample_records if st <= r[0] <= en]
                seg_mot = float(np.mean([r[1] for r in seg_samples])) if seg_samples else avg_motion
                seg_sharp = float(np.mean([r[2] for r in seg_samples])) if seg_samples else avg_blur
                seg_b = float(np.mean([r[3] for r in seg_samples])) if seg_samples else avg_b
                label = "establishing_shot" if s_idx == 0 else ("action_segment" if seg_mot > 0.07 else "detail_shot")
                moments.append(
                    VideoMoment(
                        start_time=round(st, 3),
                        end_time=round(en, 3),
                        label=label,
                        description=f"{label.replace('_', ' ')} (motion={seg_mot:.3f}, sharpness={seg_sharp:.1f})",
                        motion_score=round(seg_mot, 4),
                        sharpness_score=round(seg_sharp, 1),
                        brightness_mean=round(seg_b, 3),
                        energy_score=round(min(1.0, seg_mot * 5.0 + 0.2), 3),
                        confidence=0.82,
                    )
                )

        analysis = VideoAnalysis(
            asset_id=asset.asset_id,
            duration_sec=duration,
            width=tech.width,
            height=tech.height,
            fps=tech.fps,
            aspect_ratio=tech.aspect_ratio,
            scene_changes=scene_changes,
            shot_boundaries=shot_boundaries,
            keyframe_paths=kf_paths,
            camera_movement=cam_move,
            subject_movement=cam_move,
            lighting=lighting,
            brightness_mean=round(avg_b, 3),
            contrast_std=round(avg_c, 3),
            blur_score=round(avg_blur, 1),
            shakiness_score=round(shakiness, 4),
            motion_score=round(avg_motion, 4),
            visual_quality_score=quality_score,
            is_poor_quality=is_poor,
            dominant_colors=dom_colors,
            emotional_tone="moody" if avg_b < 0.30 else ("bright_energetic" if avg_b > 0.62 else "balanced"),
            storytelling_value=round(min(1.0, max(0.2, quality_score / 100.0 + avg_motion)), 2),
            moments=moments,
            editing_opportunities=opportunities,
            subject_centroid=focal_xy,
            take_cluster_hash=take_hash,
            is_high_fps_capable=high_fps_ok,
            analysis_mode="deterministic_cv",
        )

        # Optional multimodal Vision enrichment when GeminiProvider is active
        if self.provider and not getattr(self.provider, "is_fallback", True) and kf_paths:
            try:
                vis_resp = self.provider.generate_structured(
                    system_prompt="You are a professional Video Intelligence Analyst. Describe only what is visible in the keyframes concisely.",
                    user_prompt=(
                        f"Video asset '{asset.filename}' duration={duration:.2f}s, "
                        f"resolution={tech.width}x{tech.height}, motion={avg_motion:.3f}, lighting={lighting}. "
                        "Provide structured visual metadata."
                    ),
                    response_schema=_VisionVideoSummary,
                    image_paths=[Path(p) for p in kf_paths[:3]],
                    temperature=0.1,
                )
                usage.record(
                    prompt_tokens=vis_resp.prompt_tokens,
                    output_tokens=vis_resp.output_tokens,
                    estimated_cost_usd=vis_resp.estimated_cost_usd,
                    model_name=vis_resp.model_name,
                )
                s = vis_resp.parsed
                analysis.subject = s.subject
                analysis.objects = s.objects
                analysis.main_actions = s.main_actions
                analysis.camera_movement = s.camera_movement or analysis.camera_movement
                analysis.shot_size = s.shot_size
                analysis.background = s.background
                analysis.environment = s.environment
                analysis.emotional_tone = s.emotional_tone or analysis.emotional_tone
                analysis.storytelling_value = s.storytelling_value
                analysis.analysis_mode = "cv_plus_vision"
            except Exception as exc:
                logger.warning("Vision enrichment skipped for video %s: %s", asset.asset_id, exc)

        if self.store and asset.sha256:
            self.store.set_cached_analysis(asset.sha256, "video_v2", analysis.model_dump(mode="json"))
        return analysis

    def _execute(self, payload: VideoAgentInput, usage: UsageAccumulator) -> VideoAgentOutput:
        results: list[VideoAnalysis] = []
        for asset in payload.assets:
            tech = payload.technical_map.get(asset.asset_id)
            if asset.asset_type != AssetType.VIDEO or not tech or tech.is_corrupted:
                continue
            results.append(self._analyze_one(asset, tech, usage))
        return VideoAgentOutput(analyses=results)


# ---------------------------------------------------------------------------
# Agent 2: Image Intelligence Analyst
# ---------------------------------------------------------------------------

class ImageAgentInput(BaseModel):
    assets: list[AssetRecord]
    technical_map: dict[str, TechnicalAssetReport]


class ImageAgentOutput(BaseModel):
    analyses: list[ImageAnalysis] = Field(default_factory=list)


class ImageIntelligenceAnalyst(BaseAgent[ImageAgentInput, ImageAgentOutput]):
    agent_id = "image_intelligence_analyst"
    name = "Image Intelligence Analyst"
    description = "Evaluates image composition, sharpness, lighting, depth separation, and animation suitability."
    input_schema = ImageAgentInput
    output_schema = ImageAgentOutput
    tools = ("pil_inspect", "opencv_depth_heuristic", "vision_image_tags")
    max_retries = 1

    def __init__(self, provider: ModelProvider | None = None, store: ProjectStore | None = None) -> None:
        super().__init__(provider=provider)
        self.store = store

    def _analyze_one(
        self,
        asset: AssetRecord,
        tech: TechnicalAssetReport,
        usage: UsageAccumulator,
    ) -> ImageAnalysis:
        if self.store and asset.sha256:
            cached = self.store.get_cached_analysis(asset.sha256, "image_v1")
            if cached:
                cached["asset_id"] = asset.asset_id
                return ImageAnalysis.model_validate(cached)

        bgr = cv2.imread(asset.path)
        if bgr is None or bgr.size == 0:
            raise ValueError(f"Could not read image '{asset.path}'")
        h, w = bgr.shape[:2]
        small = cv2.resize(bgr, (320, max(180, int(320 * h / max(1, w)))), interpolation=cv2.INTER_AREA)
        gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
        b_mean = float(gray.mean() / 255.0)
        c_std = float(gray.std() / 255.0)
        sharp = float(cv2.Laplacian(gray, cv2.CV_64F).var())

        # Foreground vs background edge density separation heuristic for depth/parallax suitability
        edges = cv2.Canny(gray, 80, 180).astype(np.float32) / 255.0
        sh, sw = edges.shape
        cy0, cy1 = int(sh * 0.22), int(sh * 0.78)
        cx0, cx1 = int(sw * 0.22), int(sw * 0.78)
        center_density = float(edges[cy0:cy1, cx0:cx1].mean())
        mask = np.ones_like(edges, dtype=bool)
        mask[cy0:cy1, cx0:cx1] = False
        border_density = float(edges[mask].mean()) if mask.any() else 0.0
        depth_sep = round(min(1.0, max(0.0, (center_density - border_density * 0.6) * 4.5 + (0.25 if center_density > 0.06 else 0.0))), 3)

        sharp_norm = min(1.0, sharp / 200.0)
        exp_norm = 1.0 - min(1.0, abs(b_mean - 0.5) / 0.5)
        res_norm = min(1.0, (w * h) / (1080.0 * 1080.0))
        q_score = round((0.45 * sharp_norm + 0.30 * exp_norm + 0.25 * res_norm) * 100.0, 1)
        is_poor = q_score < 36.0 or sharp < 20.0 or w < 320 or h < 320

        orientation = "portrait" if h > w * 1.08 else ("landscape" if w > h * 1.08 else "square")
        lighting = "low_light_dark" if b_mean < 0.25 else ("overexposed_bright" if b_mean > 0.80 else "balanced")
        dom_colors = _dominant_hex_colors(small)
        focal_xy = _estimate_focal_centroid(gray)

        # Deterministic 2.5D Parallax Hazard Screening (Anti-Pattern #14 & Decision Matrix Row 6)
        hazard_reasons: list[str] = []
        blown_ratio = float((gray > 245).mean())
        if blown_ratio > 0.18:
            hazard_reasons.append(f"high specular/blown-highlight glass/window ratio ({blown_ratio:.2f})")
        edge_density = float(edges.mean())
        if edge_density > 0.22:
            hazard_reasons.append(f"dense thin-edge/railing pattern risk ({edge_density:.2f})")
        try:
            edge_u8 = (edges * 255.0).astype(np.uint8)
            lines = cv2.HoughLinesP(edge_u8, 1, np.pi / 180.0, threshold=70, minLineLength=int(min(sh, sw) * 0.35), maxLineGap=6)
            if lines is not None and len(lines) >= 28:
                hazard_reasons.append(f"many repeating straight lines/railings detected ({len(lines)})")
        except Exception:
            pass
        if w < 640 or h < 640:
            hazard_reasons.append(f"insufficient resolution headroom ({w}x{h}) for parallax warping")
        has_hazard = len(hazard_reasons) > 0

        # Recommend animation selectively — never parallax if hazard screening fails
        suitable: list[str] = ["photo_montage", "image_transitions"]
        if is_poor:
            rec_anim = "static"
            anim_reason = f"Low sharpness/resolution (quality={q_score}, sharp={sharp:.1f}); hold static to avoid amplifying flaws."
        elif depth_sep >= 0.45 and q_score >= 55.0 and not has_hazard:
            rec_anim = "parallax_2_5d"
            suitable.extend(["parallax_2_5d", "subject_isolation", "ken_burns", "cinematic_zoom"])
            anim_reason = f"Strong center/background separation ({depth_sep:.2f}), high quality ({q_score}), zero parallax hazards."
        elif has_hazard and depth_sep >= 0.45:
            rec_anim = "ken_burns"
            suitable.extend(["ken_burns", "cinematic_zoom"])
            anim_reason = f"Parallax hazard detected ({'; '.join(hazard_reasons)}); fell back to eased Ken Burns."
        elif orientation == "landscape" and w >= 800:
            rec_anim = "pan"
            suitable.extend(["pan", "ken_burns", "cinematic_zoom"])
            anim_reason = "Wide landscape framing suits gentle horizontal pan."
        else:
            rec_anim = "ken_burns"
            suitable.extend(["ken_burns", "cinematic_zoom"])
            anim_reason = f"Good image quality ({q_score}); subtle Ken Burns zoom keeps still photograph engaging."

        analysis = ImageAnalysis(
            asset_id=asset.asset_id,
            width=w,
            height=h,
            orientation=orientation,
            aspect_ratio=_aspect_label(w, h),
            lighting=lighting,
            brightness_mean=round(b_mean, 3),
            contrast_std=round(c_std, 3),
            sharpness_score=round(sharp, 1),
            visual_quality_score=q_score,
            is_poor_quality=is_poor,
            dominant_colors=dom_colors,
            visual_mood="moody" if b_mean < 0.30 else ("bright" if b_mean > 0.65 else "neutral"),
            depth_separation_score=depth_sep,
            has_parallax_hazard=has_hazard,
            parallax_hazard_reasons=hazard_reasons,
            focal_point=focal_xy,
            recommended_animation=rec_anim,
            suitable_techniques=suitable,
            animation_reason=anim_reason,
            analysis_mode="deterministic_cv",
        )

        if self.provider and not getattr(self.provider, "is_fallback", True):
            try:
                vis_resp = self.provider.generate_structured(
                    system_prompt="You are a professional Image Intelligence Analyst. Return concise visual descriptors.",
                    user_prompt=f"Image '{asset.filename}' {w}x{h} orientation={orientation} lighting={lighting}.",
                    response_schema=_VisionImageSummary,
                    image_paths=[Path(asset.path)],
                    temperature=0.1,
                )
                usage.record(
                    prompt_tokens=vis_resp.prompt_tokens,
                    output_tokens=vis_resp.output_tokens,
                    estimated_cost_usd=vis_resp.estimated_cost_usd,
                    model_name=vis_resp.model_name,
                )
                s = vis_resp.parsed
                analysis.subject = s.subject
                analysis.background = s.background
                analysis.composition = s.composition
                analysis.perspective = s.perspective
                analysis.visual_mood = s.visual_mood or analysis.visual_mood
                analysis.analysis_mode = "cv_plus_vision"
            except Exception as exc:
                logger.warning("Vision enrichment skipped for image %s: %s", asset.asset_id, exc)

        if self.store and asset.sha256:
            self.store.set_cached_analysis(asset.sha256, "image_v1", analysis.model_dump(mode="json"))
        return analysis

    def _execute(self, payload: ImageAgentInput, usage: UsageAccumulator) -> ImageAgentOutput:
        results: list[ImageAnalysis] = []
        for asset in payload.assets:
            tech = payload.technical_map.get(asset.asset_id)
            if asset.asset_type != AssetType.IMAGE or not tech or tech.is_corrupted:
                continue
            results.append(self._analyze_one(asset, tech, usage))
        return ImageAgentOutput(analyses=results)


# ---------------------------------------------------------------------------
# Agent 3: Audio Intelligence Analyst
# ---------------------------------------------------------------------------

class AudioAgentInput(BaseModel):
    assets: list[AssetRecord]
    technical_map: dict[str, TechnicalAssetReport]


class AudioAgentOutput(BaseModel):
    analyses: list[AudioAnalysis] = Field(default_factory=list)


class AudioIntelligenceAnalyst(BaseAgent[AudioAgentInput, AudioAgentOutput]):
    agent_id = "audio_intelligence_analyst"
    name = "Audio Intelligence Analyst"
    description = "Analyzes audio waveforms, silence, clipping, energy, speech activity, BPM, and beat timestamps."
    input_schema = AudioAgentInput
    output_schema = AudioAgentOutput
    tools = ("ffmpeg_pcm_decode", "scipy_dsp_beats", "speech_band_detector")
    max_retries = 1

    def __init__(self, provider: ModelProvider | None = None, store: ProjectStore | None = None) -> None:
        super().__init__(provider=provider)
        self.store = store

    def _analyze_waveform(self, asset: AssetRecord, tech: TechnicalAssetReport, source_kind: str) -> AudioAnalysis:
        sr = 16000
        pcm, err = decode_audio_pcm(Path(asset.path), sample_rate=sr, max_sec=180.0)
        if pcm is None or pcm.size < 160:
            return AudioAnalysis(
                asset_id=asset.asset_id,
                source_kind=source_kind,  # type: ignore[arg-type]
                duration_sec=tech.duration_sec,
                sample_rate=tech.sample_rate,
                channels=tech.channels,
                is_corrupted=True,
                low_confidence=True,
                warnings=[f"Audio decode failed: {err}"],
            )

        dur = round(float(pcm.size) / sr, 3)
        abs_pcm = np.abs(pcm)
        peak = float(abs_pcm.max())
        rms = float(np.sqrt(np.mean(np.square(pcm)) + 1e-12))
        rms_dbfs = round(20.0 * math.log10(max(rms, 1e-6)), 2)
        has_clipping = peak >= 0.995
        is_silent = rms_dbfs < -52.0

        # 0.5s energy curve & silence detection
        win = int(sr * 0.5)
        energy_curve: list[tuple[float, float]] = []
        frame_rms: list[float] = []
        for i in range(0, pcm.size, win):
            chunk = pcm[i : i + win]
            if chunk.size == 0:
                continue
            r = float(np.sqrt(np.mean(np.square(chunk)) + 1e-12))
            frame_rms.append(r)
            energy_curve.append((round(i / sr, 2), round(r, 4)))

        noise_floor = float(np.percentile(frame_rms, 15)) if frame_rms else 1e-5
        noise_floor_dbfs = round(20.0 * math.log10(max(noise_floor, 1e-6)), 2)

        silence_segments: list[tuple[float, float]] = []
        sil_thresh = max(0.004, min(0.015, noise_floor * 1.15))
        in_sil = False
        sil_start = 0.0
        for t, r in energy_curve:
            if r < sil_thresh and not in_sil:
                in_sil = True
                sil_start = t
            elif r >= sil_thresh and in_sil:
                in_sil = False
                if t - sil_start >= 0.5:
                    silence_segments.append((sil_start, t))
        if in_sil and dur - sil_start >= 0.5:
            silence_segments.append((sil_start, dur))

        # Speech activity heuristic (300-3400Hz band energy + syllable modulation)
        speech_segments: list[SpeechSegment] = []
        speech_ratio = 0.0
        if not is_silent and pcm.size > sr // 2:
            sos_speech = signal.butter(4, [300.0 / (sr / 2), 3400.0 / (sr / 2)], btype="bandpass", output="sos")
            sp_band = signal.sosfilt(sos_speech, pcm)
            sp_env = np.abs(sp_band)
            step = int(sr * 0.2)
            sp_blocks = [float(np.sqrt(np.mean(sp_env[i : i + step] ** 2))) for i in range(0, sp_env.size - step, step)]
            if sp_blocks:
                sp_arr = np.array(sp_blocks)
                total_rms = float(np.sqrt(np.mean(pcm ** 2)) + 1e-9)
                band_ratio = float(np.sqrt(np.mean(sp_band ** 2)) / total_rms)
                # Syllabic amplitude modulation ~2-7 Hz is stronger in speech than flat tones
                mod_cv = float(np.std(sp_arr) / (np.mean(sp_arr) + 1e-6))
                sp_thresh = max(0.015, float(np.median(sp_arr)) * 0.65)
                active = sp_arr > sp_thresh
                speech_ratio = float(active.mean())
                if band_ratio > 0.58 and mod_cv > 0.35 and dur >= 1.0:
                    start_i = None
                    for idx, flag in enumerate(active):
                        if flag and start_i is None:
                            start_i = idx
                        elif not flag and start_i is not None:
                            st_t = round(start_i * 0.2, 2)
                            en_t = round(idx * 0.2, 2)
                            if en_t - st_t >= 0.6:
                                speech_segments.append(
                                    SpeechSegment(start_time=st_t, end_time=en_t, text="", confidence=round(min(0.85, mod_cv), 2))
                                )
                            start_i = None
                    if start_i is not None:
                        st_t = round(start_i * 0.2, 2)
                        en_t = round(len(active) * 0.2, 2)
                        if en_t - st_t >= 0.6:
                            speech_segments.append(
                                SpeechSegment(start_time=st_t, end_time=en_t, text="", confidence=round(min(0.85, mod_cv), 2))
                            )

        has_speech = len(speech_segments) > 0

        # Real onset-envelope BPM & beat detection (NEVER invented!)
        est_bpm: float | None = None
        bpm_conf = 0.0
        beat_times: list[float] = []
        beats_conf = 0.0
        sound_events: list[SoundEvent] = []
        is_likely_music = False

        if not is_silent and dur >= 2.5:
            hop = 160  # 100 Hz envelope
            n_frames = pcm.size // hop
            if n_frames >= 250:
                env = np.sqrt(np.mean(pcm[: n_frames * hop].reshape(n_frames, hop) ** 2, axis=1))
                onset = np.maximum(0.0, np.diff(env, prepend=env[0]))
                if onset.max() > 1e-4:
                    onset_norm = onset / onset.max()
                    peaks, props = signal.find_peaks(onset_norm, height=0.35, distance=25, prominence=0.18)
                    peak_times = [round(float(pk) * hop / sr, 3) for pk in peaks]
                    for pk, h_val in zip(peaks[:25], props.get("peak_heights", [])):
                        sound_events.append(
                            SoundEvent(time_sec=round(float(pk) * hop / sr, 3), event_type="onset_peak", intensity=round(float(h_val), 3))
                        )
                    if len(peak_times) >= 4:
                        iois = np.diff(peak_times)
                        valid_iois = iois[(iois >= 0.30) & (iois <= 1.0)]  # 60-200 BPM
                        if valid_iois.size >= 3:
                            med_ioi = float(np.median(valid_iois))
                            std_ioi = float(np.std(valid_iois))
                            regularity = max(0.0, min(1.0, 1.0 - (std_ioi / (med_ioi + 1e-6)) * 2.2))
                            # Autocorrelation check strengthens confidence on true rhythmic tracks
                            ac = np.correlate(onset_norm - onset_norm.mean(), onset_norm - onset_norm.mean(), mode="full")
                            ac = ac[ac.size // 2 :]
                            lag = int(round(med_ioi * 100))
                            ac_strength = float(ac[lag] / (ac[0] + 1e-9)) if 0 < lag < ac.size else 0.0
                            combined_conf = round(max(0.0, min(0.95, 0.55 * regularity + 0.45 * max(0.0, ac_strength))), 3)
                            if combined_conf >= 0.30:
                                est_bpm = round(60.0 / med_ioi, 1)
                                bpm_conf = combined_conf
                                beat_times = peak_times
                                beats_conf = combined_conf
                                is_likely_music = (not has_speech and combined_conf >= 0.45) or (
                                    source_kind == "standalone_audio" and asset.role.value == "music" and combined_conf >= 0.40
                                )

        if asset.role.value == "music" and not is_silent:
            is_likely_music = True

        # Music sections from energy curve terciles
        sections: list[MusicSection] = []
        if frame_rms:
            lo = float(np.percentile(frame_rms, 33))
            hi = float(np.percentile(frame_rms, 66))
            chunk_len = max(1, len(frame_rms) // 3)
            for s_i in range(0, len(frame_rms), chunk_len):
                part = frame_rms[s_i : s_i + chunk_len]
                avg_e = float(np.mean(part))
                lvl = "high" if avg_e >= hi and avg_e > 0.05 else ("medium" if avg_e >= lo and avg_e > 0.015 else "low")
                sections.append(
                    MusicSection(
                        start_time=round(s_i * 0.5, 2),
                        end_time=round(min(dur, (s_i + len(part)) * 0.5), 2),
                        energy_level=lvl,
                        avg_energy=round(avg_e, 4),
                    )
                )

        sync_opps: list[str] = []
        if beat_times and beats_conf >= 0.45:
            sync_opps.append("beat_sync")
        if has_speech:
            sync_opps.extend(["audio_ducking", "dialogue_sync", "j_cut", "l_cut"])
        if len(sections) >= 2:
            sync_opps.append("music_transition")

        warnings: list[str] = []
        if is_silent:
            warnings.append("Audio track is silent or near-silent.")
        if has_clipping:
            warnings.append("Audio peak clipping detected (peak >= 0.995).")
        low_conf = beats_conf < 0.45 and not is_silent
        if low_conf and is_likely_music:
            warnings.append(f"Beat/BPM estimate is low confidence ({beats_conf:.2f}); avoid hard beat-locking.")

        q_score = 90.0
        if is_silent:
            q_score = 20.0
        else:
            if has_clipping:
                q_score -= 30.0
            if noise_floor_dbfs > -28.0:
                q_score -= 15.0
        q_score = round(max(10.0, min(100.0, q_score)), 1)

        return AudioAnalysis(
            asset_id=asset.asset_id,
            source_kind=source_kind,  # type: ignore[arg-type]
            duration_sec=dur,
            sample_rate=tech.sample_rate or sr,
            channels=tech.channels or 1,
            is_silent=is_silent,
            is_corrupted=False,
            rms_dbfs=rms_dbfs,
            peak_amplitude=round(peak, 4),
            has_clipping=has_clipping,
            noise_floor_dbfs=noise_floor_dbfs,
            estimated_bpm=est_bpm,
            bpm_confidence=bpm_conf,
            beat_timestamps=beat_times,
            beats_confidence=beats_conf,
            low_confidence=low_conf,
            energy_curve=energy_curve,
            silence_segments=silence_segments,
            speech_segments=speech_segments,
            has_speech=has_speech,
            sound_events=sound_events,
            music_sections=sections,
            emotional_characteristics="energetic" if (est_bpm and est_bpm >= 115) else ("calm" if not is_silent else "silent"),
            is_likely_music=is_likely_music,
            audio_quality_score=q_score,
            sync_opportunities=sync_opps,
            warnings=warnings,
        )

    def _execute(self, payload: AudioAgentInput, usage: UsageAccumulator) -> AudioAgentOutput:
        results: list[AudioAnalysis] = []
        for asset in payload.assets:
            tech = payload.technical_map.get(asset.asset_id)
            if not tech or tech.is_corrupted:
                continue
            if asset.asset_type == AssetType.AUDIO:
                if self.store and asset.sha256:
                    cached = self.store.get_cached_analysis(asset.sha256, "audio_v1")
                    if cached:
                        cached["asset_id"] = asset.asset_id
                        results.append(AudioAnalysis.model_validate(cached))
                        continue
                a = self._analyze_waveform(asset, tech, "standalone_audio")
                if self.store and asset.sha256 and not a.is_corrupted:
                    self.store.set_cached_analysis(asset.sha256, "audio_v1", a.model_dump(mode="json"))
                results.append(a)
            elif asset.asset_type == AssetType.VIDEO and tech.has_audio:
                a = self._analyze_waveform(asset, tech, "video_audio_track")
                results.append(a)
        return AudioAgentOutput(analyses=results)


# ---------------------------------------------------------------------------
# Layer 1 Consolidator (Parallel Execution)
# ---------------------------------------------------------------------------

def run_media_intelligence_layer(
    assets: list[AssetRecord],
    *,
    provider: ModelProvider | None = None,
    store: ProjectStore | None = None,
) -> tuple[MediaIntelligenceReport, list[Any]]:
    """Run Technical Analyst first, then run Video, Image, and Audio Analysts in parallel."""
    runs: list[Any] = []
    tech_agent = TechnicalMediaAnalyst(provider=provider)
    tech_out, tech_run = tech_agent.run(TechnicalAgentInput(assets=assets), stage="MEDIA_ANALYSIS")
    runs.append(tech_run)
    tech_map = {r.asset_id: r for r in tech_out.reports}

    vid_agent = VideoIntelligenceAnalyst(provider=provider, store=store)
    img_agent = ImageIntelligenceAnalyst(provider=provider, store=store)
    aud_agent = AudioIntelligenceAnalyst(provider=provider, store=store)

    with ThreadPoolExecutor(max_workers=3) as pool:
        f_vid = pool.submit(vid_agent.run, VideoAgentInput(assets=assets, technical_map=tech_map), stage="MEDIA_ANALYSIS")
        f_img = pool.submit(img_agent.run, ImageAgentInput(assets=assets, technical_map=tech_map), stage="MEDIA_ANALYSIS")
        f_aud = pool.submit(aud_agent.run, AudioAgentInput(assets=assets, technical_map=tech_map), stage="MEDIA_ANALYSIS")
        vid_out, vid_run = f_vid.result()
        img_out, img_run = f_img.result()
        aud_out, aud_run = f_aud.result()

    runs.extend([vid_run, img_run, aud_run])

    valid_video_ids = [v.asset_id for v in vid_out.analyses]
    valid_image_ids = [i.asset_id for i in img_out.analyses]
    valid_audio_ids = [a.asset_id for a in aud_out.analyses if not a.is_corrupted]
    corrupted_ids = [r.asset_id for r in tech_out.reports if r.is_corrupted]
    corrupted_ids.extend([a.asset_id for a in aud_out.analyses if a.is_corrupted and a.asset_id not in corrupted_ids])

    has_speech = any(a.has_speech for a in aud_out.analyses if not a.is_corrupted)
    music_candidates = [
        a for a in aud_out.analyses
        if not a.is_corrupted and not a.is_silent and (a.is_likely_music or a.source_kind == "standalone_audio")
    ]
    primary_music_id = None
    if music_candidates:
        music_candidates.sort(key=lambda x: (1 if x.is_likely_music else 0, x.beats_confidence, x.duration_sec), reverse=True)
        primary_music_id = music_candidates[0].asset_id
    has_music = primary_music_id is not None

    q_vals = [v.visual_quality_score for v in vid_out.analyses] + [i.visual_quality_score for i in img_out.analyses]
    b_vals = [v.brightness_mean for v in vid_out.analyses] + [i.brightness_mean for i in img_out.analyses]
    avg_q = round(float(np.mean(q_vals)), 1) if q_vals else 50.0
    min_b = round(float(np.min(b_vals)), 3) if b_vals else 0.5

    # Determine concise media profile for Layer 2 KB retrieval
    if has_speech:
        profile = "dialogue"
    elif valid_video_ids and valid_image_ids:
        profile = "mixed_media"
    elif len(valid_video_ids) > 1:
        profile = "multi_video"
    elif valid_video_ids:
        profile = "video_only"
    elif valid_image_ids and has_music:
        profile = "images_with_music"
    elif valid_image_ids:
        profile = "images_only"
    else:
        profile = "audio_only"

    warnings: list[str] = []
    for r in tech_out.reports:
        warnings.extend([f"{r.asset_id}: {w}" for w in r.warnings])
        if r.is_corrupted:
            warnings.append(f"{r.asset_id}: quarantined ({r.error_detail})")
    for a in aud_out.analyses:
        warnings.extend([f"{a.asset_id}: {w}" for w in a.warnings])

    report = MediaIntelligenceReport(
        technical_reports=tech_out.reports,
        video_analyses=vid_out.analyses,
        image_analyses=img_out.analyses,
        audio_analyses=aud_out.analyses,
        valid_video_ids=valid_video_ids,
        valid_image_ids=valid_image_ids,
        valid_audio_ids=valid_audio_ids,
        corrupted_asset_ids=corrupted_ids,
        media_profile=profile,
        has_speech=has_speech,
        has_music=has_music,
        primary_music_asset_id=primary_music_id,
        avg_visual_quality=avg_q,
        min_brightness=min_b,
        warnings=warnings,
    )
    return report, runs

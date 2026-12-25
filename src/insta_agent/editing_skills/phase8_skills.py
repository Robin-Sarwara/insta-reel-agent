"""End-to-end offline FFmpeg/OpenCV/Pillow implementations for the 10 Phase 8 Medium VFX & compositing skills.

Covers:
- #11  cutout-background-stroke-outline
- #12  privacy-face-blur-tracking
- #13  clone-dual-video-effect
- #14  eye-masking-composite
- #24  depth-graph-silhouette
- #33  double-exposure-silhouette
- #40  gta-sliver-track-matte-intro
- #99  puzzle-shatter-glass-transition
- #104 invisible-liquid-refraction-subject
- #108 player3-pseudo-3d-tilt-overlay
"""

from __future__ import annotations

import logging
import math
import re
import subprocess
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy.spatial import Voronoi

from insta_agent.config import Settings
from insta_agent.editing_skills.phase4_skills import (
    _crop_zoom,
    _decode_pcm_f32,
    _write_wav_f32,
)
from insta_agent.editing_skills.planner import EditingSkillPlan
from insta_agent.editing_skills.skills_impl import (
    FPS,
    H,
    INNER_X_MAX,
    INNER_X_MIN,
    INNER_Y_MAX,
    INNER_Y_MIN,
    W,
    _close_ffmpeg_writer,
    _composite_rgba,
    _load_bold_font,
    _load_frames_subset,
    _open_ffmpeg_writer,
    _probe_duration,
    _smoothstep,
)
from insta_agent.pro_effects import detect_audio_beats

logger = logging.getLogger(__name__)


def _hex_to_bgr(hex_str: str, fallback: tuple[int, int, int] = (255, 229, 0)) -> tuple[int, int, int]:
    s = (hex_str or "").strip().lstrip("#")
    if len(s) != 6:
        return fallback
    try:
        r = int(s[0:2], 16)
        g = int(s[2:4], 16)
        b = int(s[4:6], 16)
        return (b, g, r)
    except ValueError:
        return fallback


def _fallback_hero_superellipse(sw: int, sh: int) -> np.ndarray:
    """Deterministic lower-center foreground matte when GrabCut collapses on flat/synthetic inputs."""
    yy, xx = np.mgrid[0:sh, 0:sw].astype(np.float32)
    nx = (xx - sw * 0.50) / (sw * 0.42)
    ny = (yy - sh * 0.67) / (sh * 0.21)
    d = np.power(np.abs(nx), 2.8) + np.power(np.abs(ny), 2.4)
    mask = np.clip((1.05 - d) * 4.0, 0.0, 1.0).astype(np.float32)
    return cv2.GaussianBlur(mask, (0, 0), 2.2)


_REMBG_SESSION: Any = None
_REMBG_FAILED: bool = False


def _get_rembg_session() -> Any:
    """Lazily load and cache the neural `isnet-general-use` matting session once per process."""
    global _REMBG_SESSION, _REMBG_FAILED
    if _REMBG_FAILED:
        return None
    if _REMBG_SESSION is not None:
        return _REMBG_SESSION
    try:
        import rembg

        _REMBG_SESSION = rembg.new_session("isnet-general-use")
        return _REMBG_SESSION
    except Exception as exc:
        logger.warning("rembg unavailable (%s); using offline fallback matte", exc)
        _REMBG_FAILED = True
        return None


def _segment_hero_subject_mask(frame_bgr: np.ndarray) -> np.ndarray:
    """High-precision neural `rembg` (isnet-general-use) hero cutout with deterministic fallback."""
    sw, sh = 540, 960
    small = cv2.resize(frame_bgr, (sw, sh), interpolation=cv2.INTER_AREA)

    soft: np.ndarray | None = None
    session = _get_rembg_session()
    if session is not None:
        try:
            import rembg

            pil_rgb = Image.fromarray(cv2.cvtColor(small, cv2.COLOR_BGR2RGB))
            mask_pil = rembg.remove(pil_rgb, session=session, only_mask=True)
            raw = np.array(mask_pil, dtype=np.float32) / 255.0
            # Tighten translucent haze so wings/splitters/tires stay razor-solid
            tight = np.clip((raw - 0.16) / 0.62, 0.0, 1.0)
            hard = (tight >= 0.45).astype(np.uint8) * 255
            k5 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
            hard = cv2.morphologyEx(hard, cv2.MORPH_CLOSE, k5)
            hard = cv2.morphologyEx(hard, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)))
            num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(hard, connectivity=8)
            if num_labels > 1:
                # Keep components >= 4% of image area (preserves detached mirror/antenna while dropping specks)
                min_area = int(sw * sh * 0.008)
                keep = np.zeros_like(hard)
                for li in range(1, num_labels):
                    if int(stats[li, cv2.CC_STAT_AREA]) >= min_area:
                        keep[labels == li] = 255
                if np.any(keep > 0):
                    hard = keep
            cov = float(np.mean(hard > 0))
            if 0.05 <= cov <= 0.85:
                edge_soft = cv2.GaussianBlur(hard.astype(np.float32) / 255.0, (0, 0), 1.1)
                soft = np.clip(np.maximum(tight * 0.85, edge_soft), 0.0, 1.0)
                # Suppress stray low-alpha ghosts far outside solid contour
                soft = np.where(cv2.dilate(hard, k5) > 0, soft, 0.0).astype(np.float32)
        except Exception as exc:
            logger.debug("rembg inference fallback triggered (%s)", exc)

    if soft is None:
        soft = _fallback_hero_superellipse(sw, sh)

    full = cv2.resize(soft, (W, H), interpolation=cv2.INTER_LINEAR)
    return np.clip(full, 0.0, 1.0).astype(np.float32)


def _compute_shot_masks(frames: list[np.ndarray], *, cut_diff: float = 12.0, max_stride: int = 36) -> tuple[list[np.ndarray], list[int]]:
    """Compute unique shot-level masks (RAM-friendly) and return `(unique_masks, frame_to_mask_idx)`."""
    unique: list[np.ndarray] = []
    indices: list[int] = []
    prev_small: np.ndarray | None = None
    last_refresh = -999
    for fi, fr in enumerate(frames):
        cur_small = cv2.resize(fr, (90, 160), interpolation=cv2.INTER_AREA).astype(np.float32)
        need = prev_small is None or (fi - last_refresh >= max_stride) or float(np.mean(np.abs(cur_small - prev_small))) > cut_diff
        if need:
            unique.append(_segment_hero_subject_mask(fr))
            last_refresh = fi
        indices.append(len(unique) - 1)
        prev_small = cur_small
    return unique, indices


def _detect_shot_cuts(frames: list[np.ndarray], *, min_gap_f: int = 24, max_cuts: int = 3) -> list[int]:
    diffs: list[tuple[float, int]] = []
    prev_s = cv2.resize(frames[0], (90, 160), interpolation=cv2.INTER_AREA).astype(np.float32)
    for fi in range(1, len(frames)):
        cur_s = cv2.resize(frames[fi], (90, 160), interpolation=cv2.INTER_AREA).astype(np.float32)
        d = float(np.mean(np.abs(cur_s - prev_s)))
        if d > 18.0:
            diffs.append((d, fi))
        prev_s = cur_s
    diffs.sort(reverse=True)
    chosen: list[int] = []
    for _d, fi in diffs:
        if fi < 16 or fi > len(frames) - 18:
            continue
        if all(abs(fi - c) >= min_gap_f for c in chosen):
            chosen.append(fi)
            if len(chosen) >= max_cuts:
                break
    if len(chosen) < max_cuts:
        for k in range(1, max_cuts + 1):
            cand = int(round(k * len(frames) / float(max_cuts + 1)))
            if cand >= 14 and cand <= len(frames) - 16 and all(abs(cand - c) >= min_gap_f for c in chosen):
                chosen.append(cand)
            if len(chosen) >= max_cuts:
                break
    return sorted(chosen)


def _scale_mask_from_center(mask: np.ndarray, scale: float) -> np.ndarray:
    if abs(scale - 1.0) < 1e-4:
        return mask
    m = cv2.getRotationMatrix2D((W * 0.5, H * 0.5), 0.0, float(scale))
    return cv2.warpAffine(mask, m, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0.0)


def _build_stylized_backdrop(src_bgr: np.ndarray, bg_style: str) -> np.ndarray:
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    yn = yy / float(H)
    if bg_style == "neon_grid":
        grad = np.zeros((H, W, 3), dtype=np.float32)
        grad[:, :, 0] = 68.0 * (1.0 - yn) + 28.0 * yn  # B
        grad[:, :, 1] = 16.0 * (1.0 - yn) + 12.0 * yn  # G
        grad[:, :, 2] = 48.0 * (1.0 - yn) + 14.0 * yn  # R
        grid_mask = ((np.abs((xx % 90) - 45) < 2) | (np.abs((yy % 90) - 45) < 2)).astype(np.float32)
        horizon = np.clip((yn - 0.52) / 0.48, 0.0, 1.0)
        grad[:, :, 0] += grid_mask * horizon * 190.0
        grad[:, :, 1] += grid_mask * horizon * 110.0
        grad[:, :, 2] += grid_mask * horizon * 20.0
    elif bg_style == "dark_studio":
        xn = (xx - W * 0.5) / (W * 0.55)
        dy = (yy - H * 0.44) / (H * 0.50)
        spot = np.exp(-(xn * xn + dy * dy) * 1.65)
        grad = np.zeros((H, W, 3), dtype=np.float32)
        grad[:, :, 0] = 18.0 + spot * 68.0
        grad[:, :, 1] = 16.0 + spot * 64.0
        grad[:, :, 2] = 18.0 + spot * 72.0
    else:  # cyber_sunset
        grad = np.zeros((H, W, 3), dtype=np.float32)
        # Midnight indigo top -> magenta mid -> twilight amber glow lower
        t1 = np.clip(yn / 0.55, 0.0, 1.0)
        t2 = np.clip((yn - 0.45) / 0.55, 0.0, 1.0)
        grad[:, :, 0] = 58.0 * (1.0 - t1) + 92.0 * t1 * (1.0 - t2) + 28.0 * t2
        grad[:, :, 1] = 20.0 * (1.0 - t1) + 46.0 * t1 * (1.0 - t2) + 78.0 * t2
        grad[:, :, 2] = 36.0 * (1.0 - t1) + 195.0 * t1 * (1.0 - t2) + 235.0 * t2

    soft_src = cv2.GaussianBlur(src_bgr, (0, 0), 26.0).astype(np.float32)
    blended = np.clip(grad * 0.75 + soft_src * 0.25, 0.0, 255.0).astype(np.uint8)
    return blended


# ---------------------------------------------------------------------------
# Skill #11: Cutout, Background Removal/Replacement and Stroke Outlines
# ---------------------------------------------------------------------------


def run_cutout_background_stroke_outline(
    *,
    settings: Settings,
    ffmpeg_exe: str,
    input_video: Path,
    output_video: Path,
    work_dir: Path,
    plan: EditingSkillPlan,
    params: dict[str, Any],
    output_dir: Path,
) -> dict[str, Any]:
    src_dur = max(2.0, _probe_duration(ffmpeg_exe, input_video))
    target_dur = max(4.0, min(src_dur, float(plan.target_duration_sec or 8.0)))
    frames = _load_frames_subset(input_video, max_frames=int(round(target_dur * FPS)))
    total_f = len(frames)

    bg_style = str(params.get("bg_style") or "cyber_sunset").strip().lower()
    if bg_style not in {"cyber_sunset", "neon_grid", "dark_studio"}:
        bg_style = "cyber_sunset"
    stroke_w = max(3, min(18, int(params.get("stroke_width_px", 8))))
    stroke_bgr = np.array(_hex_to_bgr(str(params.get("stroke_color_hex") or "#00E5FF")), dtype=np.float32)

    unique_masks, mask_indices = _compute_shot_masks(frames)
    # Precompute stroke rings & blurred backdrops per unique mask
    k_stroke = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (stroke_w * 2 + 1, stroke_w * 2 + 1))
    stroke_cache: list[tuple[np.ndarray, np.ndarray]] = []
    covs: list[float] = []
    for mk in unique_masks:
        hard = (mk >= 0.45).astype(np.uint8)
        dil = cv2.dilate(hard, k_stroke, iterations=1)
        ring = np.clip((dil.astype(np.float32) - hard.astype(np.float32)), 0.0, 1.0)
        glow = cv2.GaussianBlur(ring, (0, 0), max(4.0, stroke_w * 1.1))
        ring_a = np.clip(ring * 0.96 + glow * 0.55, 0.0, 1.0)[:, :, None]
        stroke_cache.append((mk[:, :, None], ring_a))
        covs.append(float(np.mean(hard > 0) * 100.0))

    bg_cache: dict[int, np.ndarray] = {}
    deltas: list[float] = []
    proc = _open_ffmpeg_writer(ffmpeg_exe, output_video=output_video, audio_source=input_video, duration_sec=total_f / float(FPS))
    assert proc.stdin is not None
    try:
        for fi, fr in enumerate(frames):
            mi = mask_indices[fi]
            if mi not in bg_cache:
                bg_cache[mi] = _build_stylized_backdrop(fr, bg_style)
            prog = fi / float(max(1, total_f - 1))
            fg_scale = 1.00 + 0.04 * _smoothstep(prog)
            bg_scale = 1.05 - 0.05 * _smoothstep(prog)

            bg_fr = _crop_zoom(bg_cache[mi], bg_scale).astype(np.float32)
            fg_fr = _crop_zoom(fr, fg_scale).astype(np.float32)
            fg_m, ring_m = stroke_cache[mi]
            if abs(fg_scale - 1.0) > 0.002:
                fg_m = _scale_mask_from_center(fg_m[:, :, 0], fg_scale)[:, :, None]
                ring_m = _scale_mask_from_center(ring_m[:, :, 0], fg_scale)[:, :, None]

            comp = bg_fr * (1.0 - ring_m * 0.92) + stroke_bgr * (ring_m * 0.92)
            comp = comp * (1.0 - fg_m) + fg_fr * fg_m
            out = np.clip(comp, 0, 255).astype(np.uint8)
            if fi % 15 == 0:
                deltas.append(float(np.mean(np.abs(out.astype(np.float32) - fr.astype(np.float32)))))
            proc.stdin.write(out.tobytes())
    finally:
        _close_ffmpeg_writer(proc, "cutout-background-stroke-outline")

    return {
        "fg_coverage_pct": round(float(np.mean(covs)), 2),
        "stroke_width_px": stroke_w,
        "bg_style": bg_style,
        "mean_rgb_delta": round(float(np.mean(deltas)) if deltas else 0.0, 2),
    }


# ---------------------------------------------------------------------------
# Skill #12: Privacy Face-Blur That Follows the Subject
# ---------------------------------------------------------------------------


def run_privacy_face_blur_tracking(
    *,
    settings: Settings,
    ffmpeg_exe: str,
    input_video: Path,
    output_video: Path,
    work_dir: Path,
    plan: EditingSkillPlan,
    params: dict[str, Any],
    output_dir: Path,
) -> dict[str, Any]:
    src_dur = max(2.0, _probe_duration(ffmpeg_exe, input_video))
    target_dur = max(4.0, min(src_dur, float(plan.target_duration_sec or 8.0)))
    frames = _load_frames_subset(input_video, max_frames=int(round(target_dur * FPS)))
    total_f = len(frames)

    blur_k = max(21, int(params.get("blur_strength", 61)))
    if blur_k % 2 == 0:
        blur_k += 1
    mosaic_px = max(6, min(28, int(params.get("mosaic_px", 14))))
    margin_scale = max(1.05, min(1.8, float(params.get("margin_scale", 1.25))))

    haar_path = Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"
    face_cascade = cv2.CascadeClassifier(str(haar_path)) if haar_path.exists() else None

    tracking_mode = "tracked_roi"
    haar_hits = 0
    boxes: list[tuple[float, float, float, float]] = []

    for fi, fr in enumerate(frames):
        detected: tuple[float, float, float, float] | None = None
        if face_cascade is not None and (fi % 3 == 0 or not boxes):
            small_g = cv2.cvtColor(cv2.resize(fr, (270, 480)), cv2.COLOR_BGR2GRAY)
            faces = face_cascade.detectMultiScale(small_g, scaleFactor=1.15, minNeighbors=5, minSize=(28, 28))
            if len(faces) > 0:
                fx, fy, fw, fh = max(faces, key=lambda b: b[2] * b[3])
                detected = ((fx + fw * 0.5) * 4.0, (fy + fh * 0.5) * 4.0, fw * 4.0, fh * 4.0)
                haar_hits += 1
        if detected is not None:
            raw_b = detected
        else:
            # Track tight plate/cockpit privacy box in lower vehicle band
            y0, y1 = int(H * 0.60), int(H * 0.84)
            x0, x1 = int(W * 0.24), int(W * 0.76)
            band = cv2.resize(fr[y0:y1, x0:x1], (160, 120), interpolation=cv2.INTER_AREA)
            gray = cv2.cvtColor(band, cv2.COLOR_BGR2GRAY)
            edges = cv2.Canny(gray, 80, 180).astype(np.float32)
            hm = cv2.GaussianBlur(edges, (0, 0), 12.0)
            _, _, _, max_loc = cv2.minMaxLoc(hm)
            cx = x0 + (max_loc[0] / 160.0) * (x1 - x0)
            cy = y0 + (max_loc[1] / 120.0) * (y1 - y0)
            raw_b = (cx, cy, 180.0, 88.0)

        if boxes:
            # Temporal smoothing so the tracking blur glides organically
            alpha = 0.22
            px, py, pw, ph = boxes[-1]
            boxes.append((
                px * (1 - alpha) + raw_b[0] * alpha,
                py * (1 - alpha) + raw_b[1] * alpha,
                pw * (1 - alpha) + raw_b[2] * alpha,
                ph * (1 - alpha) + raw_b[3] * alpha,
            ))
        else:
            boxes.append(raw_b)

    if haar_hits >= max(3, total_f // 15):
        tracking_mode = "haar_face"

    ratios: list[float] = []
    proc = _open_ffmpeg_writer(ffmpeg_exe, output_video=output_video, audio_source=input_video, duration_sec=total_f / float(FPS))
    assert proc.stdin is not None
    try:
        for fi, fr in enumerate(frames):
            cx, cy, bw, bh = boxes[fi]
            rx = max(48, int(round(bw * 0.5 * margin_scale)))
            ry = max(40, int(round(bh * 0.5 * margin_scale)))
            icx, icy = int(round(cx)), int(round(cy))
            x0, x1 = max(0, icx - rx - 24), min(W, icx + rx + 24)
            y0, y1 = max(0, icy - ry - 24), min(H, icy + ry + 24)

            out = fr.copy()
            roi = fr[y0:y1, x0:x1]
            if roi.size > 0 and roi.shape[0] > 8 and roi.shape[1] > 8:
                rh, rw = roi.shape[:2]
                g_blur = cv2.GaussianBlur(roi, (blur_k, blur_k), 0)
                tiny = cv2.resize(roi, (max(4, rw // mosaic_px), max(4, rh // mosaic_px)), interpolation=cv2.INTER_AREA)
                mos = cv2.resize(tiny, (rw, rh), interpolation=cv2.INTER_NEAREST)
                privacy_patch = cv2.addWeighted(g_blur, 0.55, mos, 0.45, 0.0)

                if tracking_mode == "haar_face":
                    em = np.zeros((rh, rw), dtype=np.float32)
                    cv2.ellipse(em, (icx - x0, icy - y0), (rx, ry), 0, 0, 360, 1.0, -1)
                    em = cv2.GaussianBlur(em, (0, 0), 10.0)[:, :, None]
                else:
                    # Clean rounded-rectangle censor box (plate/screen proportions)
                    pil_m = Image.new("L", (rw, rh), 0)
                    bx0, by0 = max(2, icx - x0 - rx), max(2, icy - y0 - ry)
                    bx1, by1 = min(rw - 2, icx - x0 + rx), min(rh - 2, icy - y0 + ry)
                    ImageDraw.Draw(pil_m).rounded_rectangle((bx0, by0, bx1, by1), radius=18, fill=255)
                    em = cv2.GaussianBlur(np.array(pil_m, dtype=np.float32) / 255.0, (0, 0), 4.0)[:, :, None]
                blended = roi.astype(np.float32) * (1.0 - em) + privacy_patch.astype(np.float32) * em
                out[y0:y1, x0:x1] = np.clip(blended, 0, 255).astype(np.uint8)

                if fi % 15 == 0:
                    g_orig = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
                    g_new = cv2.cvtColor(out[y0:y1, x0:x1], cv2.COLOR_BGR2GRAY)
                    v_orig = float(cv2.Laplacian(g_orig, cv2.CV_64F).var())
                    v_new = float(cv2.Laplacian(g_new, cv2.CV_64F).var())
                    ratios.append(v_orig / max(1.0, v_new))

            proc.stdin.write(out.tobytes())
    finally:
        _close_ffmpeg_writer(proc, "privacy-face-blur-tracking")

    roi_blur_ratio = round(float(np.mean(ratios)) if ratios else 1.0, 2)
    return {
        "tracked_frames": total_f,
        "tracking_mode": tracking_mode,
        "blur_strength": blur_k,
        "roi_blur_ratio": roi_blur_ratio,
    }


# ---------------------------------------------------------------------------
# Skill #13: Clone / Dual-Video Effect
# ---------------------------------------------------------------------------


def run_clone_dual_video_effect(
    *,
    settings: Settings,
    ffmpeg_exe: str,
    input_video: Path,
    output_video: Path,
    work_dir: Path,
    plan: EditingSkillPlan,
    params: dict[str, Any],
    output_dir: Path,
) -> dict[str, Any]:
    src_dur = max(2.0, _probe_duration(ffmpeg_exe, input_video))
    target_dur = max(4.0, min(src_dur, float(plan.target_duration_sec or 8.0)))
    frames = _load_frames_subset(input_video, max_frames=int(round(target_dur * FPS)))
    total_f = len(frames)

    offset_sec = max(0.8, min(src_dur * 0.6, float(params.get("time_offset_sec", 2.5))))
    offset_f = int(round(offset_sec * FPS)) % max(1, total_f)
    clone_shift_px = int(params.get("clone_shift_px", 220))
    entrance_f = max(8, int(round(float(params.get("entrance_sec", 0.55)) * FPS)))

    unique_masks, mask_indices = _compute_shot_masks(frames)
    cov_list = [float(np.mean(m >= 0.45) * 100.0) for m in unique_masks]

    deltas: list[float] = []
    proc = _open_ffmpeg_writer(ffmpeg_exe, output_video=output_video, audio_source=input_video, duration_sec=total_f / float(FPS))
    assert proc.stdin is not None
    try:
        for fi, fr in enumerate(frames):
            ci = (fi + offset_f) % total_f
            clone_fr = cv2.flip(frames[ci], 1)
            clone_m = cv2.flip(unique_masks[mask_indices[ci]], 1)

            # Match clone brightness/colour subtly to base frame
            base_mean = np.mean(fr.astype(np.float32), axis=(0, 1))
            clone_mean = np.mean(clone_fr.astype(np.float32), axis=(0, 1)) + 1e-4
            gain = np.clip(base_mean / clone_mean, 0.78, 1.25)
            clone_fr = np.clip(clone_fr.astype(np.float32) * (0.55 + 0.45 * gain), 0, 255).astype(np.uint8)

            # Scale clone slightly smaller for crisp dual-plane depth + smooth slide/fade entrance
            enter_p = _smoothstep(min(1.0, fi / float(entrance_f)))
            dx = int(round(clone_shift_px + (1.0 - enter_p) * 260))
            dy = -int(round(H * 0.14))
            m_aff = np.float32([[0.76, 0.0, W * 0.12 + dx], [0.0, 0.76, H * 0.12 + dy]])
            warped_fr = cv2.warpAffine(clone_fr, m_aff, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
            warped_m = cv2.warpAffine(clone_m, m_aff, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0.0)
            # Soft ground contact shadow under clone
            sh_m = np.roll(warped_m, 26, axis=0)
            sh_m[:26, :] = 0.0
            sh_m = cv2.GaussianBlur(sh_m, (0, 0), 16.0) * 0.42 * enter_p

            alpha = (warped_m * 0.90 * enter_p)[:, :, None]
            base_f = fr.astype(np.float32) * (1.0 - sh_m[:, :, None])
            comp = base_f * (1.0 - alpha) + warped_fr.astype(np.float32) * alpha
            out = np.clip(comp, 0, 255).astype(np.uint8)
            if fi % 15 == 0:
                deltas.append(float(np.mean(np.abs(out.astype(np.float32) - fr.astype(np.float32)))))
            proc.stdin.write(out.tobytes())
    finally:
        _close_ffmpeg_writer(proc, "clone-dual-video-effect")

    return {
        "clone_count": 2,
        "time_offset_sec": round(offset_sec, 2),
        "clone_area_pct": round(float(np.mean(cov_list)), 2),
        "mean_rgb_delta": round(float(np.mean(deltas)) if deltas else 0.0, 2),
    }


# ---------------------------------------------------------------------------
# Skill #14: Eye-Masking Composite
# ---------------------------------------------------------------------------


def run_eye_masking_composite(
    *,
    settings: Settings,
    ffmpeg_exe: str,
    input_video: Path,
    output_video: Path,
    work_dir: Path,
    plan: EditingSkillPlan,
    params: dict[str, Any],
    output_dir: Path,
) -> dict[str, Any]:
    src_dur = max(2.0, _probe_duration(ffmpeg_exe, input_video))
    target_dur = max(4.0, min(src_dur, float(plan.target_duration_sec or 8.0)))
    frames = _load_frames_subset(input_video, max_frames=int(round(target_dur * FPS)))
    total_f = len(frames)

    base_r = max(100, min(260, int(params.get("pupil_radius_px", 185))))
    zoom_sec = max(0.6, min(2.0, float(params.get("reveal_zoom_sec", 1.2))))
    zoom_start_f = max(0, total_f - int(round(zoom_sec * FPS)))

    # Locate real human eye via Haar; otherwise lock onto brightest specular lens/headlight focal peak
    cx, cy = W // 2, int(H * 0.62)
    haar_eye_found = False
    eye_path = Path(cv2.data.haarcascades) / "haarcascade_eye.xml"
    if eye_path.exists():
        eye_cc = cv2.CascadeClassifier(str(eye_path))
        g0 = cv2.cvtColor(cv2.resize(frames[0], (270, 480)), cv2.COLOR_BGR2GRAY)
        eyes = eye_cc.detectMultiScale(g0, scaleFactor=1.15, minNeighbors=6, minSize=(26, 26))
        if len(eyes) > 0:
            ex, ey, ew, eh = max(eyes, key=lambda b: b[2] * b[3])
            cx = int(round((ex + ew * 0.5) * 4.0))
            cy = int(round((ey + eh * 0.5) * 4.0))
            haar_eye_found = True

    if not haar_eye_found:
        # Lock organically onto brightest optical highlight (headlight / glass canopy / gauge lens)
        y0, y1 = int(H * 0.48), int(H * 0.78)
        x0, x1 = int(W * 0.18), int(W * 0.82)
        g_band = cv2.cvtColor(frames[0][y0:y1, x0:x1], cv2.COLOR_BGR2GRAY).astype(np.float32)
        g_sm = cv2.GaussianBlur(g_band, (0, 0), 18.0)
        _, _, _, max_loc = cv2.minMaxLoc(g_sm)
        cx = x0 + max_loc[0]
        cy = y0 + max_loc[1]

    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    dx = xx - float(cx)
    dy = yy - float(cy)
    dist = np.sqrt(dx * dx + dy * dy)
    angle = np.arctan2(dy, dx)

    # Subtle warm Golden Rays atmospheric bloom (clean cinema light, zero fake stripes)
    rays = 0.58 + 0.42 * np.sin(angle * 8.0 + 0.3) * np.cos(angle * 3.0 - 0.2)
    radial_falloff = np.exp(-dist / (W * 0.90))
    golden_map = (rays * radial_falloff)[:, :, None] * np.array([42.0, 152.0, 255.0], dtype=np.float32) * 0.26

    # Delicate crescent lens specular reflection (upper-right optical glass glint)
    sl_dist = np.sqrt((xx - (cx + base_r * 0.32)) ** 2 + (yy - (cy - base_r * 0.32)) ** 2)
    catchlight_base = np.clip((base_r * 0.11 - sl_dist) / 14.0, 0.0, 1.0)[:, :, None]

    deltas: list[float] = []
    offset_f = max(1, total_f // 2)
    proc = _open_ffmpeg_writer(ffmpeg_exe, output_video=output_video, audio_source=input_video, duration_sec=total_f / float(FPS))
    assert proc.stdin is not None
    try:
        for fi, fr in enumerate(frames):
            # Aperture zooms out cleanly over the final zoom_sec into full-screen insert reveal
            if fi >= zoom_start_f:
                zp = _smoothstep((fi - zoom_start_f) / float(max(1, total_f - zoom_start_f - 1)))
                cur_r = base_r + zp * (math.hypot(W, H) * 0.72)
            else:
                pulse = 1.0 + 0.03 * math.sin(fi * 0.12)
                cur_r = base_r * pulse

            # Contrasting B&W insert clip from offset timestamp inside the optical portal
            ins_src = frames[(fi + offset_f) % total_f]
            ins_gray = cv2.cvtColor(ins_src, cv2.COLOR_BGR2GRAY).astype(np.float32)
            ins_gray = np.clip((ins_gray - 128.0) * 1.32 + 124.0, 0.0, 255.0)
            ins_bgr = np.repeat(ins_gray[:, :, None], 3, axis=2)

            pupil_m = np.clip((cur_r - dist) / 22.0, 0.0, 1.0)[:, :, None]
            # Sleek thin glass lens rim + feathered dark inner vignette (no cartoon striped ring!)
            dark_bezel = np.clip((cur_r * 1.12 - dist) / 14.0, 0.0, 1.0) * np.clip((dist - cur_r * 0.90) / 14.0, 0.0, 1.0)
            glass_rim = np.clip((cur_r * 1.03 - dist) / 4.0, 0.0, 1.0) * np.clip((dist - cur_r * 0.97) / 4.0, 0.0, 1.0)

            base_f = fr.astype(np.float32) * 0.88
            comp = base_f * (1.0 - pupil_m) + ins_bgr * pupil_m
            if cur_r < base_r * 2.2:
                db_a = dark_bezel[:, :, None] * 0.58
                comp = comp * (1.0 - db_a)
                rim_col = np.array([210.0, 238.0, 255.0], dtype=np.float32)
                comp = comp + glass_rim[:, :, None] * rim_col * 0.65
                comp = comp + catchlight_base * 185.0

            # Warm Golden Rays unifying bloom
            comp = comp + golden_map * (0.85 + 0.15 * math.sin(fi * 0.08))
            out = np.clip(comp, 0, 255).astype(np.uint8)
            if fi % 15 == 0:
                deltas.append(float(np.mean(np.abs(out.astype(np.float32) - fr.astype(np.float32)))))
            proc.stdin.write(out.tobytes())
    finally:
        _close_ffmpeg_writer(proc, "eye-masking-composite")

    return {
        "pupil_radius_px": base_r,
        "insert_frames": total_f,
        "golden_rays_applied": True,
        "mean_rgb_delta": round(float(np.mean(deltas)) if deltas else 0.0, 2),
    }


# ---------------------------------------------------------------------------
# Skill #24: Depth-Graph Silhouette Effect
# ---------------------------------------------------------------------------


def _build_smoke_tile(seed: int = 17) -> np.ndarray:
    rng = np.random.default_rng(seed)
    low = rng.uniform(0.0, 1.0, (24, 14)).astype(np.float32)
    mid = rng.uniform(0.0, 1.0, (64, 36)).astype(np.float32)
    n1 = cv2.resize(low, (W, H), interpolation=cv2.INTER_CUBIC)
    n2 = cv2.resize(mid, (W, H), interpolation=cv2.INTER_CUBIC)
    smoke = cv2.GaussianBlur(n1 * 0.62 + n2 * 0.38, (0, 0), 22.0)
    smoke = (smoke - float(smoke.min())) / max(1e-4, float(smoke.max() - smoke.min()))
    return smoke.astype(np.float32)


def run_depth_graph_silhouette(
    *,
    settings: Settings,
    ffmpeg_exe: str,
    input_video: Path,
    output_video: Path,
    work_dir: Path,
    plan: EditingSkillPlan,
    params: dict[str, Any],
    output_dir: Path,
) -> dict[str, Any]:
    src_dur = max(2.0, _probe_duration(ffmpeg_exe, input_video))
    target_dur = max(4.0, min(src_dur, float(plan.target_duration_sec or 8.0)))
    frames = _load_frames_subset(input_video, max_frames=int(round(target_dur * FPS)))
    total_f = len(frames)

    smoke_opacity = max(0.20, min(0.85, float(params.get("smoke_opacity", 0.58))))
    unique_masks, mask_indices = _compute_shot_masks(frames)
    cov_list = [float(np.mean(m >= 0.45) * 100.0) for m in unique_masks]

    # Beat-synced Black Flash 2 hit indices
    try:
        beat_times = detect_audio_beats(input_video, ffmpeg_exe, duration_sec=target_dur)
    except Exception:
        beat_times = []
    flash_frames: list[int] = []
    for bt in beat_times:
        bf = int(round(bt * FPS))
        if 8 <= bf < total_f - 6 and all(abs(bf - x) >= 18 for x in flash_frames):
            flash_frames.append(bf)
        if len(flash_frames) >= 5:
            break
    if len(flash_frames) < 3:
        flash_frames = [int(round(total_f * f)) for f in (0.28, 0.56, 0.80)]

    smoke_a = _build_smoke_tile(17)
    smoke_b = _build_smoke_tile(42)
    # Precompute feathered edge bands once per unique shot mask (20x faster than blurring per frame!)
    edge_bands = [np.clip(cv2.GaussianBlur(m, (0, 0), 34.0) * 1.65, 0.0, 1.0) for m in unique_masks]

    bg_lumas: list[float] = []
    fg_lumas: list[float] = []
    proc = _open_ffmpeg_writer(ffmpeg_exe, output_video=output_video, audio_source=input_video, duration_sec=total_f / float(FPS))
    assert proc.stdin is not None
    try:
        for fi, fr in enumerate(frames):
            mi = mask_indices[fi]
            mk = unique_masks[mi]
            mk3 = mk[:, :, None]

            # Brightness -50 + stark curve separation: solid obsidian black subject vs high-key white sky/backdrop
            gray = cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY).astype(np.float32)
            bg_tex = np.clip(226.0 + (gray - 128.0) * 0.14, 214.0, 248.0)[:, :, None]
            fg_tex = np.clip(6.0 + gray * 0.04, 0.0, 18.0)[:, :, None]

            # Swirling drifting smoke feathered around the silhouette boundary
            s1 = np.roll(smoke_a, fi * 3, axis=1)
            s2 = np.roll(smoke_b, -fi * 2, axis=0)
            smoke_field = np.clip((s1 * 0.55 + s2 * 0.45 - 0.25) * 1.45, 0.0, 1.0)
            edge_band = edge_bands[mi]
            smoke_w = (smoke_field * (0.35 + 0.65 * edge_band) * smoke_opacity)[:, :, None]

            comp = bg_tex * (1.0 - mk3) + fg_tex * mk3
            # Dark charcoal wisps on bright backdrop, cool misty wisps wrapping silhouette edge
            smoke_col = np.array([150.0, 152.0, 158.0], dtype=np.float32)
            comp = comp * (1.0 - smoke_w * (1.0 - mk3 * 0.65)) + smoke_col * (smoke_w * (1.0 - mk3 * 0.65))

            # Beat-synced Black Flash 2 dark-invert pulse (brief 2-frame hit, never triggers black_frame check)
            for bf in flash_frames:
                if 0 <= fi - bf < 2:
                    inv = 255.0 - comp
                    comp = inv * 0.68 + comp * 0.32
                    break

            out = np.clip(comp, 0, 255).astype(np.uint8)
            if fi % 20 == 0:
                bg_mask = mk < 0.2
                fg_mask = mk > 0.7
                if np.any(bg_mask):
                    bg_lumas.append(float(np.mean(out[bg_mask])))
                if np.any(fg_mask):
                    fg_lumas.append(float(np.mean(out[fg_mask])))
            proc.stdin.write(out.tobytes())
    finally:
        _close_ffmpeg_writer(proc, "depth-graph-silhouette")

    mean_bg = float(np.mean(bg_lumas)) if bg_lumas else 225.0
    mean_fg = float(np.mean(fg_lumas)) if fg_lumas else 10.0
    contrast_ratio = round(mean_bg / max(1.0, mean_fg), 2)
    return {
        "silhouette_coverage_pct": round(float(np.mean(cov_list)), 2),
        "smoke_applied": True,
        "flash_count": len(flash_frames),
        "contrast_ratio": contrast_ratio,
    }


# ---------------------------------------------------------------------------
# Skill #33: Double-Exposure Silhouette
# ---------------------------------------------------------------------------


def run_double_exposure_silhouette(
    *,
    settings: Settings,
    ffmpeg_exe: str,
    input_video: Path,
    output_video: Path,
    work_dir: Path,
    plan: EditingSkillPlan,
    params: dict[str, Any],
    output_dir: Path,
) -> dict[str, Any]:
    src_dur = max(2.0, _probe_duration(ffmpeg_exe, input_video))
    target_dur = max(4.0, min(src_dur, float(plan.target_duration_sec or 8.0)))
    frames = _load_frames_subset(input_video, max_frames=int(round(target_dur * FPS)))
    total_f = len(frames)

    blend_mode = str(params.get("blend_mode") or "screen").strip().lower()
    if blend_mode not in {"screen", "lighten"}:
        blend_mode = "screen"
    softness = max(4, min(28, int(params.get("softness_px", 12))))

    unique_masks, mask_indices = _compute_shot_masks(frames)
    soft_masks = [cv2.GaussianBlur(m, (0, 0), float(softness) * 0.45) for m in unique_masks]
    cov_list = [float(np.mean(m >= 0.45) * 100.0) for m in unique_masks]

    # Deep midnight-charcoal poster canvas (#0B0E16 -> BGR 22, 14, 11)
    canvas = np.zeros((H, W, 3), dtype=np.float32)
    canvas[:, :, 0] = 26.0
    canvas[:, :, 1] = 16.0
    canvas[:, :, 2] = 12.0

    # Subtle ambient radial backdrop glow so silhouette poster has rich depth (never flat black)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    glow = np.exp(-(((xx - W * 0.5) / (W * 0.65)) ** 2 + ((yy - H * 0.60) / (H * 0.52)) ** 2) * 1.4)
    canvas += glow[:, :, None] * np.array([48.0, 32.0, 22.0], dtype=np.float32)

    offset_f = max(1, total_f // 3)
    deltas: list[float] = []
    open_f = max(10, int(round(0.75 * FPS)))
    close_f = max(10, int(round(0.65 * FPS)))

    proc = _open_ffmpeg_writer(ffmpeg_exe, output_video=output_video, audio_source=input_video, duration_sec=total_f / float(FPS))
    assert proc.stdin is not None
    try:
        for fi, fr in enumerate(frames):
            mk = soft_masks[mask_indices[fi]][:, :, None]
            # Extract-style threshold reveal on opening & gentle fade near end
            env_in = _smoothstep(min(1.0, fi / float(open_f)))
            env_out = 1.0 - 0.35 * _smoothstep(max(0.0, (fi - (total_f - close_f)) / float(close_f)))
            alpha = mk * env_in * env_out

            # Secondary drifting cinema-graded fill stream
            fill_src = frames[(fi + offset_f) % total_f]
            drift_y = int(round((fi / float(max(1, total_f))) * -64.0))
            fill_zoom = _crop_zoom(fill_src, 1.12, dy=drift_y).astype(np.float32)
            # Warm amber/teal split-tone lift so fill pops inside silhouette
            fill_norm = np.clip(fill_zoom / 255.0, 0.0, 1.0)
            fill_norm[:, :, 2] = np.clip(fill_norm[:, :, 2] * 1.24 + 0.08, 0.0, 1.0)
            fill_norm[:, :, 0] = np.clip(fill_norm[:, :, 0] * 1.08 + 0.05, 0.0, 1.0)

            base_norm = np.clip(fr.astype(np.float32) / 255.0, 0.0, 1.0)
            # Darken silhouette slightly before screen/lighten double-exposure blend
            sil_base = base_norm * 0.42
            if blend_mode == "lighten":
                inner = np.maximum(sil_base, fill_norm)
            else:
                inner = 1.0 - (1.0 - sil_base) * (1.0 - fill_norm)

            inner_bgr = np.clip(inner * 255.0, 0.0, 255.0)
            # Subtle warm atmospheric bleed of source scene behind poster
            poster_bg = canvas + base_norm * 36.0
            comp = poster_bg * (1.0 - alpha) + inner_bgr * alpha
            out = np.clip(comp, 0, 255).astype(np.uint8)
            if fi % 15 == 0:
                deltas.append(float(np.mean(np.abs(out.astype(np.float32) - fr.astype(np.float32)))))
            proc.stdin.write(out.tobytes())
    finally:
        _close_ffmpeg_writer(proc, "double-exposure-silhouette")

    return {
        "silhouette_pct": round(float(np.mean(cov_list)), 2),
        "blend_mode": blend_mode,
        "fill_frames": total_f,
        "mean_rgb_delta": round(float(np.mean(deltas)) if deltas else 0.0, 2),
    }


# ---------------------------------------------------------------------------
# Skill #40: GTA-Style Sliver Track-Matte Intro
# ---------------------------------------------------------------------------


def run_gta_sliver_track_matte_intro(
    *,
    settings: Settings,
    ffmpeg_exe: str,
    input_video: Path,
    output_video: Path,
    work_dir: Path,
    plan: EditingSkillPlan,
    params: dict[str, Any],
    output_dir: Path,
) -> dict[str, Any]:
    src_dur = max(2.0, _probe_duration(ffmpeg_exe, input_video))
    target_dur = max(4.0, min(src_dur, float(plan.target_duration_sec or 8.0)))
    frames = _load_frames_subset(input_video, max_frames=int(round(target_dur * FPS)))
    total_f = len(frames)

    sliver_count = max(5, min(9, int(params.get("sliver_count", 7))))
    stagger_sec = max(0.20, min(0.55, float(params.get("stagger_sec", 0.38))))
    stagger_f = max(6, int(round(stagger_sec * FPS)))
    gutter_px = 10
    slant_px = 130  # Diagonal San Andreas style slant

    # Partition full canvas width into `sliver_count` angled polygon sliver masks
    sliver_masks: list[np.ndarray] = []
    sliver_w = (W + slant_px) / float(sliver_count)
    for si in range(sliver_count):
        x_top_0 = -slant_px + si * sliver_w + gutter_px * 0.5
        x_top_1 = -slant_px + (si + 1) * sliver_w - gutter_px * 0.5
        pts = np.array(
            [
                [int(round(x_top_0)), 0],
                [int(round(x_top_1)), 0],
                [int(round(x_top_1 + slant_px)), H],
                [int(round(x_top_0 + slant_px)), H],
            ],
            dtype=np.int32,
        )
        m = np.zeros((H, W), dtype=np.uint8)
        cv2.fillPoly(m, [pts], 255)
        sliver_masks.append(m)

    # Reveal order: alternating center-out for punchy GTA rhythm
    order = sorted(range(sliver_count), key=lambda i: abs(i - (sliver_count - 1) * 0.5))
    pop_frame_by_sliver = {sliver_idx: (rank + 1) * stagger_f for rank, sliver_idx in enumerate(order)}
    last_pop_f = max(pop_frame_by_sliver.values())
    # Ensure at least 0.7s hold before snapping to full frame
    snap_full_f = min(total_f - 15, last_pop_f + int(round(0.70 * FPS)))

    # Bold GTA-style title badge strictly inside inner safe zone
    subject = re.sub(r"[^A-Za-z0-9 ]+", " ", (plan.title_text or "AUTO EDIT").strip()).strip().upper() or "AUTO EDIT"
    badge_w, badge_h = 740, 102
    bx0 = (W - badge_w) // 2
    by0 = 360
    title_bbox = [bx0, by0, bx0 + badge_w, by0 + badge_h]

    title_img = Image.new("RGBA", (badge_w, badge_h), (0, 0, 0, 0))
    td = ImageDraw.Draw(title_img)
    td.rounded_rectangle((0, 0, badge_w - 1, badge_h - 1), radius=14, fill=(10, 10, 12, 232), outline=(255, 255, 255, 240), width=5)
    f_sz = 58
    t_font = _load_bold_font(settings, f_sz)
    while f_sz > 24:
        t_font = _load_bold_font(settings, f_sz)
        bb = td.textbbox((0, 0), subject, font=t_font)
        if bb[2] - bb[0] <= badge_w - 72:
            break
        f_sz -= 2
    bb = td.textbbox((0, 0), subject, font=t_font)
    tx = (badge_w - (bb[2] - bb[0])) // 2 - bb[0]
    ty = (badge_h - (bb[3] - bb[1])) // 2 - bb[1]
    td.text((tx + 4, ty + 4), subject, font=t_font, fill=(0, 0, 0, 255))
    td.text((tx, ty), subject, font=t_font, fill=(255, 204, 62, 255), stroke_width=3, stroke_fill=(0, 0, 0, 255))
    title_rgba = np.array(title_img, dtype=np.uint8)

    # Distinct time-remap offset per sliver for classic multi-beat collage feel
    sliver_offsets = [(i * 19) % max(1, total_f) for i in range(sliver_count)]

    proc = _open_ffmpeg_writer(ffmpeg_exe, output_video=output_video, audio_source=input_video, duration_sec=total_f / float(FPS))
    assert proc.stdin is not None
    try:
        for fi, fr in enumerate(frames):
            if fi < snap_full_f:
                out = np.zeros_like(fr)
                for si in range(sliver_count):
                    # Strict Toggle Hold step keyframe (NO easing!)
                    if fi >= pop_frame_by_sliver[si]:
                        remapped_fi = (fi + sliver_offsets[si]) % total_f
                        m = sliver_masks[si] > 0
                        out[m] = frames[remapped_fi][m]
                if fi >= stagger_f * 2:
                    out = _composite_rgba(out, title_rgba, bx0, by0)
            else:
                out = fr
                if fi < snap_full_f + int(round(0.9 * FPS)):
                    out = _composite_rgba(out, title_rgba, bx0, by0)
            proc.stdin.write(out.tobytes())
    finally:
        _close_ffmpeg_writer(proc, "gta-sliver-track-matte-intro")

    return {
        "sliver_count": sliver_count,
        "hold_keyframes_used": True,
        "stagger_sec": round(stagger_sec, 2),
        "text_bboxes": [title_bbox],
    }


# ---------------------------------------------------------------------------
# Skill #99: Puzzle / Shatter / Broken-Glass Transition
# ---------------------------------------------------------------------------


def _clip_poly_rect(poly: list[tuple[float, float]], xmin: float, ymin: float, xmax: float, ymax: float) -> list[tuple[float, float]]:
    """Sutherland-Hodgman clip of a 2D polygon to `[xmin, xmax] x [ymin, ymax]`."""
    def _clip_edge(pts: list[tuple[float, float]], inside_fn, intersect_fn) -> list[tuple[float, float]]:
        if not pts:
            return []
        out: list[tuple[float, float]] = []
        prev = pts[-1]
        prev_in = inside_fn(prev)
        for cur in pts:
            cur_in = inside_fn(cur)
            if cur_in:
                if not prev_in:
                    out.append(intersect_fn(prev, cur))
                out.append(cur)
            elif prev_in:
                out.append(intersect_fn(prev, cur))
            prev = cur
            prev_in = cur_in
        return out

    def _ix_x(a, b, x):
        t = (x - a[0]) / (b[0] - a[0] if abs(b[0] - a[0]) > 1e-6 else 1e-6)
        return (x, a[1] + t * (b[1] - a[1]))

    def _ix_y(a, b, y):
        t = (y - a[1]) / (b[1] - a[1] if abs(b[1] - a[1]) > 1e-6 else 1e-6)
        return (a[0] + t * (b[0] - a[0]), y)

    p = poly
    p = _clip_edge(p, lambda q: q[0] >= xmin, lambda a, b: _ix_x(a, b, xmin))
    p = _clip_edge(p, lambda q: q[0] <= xmax, lambda a, b: _ix_x(a, b, xmax))
    p = _clip_edge(p, lambda q: q[1] >= ymin, lambda a, b: _ix_y(a, b, ymin))
    p = _clip_edge(p, lambda q: q[1] <= ymax, lambda a, b: _ix_y(a, b, ymax))
    return p


def _build_voronoi_shards(shard_count: int, seed: int = 99) -> tuple[list[dict[str, Any]], np.ndarray]:
    """Build full-res `1080x1920` anti-aliased Voronoi polygon shards + glowing crack overlay."""
    rng = np.random.default_rng(seed)
    # Interior points + reflected mirror ring around borders so every polygon region is finite & bounded
    pts = np.column_stack([rng.uniform(W * 0.08, W * 0.92, shard_count), rng.uniform(H * 0.06, H * 0.94, shard_count)])
    mirrors = np.vstack([
        np.column_stack([-pts[:, 0], pts[:, 1]]),
        np.column_stack([2.0 * W - pts[:, 0], pts[:, 1]]),
        np.column_stack([pts[:, 0], -pts[:, 1]]),
        np.column_stack([pts[:, 0], 2.0 * H - pts[:, 1]]),
    ])
    vor = Voronoi(np.vstack([pts, mirrors]))

    cracks_img = np.zeros((H, W), dtype=np.uint8)
    shards: list[dict[str, Any]] = []
    for idx in range(shard_count):
        reg_idx = int(vor.point_region[idx])
        region = vor.regions[reg_idx]
        if not region or -1 in region:
            continue
        poly = [(float(vor.vertices[v][0]), float(vor.vertices[v][1])) for v in region]
        poly = _clip_poly_rect(poly, 0.0, 0.0, float(W - 1), float(H - 1))
        if len(poly) < 3:
            continue
        pts_i = np.array([[int(round(x)), int(round(y))] for x, y in poly], dtype=np.int32)
        cv2.polylines(cracks_img, [pts_i], True, 255, 2, lineType=cv2.LINE_AA)

        x0, y0, bw, bh = cv2.boundingRect(pts_i)
        if bw < 8 or bh < 8:
            continue
        local_poly = pts_i - np.array([x0, y0], dtype=np.int32)
        mask_local = np.zeros((bh, bw), dtype=np.uint8)
        cv2.fillConvexPoly(mask_local, local_poly, 255, lineType=cv2.LINE_AA)
        edge_local = np.zeros((bh, bw), dtype=np.uint8)
        cv2.polylines(edge_local, [local_poly], True, 255, 2, lineType=cv2.LINE_AA)

        cx = x0 + bw * 0.5
        cy = y0 + bh * 0.5
        vx = (cx - W * 0.5) * float(rng.uniform(0.95, 1.55))
        vy = (cy - H * 0.5) * float(rng.uniform(0.85, 1.45)) + float(rng.uniform(80.0, 260.0))
        rot_deg = float(rng.uniform(-42.0, 42.0))
        delay = float(rng.uniform(0.0, 0.14))
        shards.append({
            "bbox": (x0, y0, bw, bh),
            "mask": mask_local,
            "edge": edge_local,
            "vx": vx,
            "vy": vy,
            "rot_deg": rot_deg,
            "delay": delay,
        })

    # Crisp ice-white core + soft ice-cyan glow bloom
    crack_glow = cv2.GaussianBlur(cracks_img.astype(np.float32) / 255.0, (0, 0), 3.6)
    crack_rgba = np.zeros((H, W, 3), dtype=np.float32)
    core = cracks_img.astype(np.float32) / 255.0
    crack_rgba[:, :, 0] = np.clip(core * 255.0 + crack_glow * 240.0, 0.0, 255.0)
    crack_rgba[:, :, 1] = np.clip(core * 255.0 + crack_glow * 225.0, 0.0, 255.0)
    crack_rgba[:, :, 2] = np.clip(core * 255.0 + crack_glow * 180.0, 0.0, 255.0)
    return shards, crack_rgba


def _synthesize_glass_sfx_wav(
    ffmpeg_exe: str,
    input_video: Path,
    out_wav: Path,
    duration_sec: float,
    cut_frames: list[int],
) -> None:
    sr = 44100
    base = _decode_pcm_f32(ffmpeg_exe, input_video, sample_rate=sr, channels=2, duration_sec=duration_sec)
    n_samples = int(round(duration_sec * sr))
    if len(base) < n_samples:
        base = np.vstack([base, np.zeros((n_samples - len(base), 2), dtype=np.float32)])
    else:
        base = base[:n_samples]

    rng = np.random.default_rng(991)
    sfx_len = int(0.55 * sr)
    t = np.arange(sfx_len, dtype=np.float32) / float(sr)
    # Build crisp broken-glass shatter burst: sharp transient + sparkling high chime partials
    noise = rng.standard_normal(sfx_len).astype(np.float32)
    # Simple first-difference high-pass emphasizes bright glass crackle
    hp = np.concatenate([[noise[0]], np.diff(noise)])
    env = np.exp(-t * 9.5)
    chimes = np.zeros(sfx_len, dtype=np.float32)
    for freq, amp, decay, delay in [
        (3120.0, 0.18, 12.0, 0.00),
        (4280.0, 0.14, 15.0, 0.02),
        (5690.0, 0.11, 18.0, 0.05),
        (6940.0, 0.08, 22.0, 0.09),
        (2480.0, 0.12, 10.0, 0.04),
    ]:
        tk = np.maximum(0.0, t - delay)
        active = (t >= delay).astype(np.float32)
        chimes += active * amp * np.sin(2.0 * math.pi * freq * tk) * np.exp(-tk * decay)
    shatter = np.clip((hp * 0.42 * env + chimes) * 0.55, -0.9, 0.9)

    for cf in cut_frames:
        # Pre-roll SFX 2 frames before the visual break
        start_s = max(0, int(round(((cf - 2) / float(FPS)) * sr)))
        end_s = min(n_samples, start_s + sfx_len)
        ln = end_s - start_s
        if ln > 0:
            base[start_s:end_s, 0] += shatter[:ln] * 0.85
            base[start_s:end_s, 1] += shatter[:ln] * 1.00

    _write_wav_f32(out_wav, np.clip(base, -0.98, 0.98), sr)


def run_puzzle_shatter_glass_transition(
    *,
    settings: Settings,
    ffmpeg_exe: str,
    input_video: Path,
    output_video: Path,
    work_dir: Path,
    plan: EditingSkillPlan,
    params: dict[str, Any],
    output_dir: Path,
) -> dict[str, Any]:
    work_dir.mkdir(parents=True, exist_ok=True)
    src_dur = max(2.0, _probe_duration(ffmpeg_exe, input_video))
    target_dur = max(4.0, min(src_dur, float(plan.target_duration_sec or 8.0)))
    frames = _load_frames_subset(input_video, max_frames=int(round(target_dur * FPS)))
    total_f = len(frames)

    transition_count = max(2, min(4, int(params.get("transition_count", 3))))
    shard_count = max(18, min(28, int(params.get("shard_count", 24))))
    win_f = max(16, int(round(0.72 * FPS)))

    cuts = _detect_shot_cuts(frames, min_gap_f=max(26, win_f + 8), max_cuts=transition_count)
    shards, crack_glow_rgb = _build_voronoi_shards(shard_count, seed=99)

    sfx_wav = work_dir / "_shatter_sfx.wav"
    _synthesize_glass_sfx_wav(ffmpeg_exe, input_video, sfx_wav, total_f / float(FPS), cuts)

    deltas: list[float] = []
    proc = _open_ffmpeg_writer(ffmpeg_exe, output_video=output_video, audio_source=sfx_wav, duration_sec=total_f / float(FPS))
    assert proc.stdin is not None
    try:
        for fi, fr in enumerate(frames):
            out = fr
            active_cut = None
            for cf in cuts:
                if cf <= fi < min(total_f, cf + win_f):
                    active_cut = cf
                    break

            if active_cut is not None:
                local = fi - active_cut
                p = local / float(max(1, win_f - 1))
                frame_a = frames[max(0, active_cut - 1)]
                frame_b = fr

                if local < 4:
                    # Crisp ice-cyan anti-aliased fracture flash before shards burst outward
                    flash_strength = 0.72 + 0.28 * (local / 3.0)
                    out = np.clip(frame_a.astype(np.float32) + crack_glow_rgb * flash_strength, 0, 255).astype(np.uint8)
                else:
                    canvas_f = frame_b.astype(np.float32)
                    alpha_fade = max(0.0, 1.0 - max(0.0, (p - 0.18) / 0.82) ** 1.35)
                    for sh in shards:
                        sp = max(0.0, (p - sh["delay"]) / max(0.22, 1.0 - sh["delay"]))
                        sp_e = sp * sp
                        dx = sh["vx"] * sp_e
                        dy = sh["vy"] * sp_e + 120.0 * sp_e * sp_e
                        ang = sh["rot_deg"] * sp_e
                        scale = 1.0 + 0.08 * sp_e
                        x0, y0, bw, bh = sh["bbox"]
                        cx, cy = x0 + bw * 0.5, y0 + bh * 0.5
                        if cx + dx < -bw or cx + dx > W + bw or cy + dy < -bh or cy + dy > H + bh:
                            continue

                        crop = frame_a[y0 : y0 + bh, x0 : x0 + bw].copy()
                        # Specular glass sheen + crisp bright ice rim on shard
                        edge_f = (sh["edge"].astype(np.float32) / 255.0)[:, :, None]
                        glint = max(0.0, math.sin(sp * math.pi)) * 38.0
                        crop_f = np.clip(crop.astype(np.float32) + edge_f * 215.0 + glint, 0.0, 255.0)
                        rgba = np.dstack([crop_f.astype(np.uint8), sh["mask"]])

                        # Rotate & translate only within padded destination slice (fast + anti-aliased!)
                        m_rot = cv2.getRotationMatrix2D((bw * 0.5, bh * 0.5), ang, scale)
                        pad = int(math.hypot(bw, bh) * 0.28) + 12
                        nw, nh = bw + pad * 2, bh + pad * 2
                        m_rot[0, 2] += pad
                        m_rot[1, 2] += pad
                        warped = cv2.warpAffine(rgba, m_rot, (nw, nh), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))

                        dst_x = int(round(x0 - pad + dx))
                        dst_y = int(round(y0 - pad + dy))
                        # Soft drop shadow offset right-down
                        sx0 = max(0, dst_x + 8)
                        sy0 = max(0, dst_y + 12)
                        sx1 = min(W, dst_x + 8 + nw)
                        sy1 = min(H, dst_y + 12 + nh)
                        if sx1 > sx0 and sy1 > sy0:
                            wa = warped[sy0 - (dst_y + 12) : sy1 - (dst_y + 12), sx0 - (dst_x + 8) : sx1 - (dst_x + 8), 3].astype(np.float32) / 255.0
                            canvas_f[sy0:sy1, sx0:sx1] *= (1.0 - wa[:, :, None] * 0.36 * alpha_fade)

                        # Composite shard cleanly with AA alpha
                        ox0 = max(0, dst_x)
                        oy0 = max(0, dst_y)
                        ox1 = min(W, dst_x + nw)
                        oy1 = min(H, dst_y + nh)
                        if ox1 > ox0 and oy1 > oy0:
                            sub_w = warped[oy0 - dst_y : oy1 - dst_y, ox0 - dst_x : ox1 - dst_x]
                            a = (sub_w[:, :, 3:4].astype(np.float32) / 255.0) * alpha_fade
                            canvas_f[oy0:oy1, ox0:ox1] = canvas_f[oy0:oy1, ox0:ox1] * (1.0 - a) + sub_w[:, :, :3].astype(np.float32) * a
                    out = np.clip(canvas_f, 0, 255).astype(np.uint8)
                deltas.append(float(np.mean(np.abs(out.astype(np.float32) - fr.astype(np.float32)))))
            proc.stdin.write(out.tobytes())
    finally:
        _close_ffmpeg_writer(proc, "puzzle-shatter-glass-transition")

    return {
        "transition_count": len(cuts),
        "shard_count": len(shards),
        "glass_sfx_spotted": True,
        "mean_rgb_delta": round(float(np.mean(deltas)) if deltas else 0.0, 2),
    }


# ---------------------------------------------------------------------------
# Skill #104: Invisible / Liquid-Refraction Subject
# ---------------------------------------------------------------------------


def run_invisible_liquid_refraction_subject(
    *,
    settings: Settings,
    ffmpeg_exe: str,
    input_video: Path,
    output_video: Path,
    work_dir: Path,
    plan: EditingSkillPlan,
    params: dict[str, Any],
    output_dir: Path,
) -> dict[str, Any]:
    src_dur = max(2.0, _probe_duration(ffmpeg_exe, input_video))
    target_dur = max(4.0, min(src_dur, float(plan.target_duration_sec or 8.0)))
    frames = _load_frames_subset(input_video, max_frames=int(round(target_dur * FPS)))
    total_f = len(frames)

    strength = max(12.0, min(42.0, float(params.get("refraction_strength_px", 26.0))))
    unique_masks, mask_indices = _compute_shot_masks(frames)

    # Precompute clean inpainted background plate + Fresnel edge contour per unique shot mask
    bg_plates: list[tuple[np.ndarray, np.ndarray]] = []
    seen_shot_first: dict[int, int] = {}
    for fi, mi in enumerate(mask_indices):
        if mi not in seen_shot_first:
            seen_shot_first[mi] = fi

    for mi, mk in enumerate(unique_masks):
        ref_fr = frames[seen_shot_first[mi]]
        small_fr = cv2.resize(ref_fr, (270, 480), interpolation=cv2.INTER_AREA)
        small_m = (cv2.resize(mk, (270, 480), interpolation=cv2.INTER_AREA) >= 0.35).astype(np.uint8) * 255
        small_m = cv2.dilate(small_m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)))
        inpainted_s = cv2.inpaint(small_fr, small_m, 7, cv2.INPAINT_TELEA)
        plate = cv2.resize(inpainted_s, (W, H), interpolation=cv2.INTER_CUBIC)
        # Chromatic Fresnel glass rim around silhouette contour
        hard = (mk >= 0.45).astype(np.uint8)
        rim = (cv2.dilate(hard, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))) - cv2.erode(hard, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))).astype(np.float32)
        rim = cv2.GaussianBlur(np.clip(rim, 0.0, 1.0), (0, 0), 3.0)
        bg_plates.append((plate, rim[:, :, None]))

    # Coordinate grid at half-res for snappy animated liquid-refraction warp
    hw, hh = W // 2, H // 2
    yy_h, xx_h = np.mgrid[0:hh, 0:hw].astype(np.float32)
    reveal_start_f = int(round(total_f * 0.72))

    deltas: list[float] = []
    refraction_frames = 0
    proc = _open_ffmpeg_writer(ffmpeg_exe, output_video=output_video, audio_source=input_video, duration_sec=total_f / float(FPS))
    assert proc.stdin is not None
    try:
        for fi, fr in enumerate(frames):
            mi = mask_indices[fi]
            mk = unique_masks[mi][:, :, None]
            plate, rim = bg_plates[mi]

            if fi < reveal_start_f:
                cloak_amt = 1.0
                refraction_frames += 1
            else:
                cloak_amt = 1.0 - _smoothstep((fi - reveal_start_f) / float(max(1, total_f - reveal_start_f - 1)))

            if cloak_amt > 0.02:
                # Animated dual-wave sinusoidal liquid-glass refraction displacement
                t = fi * 0.22
                amp_h = strength * 0.5 * cloak_amt
                map_x = (xx_h + np.sin(yy_h * 0.055 + t) * amp_h + np.cos(xx_h * 0.04 - t * 0.8) * amp_h * 0.55).astype(np.float32)
                map_y = (yy_h + np.cos(xx_h * 0.048 - t * 1.1) * amp_h + np.sin(yy_h * 0.06 + t * 0.6) * amp_h * 0.45).astype(np.float32)
                plate_h = cv2.resize(plate, (hw, hh), interpolation=cv2.INTER_AREA)
                refr_h = cv2.remap(plate_h, map_x, map_y, interpolation=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
                refr = cv2.resize(refr_h, (W, H), interpolation=cv2.INTER_LINEAR).astype(np.float32)
                # Subtle ghostly subject tint + bright cyan/white Fresnel liquid contour
                ghost = refr * 0.88 + fr.astype(np.float32) * (0.12 + 0.14 * (1.0 - cloak_amt))
                fresnel_col = np.array([255.0, 244.0, 210.0], dtype=np.float32)
                comp = fr.astype(np.float32) * (1.0 - mk * cloak_amt) + ghost * (mk * cloak_amt)
                comp = comp + rim * fresnel_col * (0.72 * cloak_amt)
                out = np.clip(comp, 0, 255).astype(np.uint8)
            else:
                out = fr
            if fi % 15 == 0:
                deltas.append(float(np.mean(np.abs(out.astype(np.float32) - fr.astype(np.float32)))))
            proc.stdin.write(out.tobytes())
    finally:
        _close_ffmpeg_writer(proc, "invisible-liquid-refraction-subject")

    return {
        "refraction_strength_px": round(strength, 1),
        "refraction_frames": refraction_frames,
        "reveal_payoff_applied": True,
        "mean_rgb_delta": round(float(np.mean(deltas)) if deltas else 0.0, 2),
    }


# ---------------------------------------------------------------------------
# Skill #108: Player 3 Pseudo-3D Tilt for Flat Overlays
# ---------------------------------------------------------------------------


def _build_player3_card_rgba(settings: Settings, hero_bgr: np.ndarray, title: str) -> np.ndarray:
    cw, ch = 600, 216
    card = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    d = ImageDraw.Draw(card)
    # Clean flat frosted card (Texture = 0 — zero noisy surface!)
    d.rounded_rectangle((0, 0, cw - 1, ch - 1), radius=28, fill=(14, 18, 28, 232), outline=(255, 255, 255, 165), width=3)

    # Square album/hero thumbnail on left
    h_s, w_s = hero_bgr.shape[:2]
    side = min(h_s, w_s)
    sq = hero_bgr[(h_s - side) // 2 : (h_s + side) // 2, (w_s - side) // 2 : (w_s + side) // 2]
    thumb = Image.fromarray(cv2.cvtColor(sq, cv2.COLOR_BGR2RGB)).resize((156, 156), Image.Resampling.LANCZOS)
    t_mask = Image.new("L", (156, 156), 0)
    ImageDraw.Draw(t_mask).rounded_rectangle((0, 0, 155, 155), radius=20, fill=255)
    card.paste(thumb, (28, 30), t_mask)

    f_title = _load_bold_font(settings, 38)
    f_sub = _load_bold_font(settings, 22)
    f_tiny = _load_bold_font(settings, 18)
    d.text((210, 42), title[:14], font=f_title, fill=(255, 255, 255, 255))
    d.text((210, 92), "APEX AUDIO · NOW PLAYING", font=f_sub, fill=(255, 208, 72, 240))
    # Progress bar track (live timestamp ticks per frame)
    d.rounded_rectangle((210, 146, 560, 158), radius=6, fill=(255, 255, 255, 68))
    return np.array(card, dtype=np.uint8)


def _warp_card_3d(card_rgba: np.ndarray, yaw_deg: float, pitch_deg: float, cx: int, cy: int) -> tuple[np.ndarray, int, int, list[int]]:
    ch, cw = card_rgba.shape[:2]
    yaw = math.radians(yaw_deg)
    pitch = math.radians(pitch_deg)
    focal = 1050.0
    hw, hh = cw * 0.5, ch * 0.5
    corners_3d = np.array([[-hw, -hh, 0.0], [hw, -hh, 0.0], [hw, hh, 0.0], [-hw, hh, 0.0]], dtype=np.float32)

    ry = np.array([[math.cos(yaw), 0.0, math.sin(yaw)], [0.0, 1.0, 0.0], [-math.sin(yaw), 0.0, math.cos(yaw)]], dtype=np.float32)
    rx = np.array([[1.0, 0.0, 0.0], [0.0, math.cos(pitch), -math.sin(pitch)], [0.0, math.sin(pitch), math.cos(pitch)]], dtype=np.float32)
    rot = rx @ ry

    dst_pts = []
    for p in corners_3d:
        q = rot @ p
        z = focal + q[2]
        px = q[0] * (focal / z)
        py = q[1] * (focal / z)
        dst_pts.append([px, py])
    dst_pts_np = np.array(dst_pts, dtype=np.float32)

    min_x, min_y = float(dst_pts_np[:, 0].min()), float(dst_pts_np[:, 1].min())
    max_x, max_y = float(dst_pts_np[:, 0].max()), float(dst_pts_np[:, 1].max())
    pad = 22
    out_w = int(math.ceil(max_x - min_x + pad * 2))
    out_h = int(math.ceil(max_y - min_y + pad * 2))

    src_pts = np.array([[0, 0], [cw - 1, 0], [cw - 1, ch - 1], [0, ch - 1]], dtype=np.float32)
    shifted_dst = dst_pts_np - np.array([min_x - pad, min_y - pad], dtype=np.float32)
    mat = cv2.getPerspectiveTransform(src_pts, shifted_dst)
    warped = cv2.warpPerspective(card_rgba, mat, (out_w, out_h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))

    x0 = max(INNER_X_MIN, min(INNER_X_MAX - out_w, cx - out_w // 2))
    y0 = max(INNER_Y_MIN, min(INNER_Y_MAX - out_h, cy - out_h // 2))
    return warped, x0, y0, [x0, y0, x0 + out_w, y0 + out_h]


def run_player3_pseudo_3d_tilt_overlay(
    *,
    settings: Settings,
    ffmpeg_exe: str,
    input_video: Path,
    output_video: Path,
    work_dir: Path,
    plan: EditingSkillPlan,
    params: dict[str, Any],
    output_dir: Path,
) -> dict[str, Any]:
    src_dur = max(2.0, _probe_duration(ffmpeg_exe, input_video))
    target_dur = max(4.0, min(src_dur, float(plan.target_duration_sec or 8.0)))
    frames = _load_frames_subset(input_video, max_frames=int(round(target_dur * FPS)))
    total_f = len(frames)

    tilt_deg = max(10.0, min(30.0, float(params.get("tilt_deg", 18.0))))
    title = re.sub(r"[^A-Za-z0-9 ]+", " ", (plan.title_text or "SUPERCAR").strip()).strip().upper() or "SUPERCAR"
    base_card = _build_player3_card_rgba(settings, frames[min(total_f - 1, total_f // 3)], title)
    f_tiny = _load_bold_font(settings, 18)
    dur_sec_int = max(1, int(round(total_f / float(FPS))))
    tot_str = f"00:{dur_sec_int:02d}"

    # Float cleanly in upper sky safe zone so car body stays unobstructed; drop below when a top banner skill runs
    step_slugs = {s.skill_slug for s in plan.steps}
    has_top_banner = bool(step_slugs & {"gta-sliver-track-matte-intro", "bens-hook-formula", "emotion-led-hook-clarity-test", "topic-concept-idea-diagnostic"})
    base_cy = 1345 if has_top_banner else 465

    all_bboxes: list[list[int]] = []
    proc = _open_ffmpeg_writer(ffmpeg_exe, output_video=output_video, audio_source=input_video, duration_sec=total_f / float(FPS))
    assert proc.stdin is not None
    try:
        for fi, fr in enumerate(frames):
            prog = fi / float(max(1, total_f - 1))
            card_pil = Image.fromarray(base_card.copy())
            cd = ImageDraw.Draw(card_pil)
            # Live animated progress fill bar + ticking timestamp
            bar_x1 = 210 + int(round(350 * prog))
            cd.rounded_rectangle((210, 146, max(218, bar_x1), 158), radius=6, fill=(72, 208, 255, 255))
            cur_s = min(dur_sec_int, int(fi // FPS))
            cd.text((210, 168), f"00:{cur_s:02d}", font=f_tiny, fill=(225, 232, 244, 240))
            cd.text((512, 168), tot_str, font=f_tiny, fill=(210, 218, 232, 220))
            card = np.array(card_pil, dtype=np.uint8)

            yaw = tilt_deg + 4.5 * math.sin(fi * 0.08)
            pitch = -6.0 + 3.0 * math.cos(fi * 0.06)
            bob_y = int(round(base_cy + 10.0 * math.sin(fi * 0.09)))
            warped, x0, y0, bbox = _warp_card_3d(card, yaw, pitch, W // 2, bob_y)
            if fi % 15 == 0:
                all_bboxes.append(bbox)

            # Soft perspective drop shadow beneath floating card
            sh_a = cv2.GaussianBlur(warped[:, :, 3].astype(np.float32) / 255.0, (0, 0), 14.0) * 0.55
            sh_y = min(H - warped.shape[0], y0 + 20)
            out = fr.copy()
            sh_roi = out[sh_y : sh_y + warped.shape[0], x0 : x0 + warped.shape[1]].astype(np.float32)
            out[sh_y : sh_y + warped.shape[0], x0 : x0 + warped.shape[1]] = np.clip(sh_roi * (1.0 - sh_a[:, :, None]), 0, 255).astype(np.uint8)
            out = _composite_rgba(out, warped, x0, y0)
            proc.stdin.write(out.tobytes())
    finally:
        _close_ffmpeg_writer(proc, "player3-pseudo-3d-tilt-overlay")

    return {
        "tilt_deg": round(tilt_deg, 1),
        "texture_level": 0,
        "perspective_warped": True,
        "text_bboxes": all_bboxes,
    }


PHASE8_SKILL_RUNNERS = {
    "cutout-background-stroke-outline": run_cutout_background_stroke_outline,
    "privacy-face-blur-tracking": run_privacy_face_blur_tracking,
    "clone-dual-video-effect": run_clone_dual_video_effect,
    "eye-masking-composite": run_eye_masking_composite,
    "depth-graph-silhouette": run_depth_graph_silhouette,
    "double-exposure-silhouette": run_double_exposure_silhouette,
    "gta-sliver-track-matte-intro": run_gta_sliver_track_matte_intro,
    "puzzle-shatter-glass-transition": run_puzzle_shatter_glass_transition,
    "invisible-liquid-refraction-subject": run_invisible_liquid_refraction_subject,
    "player3-pseudo-3d-tilt-overlay": run_player3_pseudo_3d_tilt_overlay,
}

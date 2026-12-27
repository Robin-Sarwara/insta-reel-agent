"""Layer 4: Agent 14 — Deterministic Video Editing and Rendering Executor.

Converts an approved ExecutableTimeline into a real playable MP4 via FFmpeg, OpenCV, and Pillow.
Makes ZERO unplanned creative decisions. Every operation traces to a timeline component.
"""

from __future__ import annotations

import hashlib
import json
import logging
import shutil
import subprocess
import time
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from pydantic import BaseModel

from insta_agent.studio.agent_base import BaseAgent, UsageAccumulator
from insta_agent.studio.media_analysts import get_ffmpeg_exe, probe_media_ffmpeg
from insta_agent.studio.schemas import (
    AssetType,
    ExecutableTimeline,
    OverlayTrackItem,
    RenderOperationLog,
    RenderResult,
    VideoTrackClip,
)

logger = logging.getLogger(__name__)


def _find_font(size_px: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        Path("assets/fonts/Inter-Bold.ttf"),
        Path("assets/fonts/Poppins-Bold.ttf"),
        Path(r"C:\Windows\Fonts\arialbd.ttf"),
        Path(r"C:\Windows\Fonts\arial.ttf"),
        Path(r"C:\Windows\Fonts\segoeui.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ]
    for p in candidates:
        if p.exists():
            try:
                return ImageFont.truetype(str(p), size_px)
            except Exception:
                continue
    return ImageFont.load_default()


def _hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    h = hex_color.lstrip("#")
    if len(h) == 6:
        try:
            return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        except ValueError:
            pass
    return 255, 255, 255


def _cover_resize(bgr: np.ndarray, target_w: int, target_h: int, focal_x: float = 0.5, focal_y: float = 0.5) -> np.ndarray:
    h, w = bgr.shape[:2]
    if h == 0 or w == 0:
        return np.zeros((target_h, target_w, 3), dtype=np.uint8)
    scale = max(target_w / w, target_h / h)
    nw = max(target_w, int(round(w * scale)))
    nh = max(target_h, int(round(h * scale)))
    resized = cv2.resize(bgr, (nw, nh), interpolation=cv2.INTER_AREA if scale < 1.0 else cv2.INTER_CUBIC)
    fx = max(0.1, min(0.9, float(focal_x)))
    fy = max(0.1, min(0.9, float(focal_y)))
    x0 = max(0, min(nw - target_w, int(round(nw * fx - target_w * 0.5))))
    y0 = max(0, min(nh - target_h, int(round(nh * fy - target_h * 0.5))))
    return resized[y0 : y0 + target_h, x0 : x0 + target_w]


def _render_color_filter(clip: VideoTrackClip) -> str:
    parts: list[str] = []
    # Technical exposure lift + creative contrast/saturation
    b_val = max(-0.35, min(0.35, clip.exposure_lift))
    c_val = max(0.7, min(1.5, clip.contrast))
    s_val = max(0.4, min(1.6, clip.saturation))
    parts.append(f"eq=brightness={b_val:.3f}:contrast={c_val:.3f}:saturation={s_val:.3f}")
    if abs(clip.warmth) > 0.005:
        w = max(-0.18, min(0.18, clip.warmth))
        parts.append(f"colorbalance=rs={w:.3f}:gs={w * 0.35:.3f}:bs={-w:.3f}")
    if clip.vignette_strength > 0.05:
        ang = max(0.15, min(0.8, clip.vignette_strength * 1.4))
        parts.append(f"vignette=angle={ang:.3f}")
    if clip.grain_strength > 0:
        g = max(1, min(6, clip.grain_strength))
        parts.append(f"noise=alls={g}:allf=t")
    return ",".join(parts)


def _segment_cache_key(clip: VideoTrackClip, out_w: int, out_h: int, out_fps: float) -> str:
    payload = {
        "sha": clip.asset_sha256,
        "path": clip.asset_path,
        "s": clip.source_start,
        "e": clip.source_end,
        "d": clip.timeline_duration,
        "spd": clip.speed_factor,
        "rot": clip.rotation_deg,
        "mot": clip.motion_type,
        "mp": clip.motion_params,
        "tin": clip.transition_in,
        "b": clip.exposure_lift,
        "c": clip.contrast,
        "sat": clip.saturation,
        "w": clip.warmth,
        "vig": clip.vignette_strength,
        "gr": clip.grain_strength,
        "ow": out_w,
        "oh": out_h,
        "fps": out_fps,
        "v": 2,
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()[:20]


def _render_image_segment(clip: VideoTrackClip, out_path: Path, out_w: int, out_h: int, out_fps: float) -> None:
    src = cv2.imread(clip.asset_path)
    if src is None or src.size == 0:
        raise RuntimeError(f"Failed to read image asset '{clip.asset_path}'")
    base = _cover_resize(src, out_w, out_h, focal_x=clip.focal_x, focal_y=clip.focal_y)
    n_frames = max(2, int(round(clip.timeline_duration * out_fps)))

    # Soft center mask for 2.5D parallax differential motion
    parallax_mask = None
    if clip.motion_type == "parallax_2_5d":
        yy, xx = np.mgrid[0:out_h, 0:out_w].astype(np.float32)
        cy, cx = out_h * 0.5, out_w * 0.5
        dist = np.sqrt(((xx - cx) / (out_w * 0.36)) ** 2 + ((yy - cy) / (out_h * 0.36)) ** 2)
        m = np.clip(1.3 - dist, 0.0, 1.0)
        parallax_mask = cv2.GaussianBlur(m, (41, 41), 18)[..., None]

    raw_tmp = out_path.with_suffix(".raw.mp4")
    ffmpeg = get_ffmpeg_exe()
    color_vf = _render_color_filter(clip)
    cmd = [
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{out_w}x{out_h}", "-r", f"{out_fps:.3f}",
        "-i", "-",
        "-vf", f"{color_vf},format=yuv420p",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
        "-movflags", "+faststart",
        str(out_path),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    assert proc.stdin is not None
    try:
        z0 = float(clip.motion_params.get("zoom_start", 1.0))
        z1 = float(clip.motion_params.get("zoom_end", 1.10))
        pan_ratio = float(clip.motion_params.get("pan_ratio", 0.03))
        for i in range(n_frames):
            t = i / max(1, n_frames - 1)
            # Smooth ease-in-out
            eased = 0.5 - 0.5 * np.cos(np.pi * t)
            if clip.motion_type == "none":
                frame = base
            elif clip.motion_type == "parallax_2_5d" and parallax_mask is not None:
                fg_z = 1.0 + float(clip.motion_params.get("fg_zoom_delta", 0.10)) * eased
                bg_z = 1.0 + float(clip.motion_params.get("bg_zoom_delta", 0.03)) * eased
                fg = _zoom_crop(base, fg_z, 0.0, 0.0)
                bg = _zoom_crop(base, bg_z, 0.012 * (eased - 0.5), 0.0)
                frame = np.clip(fg * parallax_mask + bg * (1.0 - parallax_mask), 0, 255).astype(np.uint8)
            elif clip.motion_type == "pan":
                frame = _zoom_crop(base, max(1.06, z0), pan_ratio * (eased - 0.5) * 2.0, 0.0)
            else:
                # Anti-Pattern #14: Exponential scale compensation for smooth constant perceptual velocity
                safe_z0 = max(1.0, z0)
                safe_z1 = max(1.0, z1)
                z = safe_z0 * ((safe_z1 / safe_z0) ** eased)
                frame = _zoom_crop(base, z, pan_ratio * (eased - 0.5), 0.0)
            proc.stdin.write(frame.tobytes())
        proc.stdin.close()
        stderr = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
        rc = proc.wait(timeout=120)
        if rc != 0:
            raise RuntimeError(f"FFmpeg image segment render failed (rc={rc}): {stderr}")
    finally:
        if raw_tmp.exists():
            raw_tmp.unlink(missing_ok=True)


def _zoom_crop(bgr: np.ndarray, zoom: float, pan_x_ratio: float, pan_y_ratio: float) -> np.ndarray:
    h, w = bgr.shape[:2]
    z = max(1.0, zoom)
    cw = max(16, int(round(w / z)))
    ch = max(16, int(round(h / z)))
    max_dx = max(0, (w - cw) // 2)
    max_dy = max(0, (h - ch) // 2)
    cx = w // 2 + int(round(pan_x_ratio * max_dx * 2.0))
    cy = h // 2 + int(round(pan_y_ratio * max_dy * 2.0))
    x0 = max(0, min(w - cw, cx - cw // 2))
    y0 = max(0, min(h - ch, cy - ch // 2))
    crop = bgr[y0 : y0 + ch, x0 : x0 + cw]
    return cv2.resize(crop, (w, h), interpolation=cv2.INTER_LINEAR)


def _apply_taught_skill_passes(
    current_mp4: Path,
    timeline: ExecutableTimeline,
    work_dir: Path,
) -> tuple[list[str], list[RenderOperationLog]]:
    """Run bridged taught skills (`SKILL_RUNNERS`) on the assembled MP4 safely and honestly."""
    ops: list[RenderOperationLog] = []
    applied: list[str] = []
    ffmpeg = get_ffmpeg_exe()

    try:
        from insta_agent.editing_skills.planner import EditingSkillPlan, SkillStepPlan
        from insta_agent.editing_skills.skills_impl import SKILL_RUNNERS
    except Exception as exc:
        logger.warning("SKILL_RUNNERS unavailable (%s); skipping taught skill passes.", exc)
        return applied, ops

    try:
        from insta_agent.config import get_settings

        settings = get_settings()
    except Exception:
        from insta_agent.config import Settings

        settings = Settings()

    shim_plan = EditingSkillPlan(
        goal="Studio multi-agent taught skill pass",
        target_duration_sec=float(timeline.total_duration_sec),
        target_resolution=f"{timeline.output_width}x{timeline.output_height}",
        target_fps=int(round(timeline.output_fps)),
        steps=[
            SkillStepPlan(skill_slug=sp.skill_slug, reason=sp.reason, params=dict(sp.params or {}))
            for sp in timeline.taught_skill_passes
        ],
    )

    skills_work = work_dir / "taught_skills"
    skills_work.mkdir(parents=True, exist_ok=True)
    active_mp4 = current_mp4

    for idx, sp in enumerate(timeline.taught_skill_passes):
        runner = SKILL_RUNNERS.get(sp.skill_slug)
        if runner is None:
            ops.append(
                RenderOperationLog(
                    op_id=f"ts_{idx:02d}_{sp.skill_slug}",
                    operation=f"taught_skill:{sp.skill_slug}",
                    component_id=sp.skill_slug,
                    status="failed",
                    detail="No runner registered in SKILL_RUNNERS.",
                )
            )
            continue

        step_out = skills_work / f"step_{idx:02d}_{sp.skill_slug}.mp4"
        step_tmp = skills_work / f"tmp_{idx:02d}_{sp.skill_slug}"
        step_tmp.mkdir(parents=True, exist_ok=True)
        t0 = time.perf_counter()
        try:
            runner(
                settings=settings,
                ffmpeg_exe=ffmpeg,
                input_video=active_mp4,
                output_video=step_out,
                work_dir=step_tmp,
                plan=shim_plan,
                params=dict(sp.params or {}),
                output_dir=work_dir,
            )
            if not step_out.exists() or step_out.stat().st_size < 1000:
                raise RuntimeError("Runner produced empty or missing output MP4.")
            pr = probe_media_ffmpeg(step_out)
            if not pr["has_video"]:
                raise RuntimeError("Runner output has no valid video stream.")

            # Re-normalize cleanly if the skill runner altered resolution or dropped audio
            if pr["width"] != timeline.output_width or pr["height"] != timeline.output_height or not pr["has_audio"]:
                norm_out = skills_work / f"norm_{idx:02d}_{sp.skill_slug}.mp4"
                vf = (
                    f"scale={timeline.output_width}:{timeline.output_height}:force_original_aspect_ratio=increase,"
                    f"crop={timeline.output_width}:{timeline.output_height},fps={timeline.output_fps:.3f},format=yuv420p"
                )
                cmd = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(step_out)]
                if not pr["has_audio"]:
                    cmd.extend(["-i", str(current_mp4), "-map", "0:v:0", "-map", "1:a:0", "-shortest"])
                else:
                    cmd.extend(["-map", "0:v:0", "-map", "0:a:0"])
                cmd.extend(["-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-c:a", "aac", "-b:a", "160k", str(norm_out)])
                subprocess.run(cmd, check=True, timeout=180)
                step_out = norm_out

            active_mp4 = step_out
            applied.append(sp.skill_slug)
            ops.append(
                RenderOperationLog(
                    op_id=f"ts_{idx:02d}_{sp.skill_slug}",
                    operation=f"taught_skill:{sp.skill_slug}",
                    component_id=sp.skill_slug,
                    duration_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                    status="ok",
                    detail="Applied taught editing skill runner cleanly.",
                )
            )
        except Exception as exc:
            logger.warning("Taught skill '%s' failed (%s); keeping previous valid video.", sp.skill_slug, exc)
            ops.append(
                RenderOperationLog(
                    op_id=f"ts_{idx:02d}_{sp.skill_slug}",
                    operation=f"taught_skill:{sp.skill_slug}",
                    component_id=sp.skill_slug,
                    duration_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                    status="failed",
                    detail=str(exc)[:300],
                )
            )
        finally:
            shutil.rmtree(step_tmp, ignore_errors=True)

    if active_mp4 != current_mp4 and active_mp4.exists():
        shutil.copy2(active_mp4, current_mp4)
    return applied, ops


def _apply_rgb_split(bgr: np.ndarray, shift_px: int) -> np.ndarray:
    if shift_px <= 0:
        return bgr
    out = bgr.copy()
    s = min(shift_px, 24)
    # Shift red channel right, blue channel left for crisp beat-drop chromatic hit
    out[:, s:, 2] = bgr[:, :-s, 2]
    out[:, :-s, 0] = bgr[:, s:, 0]
    return out


def _apply_horiz_motion_blur(bgr: np.ndarray, ksize: int) -> np.ndarray:
    k = int(ksize)
    if k < 3:
        return bgr
    if k % 2 == 0:
        k += 1
    k = min(k, 45)
    kernel = np.zeros((k, k), dtype=np.float32)
    kernel[k // 2, :] = 1.0 / k
    return cv2.filter2D(bgr, -1, kernel)


def _bezier_time_map(u: float) -> float:
    """Smooth rush -> hero slow-mo -> clean exit curve mapping output progress u in [0,1] to source [0,1]."""
    u = max(0.0, min(1.0, u))
    if u < 0.25:
        # Fast rush (slope ~1.9)
        t = u / 0.25
        return 0.42 * (1.0 - (1.0 - t) ** 1.6)
    if u < 0.72:
        # Hero slow-mo hold right through the action peak (slope ~0.48)
        t = (u - 0.25) / 0.47
        return 0.42 + 0.24 * (0.5 - 0.5 * np.cos(np.pi * t))
    # Smooth exit acceleration
    t = (u - 0.72) / 0.28
    return 0.66 + 0.34 * (t ** 1.25)


def _decode_upright_frames_ffmpeg(
    asset_path: str,
    start_sec: float,
    dur_sec: float,
    out_w: int,
    out_h: int,
    out_fps: float,
) -> list[np.ndarray]:
    """Decode upright, scaled, cropped BGR frames via FFmpeg (automatically respects rot=90/180/270!)."""
    ffmpeg = get_ffmpeg_exe()
    vf = (
        f"scale={out_w}:{out_h}:force_original_aspect_ratio=increase,"
        f"crop={out_w}:{out_h},fps={out_fps:.3f},setsar=1"
    )
    # Use a compact working buffer when > 180 frames to stay fast and memory-safe
    safe_dur = min(dur_sec, 6.0)
    cmd = [
        ffmpeg, "-hide_banner", "-loglevel", "error",
        "-ss", f"{start_sec:.3f}",
        "-t", f"{safe_dur:.3f}",
        "-i", asset_path,
        "-an",
        "-vf", vf,
        "-f", "rawvideo", "-pix_fmt", "bgr24",
        "-",
    ]
    proc = subprocess.run(cmd, capture_output=True, timeout=90)
    frame_bytes = out_w * out_h * 3
    if proc.returncode != 0 or len(proc.stdout) < frame_bytes:
        return []
    n = len(proc.stdout) // frame_bytes
    arr = np.frombuffer(proc.stdout[: n * frame_bytes], dtype=np.uint8).reshape((n, out_h, out_w, 3))
    return [arr[i].copy() for i in range(n)]


def _render_kinetic_video_segment(clip: VideoTrackClip, out_path: Path, out_w: int, out_h: int, out_fps: float) -> None:
    """Frame-level renderer for real Bézier speed ramps, zoom-punch drops, RGB split, shake, and whip-blur."""
    trim_dur = max(0.45, clip.source_end - clip.source_start)
    # Decode slightly extra source range for speed-ramp flexibility
    read_dur = trim_dur * (1.28 if clip.motion_type == "speed_ramp" else 1.0)
    src_frames = _decode_upright_frames_ffmpeg(clip.asset_path, clip.source_start, read_dur, out_w, out_h, out_fps)
    if len(src_frames) < 4:
        _render_video_segment_plain(clip, out_path, out_w, out_h, out_fps)
        return

    n_out = max(4, int(round(clip.timeline_duration * out_fps)))
    ffmpeg = get_ffmpeg_exe()
    color_vf = _render_color_filter(clip)
    cmd = [
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{out_w}x{out_h}", "-r", f"{out_fps:.3f}",
        "-i", "-",
        "-vf", f"{color_vf},format=yuv420p",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
        "-movflags", "+faststart",
        str(out_path),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    assert proc.stdin is not None
    z0 = float(clip.motion_params.get("zoom_start", 1.0))
    z1 = float(clip.motion_params.get("zoom_end", 1.0))
    is_ramp = clip.motion_type == "speed_ramp"
    tin = clip.transition_in

    for i in range(n_out):
        u = i / max(1, n_out - 1)
        src_u = _bezier_time_map(u) if is_ramp else u
        src_idx = min(len(src_frames) - 1, max(0, int(round(src_u * (len(src_frames) - 1)))))
        frame = src_frames[src_idx]

        # Base clip zoom / subtle kinetic push-in
        zoom = 1.0
        pan_x = 0.0
        if clip.motion_type == "cinematic_zoom":
            eased = 0.5 - 0.5 * np.cos(np.pi * u)
            safe_z0, safe_z1 = max(1.0, z0), max(1.0, z1)
            zoom *= safe_z0 * ((safe_z1 / safe_z0) ** eased)
        elif is_ramp:
            # Subtle dynamic punch right during the slow-mo peak
            zoom *= 1.0 + 0.055 * np.sin(np.pi * u)

        # Entry impact effects on the first ~0.22-0.30s
        t_in_sec = i / max(1.0, out_fps)
        rgb_shift = 0
        blur_k = 0
        flash_alpha = 0.0

        if tin == "zoom_punch" and t_in_sec < 0.30:
            p = 1.0 - (t_in_sec / 0.30)
            zoom *= 1.0 + 0.16 * (p ** 2.2)
            # Damped micro-shake
            pan_x += 0.035 * (p ** 2.0) * np.sin(i * 2.1)
            rgb_shift = int(round(12 * (p ** 1.8)))
            flash_alpha = 0.28 * (p ** 2.6)
        elif tin in {"whip_left", "whip_right"} and t_in_sec < 0.22:
            p = 1.0 - (t_in_sec / 0.22)
            sign = 1.0 if tin == "whip_left" else -1.0
            zoom *= 1.08
            pan_x += sign * 0.28 * (p ** 2.0)
            blur_k = int(round(3 + 30 * (p ** 1.5)))
        elif is_ramp and (u < 0.18 or u > 0.84):
            # Subtle speed-rush motion blur feel at edges of Bézier ramp
            edge_p = (0.18 - u) / 0.18 if u < 0.18 else (u - 0.84) / 0.16
            blur_k = max(blur_k, int(round(5 + 10 * edge_p)))

        if zoom > 1.002 or abs(pan_x) > 0.002:
            frame = _zoom_crop(frame, zoom, pan_x, 0.0)
        if blur_k >= 3:
            frame = _apply_horiz_motion_blur(frame, blur_k)
        if rgb_shift >= 2:
            frame = _apply_rgb_split(frame, rgb_shift)
        if flash_alpha > 0.01:
            frame = np.clip(frame.astype(np.float32) * (1.0 - flash_alpha) + 255.0 * flash_alpha, 0, 255).astype(np.uint8)

        proc.stdin.write(frame.tobytes())

    proc.stdin.close()
    stderr = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
    rc = proc.wait(timeout=180)
    if rc != 0 or not out_path.exists():
        raise RuntimeError(f"Kinetic video segment render failed for {clip.clip_id} (rc={rc}): {stderr}")


def _render_video_segment_plain(clip: VideoTrackClip, out_path: Path, out_w: int, out_h: int, out_fps: float) -> None:
    ffmpeg = get_ffmpeg_exe()
    trim_dur = max(0.35, clip.source_end - clip.source_start)
    vf_parts: list[str] = []
    if abs(clip.speed_factor - 1.0) > 0.01:
        vf_parts.append(f"setpts={1.0 / clip.speed_factor:.4f}*PTS")
    vf_parts.append(
        f"scale={out_w}:{out_h}:force_original_aspect_ratio=increase,"
        f"crop={out_w}:{out_h},fps={out_fps:.3f},setsar=1"
    )
    vf_parts.append(_render_color_filter(clip))
    vf_parts.append("format=yuv420p")

    cmd = [
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
        "-ss", f"{clip.source_start:.3f}",
        "-t", f"{trim_dur:.3f}",
        "-i", clip.asset_path,
        "-an",
        "-vf", ",".join(vf_parts),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
        "-movflags", "+faststart",
        str(out_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    if proc.returncode != 0 or not out_path.exists():
        raise RuntimeError(f"FFmpeg video segment failed for {clip.clip_id}: {proc.stderr}")


def _render_video_segment(clip: VideoTrackClip, out_path: Path, out_w: int, out_h: int, out_fps: float) -> None:
    # Dispatch to frame-level kinetic VFX engine when real speed-ramp / zoom / whip / drop-punch is requested
    if clip.motion_type in {"speed_ramp", "cinematic_zoom"} or clip.transition_in in {"whip_left", "whip_right", "zoom_punch"}:
        _render_kinetic_video_segment(clip, out_path, out_w, out_h, out_fps)
    else:
        _render_video_segment_plain(clip, out_path, out_w, out_h, out_fps)


def _render_overlay_png(ov: OverlayTrackItem, out_w: int, out_h: int, out_path: Path) -> None:
    canvas = Image.new("RGBA", (out_w, out_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    font_px = max(18, int(round(min(out_w, out_h) * ov.font_size_ratio * 1.4)))
    font = _find_font(font_px)

    max_width = int(out_w * 0.80)
    words = ov.text.split()
    lines: list[str] = []
    cur = ""
    for wd in words:
        trial = f"{cur} {wd}".strip()
        bbox = draw.textbbox((0, 0), trial, font=font)
        if bbox[2] - bbox[0] <= max_width or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = wd
    if cur:
        lines.append(cur)

    line_heights: list[int] = []
    line_widths: list[int] = []
    for ln in lines:
        b = draw.textbbox((0, 0), ln, font=font)
        line_widths.append(b[2] - b[0])
        line_heights.append(b[3] - b[1])
    pad_x = max(14, int(font_px * 0.55))
    pad_y = max(10, int(font_px * 0.35))
    gap = max(4, int(font_px * 0.25))
    box_w = (max(line_widths) if line_widths else 100) + pad_x * 2
    box_h = sum(line_heights) + gap * max(0, len(lines) - 1) + pad_y * 2

    cx = int(round(out_w * ov.x_ratio))
    cy = int(round(out_h * ov.y_ratio))
    x0 = max(int(out_w * 0.05), min(out_w - box_w - int(out_w * 0.05), cx - box_w // 2))
    y0 = max(int(out_h * 0.05), min(out_h - box_h - int(out_h * 0.05), cy - box_h // 2))

    if ov.bg_opacity > 0.02:
        alpha = int(round(max(0.0, min(1.0, ov.bg_opacity)) * 255))
        draw.rounded_rectangle([x0, y0, x0 + box_w, y0 + box_h], radius=max(8, font_px // 3), fill=(12, 14, 18, alpha))

    rgb = _hex_to_rgb(ov.color_hex)
    yy = y0 + pad_y
    for ln, lw, lh in zip(lines, line_widths, line_heights):
        tx = x0 + (box_w - lw) // 2
        draw.text((tx + 1, yy + 2), ln, font=font, fill=(0, 0, 0, 180))
        draw.text((tx, yy), ln, font=font, fill=(rgb[0], rgb[1], rgb[2], 255))
        yy += lh + gap

    canvas.save(out_path, "PNG")


def _assemble_video_with_transitions(
    seg_paths: list[Path],
    timeline: ExecutableTimeline,
    out_video: Path,
) -> None:
    ffmpeg = get_ffmpeg_exe()
    if len(seg_paths) == 1:
        # Copy single segment cleanly
        subprocess.run(
            [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(seg_paths[0]), "-c", "copy", str(out_video)],
            check=True,
            timeout=120,
        )
        return

    # Map transitions by (from_clip_id, to_clip_id); kinetic whip/zoom_punch are already baked crisply in-frame!
    tr_map = {(t.from_clip_id, t.to_clip_id): t for t in timeline.transitions}
    has_fancy = any(
        tr_map.get((timeline.video_clips[i].clip_id, timeline.video_clips[i + 1].clip_id))
        and tr_map[(timeline.video_clips[i].clip_id, timeline.video_clips[i + 1].clip_id)].technique == "dissolve"
        and tr_map[(timeline.video_clips[i].clip_id, timeline.video_clips[i + 1].clip_id)].duration_sec >= 0.18
        for i in range(len(timeline.video_clips) - 1)
    )

    if not has_fancy:
        # Fast lossless concat demuxer
        list_file = out_video.with_suffix(".concat.txt")
        lines = [f"file '{str(p.resolve()).replace(chr(39), chr(92) + chr(39))}'" for p in seg_paths]
        list_file.write_text("\n".join(lines), encoding="utf-8")
        try:
            proc = subprocess.run(
                [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(list_file), "-c", "copy", str(out_video)],
                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
            )
            if proc.returncode != 0:
                raise RuntimeError(proc.stderr)
        finally:
            list_file.unlink(missing_ok=True)
        return

    # Build chained filter_complex using xfade (falls back to clean cut/fade if a pair is too short)
    inputs: list[str] = []
    for sp in seg_paths:
        inputs.extend(["-i", str(sp)])

    filter_parts: list[str] = []
    for i in range(len(seg_paths)):
        filter_parts.append(f"[{i}:v]settb=AVTB,fps={timeline.output_fps:.3f},format=yuv420p[v{i}]")

    cur_label = "v0"
    cur_dur = max(0.3, probe_media_ffmpeg(seg_paths[0])["duration_sec"] or timeline.video_clips[0].timeline_duration)

    for i in range(len(seg_paths) - 1):
        c_a = timeline.video_clips[i]
        c_b = timeline.video_clips[i + 1]
        nxt_label = f"v{i + 1}"
        nxt_dur = max(0.3, probe_media_ffmpeg(seg_paths[i + 1])["duration_sec"] or c_b.timeline_duration)
        tr = tr_map.get((c_a.clip_id, c_b.clip_id))
        out_label = f"vx{i}"
        if tr and tr.technique != "cut" and tr.duration_sec >= 0.18:
            xf_dur = min(tr.duration_sec, cur_dur * 0.4, nxt_dur * 0.4)
            offset = max(0.05, cur_dur - xf_dur)
            xf_name = {
                "dissolve": "fade",
                "whip_left": "slideleft",
                "whip_right": "slideright",
                "zoom_punch": "zoomin",
            }.get(tr.technique, "fade")
            filter_parts.append(f"[{cur_label}][{nxt_label}]xfade=transition={xf_name}:duration={xf_dur:.3f}:offset={offset:.3f}[{out_label}]")
            cur_dur = cur_dur + nxt_dur - xf_dur
        else:
            filter_parts.append(f"[{cur_label}][{nxt_label}]concat=n=2:v=1:a=0[{out_label}]")
            cur_dur = cur_dur + nxt_dur
        cur_label = out_label

    cmd = [
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
        *inputs,
        "-filter_complex", ";".join(filter_parts),
        "-map", f"[{cur_label}]",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart",
        str(out_video),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)
    if proc.returncode != 0 or not out_video.exists():
        # Deterministic fallback to concat without fancy xfade
        logger.warning("xfade filter failed (%s); falling back to clean concat.", proc.stderr.strip()[:240])
        list_file = out_video.with_suffix(".concat.txt")
        lines = [f"file '{str(p.resolve()).replace(chr(39), chr(92) + chr(39))}'" for p in seg_paths]
        list_file.write_text("\n".join(lines), encoding="utf-8")
        try:
            subprocess.run(
                [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(list_file), "-c", "copy", str(out_video)],
                check=True,
                timeout=120,
            )
        finally:
            list_file.unlink(missing_ok=True)


def _apply_overlays_and_audio(
    base_video: Path,
    timeline: ExecutableTimeline,
    work_dir: Path,
    final_output: Path,
) -> tuple[bool, list[RenderOperationLog]]:
    ffmpeg = get_ffmpeg_exe()
    ops: list[RenderOperationLog] = []
    v_dur = probe_media_ffmpeg(base_video)["duration_sec"] or timeline.total_duration_sec

    # 1) Overlay PNGs
    cur_video = base_video
    if timeline.overlays:
        ov_pngs: list[tuple[Path, OverlayTrackItem]] = []
        for idx, ov in enumerate(timeline.overlays):
            p_png = work_dir / f"overlay_{idx:03d}.png"
            _render_overlay_png(ov, timeline.output_width, timeline.output_height, p_png)
            ov_pngs.append((p_png, ov))

        ov_out = work_dir / "video_with_overlays.mp4"
        inputs = ["-i", str(base_video)]
        filter_parts: list[str] = []
        prev_lbl = "0:v"
        for idx, (png_p, ov) in enumerate(ov_pngs, start=1):
            inputs.extend(["-i", str(png_p)])
            out_lbl = f"ov{idx}"
            filter_parts.append(
                f"[{prev_lbl}][{idx}:v]overlay=0:0:enable='between(t,{ov.start_time:.3f},{ov.end_time:.3f})'[{out_lbl}]"
            )
            prev_lbl = out_lbl
        cmd = [
            ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
            *inputs,
            "-filter_complex", ";".join(filter_parts),
            "-map", f"[{prev_lbl}]",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p",
            "-movflags", "+faststart",
            str(ov_out),
        ]
        t0 = time.perf_counter()
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)
        if proc.returncode != 0 or not ov_out.exists():
            raise RuntimeError(f"Overlay composite failed: {proc.stderr}")
        cur_video = ov_out
        ops.append(
            RenderOperationLog(
                op_id="op_overlays",
                operation="overlay_composite",
                component_id=",".join(o.overlay_id for o in timeline.overlays),
                duration_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                status="ok",
            )
        )

    # 2) Multi-track audio mixing + procedural SFX (riser / sub-bass drop / whip whooshes)
    t0 = time.perf_counter()
    if not timeline.audio_clips and not timeline.sfx_clips:
        cmd = [
            ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(cur_video),
            "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "128k",
            "-shortest", "-movflags", "+faststart",
            str(final_output),
        ]
        subprocess.run(cmd, check=True, timeout=120)
        ops.append(
            RenderOperationLog(
                op_id="op_audio_silent",
                operation="silent_audio_mux",
                component_id="none",
                duration_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                status="ok",
                detail="No audio clips scheduled; muxed silent AAC track.",
            )
        )
        return True, ops

    inputs = ["-i", str(cur_video)]
    af_parts: list[str] = []
    mix_labels: list[str] = []
    for idx, ac in enumerate(timeline.audio_clips, start=1):
        inputs.extend(["-i", ac.asset_path])
        dur = max(0.1, ac.source_end - ac.source_start)
        chain = [
            f"atrim=start={ac.source_start:.3f}:duration={dur:.3f}",
            "asetpts=PTS-STARTPTS",
            "aresample=48000",
            f"volume={ac.gain:.3f}",
        ]
        for ds, de, dg in ac.ducking_windows:
            local_s = max(0.0, ds - ac.timeline_start)
            local_e = max(local_s, de - ac.timeline_start)
            if local_e > local_s + 0.05:
                chain.append(f"volume=volume={dg:.3f}:enable='between(t,{local_s:.3f},{local_e:.3f})'")
        if ac.fade_in_sec > 0.02:
            chain.append(f"afade=t=in:st=0:d={ac.fade_in_sec:.3f}")
        if ac.fade_out_sec > 0.02:
            fout_st = max(0.0, dur - ac.fade_out_sec)
            chain.append(f"afade=t=out:st={fout_st:.3f}:d={ac.fade_out_sec:.3f}")
        if ac.timeline_start > 0.01:
            delay_ms = int(round(ac.timeline_start * 1000.0))
            chain.append(f"adelay={delay_ms}|{delay_ms}")
        chain.append("aformat=sample_fmts=fltp:channel_layouts=stereo")
        lbl = f"a{idx}"
        af_parts.append(f"[{idx}:a]{','.join(chain)}[{lbl}]")
        mix_labels.append(f"[{lbl}]")

    # Procedural SFX inputs (synthesized WAVs aligned to exact drop & whip timestamps)
    if timeline.sfx_clips:
        from insta_agent.studio.music_scout import synthesize_sfx_wav

        sfx_dir = work_dir / "_sfx"
        sfx_dir.mkdir(parents=True, exist_ok=True)
        base_idx = len(timeline.audio_clips) + 1
        for s_i, sc in enumerate(timeline.sfx_clips):
            wav_p = sfx_dir / f"{sc.sfx_id}.wav"
            synthesize_sfx_wav(sc.sfx_type, wav_p, duration_sec=sc.duration_sec)
            inputs.extend(["-i", str(wav_p)])
            delay_ms = max(0, int(round(sc.time_sec * 1000.0)))
            slbl = f"sfx{s_i}"
            af_parts.append(
                f"[{base_idx + s_i}:a]aresample=48000,volume={sc.gain:.3f},"
                f"adelay={delay_ms}|{delay_ms},aformat=sample_fmts=fltp:channel_layouts=stereo[{slbl}]"
            )
            mix_labels.append(f"[{slbl}]")

    if len(mix_labels) == 1:
        af_parts.append(f"{mix_labels[0]}alimiter=limit=0.89,apad=whole_dur={v_dur:.3f},atrim=0:{v_dur:.3f}[aout]")
    else:
        af_parts.append(
            f"{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=longest:normalize=0,"
            f"alimiter=limit=0.89,apad=whole_dur={v_dur:.3f},atrim=0:{v_dur:.3f}[aout]"
        )

    cmd = [
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
        *inputs,
        "-filter_complex", ";".join(af_parts),
        "-map", "0:v", "-map", "[aout]",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
        "-t", f"{v_dur:.3f}",
        "-movflags", "+faststart",
        str(final_output),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)
    if proc.returncode != 0 or not final_output.exists():
        raise RuntimeError(f"Audio mix failed: {proc.stderr}")

    ops.append(
        RenderOperationLog(
            op_id="op_audio_mix",
            operation="audio_mix",
            component_id=",".join(a.clip_id for a in timeline.audio_clips),
            duration_ms=round((time.perf_counter() - t0) * 1000.0, 2),
            status="ok",
        )
    )
    return True, ops


# ---------------------------------------------------------------------------
# Agent 14: Video Editing and Rendering Executor
# ---------------------------------------------------------------------------

class RenderInput(BaseModel):
    timeline: ExecutableTimeline
    work_dir: str
    output_path: str


class VideoRenderingExecutor(BaseAgent[RenderInput, RenderResult]):
    agent_id = "video_rendering_executor"
    name = "Video Editing and Rendering Executor"
    description = "Deterministically renders ExecutableTimeline to MP4 using FFmpeg, OpenCV, and Pillow."
    input_schema = RenderInput
    output_schema = RenderResult
    dependencies = ("timeline_compiler",)
    tools = ("ffmpeg", "opencv", "pillow")
    timeout_sec = 300.0
    max_retries = 1

    def _execute(self, payload: RenderInput, usage: UsageAccumulator) -> RenderResult:
        tl = payload.timeline
        if not tl.validation_passed:
            return RenderResult(
                success=False,
                error_message=f"Timeline failed validation: {'; '.join(tl.validation_errors)}",
                failed_operation="timeline_validation_gate",
            )

        work_dir = Path(payload.work_dir)
        seg_dir = work_dir / "segments"
        seg_dir.mkdir(parents=True, exist_ok=True)
        out_path = Path(payload.output_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)

        ops: list[RenderOperationLog] = []
        seg_paths: list[Path] = []
        cached_cnt = 0
        rendered_cnt = 0

        try:
            for clip in tl.video_clips:
                key = _segment_cache_key(clip, tl.output_width, tl.output_height, tl.output_fps)
                seg_path = seg_dir / f"seg_{key}.mp4"
                if seg_path.exists() and seg_path.stat().st_size > 1000:
                    cached_cnt += 1
                    seg_paths.append(seg_path)
                    ops.append(
                        RenderOperationLog(
                            op_id=f"seg_{clip.clip_id}",
                            operation="segment_cache_hit",
                            component_id=clip.clip_id,
                            cached=True,
                            status="ok",
                        )
                    )
                    continue

                t0 = time.perf_counter()
                if clip.asset_type == AssetType.IMAGE:
                    _render_image_segment(clip, seg_path, tl.output_width, tl.output_height, tl.output_fps)
                else:
                    _render_video_segment(clip, seg_path, tl.output_width, tl.output_height, tl.output_fps)
                rendered_cnt += 1
                seg_paths.append(seg_path)
                ops.append(
                    RenderOperationLog(
                        op_id=f"seg_{clip.clip_id}",
                        operation=f"render_{clip.asset_type.value}_{clip.motion_type}",
                        component_id=clip.clip_id,
                        cached=False,
                        duration_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                        status="ok",
                    )
                )

            t0 = time.perf_counter()
            assembled = work_dir / f"assembled_rev{tl.revision}.mp4"
            _assemble_video_with_transitions(seg_paths, tl, assembled)
            ops.append(
                RenderOperationLog(
                    op_id="op_assemble",
                    operation="assemble_transitions",
                    component_id="video_track_0",
                    duration_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                    status="ok",
                )
            )

            has_audio, post_ops = _apply_overlays_and_audio(assembled, tl, work_dir, out_path)
            ops.extend(post_ops)

            # Optional post-render taught-skill passes (all 87 SKILL_RUNNERS bridged cleanly)
            taught_applied: list[str] = []
            if tl.taught_skill_passes and out_path.exists():
                taught_applied, sk_ops = _apply_taught_skill_passes(out_path, tl, work_dir)
                ops.extend(sk_ops)

            probe = probe_media_ffmpeg(out_path)
            return RenderResult(
                success=out_path.exists() and out_path.stat().st_size > 1000,
                output_path=str(out_path),
                file_size_bytes=out_path.stat().st_size if out_path.exists() else 0,
                duration_sec=probe["duration_sec"],
                width=probe["width"],
                height=probe["height"],
                fps=probe["fps"],
                has_audio_stream=bool(probe["has_audio"] and has_audio),
                segments_cached=cached_cnt,
                segments_rendered=rendered_cnt,
                taught_skills_applied=taught_applied,
                operations=ops,
            )
        except Exception as exc:
            logger.exception("Render executor failed: %s", exc)
            return RenderResult(
                success=False,
                output_path=str(out_path),
                segments_cached=cached_cnt,
                segments_rendered=rendered_cnt,
                operations=ops,
                error_message=str(exc),
                failed_operation="render_pipeline",
            )

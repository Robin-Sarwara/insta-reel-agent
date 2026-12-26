"""End-to-end FFmpeg/OpenCV/Pillow implementations for the 8 Phase 1 editing skills."""

from __future__ import annotations

import json
import logging
import math
import re
import subprocess
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from google import genai
from google.genai import types
from PIL import Image, ImageDraw, ImageFont
from pydantic import BaseModel, Field

from insta_agent.audio import _force_align_words_mms_onnx
from insta_agent.comic_story import _render_transition
from insta_agent.config import Settings
from insta_agent.editing_skills.planner import EditingSkillPlan
from insta_agent.pro_effects import apply_cinema_grade_rgb, detect_audio_beats

logger = logging.getLogger(__name__)

W = 1080
H = 1920
FPS = 30

# Strict inner safe zone (comfortably inside validator's [100..980, 180..1560])
INNER_X_MIN = 120
INNER_X_MAX = 960
INNER_Y_MIN = 320
INNER_Y_MAX = 1500


# ---------------------------------------------------------------------------
# Shared Video / Font / FFmpeg Utilities
# ---------------------------------------------------------------------------


def _probe_duration(ffmpeg_exe: str, path: Path) -> float:
    proc = subprocess.run([ffmpeg_exe, "-i", str(path)], capture_output=True, text=True, check=False)
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", proc.stderr or "")
    if not m:
        return 0.0
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


def _load_frames_subset(
    video_path: Path,
    *,
    start_sec: float = 0.0,
    duration_sec: float | None = None,
    max_frames: int = 360,
) -> list[np.ndarray]:
    """Load bounded BGR frames (always 1080x1920) cleanly via OpenCV."""
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise RuntimeError(f"Could not open video: {video_path}")
    fps_src = float(cap.get(cv2.CAP_PROP_FPS) or FPS)
    start_idx = max(0, int(round(start_sec * fps_src)))
    if start_idx > 0:
        cap.set(cv2.CAP_PROP_POS_FRAMES, start_idx)
    cap_count = max_frames if duration_sec is None else min(max_frames, max(1, int(round(duration_sec * FPS))))
    frames: list[np.ndarray] = []
    try:
        while len(frames) < cap_count:
            ok, fr = cap.read()
            if not ok or fr is None:
                break
            if fr.shape[1] != W or fr.shape[0] != H:
                fr = cv2.resize(fr, (W, H), interpolation=cv2.INTER_CUBIC)
            frames.append(fr)
    finally:
        cap.release()
    if not frames:
        raise RuntimeError(f"No frames decoded from {video_path}")
    return frames


def _open_ffmpeg_writer(
    ffmpeg_exe: str,
    *,
    output_video: Path,
    audio_source: Path,
    duration_sec: float,
    fps: int = FPS,
    crf: int = 20,
    audio_fade: bool = True,
    extra_af: str = "",
) -> subprocess.Popen[bytes]:
    output_video.parent.mkdir(parents=True, exist_ok=True)
    af_chain: list[str] = []
    if extra_af:
        af_chain.append(extra_af)
    if audio_fade and duration_sec > 0.6:
        fade_out_start = max(0.05, duration_sec - 0.30)
        af_chain.append(f"afade=t=in:st=0:d=0.12,afade=t=out:st={fade_out_start:.2f}:d=0.28")

    cmd = [
        ffmpeg_exe,
        "-y",
        "-loglevel",
        "error",
        "-f",
        "rawvideo",
        "-vcodec",
        "rawvideo",
        "-pix_fmt",
        "bgr24",
        "-s",
        f"{W}x{H}",
        "-r",
        str(fps),
        "-i",
        "-",
        "-i",
        str(audio_source),
        "-map",
        "0:v:0",
        "-map",
        "1:a:0",
        "-t",
        f"{duration_sec:.3f}",
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-crf",
        str(crf),
        "-pix_fmt",
        "yuv420p",
    ]
    if af_chain:
        cmd.extend(["-af", ",".join(af_chain)])
    cmd.extend(["-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", str(output_video)])
    return subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)


def _close_ffmpeg_writer(proc: subprocess.Popen[bytes], label: str) -> None:
    try:
        if proc.stdin is not None:
            proc.stdin.close()
    except Exception:
        pass
    stderr = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
    rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"FFmpeg encode failed for '{label}' (rc={rc}): {stderr[:600]}")


def _load_bold_font(settings: Settings, size: int) -> ImageFont.FreeTypeFont:
    candidates = [
        settings.assets_dir / "fonts" / "Poppins-SemiBold.ttf",
        settings.assets_dir / "fonts" / "Montserrat-ExtraBold.ttf",
        settings.assets_dir / "fonts" / "Montserrat-Bold.ttf",
        settings.assets_dir / "fonts" / "Montserrat-Medium.ttf",
        Path(r"C:\Windows\Fonts\arialbd.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ]
    for p in candidates:
        if p.exists():
            try:
                return ImageFont.truetype(str(p), size)
            except OSError:
                pass
    return ImageFont.load_default()  # type: ignore[return-value]


def _smoothstep(t: float) -> float:
    x = max(0.0, min(1.0, float(t)))
    return x * x * (3.0 - 2.0 * x)


def _composite_rgba(frame_bgr: np.ndarray, overlay_rgba: np.ndarray, x0: int, y0: int) -> np.ndarray:
    oh, ow = overlay_rgba.shape[:2]
    fx0 = max(0, x0)
    fy0 = max(0, y0)
    fx1 = min(W, x0 + ow)
    fy1 = min(H, y0 + oh)
    if fx1 <= fx0 or fy1 <= fy0:
        return frame_bgr
    ox0, oy0 = fx0 - x0, fy0 - y0
    ox1, oy1 = ox0 + (fx1 - fx0), oy0 + (fy1 - fy0)
    ov = overlay_rgba[oy0:oy1, ox0:ox1]
    alpha = (ov[:, :, 3:4].astype(np.float32)) / 255.0
    rgb_bgr = ov[:, :, [2, 1, 0]].astype(np.float32)
    roi = frame_bgr[fy0:fy1, fx0:fx1].astype(np.float32)
    out = frame_bgr.copy()
    out[fy0:fy1, fx0:fx1] = np.clip(roi * (1.0 - alpha) + rgb_bgr * alpha, 0, 255).astype(np.uint8)
    return out


# ---------------------------------------------------------------------------
# Skill #3: Beat-Sync Editing & Rapid Montage
# ---------------------------------------------------------------------------


def run_beat_sync_montage(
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
    src_dur = max(1.0, _probe_duration(ffmpeg_exe, input_video))
    target_dur = max(4.0, min(src_dur, float(plan.target_duration_sec or 8.0)))
    min_shot = max(0.20, float(params.get("min_shot_sec", 0.22)))
    max_shot = max(min_shot + 0.05, float(params.get("max_shot_sec", 0.45)))
    rot_deg = float(params.get("rotation_deg", 2.5))
    zoom_end = float(params.get("zoom_end", 1.07))
    blend_frames = max(1, int(params.get("motion_blend_frames", 2)))

    beats = detect_audio_beats(input_video, ffmpeg_exe, duration_sec=target_dur, min_gap_sec=min_shot)
    # Build dense beat-cut schedule strictly clamped to [min_shot, max_shot]
    cut_times: list[float] = [0.0]
    for b in beats:
        bt = float(b)
        if bt <= cut_times[-1] + min_shot:
            continue
        while bt - cut_times[-1] > max_shot:
            cut_times.append(round(cut_times[-1] + 0.35, 3))
        if bt < target_dur - min_shot:
            cut_times.append(round(bt, 3))
    while target_dur - cut_times[-1] > max_shot:
        cut_times.append(round(cut_times[-1] + 0.35, 3))
    if cut_times[-1] < target_dur - 0.05:
        cut_times.append(round(target_dur, 3))

    shots: list[tuple[float, float]] = [(cut_times[i], cut_times[i + 1]) for i in range(len(cut_times) - 1)]
    src_frames = _load_frames_subset(input_video, max_frames=min(750, int(round(src_dur * FPS))))
    n_src = len(src_frames)

    proc = _open_ffmpeg_writer(ffmpeg_exe, output_video=output_video, audio_source=input_video, duration_sec=target_dur)
    assert proc.stdin is not None
    prev_tail: np.ndarray | None = None
    total_written = 0
    try:
        n_shots = max(1, len(shots))
        n_bins = max(6, n_shots)
        # Visit distinct non-adjacent bins so consecutive cuts never repeat the same angle
        stride = 2 if n_bins % 2 == 1 else (3 if n_bins % 3 != 0 else max(1, n_bins // 2 - 1))
        for si, (t0, t1) in enumerate(shots):
            n_f = max(2, int(round((t1 - t0) * FPS)))
            bin_idx = (si * stride) % n_bins
            anchor_frac = (bin_idx / float(n_bins)) * 0.90
            base_idx = int(anchor_frac * max(1, n_src - n_f - 1))
            sign = 1.0 if si % 2 == 0 else -1.0
            for fi in range(n_f):
                prog = fi / float(max(1, n_f - 1))
                src_i = max(0, min(n_src - 1, base_idx + fi))
                fr = src_frames[src_i]
                scale = 1.04 + (max(zoom_end, 1.11) - 1.04) * _smoothstep(prog)
                angle = sign * rot_deg * (0.35 + 0.65 * prog)
                mat = cv2.getRotationMatrix2D((W / 2.0, H / 2.0), angle, scale)
                warped = cv2.warpAffine(fr, mat, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT_101)
                if prev_tail is not None and fi < blend_frames:
                    alpha = (fi + 1) / float(blend_frames + 1)
                    warped = cv2.addWeighted(warped, alpha, prev_tail, 1.0 - alpha, 0.0)
                if fi == n_f - 1:
                    prev_tail = warped.copy()
                proc.stdin.write(warped.tobytes())
                total_written += 1
                if total_written >= int(round(target_dur * FPS)):
                    break
            if total_written >= int(round(target_dur * FPS)):
                break
    finally:
        _close_ffmpeg_writer(proc, "beat-sync-montage")

    return {
        "beat_cuts_count": len(shots),
        "detected_beats": len(beats),
        "duration_sec": round(total_written / float(FPS), 2),
        "rotation_deg": rot_deg,
    }


# ---------------------------------------------------------------------------
# Skill #4: Masking & Feathered Reveals
# ---------------------------------------------------------------------------


def _build_feathered_mask(shape_name: str, prog: float, feather_px: float) -> np.ndarray:
    """Return float32 `(H, W)` alpha mask in `[0, 1]` for animated feathered reveal."""
    p = _smoothstep(prog)
    k_sigma = max(4.0, float(feather_px) * 0.45)
    # Build on 1/4 resolution for silky fast Gaussian feathering, then resize smoothly
    sw, sh = W // 4, H // 4
    yy, xx = np.mgrid[0:sh, 0:sw].astype(np.float32)
    xn = xx / float(sw)
    yn = yy / float(sh)
    mode = (shape_name or "diagonal").lower()

    if mode == "horizontal":
        edge = -0.1 + 1.2 * p
        raw = (xn <= edge).astype(np.float32)
    elif mode == "circle":
        r = math.sqrt((0.5 ** 2) + (0.5 ** 2)) * 1.15 * p
        dist = np.sqrt((xn - 0.5) ** 2 + ((yn - 0.5) * (H / float(W))) ** 2)
        raw = (dist <= r).astype(np.float32)
    elif mode == "mirror":
        half = 0.55 * p
        raw = (np.abs(xn - 0.5) <= half).astype(np.float32)
    else:  # diagonal (~27 deg)
        coord = xn * 0.89 + yn * 0.45
        edge = -0.15 + 1.55 * p
        raw = (coord <= edge).astype(np.float32)

    s_sigma = max(1.0, k_sigma / 4.0)
    blurred = cv2.GaussianBlur(raw, (0, 0), sigmaX=s_sigma, sigmaY=s_sigma)
    return cv2.resize(np.clip(blurred, 0.0, 1.0), (W, H), interpolation=cv2.INTER_LINEAR)


def run_masking_feathered_reveals(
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
    src_dur = max(1.0, _probe_duration(ffmpeg_exe, input_video))
    target_dur = max(4.0, min(src_dur, float(plan.target_duration_sec or 8.0)))
    mask_shape = str(params.get("mask_shape") or "diagonal").lower()
    feather_px = max(10.0, float(params.get("feather_px", 70.0)))
    total_f = int(round(target_dur * FPS))

    layer_a = _load_frames_subset(input_video, start_sec=0.0, max_frames=total_f)
    offset_b = min(max(0.0, src_dur - target_dur), max(2.0, src_dur * 0.42))
    layer_b = _load_frames_subset(input_video, start_sec=offset_b, max_frames=total_f)

    proc = _open_ffmpeg_writer(ffmpeg_exe, output_video=output_video, audio_source=input_video, duration_sec=target_dur)
    assert proc.stdin is not None
    reveal_frames = 0
    try:
        for fi in range(total_f):
            t_s = fi / float(FPS)
            fa = layer_a[fi % len(layer_a)]
            fb_raw = layer_b[fi % len(layer_b)]
            # Subtle cool/contrast shift on Layer B so the feathered reveal clearly pops
            fb = apply_cinema_grade_rgb(fb_raw[:, :, ::-1], "cool_moody")[:, :, ::-1]

            if t_s < 0.8:
                out = fa
            elif t_s <= 3.2:
                m = _build_feathered_mask(mask_shape, (t_s - 0.8) / 2.4, feather_px)[:, :, None]
                out = np.clip(fa.astype(np.float32) * (1.0 - m) + fb.astype(np.float32) * m, 0, 255).astype(np.uint8)
                reveal_frames += 1
            elif t_s < 4.2:
                out = fb
            elif t_s <= 6.8:
                m = _build_feathered_mask("circle" if mask_shape != "circle" else "horizontal", (t_s - 4.2) / 2.6, feather_px)[:, :, None]
                out = np.clip(fb.astype(np.float32) * (1.0 - m) + fa.astype(np.float32) * m, 0, 255).astype(np.uint8)
                reveal_frames += 1
            else:
                out = fa
            proc.stdin.write(out.tobytes())
    finally:
        _close_ffmpeg_writer(proc, "masking-feathered-reveals")

    return {
        "mask_shape": mask_shape,
        "feather_px": feather_px,
        "reveal_frames": reveal_frames,
    }


# ---------------------------------------------------------------------------
# Skill #6: Text Animation Presets
# ---------------------------------------------------------------------------


def _hex_to_rgb_tuple(hex_code: str) -> tuple[int, int, int]:
    h = (hex_code or "#FFFFFF").strip().lstrip("#")
    if len(h) != 6:
        return (255, 255, 255)
    try:
        return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
    except ValueError:
        return (255, 255, 255)


def run_text_animation_presets(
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
    src_dur = max(1.0, _probe_duration(ffmpeg_exe, input_video))
    target_dur = max(4.0, min(src_dur, float(plan.target_duration_sec or 8.0)))
    title = (plan.title_text or str(params.get("title_text") or "") or "APEX MOTION").strip().upper()[:26]
    preset = str(params.get("preset") or "jumping_note").lower()
    t_start = max(0.0, float(params.get("start_sec", 0.4)))
    t_end = min(target_dur - 0.1, float(params.get("end_sec", min(target_dur - 0.3, 4.8))))
    fill_rgb = _hex_to_rgb_tuple(str(params.get("color_hex") or "#FFFFFF"))

    max_text_w = INNER_X_MAX - INNER_X_MIN - 40
    font_size = 96
    font = _load_bold_font(settings, font_size)
    dummy = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    while font_size > 44:
        bb = dummy.textbbox((0, 0), title, font=font)
        if (bb[2] - bb[0]) <= max_text_w:
            break
        font_size -= 6
        font = _load_bold_font(settings, font_size)

    bb_full = dummy.textbbox((0, 0), title, font=font)
    tw = bb_full[2] - bb_full[0]
    th = bb_full[3] - bb_full[1]
    base_x = max(INNER_X_MIN + 24, min(INNER_X_MAX - tw - 24, (W - tw) // 2)) - bb_full[0]
    base_y = max(INNER_Y_MIN + 60, min(INNER_Y_MAX - th - 260, int(H * 0.42))) - bb_full[1]

    # Account for nonzero Pillow top bearing & vertical bounce headroom so glyphs never clip
    x_left = max(INNER_X_MIN, base_x + bb_full[0] - 24)
    x_right = min(INNER_X_MAX, base_x + bb_full[2] + 24)
    y_top = max(INNER_Y_MIN, base_y + bb_full[1] - 48)
    y_bot = min(INNER_Y_MAX, base_y + bb_full[3] + 24)
    safe_bbox = [x_left, y_top, x_right, y_bot]

    # Pre-render static canvas for fast compositing during hold
    canvas_w = safe_bbox[2] - safe_bbox[0]
    canvas_h = safe_bbox[3] - safe_bbox[1]

    def _render_preset_frame(local_t: float) -> np.ndarray:
        ent_dur = 0.85
        exit_dur = 0.35
        span = max(0.8, t_end - t_start)
        ent_p = min(1.0, local_t / ent_dur)
        fade_out = 1.0 if local_t < span - exit_dur else max(0.0, (span - local_t) / exit_dur)
        img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        if preset == "jumping_note":
            cur_x = float(base_x)
            for ci, ch in enumerate(title):
                adv = float(dummy.textlength(ch, font=font))
                lp = max(0.0, min(1.0, (local_t - ci * 0.045) / 0.45))
                bounce_y = -math.sin(lp * math.pi) * 34.0 * (1.0 - lp * 0.5) if lp < 1.0 else 0.0
                alpha = int(round(255 * min(1.0, lp * 2.2) * fade_out))
                if alpha > 5 and ch != " ":
                    draw.text(
                        (int(round(cur_x)) + 4, int(round(base_y + bounce_y)) + 5),
                        ch,
                        font=font,
                        fill=(0, 0, 0, int(alpha * 0.65)),
                    )
                    draw.text(
                        (int(round(cur_x)), int(round(base_y + bounce_y))),
                        ch,
                        font=font,
                        fill=(*fill_rgb, alpha),
                        stroke_width=3,
                        stroke_fill=(0, 0, 0, int(alpha * 0.85)),
                    )
                cur_x += adv
        elif preset == "arrow_split":
            mid = len(title) // 2
            left_s, right_s = title[:mid], title[mid:]
            shift = int(round((1.0 - _smoothstep(ent_p)) * 75.0))
            alpha = int(round(255 * min(1.0, ent_p * 2.0) * fade_out))
            lw = int(round(dummy.textlength(left_s, font=font)))
            draw.text((base_x - shift, base_y), left_s, font=font, fill=(*fill_rgb, alpha), stroke_width=3, stroke_fill=(0, 0, 0, alpha))
            draw.text((base_x + lw + shift, base_y), right_s, font=font, fill=(*fill_rgb, alpha), stroke_width=3, stroke_fill=(0, 0, 0, alpha))
        elif preset == "annular_roll":
            cur_x = float(base_x)
            for ci, ch in enumerate(title):
                adv = float(dummy.textlength(ch, font=font))
                cb = dummy.textbbox((0, 0), ch, font=font)
                cw = max(1, cb[2] - cb[0])
                ch_h = max(1, cb[3] - cb[1])
                lp = max(0.0, min(1.0, (local_t - ci * 0.04) / 0.5))
                ang = (1.0 - _smoothstep(lp)) * (28.0 if ci % 2 == 0 else -28.0)
                alpha = int(round(255 * min(1.0, lp * 2.0) * fade_out))
                if alpha > 5 and ch != " ":
                    g_img = Image.new("RGBA", (cw + 40, ch_h + 60), (0, 0, 0, 0))
                    gd = ImageDraw.Draw(g_img)
                    gd.text((20 - cb[0], 20 - cb[1]), ch, font=font, fill=(*fill_rgb, alpha), stroke_width=3, stroke_fill=(0, 0, 0, alpha))
                    rot = g_img.rotate(ang, resample=Image.Resampling.BICUBIC, expand=True)
                    img.alpha_composite(rot, (int(round(cur_x - (rot.width - cw) // 2)), int(round(base_y + bb_full[1] - (rot.height - ch_h) // 2))))
                cur_x += adv
        else:  # word_zoom (Quad-In scale punch)
            quad_p = ent_p * ent_p
            scale = 0.65 + 0.35 * quad_p
            alpha = int(round(255 * min(1.0, ent_p * 2.2) * fade_out))
            patch = Image.new("RGBA", (canvas_w + 40, canvas_h + 40), (0, 0, 0, 0))
            pd = ImageDraw.Draw(patch)
            pd.text((20, 20), title, font=font, fill=(*fill_rgb, alpha), stroke_width=4, stroke_fill=(0, 0, 0, alpha))
            nw = max(4, int(round(patch.width * scale)))
            nh = max(4, int(round(patch.height * scale)))
            scaled = patch.resize((nw, nh), Image.Resampling.BICUBIC)
            img.alpha_composite(scaled, (base_x - (nw - tw) // 2 - 12, base_y - (nh - th) // 2 - 12))

        arr = np.array(img)
        return arr[safe_bbox[1] : safe_bbox[3], safe_bbox[0] : safe_bbox[2]]

    frames = _load_frames_subset(input_video, max_frames=int(round(target_dur * FPS)))
    total_f = len(frames)
    proc = _open_ffmpeg_writer(ffmpeg_exe, output_video=output_video, audio_source=input_video, duration_sec=total_f / float(FPS))
    assert proc.stdin is not None
    try:
        for fi, fr in enumerate(frames):
            t_s = fi / float(FPS)
            if t_start <= t_s <= t_end:
                ov = _render_preset_frame(t_s - t_start)
                fr = _composite_rgba(fr, ov, safe_bbox[0], safe_bbox[1])
            proc.stdin.write(fr.tobytes())
    finally:
        _close_ffmpeg_writer(proc, "text-animation-presets")

    return {
        "preset": preset,
        "title_text": title,
        "text_bboxes": [safe_bbox],
    }


# ---------------------------------------------------------------------------
# Skill #18: Speed Ramping & Smooth Slow Motion
# ---------------------------------------------------------------------------


def run_speed_ramping_slow_motion(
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
    src_dur = max(1.0, _probe_duration(ffmpeg_exe, input_video))
    target_dur = max(4.0, min(src_dur, float(plan.target_duration_sec or 8.0)))
    fast_speed = max(1.25, float(params.get("fast_speed", 1.75)))
    slow_speed = max(0.25, min(0.65, float(params.get("slow_speed", 0.35))))
    exit_speed = max(1.25, float(params.get("exit_speed", 1.65)))

    src_frames = _load_frames_subset(input_video, max_frames=min(450, int(round(src_dur * FPS))))
    n_src = len(src_frames)
    total_out = int(round(target_dur * FPS))

    # Build smoothstep speed envelope: fast approach -> smooth slow-mo hero -> fast exit
    speeds: list[float] = []
    for fi in range(total_out):
        u = fi / float(max(1, total_out - 1))
        if u < 0.25:
            s = fast_speed + (slow_speed - fast_speed) * _smoothstep(u / 0.25)
        elif u <= 0.68:
            s = slow_speed
        else:
            s = slow_speed + (exit_speed - slow_speed) * _smoothstep((u - 0.68) / 0.32)
        speeds.append(s)

    # Integrate speed curve to map each output frame to a smooth fractional source frame index
    cum = np.cumsum(speeds, dtype=np.float64)
    if cum[-1] > 0:
        src_positions = (cum / cum[-1]) * max(1, n_src - 2)
    else:
        src_positions = np.linspace(0, max(1, n_src - 2), total_out)

    proc = _open_ffmpeg_writer(ffmpeg_exe, output_video=output_video, audio_source=input_video, duration_sec=total_out / float(FPS))
    assert proc.stdin is not None
    prev_out: np.ndarray | None = None
    try:
        for fi in range(total_out):
            pos = float(src_positions[fi])
            spd = speeds[fi]
            i0 = max(0, min(n_src - 1, int(math.floor(pos))))
            i1 = max(0, min(n_src - 1, i0 + 1))
            frac = pos - i0
            if spd < 0.85 and i0 != i1:
                # Silky linear sub-frame interpolation during slow-mo
                fr = cv2.addWeighted(src_frames[i0], 1.0 - frac, src_frames[i1], frac, 0.0)
            else:
                fr = src_frames[i0]
            if spd > 1.35 and prev_out is not None:
                # Subtle directional trail blur during fast ramp
                fr = cv2.addWeighted(fr, 0.78, prev_out, 0.22, 0.0)
            prev_out = fr
            proc.stdin.write(fr.tobytes())
    finally:
        _close_ffmpeg_writer(proc, "speed-ramping-slow-motion")

    return {
        "min_speed": round(min(speeds), 3),
        "max_speed": round(max(speeds), 3),
        "frames_out": total_out,
    }


# ---------------------------------------------------------------------------
# Skill #19: Colour Grading, Filters, Glow & Curves
# ---------------------------------------------------------------------------


def _apply_grade_curves_glow(bgr: np.ndarray, preset: str, curves_strength: float, glow_strength: float) -> np.ndarray:
    f = bgr.astype(np.float32) / 255.0
    # Black/white-point S-curve (soft shadow crush so dark cars retain body lines)
    if curves_strength > 0.01:
        s = max(0.0, min(0.85, curves_strength))
        f = np.clip(f * (1.0 - s) + (f * f * (3.0 - 2.0 * f)) * s, 0.0, 1.0)
        f = np.clip((f - 0.018 * s) / max(0.5, 1.0 - 0.036 * s), 0.0, 1.0)

    # Preset look transform (BGR channels)
    p = (preset or "black_gold").lower()
    if p == "dreamy_glow":
        f[:, :, 2] = np.clip(f[:, :, 2] * 1.08 + 0.03, 0.0, 1.0)
        f[:, :, 1] = np.clip(f[:, :, 1] * 1.03 + 0.02, 0.0, 1.0)
        f[:, :, 0] = np.clip(f[:, :, 0] * 0.96 + 0.04, 0.0, 1.0)
    elif p == "teal_orange":
        luma = 0.114 * f[:, :, 0] + 0.587 * f[:, :, 1] + 0.299 * f[:, :, 2]
        shadow_m = np.clip(1.0 - luma * 1.6, 0.0, 1.0)
        high_m = np.clip((luma - 0.4) * 1.6, 0.0, 1.0)
        f[:, :, 0] = np.clip(f[:, :, 0] + 0.10 * shadow_m - 0.06 * high_m, 0.0, 1.0)
        f[:, :, 2] = np.clip(f[:, :, 2] - 0.05 * shadow_m + 0.12 * high_m, 0.0, 1.0)
    elif p == "pink_fuzz":
        f[:, :, 2] = np.clip(f[:, :, 2] * 1.12 + 0.05, 0.0, 1.0)
        f[:, :, 0] = np.clip(f[:, :, 0] * 1.08 + 0.04, 0.0, 1.0)
        f[:, :, 1] = np.clip(f[:, :, 1] * 0.93 + 0.01, 0.0, 1.0)
    else:  # black_gold (default) — keeps shadow detail while warming highlights
        luma = 0.114 * f[:, :, 0] + 0.587 * f[:, :, 1] + 0.299 * f[:, :, 2]
        hi = np.clip((luma - 0.42) * 1.8, 0.0, 1.0)
        f = np.clip(f * (0.95 + 0.16 * hi[:, :, None]), 0.0, 1.0)
        f[:, :, 2] = np.clip(f[:, :, 2] + 0.11 * hi, 0.0, 1.0)
        f[:, :, 1] = np.clip(f[:, :, 1] + 0.06 * hi, 0.0, 1.0)
        f[:, :, 0] = np.clip(f[:, :, 0] * (1.0 - 0.16 * hi), 0.0, 1.0)

    # Highlight bloom glow computed at quarter-res (~5x faster, identical silky bloom)
    if glow_strength > 0.01:
        g = max(0.0, min(0.75, glow_strength))
        bright = np.clip((f - 0.62) / 0.38, 0.0, 1.0)
        bright_q = cv2.resize(bright, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
        bloom_q = cv2.GaussianBlur(bright_q, (0, 0), sigmaX=4.5, sigmaY=4.5)
        bloom = cv2.resize(bloom_q, (W, H), interpolation=cv2.INTER_LINEAR)
        f = 1.0 - (1.0 - f) * (1.0 - bloom * g)

    return np.clip(f * 255.0, 0, 255).astype(np.uint8)


def run_colour_grading_glow_curves(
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
    src_dur = max(1.0, _probe_duration(ffmpeg_exe, input_video))
    target_dur = max(4.0, min(src_dur, float(plan.target_duration_sec or 8.0)))
    preset = str(params.get("preset") or "black_gold").lower()
    curves_strength = float(params.get("curves_strength", 0.45))
    glow_strength = float(params.get("glow_strength", 0.35))

    frames = _load_frames_subset(input_video, max_frames=int(round(target_dur * FPS)))
    proc = _open_ffmpeg_writer(ffmpeg_exe, output_video=output_video, audio_source=input_video, duration_sec=len(frames) / float(FPS))
    assert proc.stdin is not None
    deltas: list[float] = []
    try:
        for fi, fr in enumerate(frames):
            graded = _apply_grade_curves_glow(fr, preset, curves_strength, glow_strength)
            if fi % 15 == 0:
                deltas.append(float(np.mean(np.abs(graded.astype(np.float32) - fr.astype(np.float32)))))
            proc.stdin.write(graded.tobytes())
    finally:
        _close_ffmpeg_writer(proc, "colour-grading-glow-curves")

    mean_delta = round(float(np.mean(deltas)) if deltas else 0.0, 2)
    return {
        "preset": preset,
        "curves_strength": curves_strength,
        "glow_strength": glow_strength,
        "mean_rgb_delta": mean_delta,
    }


# ---------------------------------------------------------------------------
# Skill #26: Procedural Transition Library
# ---------------------------------------------------------------------------


def _apply_custom_transition(fa: np.ndarray, fb: np.ndarray, name: str, p: float, f_idx: int) -> np.ndarray:
    t = _smoothstep(p)
    nm = (name or "cross_dissolve").lower()
    if nm == "zoom_blur":
        s_out = 1.0 + 0.16 * t
        s_in = 1.16 - 0.16 * t
        ma = cv2.getRotationMatrix2D((W / 2.0, H / 2.0), 0.0, s_out)
        mb = cv2.getRotationMatrix2D((W / 2.0, H / 2.0), 0.0, s_in)
        wa = cv2.warpAffine(fa, ma, (W, H), borderMode=cv2.BORDER_REFLECT_101)
        wb = cv2.warpAffine(fb, mb, (W, H), borderMode=cv2.BORDER_REFLECT_101)
        k = max(1, int(round(math.sin(t * math.pi) * 21)) | 1)
        wa = cv2.GaussianBlur(wa, (k, k), 0)
        wb = cv2.GaussianBlur(wb, (k, k), 0)
        return cv2.addWeighted(wa, 1.0 - t, wb, t, 0.0)
    if nm == "flash_white":
        base = fa if t < 0.5 else fb
        peak = math.sin(t * math.pi) ** 1.4
        return np.clip(base.astype(np.float32) * (1.0 - 0.85 * peak) + 255.0 * (0.85 * peak), 0, 255).astype(np.uint8)
    if nm == "diagonal_wipe":
        m = _build_feathered_mask("diagonal", t, 36.0)[:, :, None]
        return np.clip(fa.astype(np.float32) * (1.0 - m) + fb.astype(np.float32) * m, 0, 255).astype(np.uint8)
    return _render_transition(fa, fb, nm, t, f_idx)


def run_procedural_transitions(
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
    trans_list = params.get("transitions") or ["whip_pan", "glitch_cut", "flash_white"]
    if not isinstance(trans_list, list) or len(trans_list) < 2:
        trans_list = ["whip_pan", "glitch_cut", "flash_white"]
    trans_sec = max(0.20, min(0.55, float(params.get("transition_sec", 0.35))))
    trans_f = max(6, int(round(trans_sec * FPS)))

    n_segs = 4
    total_out = int(round(target_dur * FPS))
    seg_len = max(trans_f + 10, (total_out + trans_f * (n_segs - 1)) // n_segs)

    src_frames = _load_frames_subset(input_video, max_frames=min(750, int(round(src_dur * FPS))))
    n_src = len(src_frames)
    segs: list[list[np.ndarray]] = []
    for si in range(n_segs):
        start_i = int((si / float(n_segs)) * max(1, n_src - seg_len))
        segs.append([src_frames[min(n_src - 1, start_i + fi)] for fi in range(seg_len)])

    used_names: list[str] = []
    proc = _open_ffmpeg_writer(ffmpeg_exe, output_video=output_video, audio_source=input_video, duration_sec=total_out / float(FPS))
    assert proc.stdin is not None
    written = 0
    try:
        for si in range(n_segs):
            seg = segs[si]
            # Body frames (skip overlapping head/tail except edges)
            head_skip = trans_f if si > 0 else 0
            tail_keep = len(seg) - (trans_f if si < n_segs - 1 else 0)
            for fi in range(head_skip, tail_keep):
                if written >= total_out:
                    break
                proc.stdin.write(seg[fi].tobytes())
                written += 1
            if si < n_segs - 1 and written < total_out:
                t_name = str(trans_list[si % len(trans_list)])
                used_names.append(t_name)
                nxt = segs[si + 1]
                for ti in range(trans_f):
                    if written >= total_out:
                        break
                    fa = seg[len(seg) - trans_f + ti]
                    fb = nxt[ti]
                    blended = _apply_custom_transition(fa, fb, t_name, (ti + 1) / float(trans_f + 1), written)
                    proc.stdin.write(blended.tobytes())
                    written += 1
    finally:
        _close_ffmpeg_writer(proc, "procedural-transitions")

    return {
        "transition_count": len(used_names),
        "transitions_used": used_names,
        "transition_sec": trans_sec,
    }


# ---------------------------------------------------------------------------
# Skill #37: Word-by-Word Auto Captions
# ---------------------------------------------------------------------------


class _CaptionPhrase(BaseModel):
    start_sec: float = 0.0
    end_sec: float = 1.0
    text: str = ""


class _CaptionTranscript(BaseModel):
    has_speech: bool = False
    phrases: list[_CaptionPhrase] = Field(default_factory=list)


def _try_gemini_caption_transcribe(settings: Settings, ffmpeg_exe: str, video_path: Path, dur: float, work_dir: Path) -> list[_CaptionPhrase]:
    if not settings.has_gemini:
        return []
    mp3 = work_dir / "_cap_audio.mp3"
    proc = subprocess.run(
        [ffmpeg_exe, "-y", "-loglevel", "error", "-i", str(video_path), "-t", f"{min(dur, 30.0):.2f}", "-ac", "1", "-ar", "16000", "-b:a", "48k", str(mp3)],
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0 or not mp3.exists():
        return []
    try:
        client = genai.Client(api_key=settings.gemini_api_key)
        res = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=[
                types.Part.from_bytes(data=mp3.read_bytes(), mime_type="audio/mpeg"),
                f"Listen to this {min(dur, 30.0):.1f}s clip. Set `has_speech=true` ONLY if there are clear spoken words or sung lyrics; otherwise `has_speech=false` and empty `phrases`. Keep phrases short (3-5 words) in Roman letters.",
            ],
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=_CaptionTranscript,
                temperature=0.0,
            ),
        )
        parsed = _CaptionTranscript.model_validate_json(res.text)
        if parsed.has_speech and parsed.phrases:
            return [p for p in parsed.phrases if p.text.strip()]
    except Exception as exc:
        logger.debug("Caption transcription skipped (%s)", exc)
    return []


def _render_caption_pill_rgba(
    chunk_words: list[str],
    active_idx: int,
    font: ImageFont.FreeTypeFont,
    highlight_rgb: tuple[int, int, int],
) -> tuple[np.ndarray, list[int]]:
    """Render a crisp translucent dark-pill caption strictly inside IG bottom safe zone."""
    max_w = INNER_X_MAX - INNER_X_MIN - 48
    dummy = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    text_full = " ".join(chunk_words)
    bb = dummy.textbbox((0, 0), text_full, font=font)
    tw = min(max_w, bb[2] - bb[0])
    th = max(36, bb[3] - bb[1])

    pad_x, pad_y = 28, 18
    pill_w = min(INNER_X_MAX - INNER_X_MIN, tw + pad_x * 2)
    pill_h = th + pad_y * 2
    img = Image.new("RGBA", (pill_w, pill_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle((0, 0, pill_w - 1, pill_h - 1), radius=24, fill=(10, 12, 18, 182))

    # Draw words side-by-side with active word highlight
    space_w = dummy.textbbox((0, 0), " ", font=font)[2]
    total_line_w = sum(dummy.textbbox((0, 0), w, font=font)[2] for w in chunk_words) + space_w * max(0, len(chunk_words) - 1)
    cur_x = max(pad_x // 2, (pill_w - total_line_w) // 2)
    cur_y = max(pad_y // 2, (pill_h - th) // 2 - 4)

    for wi, w in enumerate(chunk_words):
        col = (*highlight_rgb, 255) if wi == active_idx else (255, 255, 255, 245)
        draw.text((cur_x, cur_y), w, font=font, fill=col, stroke_width=3, stroke_fill=(0, 0, 0, 220))
        cur_x += dummy.textbbox((0, 0), w, font=font)[2] + space_w

    x0 = max(INNER_X_MIN, min(INNER_X_MAX - pill_w, (W - pill_w) // 2))
    y0 = max(1180, min(INNER_Y_MAX - pill_h, 1340))
    return np.array(img), [x0, y0, x0 + pill_w, y0 + pill_h]


def run_word_by_word_auto_captions(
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
    src_dur = max(1.0, _probe_duration(ffmpeg_exe, input_video))
    target_dur = max(4.0, min(src_dur, float(plan.target_duration_sec or 8.0)))
    highlight_rgb = _hex_to_rgb_tuple(str(params.get("highlight_color_hex") or "#FFD54F"))
    max_words = max(2, min(6, int(params.get("max_words_per_chunk", 5))))
    try_transcribe = bool(params.get("try_transcribe", True))

    caption_source = "plan_text"
    phrases: list[_CaptionPhrase] = []
    explicit_text = (plan.caption_text or str(params.get("caption_text") or "")).strip()

    if not explicit_text and try_transcribe:
        trans = _try_gemini_caption_transcribe(settings, ffmpeg_exe, input_video, target_dur, work_dir)
        if trans:
            phrases = trans
            caption_source = "gemini_audio_transcribe"

    if not phrases:
        raw_text = explicit_text or "Built for speed. Feel every single beat. Pure adrenaline."
        caption_source = "plan_text" if explicit_text else "instrumental_fallback"
        # Split on sentence punctuation first so pills never cut mid-sentence!
        sentences = [s.strip() for s in re.split(r"(?<=[.!?|])\s+", raw_text) if s.strip()]
        chunks: list[list[str]] = []
        for sent in sentences or [raw_text]:
            sw = sent.split()
            for i in range(0, len(sw), max_words):
                chunks.append(sw[i : i + max_words])
        total_w = max(1, sum(len(c) for c in chunks))
        span = max(1.0, target_dur - 0.6)
        cursor_t = 0.3
        for ch in chunks:
            ch_dur = max(0.45, span * (len(ch) / float(total_w)))
            phrases.append(_CaptionPhrase(start_sec=cursor_t, end_sec=cursor_t + ch_dur, text=" ".join(ch)))
            cursor_t += ch_dur

    # Build word-by-word cue schedule (use MMS-300M when audio contains speech)
    entries: list[tuple[float, float, list[str], int]] = []
    if caption_source == "gemini_audio_transcribe":
        try:
            wav16 = work_dir / "_cap_16k.wav"
            subprocess.run(
                [ffmpeg_exe, "-y", "-loglevel", "error", "-i", str(input_video), "-t", f"{target_dur:.2f}", "-ac", "1", "-ar", "16000", str(wav16)],
                check=True,
            )
            cues = _force_align_words_mms_onnx(wav16, [p.text for p in phrases], settings=settings, duration_sec=target_dur)
            for p, c in zip(phrases, cues):
                dw = p.text.split()[:max_words]
                if not dw:
                    continue
                if len(c.words) == len(dw):
                    for wi, wt in enumerate(c.words):
                        entries.append((float(wt.start_sec), max(float(wt.start_sec) + 0.12, float(wt.end_sec)), dw, wi))
                else:
                    s_t, e_t = float(c.start_sec), max(float(c.start_sec) + 0.3, float(c.end_sec))
                    dt = (e_t - s_t) / len(dw)
                    for wi in range(len(dw)):
                        entries.append((s_t + wi * dt, s_t + (wi + 1) * dt, dw, wi))
        except Exception as exc:
            logger.debug("MMS align skipped for captions (%s)", exc)

    if not entries:
        for p in phrases:
            dw = p.text.split()
            for off in range(0, len(dw), max_words):
                sub = dw[off : off + max_words]
                p_len = max(0.35, (p.end_sec - p.start_sec) * (len(sub) / max(1, len(dw))))
                p_s = p.start_sec + (p.end_sec - p.start_sec) * (off / max(1, len(dw)))
                dt = p_len / len(sub)
                for wi in range(len(sub)):
                    entries.append((p_s + wi * dt, p_s + (wi + 1) * dt, sub, wi))

    font = _load_bold_font(settings, 50)
    rendered_cache: dict[int, tuple[np.ndarray, list[int]]] = {}
    all_bboxes: list[list[int]] = []
    for ei, (_ws, _we, cw, ai) in enumerate(entries):
        ov, bb = _render_caption_pill_rgba(cw, ai, font, highlight_rgb)
        rendered_cache[ei] = (ov, bb)
        all_bboxes.append(bb)

    frames = _load_frames_subset(input_video, max_frames=int(round(target_dur * FPS)))
    total_f = len(frames)
    proc = _open_ffmpeg_writer(ffmpeg_exe, output_video=output_video, audio_source=input_video, duration_sec=total_f / float(FPS))
    assert proc.stdin is not None
    try:
        for fi, fr in enumerate(frames):
            t_s = fi / float(FPS)
            active_ei = -1
            for ei, (ws, we, _cw, _ai) in enumerate(entries):
                if ws <= t_s <= we + 0.08:
                    active_ei = ei
                    break
            if active_ei >= 0:
                ov, bb = rendered_cache[active_ei]
                fr = _composite_rgba(fr, ov, bb[0], bb[1])
            proc.stdin.write(fr.tobytes())
    finally:
        _close_ffmpeg_writer(proc, "word-by-word-auto-captions")

    return {
        "word_count": len(entries),
        "caption_source": caption_source,
        "caption_bboxes": all_bboxes,
    }


# ---------------------------------------------------------------------------
# Skill #126: Final Polish & QC Pass
# ---------------------------------------------------------------------------


def _measure_lufs(ffmpeg_exe: str, video_path: Path) -> float | None:
    proc = subprocess.run(
        [
            ffmpeg_exe,
            "-i",
            str(video_path),
            "-af",
            "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json",
            "-vn",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    m = re.search(r'"input_i"\s*:\s*"([-\d.]+)"', proc.stderr or "")
    if not m:
        return None
    try:
        val = float(m.group(1))
        return round(val, 2) if math.isfinite(val) else None
    except ValueError:
        return None


def _extract_best_cover(video_path: Path, cover_path: Path) -> tuple[bool, float]:
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        return False, 0.0
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    best_frame: np.ndarray | None = None
    best_score = -1.0
    best_luma = 0.0
    try:
        for frac in (0.15, 0.35, 0.55, 0.75):
            idx = max(0, min(max(0, total - 1), int(round(total * frac)))) if total > 0 else 0
            cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
            ok, fr = cap.read()
            if not ok or fr is None:
                continue
            luma = float(np.mean(fr))
            if luma <= 18.0:
                continue
            gray = cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY)
            sharp = float(cv2.Laplacian(gray, cv2.CV_64F).var())
            score = sharp * min(1.5, luma / 80.0)
            if score > best_score:
                best_score = score
                best_luma = luma
                best_frame = fr.copy()
    finally:
        cap.release()
    if best_frame is None:
        return False, 0.0
    cover_path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(cover_path), best_frame)
    return True, round(best_luma, 2)


def run_final_polish_qc_pass(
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
    target_lufs = float(params.get("target_lufs", -14.0))
    tp_db = float(params.get("true_peak_db", -1.5))
    lra = float(params.get("lra", 11.0))
    src_dur = max(1.0, _probe_duration(ffmpeg_exe, input_video))
    out_dur = min(src_dur, float(plan.target_duration_sec or src_dur))

    output_video.parent.mkdir(parents=True, exist_ok=True)
    vf = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS},format=yuv420p"
    af = f"loudnorm=I={target_lufs:.1f}:TP={tp_db:.1f}:LRA={lra:.1f}"
    cmd = [
        ffmpeg_exe,
        "-y",
        "-loglevel",
        "error",
        "-i",
        str(input_video),
        "-t",
        f"{out_dur:.3f}",
        "-vf",
        vf,
        "-af",
        af,
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-crf",
        "21",
        "-maxrate",
        "8M",
        "-bufsize",
        "16M",
        "-profile:v",
        "high",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "160k",
        "-ar",
        "44100",
        "-movflags",
        "+faststart",
        str(output_video),
    ]
    subprocess.run(cmd, check=True)

    measured_lufs = _measure_lufs(ffmpeg_exe, output_video)
    cover_path = output_dir / "cover.png"
    cover_ok, cover_luma = _extract_best_cover(output_video, cover_path)

    qc_data = {
        "target_lufs": target_lufs,
        "integrated_lufs": measured_lufs,
        "cover_path": str(cover_path) if cover_ok else "",
        "cover_luma": cover_luma,
        "resolution": f"{W}x{H}",
        "fps": FPS,
        "duration_sec": round(out_dur, 2),
        "size_mb": round(output_video.stat().st_size / (1024 * 1024), 2),
    }
    (output_dir / "qc_report.json").write_text(json.dumps(qc_data, indent=2), encoding="utf-8")
    return qc_data


SKILL_RUNNERS = {
    "beat-sync-montage": run_beat_sync_montage,
    "masking-feathered-reveals": run_masking_feathered_reveals,
    "text-animation-presets": run_text_animation_presets,
    "speed-ramping-slow-motion": run_speed_ramping_slow_motion,
    "colour-grading-glow-curves": run_colour_grading_glow_curves,
    "procedural-transitions": run_procedural_transitions,
    "word-by-word-auto-captions": run_word_by_word_auto_captions,
    "final-polish-qc-pass": run_final_polish_qc_pass,
}

# Register Phase 2–9 skill runners cleanly without touching any legacy viral_vfx.py code
from insta_agent.editing_skills.phase2_skills import PHASE2_SKILL_RUNNERS  # noqa: E402
from insta_agent.editing_skills.phase3_skills import PHASE3_SKILL_RUNNERS  # noqa: E402
from insta_agent.editing_skills.phase4_skills import PHASE4_SKILL_RUNNERS  # noqa: E402
from insta_agent.editing_skills.phase5_skills import PHASE5_SKILL_RUNNERS  # noqa: E402
from insta_agent.editing_skills.phase6_skills import PHASE6_SKILL_RUNNERS  # noqa: E402
from insta_agent.editing_skills.phase7_skills import PHASE7_SKILL_RUNNERS  # noqa: E402
from insta_agent.editing_skills.phase8_skills import PHASE8_SKILL_RUNNERS  # noqa: E402
from insta_agent.editing_skills.phase9_skills import PHASE9_SKILL_RUNNERS  # noqa: E402

SKILL_RUNNERS.update(PHASE2_SKILL_RUNNERS)
SKILL_RUNNERS.update(PHASE3_SKILL_RUNNERS)
SKILL_RUNNERS.update(PHASE4_SKILL_RUNNERS)
SKILL_RUNNERS.update(PHASE5_SKILL_RUNNERS)
SKILL_RUNNERS.update(PHASE6_SKILL_RUNNERS)
SKILL_RUNNERS.update(PHASE7_SKILL_RUNNERS)
SKILL_RUNNERS.update(PHASE8_SKILL_RUNNERS)
SKILL_RUNNERS.update(PHASE9_SKILL_RUNNERS)

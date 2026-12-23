"""End-to-end FFmpeg/OpenCV/Pillow implementations for the 10 Phase 3 editing skills.

Covers:
- #10  movie-carousel-curved-panels
- #15  chroma-key-green-screen
- #17  reverse-boomerang-utility
- #25  scrolling-strip-calendar-template
- #28  pixel-stretch-effect
- #29  light-simulation-halation-leaks
- #31  focus-blur-bokeh-tilt-shift
- #34  halftone-pop-art-batch
- #39  split-screen-rounded-borders
- #121 impact-shake-trend-rhythm
"""

from __future__ import annotations

import logging
import math
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageDraw

from insta_agent.config import Settings
from insta_agent.editing_skills.planner import EditingSkillPlan
from insta_agent.editing_skills.skills_impl import (
    FPS,
    H,
    INNER_X_MAX,
    INNER_X_MIN,
    W,
    _close_ffmpeg_writer,
    _load_bold_font,
    _load_frames_subset,
    _open_ffmpeg_writer,
    _probe_duration,
    _smoothstep,
)
from insta_agent.pro_effects import detect_audio_beats

logger = logging.getLogger(__name__)


def _rounded_rect_mask(w: int, h: int, radius: int) -> np.ndarray:
    """Return anti-aliased float32 `(h, w, 1)` rounded-rectangle alpha mask."""
    scale = 2
    img = Image.new("L", (w * scale, h * scale), 0)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, w * scale - 1, h * scale - 1), radius=radius * scale, fill=255)
    small = img.resize((w, h), Image.Resampling.LANCZOS)
    return (np.array(small, dtype=np.float32) / 255.0)[:, :, None]


def _cover_crop_resize(fr: np.ndarray, tw: int, th: int) -> np.ndarray:
    ih, iw = fr.shape[:2]
    s = max(tw / float(iw), th / float(ih))
    nw, nh = int(round(iw * s)), int(round(ih * s))
    resized = cv2.resize(fr, (nw, nh), interpolation=cv2.INTER_CUBIC)
    x0 = max(0, (nw - tw) // 2)
    y0 = max(0, (nh - th) // 2)
    return resized[y0 : y0 + th, x0 : x0 + tw]


# ---------------------------------------------------------------------------
# Skill #10: Movie Carousel & Curved Panel Compositions
# ---------------------------------------------------------------------------


def run_movie_carousel_curved_panels(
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
    panel_count = max(3, min(5, int(params.get("panel_count", 3))))
    has_reflection = bool(params.get("has_reflection", True))

    src_frames = _load_frames_subset(input_video, max_frames=min(600, int(round(src_dur * FPS))))
    n_src = len(src_frames)
    total_f = int(round(target_dur * FPS))

    pw, ph = 520, 860
    gap = 42
    # Curved panoramic arc positions (outer panels slightly smaller + tapered)
    y_base = 340
    step_span = max(1, n_src // panel_count)

    # Precompute dark charcoal cinema stage backdrop (luma >= 24)
    stage_bg = np.zeros((H, W, 3), dtype=np.uint8)
    yy = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None]
    glow = np.exp(-((yy - 0.56) ** 2) / 0.08) * 32.0
    stage_bg[:, :, 0] = np.clip(22.0 + glow * 0.9, 0, 255).astype(np.uint8)
    stage_bg[:, :, 1] = np.clip(23.0 + glow * 0.95, 0, 255).astype(np.uint8)
    stage_bg[:, :, 2] = np.clip(26.0 + glow * 1.1, 0, 255).astype(np.uint8)

    # Wave reflection vertical fade ramp
    ref_h = 340
    fade_ramp = np.linspace(0.42, 0.0, ref_h, dtype=np.float32)[:, None, None]
    wave_y = np.arange(ref_h, dtype=np.float32)

    proc = _open_ffmpeg_writer(ffmpeg_exe, output_video=output_video, audio_source=input_video, duration_sec=total_f / float(FPS))
    assert proc.stdin is not None
    try:
        for fi in range(total_f):
            u = fi / float(max(1, total_f - 1))
            pan_x = (u - 0.5) * -280.0
            canvas = stage_bg.copy()
            strip_layer = np.zeros((ph, W, 3), dtype=np.uint8)
            strip_mask = np.zeros((ph, W), dtype=np.uint8)

            total_w = panel_count * pw + (panel_count - 1) * gap
            start_x = (W - total_w) / 2.0 + pan_x

            for pi in range(panel_count):
                src_idx = (pi * step_span + fi) % n_src
                panel = _cover_crop_resize(src_frames[src_idx], pw, ph)
                px = int(round(start_x + pi * (pw + gap)))
                center_d = abs((px + pw / 2.0) - W / 2.0) / float(W)
                scale_p = max(0.84, 1.0 - center_d * 0.22)
                # Subtle cinema-arc curve perspective on outer panels
                sw = int(round(pw * scale_p))
                sh = int(round(ph * scale_p))
                taper = int(round(min(38.0, center_d * 68.0)))
                dst_pts = np.float32([[0, taper], [sw, 0], [sw, sh], [0, sh - taper]]) if (px + pw / 2.0) < W / 2.0 else np.float32([[0, 0], [sw, taper], [sw, sh - taper], [0, sh]])
                src_pts = np.float32([[0, 0], [pw, 0], [pw, ph], [0, ph]])
                M = cv2.getPerspectiveTransform(src_pts, dst_pts)
                warped = cv2.warpPerspective(panel, M, (sw, sh), flags=cv2.INTER_CUBIC, borderValue=(26, 26, 30))
                wmask = cv2.warpPerspective(np.full((ph, pw), 255, dtype=np.uint8), M, (sw, sh))
                # Soft curved border highlight
                cv2.polylines(warped, [dst_pts.astype(np.int32)], True, (220, 210, 195), 3, cv2.LINE_AA)

                dx0 = px + (pw - sw) // 2
                dy0 = (ph - sh) // 2
                fx0, fx1 = max(0, dx0), min(W, dx0 + sw)
                fy0, fy1 = max(0, dy0), min(ph, dy0 + sh)
                if fx1 > fx0 and fy1 > fy0:
                    ox0, oy0 = fx0 - dx0, fy0 - dy0
                    ox1, oy1 = ox0 + (fx1 - fx0), oy0 + (fy1 - fy0)
                    roi_m = wmask[oy0:oy1, ox0:ox1] > 127
                    canvas[y_base + fy0 : y_base + fy1, fx0:fx1][roi_m] = warped[oy0:oy1, ox0:ox1][roi_m]
                    strip_layer[fy0:fy1, fx0:fx1][roi_m] = warped[oy0:oy1, ox0:ox1][roi_m]
                    strip_mask[fy0:fy1, fx0:fx1][roi_m] = 255

            if has_reflection:
                ref_raw = cv2.flip(strip_layer[ph - ref_h :, :], 0)
                ref_m = cv2.flip(strip_mask[ph - ref_h :, :], 0)
                # Gentle horizontal wave ripple
                shifts = (np.sin(wave_y * 0.14 + fi * 0.22) * 7.0).astype(np.float32)
                map_x, map_y = np.meshgrid(np.arange(W, dtype=np.float32), wave_y)
                map_x = np.clip(map_x + shifts[:, None], 0, W - 1)
                rippled = cv2.remap(ref_raw, map_x, map_y, interpolation=cv2.INTER_LINEAR)
                rm = (cv2.remap(ref_m, map_x, map_y, interpolation=cv2.INTER_LINEAR) > 127)[:, :, None]
                ry0 = y_base + ph + 16
                ry1 = min(H, ry0 + ref_h)
                rh_eff = ry1 - ry0
                if rh_eff > 0:
                    a = fade_ramp[:rh_eff] * rm[:rh_eff].astype(np.float32)
                    roi = canvas[ry0:ry1, :].astype(np.float32)
                    canvas[ry0:ry1, :] = np.clip(roi * (1.0 - a) + rippled[:rh_eff].astype(np.float32) * a, 0, 255).astype(np.uint8)

            proc.stdin.write(canvas.tobytes())
    finally:
        _close_ffmpeg_writer(proc, "movie-carousel-curved-panels")

    return {
        "panel_count": panel_count,
        "has_reflection": has_reflection,
    }


# ---------------------------------------------------------------------------
# Skill #15: Chroma Key (Green-Screen Removal + Spill Suppression)
# ---------------------------------------------------------------------------


def _generate_procedural_greenscreen_frame(t_sec: float, frame_idx: int) -> np.ndarray:
    """Create a crisp `#00FF00` green-screen overlay with rising golden amber sparks & HUD ticks."""
    ov = np.zeros((H, W, 3), dtype=np.uint8)
    ov[:, :] = (0, 255, 0)  # pure BGR green screen

    rng = np.random.default_rng(123)
    # 26 rising amber/gold spark streaks drifting smoothly upward
    for i in range(26):
        bx = float(rng.integers(90, W - 90))
        spd = float(rng.uniform(220.0, 480.0))
        phase = float(rng.uniform(0.0, H))
        rad = int(rng.integers(5, 13))
        y = int((H - ((t_sec * spd + phase) % H)))
        x = int(bx + math.sin(t_sec * 2.5 + i) * 32.0)
        col = (60, 200, 255) if i % 2 == 0 else (180, 240, 255)
        cv2.circle(ov, (x, y), rad, col, -1, cv2.LINE_AA)
        cv2.line(ov, (x, y), (x, min(H - 1, y + rad * 4)), (30, 155, 255), max(2, rad // 2), cv2.LINE_AA)

    # Crisp corner cinema brackets (warm white/gold)
    bcol = (240, 232, 210)
    m, bl, th = 72, 64, 5
    for cx, sx in ((m, 1), (W - m, -1)):
        for cy, sy in ((m, 1), (H - m, -1)):
            cv2.line(ov, (cx, cy), (cx + sx * bl, cy), bcol, th, cv2.LINE_AA)
            cv2.line(ov, (cx, cy), (cx, cy + sy * bl), bcol, th, cv2.LINE_AA)
    return ov


def run_chroma_key_green_screen(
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
    h_min = int(params.get("hue_min", 35))
    h_max = int(params.get("hue_max", 85))
    ov_path_raw = str(params.get("overlay_path") or "").strip()
    ext_img: np.ndarray | None = None
    if ov_path_raw and Path(ov_path_raw).exists():
        loaded = cv2.imread(ov_path_raw, cv2.IMREAD_COLOR)
        if loaded is not None:
            ext_img = _cover_crop_resize(loaded, W, H)

    frames = _load_frames_subset(input_video, max_frames=int(round(target_dur * FPS)))
    total_f = len(frames)
    keyed_pcts: list[float] = []

    proc = _open_ffmpeg_writer(ffmpeg_exe, output_video=output_video, audio_source=input_video, duration_sec=total_f / float(FPS))
    assert proc.stdin is not None
    try:
        for fi, fr in enumerate(frames):
            t_s = fi / float(FPS)
            ov = ext_img if ext_img is not None else _generate_procedural_greenscreen_frame(t_s, fi)
            hsv = cv2.cvtColor(ov, cv2.COLOR_BGR2HSV)
            green_mask = (hsv[:, :, 0] >= h_min) & (hsv[:, :, 0] <= h_max) & (hsv[:, :, 1] > 70) & (hsv[:, :, 2] > 60)
            fg_alpha = (~green_mask).astype(np.float32)
            # Feather key edge softly for seamless composite
            fg_alpha = cv2.GaussianBlur(fg_alpha, (5, 5), sigmaX=1.2)
            # Spill suppression on green channel along edges
            ov_clean = ov.copy()
            rb_avg = (ov_clean[:, :, 0].astype(np.int16) + ov_clean[:, :, 2].astype(np.int16)) // 2
            ov_clean[:, :, 1] = np.minimum(ov_clean[:, :, 1], rb_avg.astype(np.uint8))

            a = fg_alpha[:, :, None]
            out = np.clip(fr.astype(np.float32) * (1.0 - a) + ov_clean.astype(np.float32) * a, 0, 255).astype(np.uint8)
            if fi % 20 == 0:
                keyed_pcts.append(float(np.mean(green_mask)) * 100.0)
            proc.stdin.write(out.tobytes())
    finally:
        _close_ffmpeg_writer(proc, "chroma-key-green-screen")

    return {
        "keyed_pixels_pct": round(float(np.mean(keyed_pcts)) if keyed_pcts else 0.0, 2),
        "spill_cleaned": True,
        "overlay_source": "external" if ext_img is not None else "procedural_amber_sparks",
    }


# ---------------------------------------------------------------------------
# Skill #17: Reverse & Boomerang Utilities
# ---------------------------------------------------------------------------


def run_reverse_boomerang_utility(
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
    mode = str(params.get("mode") or "boomerang").lower()
    total_target = int(round(target_dur * FPS))

    src_frames = _load_frames_subset(input_video, max_frames=total_target)
    if mode == "reverse":
        seq = list(reversed(src_frames))
        rev_count = len(seq)
    else:
        half = max(30, min(len(src_frames), total_target // 2 + 1))
        fwd = src_frames[:half]
        rev = list(reversed(fwd[1:-1])) if len(fwd) > 2 else list(reversed(fwd))
        cycle = fwd + rev
        seq = [cycle[i % len(cycle)] for i in range(total_target)]
        rev_count = sum(1 for i in range(total_target) if (i % len(cycle)) >= len(fwd))

    proc = _open_ffmpeg_writer(ffmpeg_exe, output_video=output_video, audio_source=input_video, duration_sec=len(seq) / float(FPS))
    assert proc.stdin is not None
    try:
        for fr in seq:
            proc.stdin.write(fr.tobytes())
    finally:
        _close_ffmpeg_writer(proc, "reverse-boomerang-utility")

    return {
        "mode": mode,
        "reversed_frames": rev_count,
    }


# ---------------------------------------------------------------------------
# Skill #25: Scrolling-Strip & Calendar-Intro Templates
# ---------------------------------------------------------------------------


def run_scrolling_strip_calendar_template(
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
    mode = str(params.get("template_mode") or "scrolling_strip").lower()
    strip_panels = max(3, min(6, int(params.get("strip_panels", 4))))

    src_frames = _load_frames_subset(input_video, max_frames=min(600, int(round(src_dur * FPS))))
    n_src = len(src_frames)
    total_f = int(round(target_dur * FPS))

    proc = _open_ffmpeg_writer(ffmpeg_exe, output_video=output_video, audio_source=input_video, duration_sec=total_f / float(FPS))
    assert proc.stdin is not None
    try:
        if mode == "calendar_intro":
            months = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
            font_m = _load_bold_font(settings, 118)
            font_hi = _load_bold_font(settings, 152)
            for fi, fr in enumerate(src_frames[:total_f]):
                u = fi / float(max(1, total_f - 1))
                small = cv2.resize(fr, (W // 6, H // 6))
                bg = cv2.resize(cv2.GaussianBlur(small, (0, 0), 6.0), (W, H))
                bg = np.clip(bg.astype(np.float32) * 0.40 + 18.0, 0, 255).astype(np.uint8)
                ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                d = ImageDraw.Draw(ov)
                scroll_y = int(round(1350 - u * 1650))
                for mi, mtxt in enumerate(months):
                    my = scroll_y + mi * 175
                    is_cur = (mi == 11)
                    fnt = font_hi if is_cur else font_m
                    col = (255, 213, 79, 255) if is_cur else (235, 235, 240, 145)
                    tw = int(d.textlength(mtxt, font=fnt))
                    d.text(((W - tw) // 2, my), mtxt, font=fnt, fill=col, stroke_width=3, stroke_fill=(0, 0, 0, 180))
                arr = np.array(ov)
                a = arr[:, :, 3:4].astype(np.float32) / 255.0
                rgb = arr[:, :, [2, 1, 0]].astype(np.float32)
                out = np.clip(bg.astype(np.float32) * (1.0 - a) + rgb * a, 0, 255).astype(np.uint8)
                proc.stdin.write(out.tobytes())
        else:  # scrolling_strip (filmstrip horizontal band)
            pw, ph = 640, 1140
            div_w = 24
            band_w = strip_panels * (pw + div_w)
            y0 = (H - ph) // 2
            step_span = max(1, n_src // strip_panels)
            flash_beats = {int(round(total_f * f)) for f in (0.25, 0.50, 0.75)}
            for fi in range(total_f):
                u = fi / float(max(1, total_f - 1))
                bg_src = src_frames[fi % n_src]
                small = cv2.resize(bg_src, (W // 6, H // 6))
                bg = cv2.resize(cv2.GaussianBlur(small, (0, 0), 7.0), (W, H))
                bg = np.clip(bg.astype(np.float32) * 0.34 + 18.0, 0, 255).astype(np.uint8)
                # Film borders top/bottom
                cv2.rectangle(bg, (0, y0 - 26), (W, y0), (240, 240, 240), -1)
                cv2.rectangle(bg, (0, y0 + ph), (W, y0 + ph + 26), (240, 240, 240), -1)
                for sx in range(28, W, 86):
                    cv2.rectangle(bg, (sx, y0 - 20), (sx + 38, y0 - 6), (24, 24, 28), -1)
                    cv2.rectangle(bg, (sx, y0 + ph + 6), (sx + 38, y0 + ph + 20), (24, 24, 28), -1)

                scroll_x = int(round(u * (band_w - W)))
                for x_cursor_idx in range(strip_panels + 1):
                    px_start = x_cursor_idx * (pw + div_w) - scroll_x
                    if px_start > W or px_start + pw + div_w < 0:
                        continue
                    pi = x_cursor_idx % strip_panels
                    pfr = _cover_crop_resize(src_frames[(pi * step_span + fi) % n_src], pw, ph)
                    dx0, dx1 = max(0, px_start), min(W, px_start + pw)
                    if dx1 > dx0:
                        bg[y0 : y0 + ph, dx0:dx1] = pfr[:, dx0 - px_start : dx1 - px_start]
                    gx0, gx1 = max(0, px_start + pw), min(W, px_start + pw + div_w)
                    if gx1 > gx0:
                        bg[y0 : y0 + ph, gx0:gx1] = (242, 242, 242)

                # Brief crisp white-flash beat hits on panel swaps
                if any(0 <= fi - fb <= 2 for fb in flash_beats):
                    bg = cv2.addWeighted(bg, 0.58, np.full_like(bg, 255), 0.42, 0.0)
                proc.stdin.write(bg.tobytes())
    finally:
        _close_ffmpeg_writer(proc, "scrolling-strip-calendar-template")

    return {
        "template_mode": mode,
        "strip_panels": strip_panels,
    }


# ---------------------------------------------------------------------------
# Skill #28: Pixel-Stretch Effect
# ---------------------------------------------------------------------------


def run_pixel_stretch_effect(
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
    strip_pct = max(0.5, min(6.0, float(params.get("strip_width_pct", 2.0))))
    strip_w = max(4, int(round(W * (strip_pct / 100.0))))

    card_w = int(round(W * 0.74))
    card_h = int(round(H * 0.72))
    cx0 = (W - card_w) // 2
    cy0 = (H - card_h) // 2
    card_mask = _rounded_rect_mask(card_w, card_h, 30)

    frames = _load_frames_subset(input_video, max_frames=int(round(target_dur * FPS)))
    total_f = len(frames)
    deltas: list[float] = []

    proc = _open_ffmpeg_writer(ffmpeg_exe, output_video=output_video, audio_source=input_video, duration_sec=total_f / float(FPS))
    assert proc.stdin is not None
    try:
        for fi, fr in enumerate(frames):
            u = fi / float(max(1, total_f - 1))
            # Sweep sliver smoothly across the middle third of the car
            col_center = int(round(W * (0.34 + 0.32 * (0.5 + 0.5 * math.sin(u * math.pi * 2.0)))))
            sx0 = max(0, min(W - strip_w, col_center - strip_w // 2))
            sliver = fr[:, sx0 : sx0 + strip_w]
            stretched = cv2.resize(sliver, (W, H), interpolation=cv2.INTER_LINEAR)
            stretched = cv2.GaussianBlur(stretched, (15, 3), sigmaX=4.0, sigmaY=0.5)
            # Soft shadow under floating hero card
            sh_x0, sh_y0 = max(0, cx0 - 18), max(0, cy0 + 14)
            sh_x1, sh_y1 = min(W, cx0 + card_w + 18), min(H, cy0 + card_h + 24)
            stretched[sh_y0:sh_y1, sh_x0:sh_x1] = (stretched[sh_y0:sh_y1, sh_x0:sh_x1].astype(np.float32) * 0.45).astype(np.uint8)

            hero = _cover_crop_resize(fr, card_w, card_h)
            roi = stretched[cy0 : cy0 + card_h, cx0 : cx0 + card_w].astype(np.float32)
            stretched[cy0 : cy0 + card_h, cx0 : cx0 + card_w] = np.clip(
                roi * (1.0 - card_mask) + hero.astype(np.float32) * card_mask, 0, 255
            ).astype(np.uint8)
            if fi % 15 == 0:
                deltas.append(float(np.mean(np.abs(stretched.astype(np.float32) - fr.astype(np.float32)))))
            proc.stdin.write(stretched.tobytes())
    finally:
        _close_ffmpeg_writer(proc, "pixel-stretch-effect")

    return {
        "strip_width_pct": strip_pct,
        "mean_rgb_delta": round(float(np.mean(deltas)) if deltas else 0.0, 2),
    }


# ---------------------------------------------------------------------------
# Skill #29: Light Simulation — Film Halation, Light Leaks & Grain
# ---------------------------------------------------------------------------


def run_light_simulation_halation_leaks(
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
    hal_str = max(0.15, min(1.0, float(params.get("halation_strength", 0.55))))
    leak_str = max(0.08, min(0.75, float(params.get("leak_strength", 0.34))))
    grain_pct = max(1.0, min(12.0, float(params.get("grain_pct", 4.5))))
    grain_std = (grain_pct / 100.0) * 1.1

    # Precompute quarter-res grid for silky fast moving light leaks
    qw, qh = W // 4, H // 4
    yy, xx = np.mgrid[0:qh, 0:qw].astype(np.float32)
    xn = xx / float(qw)
    yn = yy / float(qh)

    rng = np.random.default_rng(99)
    frames = _load_frames_subset(input_video, max_frames=int(round(target_dur * FPS)))
    total_f = len(frames)
    deltas: list[float] = []

    proc = _open_ffmpeg_writer(ffmpeg_exe, output_video=output_video, audio_source=input_video, duration_sec=total_f / float(FPS))
    assert proc.stdin is not None
    try:
        for fi, fr in enumerate(frames):
            t_s = fi / float(FPS)
            f = fr.astype(np.float32) / 255.0
            # 1. Quarter-res highlight halation (orange-red tint, tight + wide blur)
            fq = cv2.resize(f, (qw, qh), interpolation=cv2.INTER_AREA)
            luma_q = 0.114 * fq[:, :, 0] + 0.587 * fq[:, :, 1] + 0.299 * fq[:, :, 2]
            hi_q = np.clip((luma_q - 0.65) / 0.35, 0.0, 1.0)
            b_tight = cv2.GaussianBlur(hi_q, (0, 0), 3.0)
            b_wide = cv2.GaussianBlur(hi_q, (0, 0), 11.0)
            hal_q = np.clip(b_tight * 0.55 + b_wide * 0.70, 0.0, 1.0)
            hal_bgr_q = np.zeros_like(fq)
            hal_bgr_q[:, :, 2] = hal_q * 1.00 * hal_str  # R
            hal_bgr_q[:, :, 1] = hal_q * 0.36 * hal_str  # G
            hal_bgr_q[:, :, 0] = hal_q * 0.08 * hal_str  # B

            # 2. Moving warm amber/crimson edge light leak
            lx = 0.18 + 0.64 * (0.5 + 0.5 * math.sin(t_s * 0.85))
            ly = 0.22 + 0.50 * (0.5 + 0.5 * math.cos(t_s * 0.55))
            d2 = (xn - lx) ** 2 + ((yn - ly) * 0.8) ** 2
            lk = np.exp(-d2 / 0.16) * leak_str
            leak_bgr_q = np.zeros_like(fq)
            leak_bgr_q[:, :, 2] = lk * 1.00
            leak_bgr_q[:, :, 1] = lk * 0.44
            leak_bgr_q[:, :, 0] = lk * 0.12

            glow_full = cv2.resize(np.clip(hal_bgr_q + leak_bgr_q, 0.0, 1.0), (W, H), interpolation=cv2.INTER_LINEAR)
            f = 1.0 - (1.0 - f) * (1.0 - glow_full)

            # 3. Fine monochrome 35mm film grain (zero colour noise)
            grain = rng.normal(0.0, grain_std, (H // 2, W // 2)).astype(np.float32)
            grain_full = cv2.resize(grain, (W, H), interpolation=cv2.INTER_LINEAR)[:, :, None]
            f = np.clip(f + grain_full, 0.0, 1.0)

            out = (f * 255.0).astype(np.uint8)
            if fi % 15 == 0:
                deltas.append(float(np.mean(np.abs(out.astype(np.float32) - fr.astype(np.float32)))))
            proc.stdin.write(out.tobytes())
    finally:
        _close_ffmpeg_writer(proc, "light-simulation-halation-leaks")

    return {
        "halation_applied": True,
        "grain_pct": grain_pct,
        "mean_rgb_delta": round(float(np.mean(deltas)) if deltas else 0.0, 2),
    }


# ---------------------------------------------------------------------------
# Skill #31: Focus Blur, Bokeh & Tilt-Shift
# ---------------------------------------------------------------------------


def _disc_kernel(radius: int) -> np.ndarray:
    r = max(1, int(radius))
    yy, xx = np.ogrid[-r : r + 1, -r : r + 1]
    k = ((xx * xx + yy * yy) <= r * r).astype(np.float32)
    return k / max(1.0, float(np.sum(k)))


def run_focus_blur_bokeh_tilt_shift(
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
    pull_sec = max(1.0, min(2.8, float(params.get("focus_pull_sec", 1.8))))
    band_pct = max(15.0, min(55.0, float(params.get("band_height_pct", 28.0))))
    feather = max(40, int(params.get("feather", 88)))

    # Precompute vertical tilt-shift blur mask (0 = sharp center car band, 1 = blurred top/bottom)
    yy = np.arange(H, dtype=np.float32)
    center_y = H * 0.56
    half_band = H * (band_pct / 200.0)
    dist = np.maximum(0.0, np.abs(yy - center_y) - half_band)
    blur_mask_1d = np.clip(dist / max(20.0, float(feather) * 2.2), 0.0, 1.0)
    blur_mask = blur_mask_1d[:, None, None]

    frames = _load_frames_subset(input_video, max_frames=int(round(target_dur * FPS)))
    total_f = len(frames)
    pull_frames = int(round(pull_sec * FPS))

    proc = _open_ffmpeg_writer(ffmpeg_exe, output_video=output_video, audio_source=input_video, duration_sec=total_f / float(FPS))
    assert proc.stdin is not None
    try:
        for fi, fr in enumerate(frames):
            if fi < pull_frames:
                # Dreamy circular-disc bokeh focus-pull (quarter-res convolution for speed + silky circles)
                p = 1.0 - _smoothstep(fi / float(max(1, pull_frames - 1)))
                rad = max(1, int(round(12.0 * p)))
                if rad >= 2:
                    fq = cv2.resize(fr, (W // 2, H // 2), interpolation=cv2.INTER_AREA)
                    bokeh_q = cv2.filter2D(fq, -1, _disc_kernel(rad))
                    out = cv2.resize(bokeh_q, (W, H), interpolation=cv2.INTER_LINEAR)
                else:
                    out = fr
            else:
                # Tilt-shift band with subtle chromatic fringe inside blurred edges
                blurred = cv2.GaussianBlur(fr, (0, 0), sigmaX=12.0, sigmaY=12.0)
                b, g, r = cv2.split(blurred)
                r_s = np.roll(r, 5, axis=1)
                b_s = np.roll(b, -5, axis=1)
                blurred_ca = cv2.merge([b_s, g, r_s]).astype(np.float32)
                out = np.clip(fr.astype(np.float32) * (1.0 - blur_mask) + blurred_ca * blur_mask, 0, 255).astype(np.uint8)
            proc.stdin.write(out.tobytes())
    finally:
        _close_ffmpeg_writer(proc, "focus-blur-bokeh-tilt-shift")

    return {
        "focus_pull_frames": pull_frames,
        "feather": feather,
        "band_height_pct": band_pct,
    }


# ---------------------------------------------------------------------------
# Skill #34: Halftone Pop-Art & Batch Frame Processing
# ---------------------------------------------------------------------------


def run_halftone_pop_art_batch(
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
    dot_cell = max(4, min(14, int(params.get("dot_cell_px", 8))))
    eff_fps = max(6, min(15, int(params.get("effective_fps", 10))))
    colour_blend = max(0.15, min(0.55, float(params.get("colour_blend", 0.35))))
    hold_n = max(2, int(round(FPS / float(eff_fps))))

    # Precompute vectorized diagonal halftone dot-screen distance field
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    ca, sa = math.cos(math.radians(30.0)), math.sin(math.radians(30.0))
    xr = (xx * ca - yy * sa) % dot_cell - (dot_cell / 2.0)
    yr = (xx * sa + yy * ca) % dot_cell - (dot_cell / 2.0)
    dist_norm = np.sqrt(xr * xr + yr * yr) / (dot_cell * 0.62)

    frames = _load_frames_subset(input_video, max_frames=int(round(target_dur * FPS)))
    total_f = len(frames)
    deltas: list[float] = []
    # Cream paper & deep crimson/charcoal comic duotone palette (BGR)
    ink_bgr = np.array([28.0, 22.0, 24.0], dtype=np.float32)
    cream_bgr = np.array([228.0, 242.0, 248.0], dtype=np.float32)

    proc = _open_ffmpeg_writer(ffmpeg_exe, output_video=output_video, audio_source=input_video, duration_sec=total_f / float(FPS))
    assert proc.stdin is not None
    cached_pop: np.ndarray | None = None
    try:
        for fi, fr in enumerate(frames):
            if fi % hold_n == 0 or cached_pop is None:
                gray = cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0
                # Boost contrast for punchy print dots
                gray_c = np.clip((gray - 0.5) * 1.45 + 0.5, 0.0, 1.0)
                dot_r = np.sqrt(np.clip(1.0 - gray_c, 0.0, 1.0))
                is_ink = (dist_norm < dot_r).astype(np.float32)[:, :, None]
                duotone = cream_bgr * (1.0 - is_ink) + ink_bgr * is_ink
                # Retain crisp comic colour detail from original car
                cached_pop = np.clip(
                    duotone * (1.0 - colour_blend) + fr.astype(np.float32) * colour_blend, 0, 255
                ).astype(np.uint8)
            if fi % 15 == 0:
                deltas.append(float(np.mean(np.abs(cached_pop.astype(np.float32) - fr.astype(np.float32)))))
            proc.stdin.write(cached_pop.tobytes())
    finally:
        _close_ffmpeg_writer(proc, "halftone-pop-art-batch")

    return {
        "dot_cell_px": dot_cell,
        "effective_fps": eff_fps,
        "mean_rgb_delta": round(float(np.mean(deltas)) if deltas else 0.0, 2),
    }


# ---------------------------------------------------------------------------
# Skill #39: Split-Screen & Rounded-Border Layouts
# ---------------------------------------------------------------------------


def run_split_screen_rounded_borders(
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
    panel_count = 2 if int(params.get("panel_count", 3)) == 2 else 3
    radius = max(12, min(64, int(params.get("corner_radius_px", 34))))
    gutter = max(10, min(32, int(params.get("gutter_px", 18))))

    src_frames = _load_frames_subset(input_video, max_frames=min(600, int(round(src_dur * FPS))))
    n_src = len(src_frames)
    total_f = int(round(target_dur * FPS))
    step_span = max(1, n_src // panel_count)

    # Dark charcoal film background
    bg_color = np.array([20, 21, 26], dtype=np.uint8)

    if panel_count == 2:
        ph = (H - gutter * 3) // 2
        pw = W - gutter * 2
        rects = [(gutter, gutter, pw, ph), (gutter, gutter * 2 + ph, pw, ph)]
    else:
        top_h = int(round((H - gutter * 3) * 0.56))
        bot_h = H - gutter * 3 - top_h
        bot_w = (W - gutter * 3) // 2
        rects = [
            (gutter, gutter, W - gutter * 2, top_h),
            (gutter, gutter * 2 + top_h, bot_w, bot_h),
            (gutter * 2 + bot_w, gutter * 2 + top_h, bot_w, bot_h),
        ]
    masks = [_rounded_rect_mask(rw, rh, radius) for (_rx, _ry, rw, rh) in rects]

    proc = _open_ffmpeg_writer(ffmpeg_exe, output_video=output_video, audio_source=input_video, duration_sec=total_f / float(FPS))
    assert proc.stdin is not None
    try:
        for fi in range(total_f):
            canvas = np.empty((H, W, 3), dtype=np.uint8)
            canvas[:, :] = bg_color
            for pi, (rx, ry, rw, rh) in enumerate(rects):
                fr = src_frames[(pi * step_span + fi) % n_src]
                # Subtle breathing crop zoom per panel
                z = 1.0 + 0.04 * (0.5 + 0.5 * math.sin(fi * 0.05 + pi * 1.4))
                crop = _cover_crop_resize(fr, rw, rh)
                if z > 1.005:
                    mat = cv2.getRotationMatrix2D((rw / 2.0, rh / 2.0), 0.0, z)
                    crop = cv2.warpAffine(crop, mat, (rw, rh), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT_101)
                m = masks[pi]
                roi = canvas[ry : ry + rh, rx : rx + rw].astype(np.float32)
                canvas[ry : ry + rh, rx : rx + rw] = np.clip(roi * (1.0 - m) + crop.astype(np.float32) * m, 0, 255).astype(np.uint8)
            proc.stdin.write(canvas.tobytes())
    finally:
        _close_ffmpeg_writer(proc, "split-screen-rounded-borders")

    return {
        "panel_count": panel_count,
        "corner_radius_px": radius,
        "gutter_px": gutter,
    }


# ---------------------------------------------------------------------------
# Skill #121: Impact Shake & Trend-Rhythm Editing
# ---------------------------------------------------------------------------


def run_impact_shake_trend_rhythm(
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
    pre_scale = max(1.06, float(params.get("pre_scale", 1.07)))
    punch_scale = max(pre_scale + 0.04, float(params.get("punch_scale", 1.13)))
    shake_px = max(6.0, min(18.0, float(params.get("shake_px", 10.0))))

    beats = detect_audio_beats(input_video, ffmpeg_exe, duration_sec=target_dur, min_gap_sec=0.45)
    if len(beats) < 5:
        beats = [round(t, 3) for t in np.arange(0.35, target_dur - 0.3, 0.55)]
    beat_frames = [int(round(b * FPS)) for b in beats]

    frames = _load_frames_subset(input_video, max_frames=int(round(target_dur * FPS)))
    total_f = len(frames)
    proc = _open_ffmpeg_writer(ffmpeg_exe, output_video=output_video, audio_source=input_video, duration_sec=total_f / float(FPS))
    assert proc.stdin is not None
    prev_out: np.ndarray | None = None
    try:
        for fi, fr in enumerate(frames):
            tx, ty, sc = 0.0, 0.0, pre_scale
            on_hit = False
            for bi, bf in enumerate(beat_frames):
                dt = fi - bf
                if 0 <= dt <= 4:
                    decay = (1.0 - dt / 5.0) ** 2
                    dir_x = 1.0 if bi % 2 == 0 else -1.0
                    dir_y = 1.0 if (bi // 2) % 2 == 0 else -1.0
                    tx = dir_x * shake_px * decay
                    ty = dir_y * (shake_px * 0.72) * decay
                    sc = pre_scale + (punch_scale - pre_scale) * decay
                    on_hit = True
                    break
            mat = cv2.getRotationMatrix2D((W / 2.0, H / 2.0), 0.0, sc)
            mat[0, 2] += tx
            mat[1, 2] += ty
            out = cv2.warpAffine(fr, mat, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT_101)
            if on_hit and prev_out is not None:
                out = cv2.addWeighted(out, 0.78, prev_out, 0.22, 0.0)
            prev_out = out
            proc.stdin.write(out.tobytes())
    finally:
        _close_ffmpeg_writer(proc, "impact-shake-trend-rhythm")

    return {
        "shake_hits": len(beat_frames),
        "pre_scale": pre_scale,
        "punch_scale": punch_scale,
    }


PHASE3_SKILL_RUNNERS = {
    "movie-carousel-curved-panels": run_movie_carousel_curved_panels,
    "chroma-key-green-screen": run_chroma_key_green_screen,
    "reverse-boomerang-utility": run_reverse_boomerang_utility,
    "scrolling-strip-calendar-template": run_scrolling_strip_calendar_template,
    "pixel-stretch-effect": run_pixel_stretch_effect,
    "light-simulation-halation-leaks": run_light_simulation_halation_leaks,
    "focus-blur-bokeh-tilt-shift": run_focus_blur_bokeh_tilt_shift,
    "halftone-pop-art-batch": run_halftone_pop_art_batch,
    "split-screen-rounded-borders": run_split_screen_rounded_borders,
    "impact-shake-trend-rhythm": run_impact_shake_trend_rhythm,
}

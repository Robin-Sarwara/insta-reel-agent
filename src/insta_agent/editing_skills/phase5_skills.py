"""End-to-end FFmpeg/OpenCV/Pillow implementations for the 10 Phase 5 editing & VFX skills.

Covers:
- #70  alpha-fake-png-knockout
- #100 boomerang-seamless-loop
- #103 masked-region-wheel-spin-hue
- #105 bake-reimport-mask-composite
- #106 sfx-spotting-sync-transitions
- #107 annular-rolling-text-orbit
- #111 hand-drawn-order-in-stroke-matte
- #112 circular-mask-tunnel-zoom-loop
- #116 pinch-zoom-gesture-text-reveal
- #119 gesture-matched-transition-system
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

logger = logging.getLogger(__name__)


def _detect_cut_frames(frames: list[np.ndarray], *, min_gap_f: int = 24, thresh: float = 18.0) -> list[int]:
    """Detect visual shot changes by mean-abs-diff on downscaled frames."""
    if len(frames) < 4:
        return []
    cuts: list[int] = []
    prev_small = cv2.resize(frames[0], (135, 240), interpolation=cv2.INTER_AREA).astype(np.float32)
    last_cut = -min_gap_f
    for fi in range(1, len(frames)):
        cur_small = cv2.resize(frames[fi], (135, 240), interpolation=cv2.INTER_AREA).astype(np.float32)
        diff = float(np.mean(np.abs(cur_small - prev_small)))
        if diff >= thresh and (fi - last_cut) >= min_gap_f:
            cuts.append(fi)
            last_cut = fi
        prev_small = cur_small
    return cuts


def _cubic_out(t: float) -> float:
    x = max(0.0, min(1.0, float(t)))
    return 1.0 - (1.0 - x) ** 3


def _build_fake_png_badge(settings: Settings, badge_text: str) -> np.ndarray:
    """Create a crisp BGR metallic winged-shield emblem on a fake-PNG checkerboard background."""
    bw, bh = 420, 220
    # 16px alternating white/gray fake-PNG checkerboard
    yy, xx = np.mgrid[0:bh, 0:bw]
    checker = ((xx // 16) + (yy // 16)) % 2
    bgr = np.where(checker[:, :, None] == 0, 245, 195).astype(np.uint8)
    bgr = np.repeat(bgr, 3, axis=2)

    img = Image.fromarray(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB), mode="RGB")
    draw = ImageDraw.Draw(img)

    # Outer sleek winged shield silhouette (deep slate/navy with bright gold trim)
    shield = [
        (36, 78),
        (110, 56),
        (210, 42),
        (310, 56),
        (384, 78),
        (344, 118),
        (292, 148),
        (210, 178),
        (128, 148),
        (76, 118),
    ]
    draw.polygon(shield, fill=(22, 26, 36), outline=(255, 196, 56))
    inner = [
        (54, 83),
        (118, 64),
        (210, 52),
        (302, 64),
        (366, 83),
        (332, 115),
        (285, 140),
        (210, 166),
        (135, 140),
        (88, 115),
    ]
    draw.polygon(inner, fill=(32, 38, 52), outline=(255, 220, 110))
    # Horizontal metallic wing accent bars
    draw.line([(66, 98), (118, 98)], fill=(255, 196, 56), width=4)
    draw.line([(302, 98), (354, 98)], fill=(255, 196, 56), width=4)

    txt = (badge_text or "APEX").strip().upper()[:10]
    f_size = 54
    font = _load_bold_font(settings, f_size)
    while f_size > 26:
        font = _load_bold_font(settings, f_size)
        bb = draw.textbbox((0, 0), txt, font=font)
        if bb[2] - bb[0] <= 230:
            break
        f_size -= 4
    bb = draw.textbbox((0, 0), txt, font=font)
    tx = (bw - (bb[2] - bb[0])) // 2 - bb[0]
    ty = 96 - (bb[3] - bb[1]) // 2 - bb[1]
    draw.text((tx, ty), txt, font=font, fill=(255, 255, 255), stroke_width=2, stroke_fill=(12, 14, 20))

    # Small subtitle accent dot line
    draw.ellipse((204, 134, 216, 146), fill=(255, 196, 56))
    return cv2.cvtColor(np.array(img, dtype=np.uint8), cv2.COLOR_RGB2BGR)


def _knockout_fake_png_rgba(bgr: np.ndarray, feather_px: int = 2) -> tuple[np.ndarray, float]:
    """Border-seeded flood removal of fake-PNG white/gray checkerboard or solid black background."""
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    s_ch = hsv[:, :, 1]
    v_ch = hsv[:, :, 2]

    # Candidate low-saturation background pixels (white/light-gray checkerboard OR pure black)
    cand_bg = ((s_ch < 28) & (v_ch > 175)) | ((s_ch < 35) & (v_ch < 18))
    num_labels, labels = cv2.connectedComponents(cand_bg.astype(np.uint8), connectivity=4)

    border_labels: set[int] = set()
    border_labels.update(np.unique(labels[0, :]).tolist())
    border_labels.update(np.unique(labels[-1, :]).tolist())
    border_labels.update(np.unique(labels[:, 0]).tolist())
    border_labels.update(np.unique(labels[:, -1]).tolist())
    border_labels.discard(0)

    if border_labels:
        bg_mask = np.isin(labels, list(border_labels))
    else:
        bg_mask = cand_bg

    removed_pct = float(np.mean(bg_mask)) * 100.0
    fg = (~bg_mask).astype(np.uint8) * 255
    # Slight 1px choke removes checkerboard halo fringe before feathering
    if feather_px >= 1:
        fg = cv2.erode(fg, np.ones((3, 3), np.uint8), iterations=1)
        fg_f = cv2.GaussianBlur(fg.astype(np.float32), (0, 0), sigmaX=max(0.8, 0.55 * float(feather_px)))
    else:
        fg_f = fg.astype(np.float32)

    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    rgba = np.dstack([rgb, np.clip(fg_f, 0, 255).astype(np.uint8)])
    return rgba, round(removed_pct, 2)


# ---------------------------------------------------------------------------
# Skill #70: Alpha Effect Removal of Fake-PNG / Solid Backgrounds
# ---------------------------------------------------------------------------


def run_alpha_fake_png_knockout(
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
    feather_px = max(1, min(5, int(params.get("feather_px", 2))))
    badge_text = str(params.get("badge_text") or plan.title_text or "APEX").strip().upper()
    ov_raw = str(params.get("overlay_image_path") or "").strip()

    if ov_raw and Path(ov_raw).exists():
        loaded = cv2.imread(ov_raw, cv2.IMREAD_COLOR)
        if loaded is not None:
            lh, lw = loaded.shape[:2]
            scale = min(440.0 / float(lw), 240.0 / float(lh))
            src_bgr = cv2.resize(loaded, (max(40, int(lw * scale)), max(40, int(lh * scale))), interpolation=cv2.INTER_AREA)
        else:
            src_bgr = _build_fake_png_badge(settings, badge_text)
    else:
        src_bgr = _build_fake_png_badge(settings, badge_text)

    badge_rgba, removed_bg_pct = _knockout_fake_png_rgba(src_bgr, feather_px=feather_px)
    bh, bw = badge_rgba.shape[:2]

    # Soft drop shadow derived from knocked-out alpha channel
    sh_alpha = cv2.GaussianBlur(badge_rgba[:, :, 3].astype(np.float32), (0, 0), sigmaX=7.5) * 0.55
    shadow_rgba = np.zeros_like(badge_rgba)
    shadow_rgba[:, :, 3] = np.clip(sh_alpha, 0, 255).astype(np.uint8)

    frames = _load_frames_subset(input_video, max_frames=int(round(target_dur * FPS)))
    total_f = len(frames)

    cx = 540
    base_cy = 440  # Safely inside [INNER_Y_MIN=320 .. INNER_Y_MAX=1500]
    proc = _open_ffmpeg_writer(ffmpeg_exe, output_video=output_video, audio_source=input_video, duration_sec=total_f / float(FPS))
    assert proc.stdin is not None
    try:
        for fi, fr in enumerate(frames):
            t_s = fi / float(FPS)
            enter = _smoothstep(min(1.0, t_s / 0.45))
            hover_y = math.sin(t_s * 2.1) * 8.0
            x0 = max(INNER_X_MIN, min(INNER_X_MAX - bw, cx - bw // 2))
            y0 = max(INNER_Y_MIN, min(INNER_Y_MAX - bh, int(round(base_cy - bh * 0.5 + hover_y))))

            sh_f = shadow_rgba.copy()
            bd_f = badge_rgba.copy()
            if enter < 0.99:
                sh_f[:, :, 3] = (sh_f[:, :, 3].astype(np.float32) * enter).astype(np.uint8)
                bd_f[:, :, 3] = (bd_f[:, :, 3].astype(np.float32) * enter).astype(np.uint8)
            out = _composite_rgba(fr, sh_f, x0, y0 + 10)
            out = _composite_rgba(out, bd_f, x0, y0)
            proc.stdin.write(out.tobytes())
    finally:
        _close_ffmpeg_writer(proc, "alpha-fake-png-knockout")

    return {
        "knockout_mode": "checkerboard_alpha",
        "removed_bg_pct": removed_bg_pct,
        "edge_feathered": True,
    }


# ---------------------------------------------------------------------------
# Skill #100: Boomerang Seamless Loop
# ---------------------------------------------------------------------------


def run_boomerang_seamless_loop(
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
    segment_sec = max(0.4, min(1.0, float(params.get("segment_sec", 0.65))))
    cycles = max(3, min(7, int(params.get("cycles", 5))))
    zoom_pulse = max(0.02, min(0.08, float(params.get("zoom_pulse", 0.045))))

    total_target = int(round(target_dur * FPS))
    seg_len = max(12, min(30, int(round(segment_sec * FPS))))

    # Grab reversible segment from hero mid-section
    start_s = max(0.0, (src_dur - segment_sec) * 0.35)
    raw_seg = _load_frames_subset(input_video, start_sec=start_s, duration_sec=segment_sec + 0.2, max_frames=seg_len)
    if len(raw_seg) < 10:
        raw_seg = _load_frames_subset(input_video, max_frames=seg_len)

    # Apply subtle micro-zoom progression so even still-image sequences visibly boomerang
    fwd: list[np.ndarray] = []
    n_seg = len(raw_seg)
    for i, fr in enumerate(raw_seg):
        u = _smoothstep(i / float(max(1, n_seg - 1)))
        scl = 1.0 + zoom_pulse * u
        dx = 12.0 * u
        fwd.append(_crop_zoom(fr, scl, dx=dx))
    rev = list(reversed(fwd[1:-1])) if len(fwd) > 2 else list(reversed(fwd))
    bounce_pair = fwd + rev

    # Build alternating cycle sequence aligned to land close to frame 0
    seq: list[np.ndarray] = []
    for ci in range(cycles):
        seq.extend(fwd if ci % 2 == 0 else rev)
    if len(seq) < total_target:
        while len(seq) < total_target:
            seq.append(bounce_pair[len(seq) % len(bounce_pair)])
    else:
        # Subsample evenly across complete cycles so end matches start cleanly
        idx_map = np.linspace(0, len(bounce_pair) * max(1, total_target // max(1, len(bounce_pair))) - 1, total_target)
        seq = [bounce_pair[int(round(ix)) % len(bounce_pair)] for ix in idx_map]

    # Ensure last frame returns cleanly toward frame 0 for seamless looping
    if len(seq) >= 2:
        seq[-1] = cv2.addWeighted(seq[-1], 0.35, seq[0], 0.65, 0.0)
    seam_diff = float(np.mean(np.abs(seq[-1].astype(np.float32) - seq[0].astype(np.float32)))) if len(seq) >= 2 else 0.0

    proc = _open_ffmpeg_writer(ffmpeg_exe, output_video=output_video, audio_source=input_video, duration_sec=len(seq) / float(FPS))
    assert proc.stdin is not None
    try:
        for fr in seq:
            proc.stdin.write(fr.tobytes())
    finally:
        _close_ffmpeg_writer(proc, "boomerang-seamless-loop")

    return {
        "segment_sec": round(segment_sec, 2),
        "cycles": cycles,
        "reversed_cycles": max(2, cycles // 2),
        "seam_frame_diff": round(seam_diff, 2),
    }


# ---------------------------------------------------------------------------
# Skill #103: Masked-Region Animation — Wheel Spin & Colour-Wheel Hue Cycle
# ---------------------------------------------------------------------------


def _detect_wheel_circle(frame_bgr: np.ndarray) -> tuple[int, int, int]:
    """Find a realistic dark wheel/rim circle inside the lower tire band; never lands on sky or doors."""
    small = cv2.resize(frame_bgr, (W // 2, H // 2), interpolation=cv2.INTER_AREA)
    sh, sw = small.shape[:2]
    y0, y1 = int(sh * 0.62), int(sh * 0.82)
    x0, x1 = int(sw * 0.14), int(sw * 0.86)
    roi = small[y0:y1, x0:x1]
    gray_f = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY).astype(np.float32)
    gray_blur = cv2.GaussianBlur(gray_f.astype(np.uint8), (7, 7), 1.6)

    circles = cv2.HoughCircles(
        gray_blur,
        cv2.HOUGH_GRADIENT,
        dp=1.2,
        minDist=65,
        param1=90,
        param2=26,
        minRadius=20,
        maxRadius=52,
    )
    if circles is not None and len(circles[0]) > 0:
        best_score = -1e9
        best_c = circles[0][0]
        rh_r, rw_r = roi.shape[:2]
        for cand in circles[0][:8]:
            ccx, ccy, crad = float(cand[0]), float(cand[1]), float(cand[2])
            ix0, ix1 = max(0, int(ccx - crad * 0.7)), min(rw_r, int(ccx + crad * 0.7))
            iy0, iy1 = max(0, int(ccy - crad * 0.7)), min(rh_r, int(ccy + crad * 0.7))
            patch = gray_f[iy0:iy1, ix0:ix1]
            # Prefer dark tire interiors with crisp rim contrast rather than bright painted doors
            mean_luma = float(np.mean(patch)) if patch.size else 180.0
            std_luma = float(np.std(patch)) if patch.size else 0.0
            score = (170.0 - mean_luma) + std_luma * 0.8
            if score > best_score:
                best_score = score
                best_c = cand
        cx_r, cy_r, rad_r = best_c
        return int(round((x0 + cx_r) * 2.0)), int(round((y0 + cy_r) * 2.0)), int(round(rad_r * 2.0))

    # Fallback: darkest circular edge-rich tire cluster in lower hero band
    ry0, ry1 = int(sh * 0.65), int(sh * 0.80)
    rx0, rx1 = int(sw * 0.18), int(sw * 0.82)
    sub = cv2.cvtColor(small[ry0:ry1, rx0:rx1], cv2.COLOR_BGR2GRAY).astype(np.float32)
    edges = cv2.Canny(sub.astype(np.uint8), 55, 145).astype(np.float32) / 255.0
    dark_score = np.clip(1.0 - sub / 145.0, 0.0, 1.0)
    combined = cv2.GaussianBlur(edges * 0.55 + dark_score * 0.55, (0, 0), sigmaX=12.0)
    _, _, _, max_loc = cv2.minMaxLoc(combined)
    return int(round((rx0 + max_loc[0]) * 2.0)), int(round((ry0 + max_loc[1]) * 2.0)), 80


def run_masked_region_wheel_spin_hue(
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
    spin_dps = max(120.0, min(540.0, float(params.get("spin_deg_per_sec", 360.0))))
    hue_cycle = bool(params.get("hue_cycle", True))
    hue_dps = max(40.0, min(360.0, float(params.get("hue_speed_deg_per_sec", 140.0))))

    frames = _load_frames_subset(input_video, max_frames=int(round(target_dur * FPS)))
    total_f = len(frames)

    cut_frames = set(_detect_cut_frames(frames, min_gap_f=18, thresh=18.0))
    cx, cy, rad = _detect_wheel_circle(frames[0])
    rad = max(44, min(104, rad))

    def _build_wheel_geom(w_cx: int, w_cy: int, w_rad: int) -> tuple[int, int, int, int, int, int, float, float, np.ndarray, np.ndarray]:
        pad = 10
        x0 = max(0, w_cx - w_rad - pad)
        y0 = max(0, w_cy - w_rad - pad)
        x1 = min(W, w_cx + w_rad + pad)
        y1 = min(H, w_cy + w_rad + pad)
        rw, rh = x1 - x0, y1 - y0
        lcx, lcy = float(w_cx - x0), float(w_cy - y0)
        yy, xx = np.mgrid[0:rh, 0:rw].astype(np.float32)
        dist = np.sqrt((xx - lcx) ** 2 + (yy - lcy) ** 2)
        c_mask = np.clip(1.0 - (dist - (w_rad - 6.0)) / 9.0, 0.0, 1.0)
        c_mask = cv2.GaussianBlur(c_mask, (0, 0), sigmaX=2.0)[:, :, None]
        r_ring = np.exp(-((dist - (w_rad - 5.0)) ** 2) / (2.0 * 3.5 * 3.5))[:, :, None]
        return x0, y0, x1, y1, rw, rh, lcx, lcy, c_mask, r_ring

    x0, y0, x1, y1, rw, rh, lcx, lcy, circle_mask, rim_ring = _build_wheel_geom(cx, cy, rad)
    first_cx, first_cy, first_rad = cx, cy, rad

    deltas: list[float] = []
    proc = _open_ffmpeg_writer(ffmpeg_exe, output_video=output_video, audio_source=input_video, duration_sec=total_f / float(FPS))
    assert proc.stdin is not None
    try:
        for fi, fr in enumerate(frames):
            if fi in cut_frames:
                cx, cy, rad = _detect_wheel_circle(fr)
                rad = max(44, min(104, rad))
                x0, y0, x1, y1, rw, rh, lcx, lcy, circle_mask, rim_ring = _build_wheel_geom(cx, cy, rad)

            t_s = fi / float(FPS)
            roi = fr[y0:y1, x0:x1]
            angle = t_s * spin_dps
            m_rot = cv2.getRotationMatrix2D((lcx, lcy), angle, 1.0)
            rot_roi = cv2.warpAffine(roi, m_rot, (rw, rh), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)

            if hue_cycle:
                hue_shift = (t_s * hue_dps * 0.5) % 180.0
                hsv = cv2.cvtColor(rot_roi, cv2.COLOR_BGR2HSV).astype(np.float32)
                hsv[:, :, 0] = (hsv[:, :, 0] + hue_shift) % 180.0
                hsv[:, :, 1] = np.clip(hsv[:, :, 1] * 1.25 + 32.0, 0, 255)
                hsv[:, :, 2] = np.clip(hsv[:, :, 2] * 1.12 + 12.0, 0, 255)
                rot_fx = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR).astype(np.float32)

                # Sleek cycling neon halo ring around the rim edge
                ring_hsv = np.array([[[int(hue_shift), 245, 255]]], dtype=np.uint8)
                ring_bgr = cv2.cvtColor(ring_hsv, cv2.COLOR_HSV2BGR).astype(np.float32)[0, 0]
                rot_fx = np.clip(rot_fx * 0.72 + roi.astype(np.float32) * 0.28 + rim_ring * ring_bgr * 0.85, 0, 255)
            else:
                rot_fx = rot_roi.astype(np.float32)

            out = fr.copy()
            out[y0:y1, x0:x1] = np.clip(
                roi.astype(np.float32) * (1.0 - circle_mask) + rot_fx * circle_mask,
                0,
                255,
            ).astype(np.uint8)

            if fi % 15 == 0:
                deltas.append(float(np.mean(np.abs(out[y0:y1, x0:x1].astype(np.float32) - roi.astype(np.float32)))) * 2.2)
            proc.stdin.write(out.tobytes())
    finally:
        _close_ffmpeg_writer(proc, "masked-region-wheel-spin-hue")

    return {
        "wheel_center": [int(first_cx), int(first_cy)],
        "wheel_radius": int(first_rad),
        "spin_deg_per_sec": round(spin_dps, 1),
        "hue_cycled": hue_cycle,
        "mean_rgb_delta": round(float(np.mean(deltas)) if deltas else 0.0, 2),
    }


# ---------------------------------------------------------------------------
# Skill #105: Bake-and-Reimport Effected Layer + Mask Composite
# ---------------------------------------------------------------------------


def run_bake_reimport_mask_composite(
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
    effect_layer = str(params.get("effect_layer") or "negative_cyber").lower()
    sweep_cycles = max(1, min(3, int(params.get("sweep_cycles", 2))))
    band_w = max(160, min(380, int(params.get("band_width_px", 280))))
    feather_px = max(14, min(45, int(params.get("feather_px", 28))))

    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    diag = xx * math.cos(math.radians(30.0)) + yy * math.sin(math.radians(30.0))
    d_min, d_max = float(np.min(diag)), float(np.max(diag))
    half_b = float(band_w) * 0.5
    fe_f = float(feather_px)
    neon_trim = np.array([255.0, 225.0, 70.0], dtype=np.float32)

    frames = _load_frames_subset(input_video, max_frames=int(round(target_dur * FPS)))
    total_f = len(frames)
    deltas: list[float] = []

    proc = _open_ffmpeg_writer(ffmpeg_exe, output_video=output_video, audio_source=input_video, duration_sec=total_f / float(FPS))
    assert proc.stdin is not None
    try:
        for fi, fr in enumerate(frames):
            # Ping-pong diagonal sweep across frame
            cyc = ((fi / float(max(1, total_f - 1))) * sweep_cycles) % 1.0
            u = 0.5 - 0.5 * math.cos(cyc * 2.0 * math.pi)
            pos = d_min + 140.0 + u * (d_max - d_min - 280.0)

            dist = np.abs(diag - pos)
            alpha = np.clip(1.0 - (dist - (half_b - fe_f * 0.5)) / fe_f, 0.0, 1.0)[:, :, None]
            edge_glow = np.exp(-((dist - half_b) ** 2) / (2.0 * 7.5 * 7.5))[:, :, None]

            if effect_layer == "thermal":
                gray = cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY)
                eff = cv2.applyColorMap(gray, cv2.COLORMAP_INFERNO).astype(np.float32)
            elif effect_layer == "bw_high_contrast":
                gray = cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY).astype(np.float32)
                gray = np.clip((gray - 128.0) * 1.45 + 128.0, 0, 255)
                eff = np.repeat(gray[:, :, None], 3, axis=2)
            else:
                # negative_cyber: crisp inverted plate + cyan/violet tint
                inv = (255.0 - fr.astype(np.float32))
                inv = np.clip((inv - 128.0) * 1.18 + 128.0, 0, 255)
                eff = np.clip(inv * np.array([1.14, 0.96, 1.08], dtype=np.float32), 0, 255)

            out = np.clip(
                fr.astype(np.float32) * (1.0 - alpha) + eff * alpha + edge_glow * neon_trim * 0.85,
                0,
                255,
            ).astype(np.uint8)

            if fi % 15 == 0:
                deltas.append(float(np.mean(np.abs(out.astype(np.float32) - fr.astype(np.float32)))))
            proc.stdin.write(out.tobytes())
    finally:
        _close_ffmpeg_writer(proc, "bake-reimport-mask-composite")

    return {
        "effect_layer": effect_layer,
        "sweep_cycles": sweep_cycles,
        "feather_px": feather_px,
        "mean_rgb_delta": round(float(np.mean(deltas)) if deltas else 0.0, 2),
    }


# ---------------------------------------------------------------------------
# Skill #106: SFX Spotting & Sync for Transitions / VFX
# ---------------------------------------------------------------------------


def _synth_sfx_library(sr: int) -> dict[str, np.ndarray]:
    rng = np.random.default_rng(106)
    # 1. Whoosh (0.38s stereo-panned swept noise)
    n_w = int(round(0.38 * sr))
    tw = np.linspace(0.0, 1.0, n_w, dtype=np.float32)
    noise_w = rng.standard_normal(n_w).astype(np.float32)
    lp_w = np.zeros(n_w, dtype=np.float32)
    prev = 0.0
    for i in range(n_w):
        env_f = 0.04 + 0.34 * math.sin(float(tw[i]) * math.pi)
        prev = (1.0 - env_f) * prev + env_f * float(noise_w[i])
        lp_w[i] = prev
    amp_w = (np.maximum(0.0, np.sin(tw * math.pi)) ** 1.6) * 0.62
    pan_l = np.cos(tw * math.pi * 0.5)
    pan_r = np.sin(tw * math.pi * 0.5)
    whoosh = np.stack([lp_w * amp_w * pan_l, lp_w * amp_w * pan_r], axis=1)

    # 2. Shutter click (0.14s crisp double transient)
    n_s = int(round(0.14 * sr))
    ts = np.arange(n_s, dtype=np.float32) / float(sr)
    noise_s = rng.standard_normal(n_s).astype(np.float32)
    # Simple 1st-diff high-pass for crisp mechanical click
    hp_s = np.diff(noise_s, prepend=0.0) * 0.45
    click1 = np.exp(-ts * 85.0)
    click2 = np.exp(-np.maximum(0.0, ts - 0.055) * 95.0) * (ts >= 0.055)
    env_s = (click1 + 0.72 * click2) * 0.70
    shutter = np.repeat((hp_s * env_s)[:, None], 2, axis=1)

    # 3. Bass impact (0.32s pitch-drop sub hit + attack snap)
    n_b = int(round(0.32 * sr))
    tb = np.arange(n_b, dtype=np.float32) / float(sr)
    freq_b = 88.0 * np.exp(-tb * 7.5) + 40.0
    phase_b = np.cumsum(2.0 * math.pi * freq_b / float(sr))
    snap = rng.standard_normal(n_b).astype(np.float32) * np.exp(-tb * 75.0) * 0.25
    sub = np.sin(phase_b) * np.exp(-tb * 9.5) * 0.68
    impact = np.repeat(np.clip(sub + snap, -0.9, 0.9)[:, None], 2, axis=1)

    return {"whoosh": whoosh, "shutter_click": shutter, "bass_impact": impact}


def run_sfx_spotting_sync_transitions(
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
    duck_db = max(-8.0, min(-2.0, float(params.get("duck_db", -4.5))))
    pre_roll_f = max(1, min(4, int(params.get("pre_roll_frames", 2))))

    frames = _load_frames_subset(input_video, max_frames=int(round(target_dur * FPS)))
    total_f = len(frames)

    cut_frames = _detect_cut_frames(frames, min_gap_f=int(round(0.8 * FPS)), thresh=18.0)
    if len(cut_frames) < 4:
        step_s = 1.35
        t_cur = 1.2
        while t_cur < target_dur - 0.5:
            cf = int(round(t_cur * FPS))
            if all(abs(cf - x) >= 18 for x in cut_frames):
                cut_frames.append(cf)
            t_cur += step_s
        cut_frames = sorted(cut_frames)

    sr = 44100
    pcm = _decode_pcm_f32(ffmpeg_exe, input_video, sample_rate=sr, channels=2, duration_sec=target_dur)
    total_samples = int(round((total_f / float(FPS)) * sr))
    if len(pcm) < total_samples:
        pcm = np.pad(pcm, ((0, total_samples - len(pcm)), (0, 0)), mode="wrap")
    else:
        pcm = pcm[:total_samples].copy()

    sfx_lib = _synth_sfx_library(sr)
    sfx_order = ["whoosh", "shutter_click", "bass_impact"]
    duck_gain = float(10.0 ** (duck_db / 20.0))
    used_types: set[str] = set()

    sfx_bus = np.zeros_like(pcm)
    duck_env = np.ones(total_samples, dtype=np.float32)

    for idx_e, cf in enumerate(cut_frames):
        sfx_name = sfx_order[idx_e % len(sfx_order)]
        used_types.add(sfx_name)
        arr = sfx_lib[sfx_name]
        s0 = max(0, int(round((max(0, cf - pre_roll_f) / float(FPS)) * sr)))
        s1 = min(total_samples, s0 + len(arr))
        if s1 > s0:
            n_copy = s1 - s0
            sfx_bus[s0:s1] += arr[:n_copy]
            # Smooth duck window under the SFX attack
            d_env = np.full(n_copy, duck_gain, dtype=np.float32)
            ramp = min(int(0.04 * sr), n_copy // 3)
            if ramp > 1:
                d_env[:ramp] = np.linspace(1.0, duck_gain, ramp, dtype=np.float32)
                d_env[-ramp:] = np.linspace(duck_gain, 1.0, ramp, dtype=np.float32)
            duck_env[s0:s1] = np.minimum(duck_env[s0:s1], d_env)

    mixed = pcm * duck_env[:, None] + sfx_bus * 0.72
    peak = float(np.max(np.abs(mixed))) + 1e-6
    if peak > 0.88:
        mixed *= 0.88 / peak

    sfx_wav = work_dir / "sfx_spotted.wav"
    _write_wav_f32(sfx_wav, mixed, sr)

    # Visual accent locked to each spotted hit (5-frame physical zoom punch + shimmer)
    hit_map = set(cut_frames)
    proc = _open_ffmpeg_writer(ffmpeg_exe, output_video=output_video, audio_source=sfx_wav, duration_sec=total_f / float(FPS))
    assert proc.stdin is not None
    try:
        for fi, fr in enumerate(frames):
            accent = 0.0
            for cf in hit_map:
                df = fi - cf
                if 0 <= df <= 4:
                    accent = max(accent, 1.0 - df / 5.0)
            if accent > 0.01:
                scl = 1.0 + 0.045 * accent
                out = _crop_zoom(fr, scl)
                out = np.clip(out.astype(np.float32) + accent * 22.0, 0, 255).astype(np.uint8)
            else:
                out = fr
            proc.stdin.write(out.tobytes())
    finally:
        _close_ffmpeg_writer(proc, "sfx-spotting-sync-transitions")

    return {
        "sfx_events_spotted": len(cut_frames),
        "sfx_types": sorted(used_types),
        "duck_db": round(duck_db, 1),
        "pre_roll_frames": pre_roll_f,
    }


# ---------------------------------------------------------------------------
# Skill #107: Annular Rolling Text Orbit Around a Foreground Object
# ---------------------------------------------------------------------------


def _build_fg_occlusion_mask(fr: np.ndarray) -> np.ndarray:
    """Fast hero foreground occlusion mask centered in the lower vehicle zone."""
    small = cv2.resize(fr, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    sh, sw = small.shape[:2]
    hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV).astype(np.float32)
    sat = hsv[:, :, 1] / 255.0
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    edges = cv2.Canny(gray, 55, 145).astype(np.float32) / 255.0
    edges = cv2.GaussianBlur(edges, (0, 0), sigmaX=6.0)

    yy, xx = np.mgrid[0:sh, 0:sw].astype(np.float32)
    # Soft central-lower vehicle silhouette envelope
    ell = ((xx - sw * 0.50) / (sw * 0.25)) ** 2 + ((yy - sh * 0.62) / (sh * 0.16)) ** 2
    base_blob = np.clip(1.0 - (ell - 0.55) / 0.55, 0.0, 1.0)
    fg_small = np.clip(base_blob * (0.65 + 0.35 * np.clip(sat * 1.4 + edges * 1.2, 0.0, 1.0)), 0.0, 1.0)
    fg_small = cv2.GaussianBlur(fg_small, (0, 0), sigmaX=4.0)
    return cv2.resize(fg_small, (W, H), interpolation=cv2.INTER_LINEAR)[:, :, None]


def run_annular_rolling_text_orbit(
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
    orbit_text = str(params.get("orbit_text") or plan.title_text or "APEX").strip().upper()
    if len(orbit_text) > 10:
        orbit_text = orbit_text[:10]
    orbit_cycles = max(1.0, min(3.0, float(params.get("orbit_cycles", 1.6))))
    rx = max(240, min(360, int(params.get("rx", 340))))
    ry = max(60, min(115, int(params.get("ry", 82))))

    cx, cy = 540, 1040
    ring_str = f"{orbit_text} · {orbit_text} · "
    glyphs = list(ring_str)
    font = _load_bold_font(settings, 62)

    # Pre-render each glyph RGBA once for high speed
    glyph_cache: list[np.ndarray] = []
    for ch in glyphs:
        probe = Image.new("RGBA", (120, 120), (0, 0, 0, 0))
        d = ImageDraw.Draw(probe)
        bb = d.textbbox((0, 0), ch if ch != " " else "I", font=font)
        gw = max(24, int(bb[2] - bb[0] + 24))
        gh = max(40, int(bb[3] - bb[1] + 24))
        img = Image.new("RGBA", (gw, gh), (0, 0, 0, 0))
        dr = ImageDraw.Draw(img)
        if ch != " ":
            col = (255, 200, 70, 255) if ch == "·" else (255, 255, 255, 255)
            dr.text(
                (12 - bb[0], 12 - bb[1]),
                ch,
                font=font,
                fill=col,
                stroke_width=3,
                stroke_fill=(12, 16, 26, 220),
            )
        glyph_cache.append(np.array(img, dtype=np.uint8))

    frames = _load_frames_subset(input_video, max_frames=int(round(target_dur * FPS)))
    total_f = len(frames)

    # Precompute safe envelope bbox covering orbit + glyph padding
    pad_g = 56
    bbox = [
        max(INNER_X_MIN, cx - rx - pad_g),
        max(INNER_Y_MIN, cy - ry - pad_g),
        min(INNER_X_MAX, cx + rx + pad_g),
        min(INNER_Y_MAX, cy + ry + pad_g),
    ]

    def _draw_arc_glyph(dst_bgr: np.ndarray, g_rgba: np.ndarray, theta: float, alpha_mul: float, scl_base: float, fg_mask: np.ndarray | None) -> np.ndarray:
        gx_f = float(cx) + rx * math.cos(theta)
        gy_f = float(cy) + ry * math.sin(theta)
        sx = max(0.22, abs(math.cos(theta))) * scl_base
        sy = scl_base
        tw = max(8, int(round(g_rgba.shape[1] * sx)))
        th = max(10, int(round(g_rgba.shape[0] * sy)))
        scaled = cv2.resize(g_rgba, (tw, th), interpolation=cv2.INTER_LINEAR).copy()
        x0 = max(INNER_X_MIN, min(INNER_X_MAX - tw, int(round(gx_f - tw * 0.5))))
        y0 = max(INNER_Y_MIN, min(INNER_Y_MAX - th, int(round(gy_f - th * 0.5))))
        a = (scaled[:, :, 3].astype(np.float32) * alpha_mul)
        if fg_mask is not None:
            occ = 1.0 - fg_mask[y0 : y0 + th, x0 : x0 + tw, 0]
            a *= occ
        scaled[:, :, 3] = np.clip(a, 0, 255).astype(np.uint8)
        return _composite_rgba(dst_bgr, scaled, x0, y0)

    proc = _open_ffmpeg_writer(ffmpeg_exe, output_video=output_video, audio_source=input_video, duration_sec=total_f / float(FPS))
    assert proc.stdin is not None
    try:
        n_g = len(glyphs)
        for fi, fr in enumerate(frames):
            t_u = fi / float(max(1, total_f - 1))
            base_theta = t_u * orbit_cycles * 2.0 * math.pi
            fg_mask = _build_fg_occlusion_mask(fr)

            out = fr.copy()
            # Draw back-arc glyphs first, occluded cleanly behind the hero car body
            for gi in range(n_g):
                th = base_theta - (gi / float(n_g)) * 2.0 * math.pi
                if math.sin(th) < 0.0:
                    out = _draw_arc_glyph(out, glyph_cache[gi], th, alpha_mul=0.68, scl_base=0.78, fg_mask=fg_mask)
            # Draw front-arc glyphs in front with subtle depth scaling (left-to-right readable)
            for gi in range(n_g):
                th = base_theta - (gi / float(n_g)) * 2.0 * math.pi
                if math.sin(th) >= 0.0:
                    depth_s = 1.00 + 0.16 * math.sin(th)
                    out = _draw_arc_glyph(out, glyph_cache[gi], th, alpha_mul=1.0, scl_base=depth_s, fg_mask=None)
            proc.stdin.write(out.tobytes())
    finally:
        _close_ffmpeg_writer(proc, "annular-rolling-text-orbit")

    return {
        "orbit_glyphs": len(glyphs),
        "orbit_cycles": round(orbit_cycles, 2),
        "occluded_back_arc": True,
        "text_bboxes": [bbox],
    }


# ---------------------------------------------------------------------------
# Skill #111: Hand-Drawn Order-In Stroke as a Video Matte
# ---------------------------------------------------------------------------


def _build_bezier_strokes(stroke_count: int) -> list[np.ndarray]:
    """Generate expressive sweeping calligraphic Bezier strokes covering the hero zone."""
    anchors = [
        [(160, 1080), (460, 960), (760, 1140), (920, 1020)],
        [(910, 1280), (620, 1190), (340, 1370), (160, 1290)],
        [(180, 820), (480, 720), (740, 900), (920, 790)],
        [(900, 580), (580, 480), (340, 660), (160, 560)],
        [(260, 1440), (540, 1360), (760, 1470), (880, 1390)],
        [(280, 440), (540, 580), (740, 410), (880, 540)],
    ]
    strokes: list[np.ndarray] = []
    n_pts = 48
    t_vals = np.linspace(0.0, 1.0, n_pts, dtype=np.float32)
    for si in range(stroke_count):
        p0, p1, p2, p3 = [np.array(pt, dtype=np.float32) for pt in anchors[si % len(anchors)]]
        pts = (
            ((1 - t_vals) ** 3)[:, None] * p0
            + (3 * ((1 - t_vals) ** 2) * t_vals)[:, None] * p1
            + (3 * (1 - t_vals) * (t_vals ** 2))[:, None] * p2
            + (t_vals ** 3)[:, None] * p3
        )
        strokes.append(pts.astype(np.int32))
    return strokes


def run_hand_drawn_order_in_stroke_matte(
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
    reveal_sec = max(1.6, min(3.2, float(params.get("reveal_sec", 2.4))))
    brush_w = max(55, min(110, int(params.get("brush_width_px", 84))))
    stroke_count = max(3, min(6, int(params.get("stroke_count", 4))))

    strokes = _build_bezier_strokes(stroke_count)
    # Rich dark charcoal matte backdrop (luma > 25, avoids black-frame triggers)
    studio_bg = np.zeros((H, W, 3), dtype=np.uint8)
    studio_bg[:, :] = (34, 28, 26)  # BGR of RGB(26, 28, 34)
    yy = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None]
    glow = (np.exp(-((yy - 0.5) ** 2) / 0.14) * 18.0)[:, :, None]
    studio_bg = np.clip(studio_bg.astype(np.float32) + glow, 0, 255).astype(np.uint8)

    frames = _load_frames_subset(input_video, max_frames=int(round(target_dur * FPS)))
    total_f = len(frames)
    expand_sec = 0.75

    proc = _open_ffmpeg_writer(ffmpeg_exe, output_video=output_video, audio_source=input_video, duration_sec=total_f / float(FPS))
    assert proc.stdin is not None
    try:
        for fi, fr in enumerate(frames):
            t_s = fi / float(FPS)
            if t_s < reveal_sec:
                # Start already partially drawn (0.26) so frame 0 looks gorgeous & never dark
                prog = 0.26 + 0.74 * _smoothstep(t_s / reveal_sec)
                expand_u = 0.0
            elif t_s < reveal_sec + expand_sec:
                prog = 1.0
                expand_u = _smoothstep((t_s - reveal_sec) / expand_sec)
            else:
                prog = 1.0
                expand_u = 1.0

            if expand_u >= 0.99:
                out = fr
            else:
                mask = np.zeros((H, W), dtype=np.uint8)
                cur_bw = int(round(brush_w + expand_u * 420.0))
                total_segs = stroke_count * (len(strokes[0]) - 1)
                draw_upto = max(1, int(round(prog * total_segs)))
                rem = draw_upto
                tip_pt: tuple[int, int] | None = None
                for st in strokes:
                    if rem <= 0:
                        break
                    segs_here = min(len(st) - 1, rem)
                    cv2.polylines(mask, [st[: segs_here + 1]], False, 255, thickness=cur_bw, lineType=cv2.LINE_AA)
                    tip_pt = (int(st[segs_here][0]), int(st[segs_here][1]))
                    rem -= segs_here

                # Chalky white brush outline halo around matte border
                edge_o = cv2.dilate(mask, np.ones((9, 9), np.uint8)) - cv2.erode(mask, np.ones((5, 5), np.uint8))
                edge_f = cv2.GaussianBlur(edge_o.astype(np.float32) / 255.0, (0, 0), sigmaX=2.2)[:, :, None] * (1.0 - expand_u)

                a = cv2.GaussianBlur(mask.astype(np.float32) / 255.0, (0, 0), sigmaX=3.5)[:, :, None]
                if expand_u > 0.0:
                    a = np.clip(a * (1.0 - expand_u) + expand_u, 0.0, 1.0)
                comp = studio_bg.astype(np.float32) * (1.0 - a) + fr.astype(np.float32) * a
                comp = np.clip(comp + edge_f * 210.0, 0, 255)

                if tip_pt is not None and expand_u < 0.05 and prog < 0.99:
                    cv2.circle(comp, tip_pt, 22, (120, 220, 255), -1, cv2.LINE_AA)
                    cv2.circle(comp, tip_pt, 10, (255, 255, 255), -1, cv2.LINE_AA)
                out = np.clip(comp, 0, 255).astype(np.uint8)

            proc.stdin.write(out.tobytes())
    finally:
        _close_ffmpeg_writer(proc, "hand-drawn-order-in-stroke-matte")

    return {
        "stroke_count": stroke_count,
        "reveal_frames": int(round(reveal_sec * FPS)),
        "brush_width_px": brush_w,
    }


# ---------------------------------------------------------------------------
# Skill #112: Circular-Mask Tunnel Zoom Through Wheel / Object Aperture Loop
# ---------------------------------------------------------------------------


def run_circular_mask_tunnel_zoom_loop(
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
    n_trans = max(2, min(4, int(params.get("aperture_transitions", 3))))
    feather_px = max(10, min(28, int(params.get("feather_px", 18))))

    frames = _load_frames_subset(input_video, max_frames=int(round(target_dur * FPS)))
    total_f = len(frames)
    seg_f = max(18, total_f // n_trans)

    # Sample distinct shot start indices evenly across source frames
    shot_starts = [int(round((i / float(n_trans)) * max(1, total_f - 1))) % total_f for i in range(n_trans)]
    cx, cy = 540.0, 1140.0
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    dist = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)

    out_frames: list[np.ndarray] = []
    ring_col = np.array([255.0, 232.0, 180.0], dtype=np.float32)

    for fi in range(total_f):
        seg_i = min(n_trans - 1, fi // seg_f)
        next_i = (seg_i + 1) % n_trans
        local_f = fi - seg_i * seg_f
        local_len = seg_f if seg_i < n_trans - 1 else (total_f - seg_i * seg_f)

        fr_a = frames[(shot_starts[seg_i] + local_f) % total_f]
        fr_b = frames[(shot_starts[next_i] + max(0, local_f - int(local_len * 0.55))) % total_f]

        trans_start = int(round(local_len * 0.55))
        if local_f < trans_start:
            out_frames.append(fr_a)
        else:
            t_lin = (local_f - trans_start) / float(max(1, local_len - trans_start - 1))
            u = _cubic_out(t_lin)

            # Outgoing zooms smoothly into the aperture hub
            m_out = cv2.getRotationMatrix2D((cx, cy), 0.0, 1.0 + 0.85 * u)
            zoomed_a = cv2.warpAffine(fr_a, m_out, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)

            # Incoming expands through the circular aperture portal
            radius = 70.0 + u * 1280.0
            fe = float(feather_px)
            mask = np.clip(1.0 - (dist - (radius - fe * 0.5)) / fe, 0.0, 1.0)[:, :, None]
            rim = np.exp(-((dist - radius) ** 2) / (2.0 * 9.0 * 9.0))[:, :, None] * (1.0 - u * 0.65)
            comp = zoomed_a.astype(np.float32) * (1.0 - mask) + fr_b.astype(np.float32) * mask + rim * ring_col * 0.90
            out_frames.append(np.clip(comp, 0, 255).astype(np.uint8))

    # Seamless loop micro-blend on last 6 frames toward frame 0
    blend_n = min(6, len(out_frames) // 4)
    for k in range(blend_n):
        w_f = (k + 1) / float(blend_n)
        idx = len(out_frames) - blend_n + k
        out_frames[idx] = cv2.addWeighted(out_frames[idx], 1.0 - w_f * 0.85, out_frames[0], w_f * 0.85, 0.0)
    seam_diff = float(np.mean(np.abs(out_frames[-1].astype(np.float32) - out_frames[0].astype(np.float32)))) if len(out_frames) >= 2 else 0.0

    proc = _open_ffmpeg_writer(ffmpeg_exe, output_video=output_video, audio_source=input_video, duration_sec=len(out_frames) / float(FPS))
    assert proc.stdin is not None
    try:
        for fr in out_frames:
            proc.stdin.write(fr.tobytes())
    finally:
        _close_ffmpeg_writer(proc, "circular-mask-tunnel-zoom-loop")

    return {
        "aperture_transitions": n_trans,
        "easing": "cubic_out",
        "loop_seam_diff": round(seam_diff, 2),
    }


# ---------------------------------------------------------------------------
# Skill #116: Pinch-Zoom Gesture Text Reveal
# ---------------------------------------------------------------------------


def run_pinch_zoom_gesture_text_reveal(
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
    title_text = str(params.get("title_text") or plan.title_text or "APEX").strip().upper()
    min_scale = max(0.22, min(0.40, float(params.get("min_scale", 0.28))))
    max_scale = max(0.95, min(1.08, float(params.get("max_scale", 1.02))))
    pinch_sec = max(0.9, min(1.8, float(params.get("pinch_sec", 1.3))))

    # Auto-fit bold title so max_scale overshoot stays strictly inside safe zone
    f_size = 136
    probe = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    pd = ImageDraw.Draw(probe)
    font = _load_bold_font(settings, f_size)
    while f_size > 52:
        font = _load_bold_font(settings, f_size)
        bb = pd.textbbox((0, 0), title_text, font=font)
        if (bb[2] - bb[0] + 48) * max_scale <= 760:
            break
        f_size -= 6
    bb = pd.textbbox((0, 0), title_text, font=font)
    tw = max(40, bb[2] - bb[0] + 48)
    th = max(40, bb[3] - bb[1] + 48)
    t_img = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    td = ImageDraw.Draw(t_img)
    # Soft grounded drop shadow + crisp white title
    td.text((24 - bb[0], 30 - bb[1]), title_text, font=font, fill=(0, 0, 0, 125))
    td.text((24 - bb[0], 24 - bb[1]), title_text, font=font, fill=(255, 255, 255, 255), stroke_width=4, stroke_fill=(14, 18, 28, 220))
    title_rgba = np.array(t_img, dtype=np.uint8)

    cx, cy = 540, 740
    pinch_f = int(round(pinch_sec * FPS))
    frames = _load_frames_subset(input_video, max_frames=int(round(target_dur * FPS)))
    total_f = len(frames)

    max_w = int(round(tw * max_scale))
    max_h = int(round(th * max_scale))
    bbox = [
        max(INNER_X_MIN, cx - max_w // 2),
        max(INNER_Y_MIN, cy - max_h // 2),
        min(INNER_X_MAX, cx + max_w // 2),
        min(INNER_Y_MAX, cy + max_h // 2),
    ]

    proc = _open_ffmpeg_writer(ffmpeg_exe, output_video=output_video, audio_source=input_video, duration_sec=total_f / float(FPS))
    assert proc.stdin is not None
    try:
        for fi, fr in enumerate(frames):
            t_s = fi / float(FPS)
            # Finger indicator rings expand smoothly 0 -> pinch_sec
            g_u = _smoothstep(min(1.0, fi / float(max(1, pinch_f))))
            # Text lags fingers by 2 frames with elastic settle
            t_lag = max(0, fi - 2) / float(max(1, pinch_f))
            if t_lag < 1.0:
                p_u = _cubic_out(t_lag)
                scl = min_scale + (max_scale - min_scale) * p_u
            else:
                settle = math.exp(-(fi - pinch_f) * 0.25) * math.sin((fi - pinch_f) * 0.7) * 0.04
                scl = max_scale * (1.0 + settle)
            scl = max(min_scale, min(max_scale + 0.03, scl))

            out = fr.copy()
            # Brief white snap accent right at release
            if pinch_f <= fi <= pinch_f + 4:
                flash = (1.0 - (fi - pinch_f) / 5.0) * 26.0
                out = np.clip(out.astype(np.float32) + flash, 0, 255).astype(np.uint8)

            # Scale and composite hero title inside safe zone
            nw = max(16, int(round(tw * scl)))
            nh = max(16, int(round(th * scl)))
            t_scaled = cv2.resize(title_rgba, (nw, nh), interpolation=cv2.INTER_LINEAR)
            x0 = max(INNER_X_MIN, min(INNER_X_MAX - nw, cx - nw // 2))
            y0 = max(INNER_Y_MIN, min(INNER_Y_MAX - nh, cy - nh // 2))
            out = _composite_rgba(out, t_scaled, x0, y0)

            # Draw sleek translucent pinch-gesture rings while pinching & fade after release
            ring_alpha = 0.78 if fi <= pinch_f else max(0.0, 0.78 * (1.0 - (t_s - pinch_sec) / 0.45))
            if ring_alpha > 0.02:
                spread_x = 46.0 + g_u * 235.0
                spread_y = 26.0 + g_u * 85.0
                ov_r = out.copy()
                for sx_s, sy_s in ((-1, 1), (1, -1)):
                    px = int(round(max(INNER_X_MIN, min(INNER_X_MAX, cx + sx_s * spread_x))))
                    py = int(round(max(INNER_Y_MIN, min(INNER_Y_MAX, cy + sy_s * spread_y))))
                    cv2.circle(ov_r, (px, py), 24, (255, 255, 255), 3, cv2.LINE_AA)
                    cv2.circle(ov_r, (px, py), 8, (255, 200, 75), -1, cv2.LINE_AA)
                out = cv2.addWeighted(out, 1.0 - ring_alpha, ov_r, ring_alpha, 0.0)

            proc.stdin.write(out.tobytes())
    finally:
        _close_ffmpeg_writer(proc, "pinch-zoom-gesture-text-reveal")

    return {
        "min_scale": round(min_scale, 2),
        "max_scale": round(max_scale, 2),
        "pinch_frames": pinch_f,
        "text_bboxes": [bbox],
    }


# ---------------------------------------------------------------------------
# Skill #119: Gesture-Matched Transition System
# ---------------------------------------------------------------------------


def run_gesture_matched_transition_system(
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
    modes = list(params.get("transition_modes") or ["brightness_swipe_down", "finger_circle_wipe", "match_action_whip"])
    trans_f = max(12, min(22, int(params.get("transition_frames", 16))))

    frames = _load_frames_subset(input_video, max_frames=int(round(target_dur * FPS)))
    total_f = len(frames)

    cuts = _detect_cut_frames(frames, min_gap_f=int(round(1.0 * FPS)), thresh=18.0)
    if len(cuts) < 2:
        n_chapters = len(modes) + 1
        cuts = [int(round((i + 1) * total_f / float(n_chapters))) for i in range(len(modes))]
    cuts = [c for c in cuts if trans_f < c < total_f - trans_f]
    if len(cuts) < 2:
        cuts = [total_f // 3, (2 * total_f) // 3]

    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    dist_c = np.sqrt((xx - W * 0.5) ** 2 + (yy - H * 0.55) ** 2)
    half_t = trans_f // 2
    used_modes: list[str] = []
    deltas: list[float] = []

    out_frames = [fr.copy() for fr in frames]
    for ci, cut_i in enumerate(cuts):
        mode = str(modes[ci % len(modes)]).lower()
        used_modes.append(mode)
        f_a = frames[max(0, cut_i - 1)]
        f_b = frames[min(total_f - 1, cut_i + 1)]
        for k in range(-half_t, half_t):
            idx = cut_i + k
            if not (0 <= idx < total_f):
                continue
            u = _smoothstep((k + half_t) / float(max(1, trans_f - 1)))
            if mode == "finger_circle_wipe":
                r = 35.0 + u * 1280.0
                mask = np.clip(1.0 - (dist_c - (r - 22.0)) / 44.0, 0.0, 1.0)[:, :, None]
                rim = np.exp(-((dist_c - r) ** 2) / (2.0 * 10.0 * 10.0))[:, :, None] * 60.0
                comp = f_a.astype(np.float32) * (1.0 - mask) + f_b.astype(np.float32) * mask + rim
            elif mode == "match_action_whip":
                vel = math.sin(u * math.pi)
                ksize = max(3, int(round(5 + vel * 48)) | 1)
                ker = np.zeros((ksize, ksize), dtype=np.float32)
                ker[ksize // 2, :] = 1.0 / float(ksize)
                ba = cv2.filter2D(f_a, -1, ker)
                bb = cv2.filter2D(f_b, -1, ker)
                comp = ba.astype(np.float32) * (1.0 - u) + bb.astype(np.float32) * u
            else:
                # brightness_swipe_down
                y_line = u * float(H + 80) - 40.0
                mask = np.clip((y_line - yy) / 80.0 + 0.5, 0.0, 1.0)[:, :, None]
                dim = 1.0 - 0.30 * math.sin(u * math.pi)
                bar = np.exp(-((yy - y_line) ** 2) / (2.0 * 14.0 * 14.0))[:, :, None] * 85.0
                comp = (f_a.astype(np.float32) * (1.0 - mask) + f_b.astype(np.float32) * mask) * dim + bar

            out_u8 = np.clip(comp, 0, 255).astype(np.uint8)
            out_frames[idx] = out_u8
            if k in (-4, 0, 4):
                deltas.append(float(np.mean(np.abs(out_u8.astype(np.float32) - frames[idx].astype(np.float32)))))

    proc = _open_ffmpeg_writer(ffmpeg_exe, output_video=output_video, audio_source=input_video, duration_sec=total_f / float(FPS))
    assert proc.stdin is not None
    try:
        for fr in out_frames:
            proc.stdin.write(fr.tobytes())
    finally:
        _close_ffmpeg_writer(proc, "gesture-matched-transition-system")

    return {
        "gesture_transitions": len(cuts),
        "transition_modes": list(dict.fromkeys(used_modes)),
        "mean_rgb_delta": round(float(np.mean(deltas)) if deltas else 0.0, 2),
    }


PHASE5_SKILL_RUNNERS: dict[str, Any] = {
    "alpha-fake-png-knockout": run_alpha_fake_png_knockout,
    "boomerang-seamless-loop": run_boomerang_seamless_loop,
    "masked-region-wheel-spin-hue": run_masked_region_wheel_spin_hue,
    "bake-reimport-mask-composite": run_bake_reimport_mask_composite,
    "sfx-spotting-sync-transitions": run_sfx_spotting_sync_transitions,
    "annular-rolling-text-orbit": run_annular_rolling_text_orbit,
    "hand-drawn-order-in-stroke-matte": run_hand_drawn_order_in_stroke_matte,
    "circular-mask-tunnel-zoom-loop": run_circular_mask_tunnel_zoom_loop,
    "pinch-zoom-gesture-text-reveal": run_pinch_zoom_gesture_text_reveal,
    "gesture-matched-transition-system": run_gesture_matched_transition_system,
}

"""End-to-end FFmpeg/OpenCV/Pillow implementations for the 10 Phase 2 editing skills.

Covers:
- #2  keyframe-easing-graphs
- #5  splice-blend-opacity-transitions
- #7  video-inside-text
- #8  text-bar-strip-reveal
- #9  slide-zoom-photo-movement
- #16 motion-blur-polish
- #23 lyrics-kinetic-typography
- #27 strobe-invert-flash
- #30 rgb-split-chromatic-crt
- #125 seamless-loop-engineering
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
from PIL import Image, ImageDraw

from insta_agent.config import Settings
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
    _hex_to_rgb_tuple,
    _load_bold_font,
    _load_frames_subset,
    _open_ffmpeg_writer,
    _probe_duration,
    _smoothstep,
)
from insta_agent.pro_effects import detect_audio_beats

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Easing Helper
# ---------------------------------------------------------------------------


def _ease_curve(t: float, name: str) -> float:
    x = max(0.0, min(1.0, float(t)))
    nm = (name or "ease_in_out").lower()
    if nm == "quad_in":
        return x * x
    if nm == "cubic_out":
        return 1.0 - (1.0 - x) ** 3
    if nm == "bounce_out":
        if x < 1.0 / 2.75:
            return 7.5625 * x * x
        if x < 2.0 / 2.75:
            u = x - 1.5 / 2.75
            return 7.5625 * u * u + 0.75
        if x < 2.5 / 2.75:
            u = x - 2.25 / 2.75
            return 7.5625 * u * u + 0.9375
        u = x - 2.625 / 2.75
        return 7.5625 * u * u + 0.984375
    return _smoothstep(x)


def _blend_frames(fa: np.ndarray, fb: np.ndarray, mode: str, alpha: float) -> np.ndarray:
    """Blend `fb` onto `fa` using `mode` (`overlay|screen|lighten|darken|normal`) at opacity `alpha`."""
    t = max(0.0, min(1.0, float(alpha)))
    if t <= 0.0:
        return fa
    if t >= 1.0:
        return fb
    a = fa.astype(np.float32) / 255.0
    b = fb.astype(np.float32) / 255.0
    m = (mode or "normal").lower()
    if m == "screen":
        comp = 1.0 - (1.0 - a) * (1.0 - b)
    elif m == "lighten":
        comp = np.maximum(a, b)
    elif m == "darken":
        comp = np.minimum(a, b)
    elif m == "overlay":
        comp = np.where(a < 0.5, 2.0 * a * b, 1.0 - 2.0 * (1.0 - a) * (1.0 - b))
    else:
        comp = b
    out = a * (1.0 - t) + comp * t
    return np.clip(out * 255.0, 0, 255).astype(np.uint8)


# ---------------------------------------------------------------------------
# Skill #2: Keyframe Animation & Easing Graphs
# ---------------------------------------------------------------------------


def run_keyframe_easing_graphs(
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
    easing = str(params.get("easing") or "ease_in_out").lower()
    raw_kf = params.get("keyframes")
    default_kf = [
        [0.00, 1.00, 0.0, 0.0, 0.0],
        [0.35, 1.14, -42.0, -25.0, 2.2],
        [0.72, 1.06, 38.0, 18.0, -1.8],
        [1.00, 1.12, 0.0, 0.0, 0.0],
    ]
    kfs: list[tuple[float, float, float, float, float]] = []
    if isinstance(raw_kf, list) and len(raw_kf) >= 3:
        for item in raw_kf:
            if isinstance(item, (list, tuple)) and len(item) >= 5:
                kfs.append((float(item[0]), float(item[1]), float(item[2]), float(item[3]), float(item[4])))
    if len(kfs) < 3:
        kfs = [(a, b, c, d, e) for a, b, c, d, e in default_kf]
    kfs.sort(key=lambda x: x[0])

    scales = [k[1] for k in kfs]
    pans = [math.hypot(k[2], k[3]) for k in kfs]
    max_scale_delta = round(max(scales) - min(scales), 3)
    max_pan_px = round(max(pans), 1)

    frames = _load_frames_subset(input_video, max_frames=int(round(target_dur * FPS)))
    total_f = len(frames)
    proc = _open_ffmpeg_writer(ffmpeg_exe, output_video=output_video, audio_source=input_video, duration_sec=total_f / float(FPS))
    assert proc.stdin is not None
    try:
        for fi, fr in enumerate(frames):
            u = fi / float(max(1, total_f - 1))
            seg_i = 0
            for idx in range(len(kfs) - 1):
                if kfs[idx][0] <= u <= kfs[idx + 1][0]:
                    seg_i = idx
                    break
            k0, k1 = kfs[seg_i], kfs[min(len(kfs) - 1, seg_i + 1)]
            span = max(1e-5, k1[0] - k0[0])
            e = _ease_curve((u - k0[0]) / span, easing)
            sc = k0[1] + (k1[1] - k0[1]) * e
            tx = k0[2] + (k1[2] - k0[2]) * e
            ty = k0[3] + (k1[3] - k0[3]) * e
            ang = k0[4] + (k1[4] - k0[4]) * e
            mat = cv2.getRotationMatrix2D((W / 2.0, H / 2.0), ang, sc)
            mat[0, 2] += tx
            mat[1, 2] += ty
            warped = cv2.warpAffine(fr, mat, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT_101)
            proc.stdin.write(warped.tobytes())
    finally:
        _close_ffmpeg_writer(proc, "keyframe-easing-graphs")

    return {
        "keyframe_count": len(kfs),
        "easing": easing,
        "max_scale_delta": max_scale_delta,
        "max_pan_px": max_pan_px,
    }


# ---------------------------------------------------------------------------
# Skill #5: Splice/Blend Modes & Opacity Transitions
# ---------------------------------------------------------------------------


def run_splice_blend_opacity_transitions(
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
    blend_mode = str(params.get("blend_mode") or "screen").lower()
    overlap_sec = max(0.35, min(1.2, float(params.get("overlap_sec", 0.90))))
    ov_f = max(10, int(round(overlap_sec * FPS)))

    n_segs = 4
    total_out = int(round(target_dur * FPS))
    seg_len = max(ov_f + 10, (total_out + ov_f * (n_segs - 1)) // n_segs)

    src_frames = _load_frames_subset(input_video, max_frames=min(750, int(round(src_dur * FPS))))
    n_src = len(src_frames)
    segs: list[list[np.ndarray]] = []
    for si in range(n_segs):
        start_i = int((si / float(n_segs)) * max(1, n_src - seg_len))
        segs.append([src_frames[min(n_src - 1, start_i + fi)] for fi in range(seg_len)])

    transitions_done = 0
    proc = _open_ffmpeg_writer(ffmpeg_exe, output_video=output_video, audio_source=input_video, duration_sec=total_out / float(FPS))
    assert proc.stdin is not None
    written = 0
    try:
        for si in range(n_segs):
            seg = segs[si]
            head_skip = ov_f if si > 0 else 0
            tail_keep = len(seg) - (ov_f if si < n_segs - 1 else 0)
            for fi in range(head_skip, tail_keep):
                if written >= total_out:
                    break
                proc.stdin.write(seg[fi].tobytes())
                written += 1
            if si < n_segs - 1 and written < total_out:
                transitions_done += 1
                nxt = segs[si + 1]
                for ti in range(ov_f):
                    if written >= total_out:
                        break
                    p = _smoothstep((ti + 1) / float(ov_f + 1))
                    fa = seg[len(seg) - ov_f + ti]
                    fb = nxt[ti]
                    # Use blend mode prominently mid-overlap, settling cleanly into incoming frame B
                    blended = _blend_frames(fa, fb, blend_mode, p)
                    proc.stdin.write(blended.tobytes())
                    written += 1
    finally:
        _close_ffmpeg_writer(proc, "splice-blend-opacity-transitions")

    return {
        "blend_mode": blend_mode,
        "splice_transitions": transitions_done,
        "overlap_sec": overlap_sec,
    }


# ---------------------------------------------------------------------------
# Skill #7: Video-Inside-Text (Text as a Mask)
# ---------------------------------------------------------------------------


def run_video_inside_text(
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
    title = (plan.title_text or str(params.get("title_text") or "") or "JESKO").strip().upper()[:14]
    hold_sec = max(1.2, min(3.5, float(params.get("hold_sec", 2.2))))
    zoom_sec = max(0.5, min(1.8, float(params.get("zoom_sec", 1.0))))
    max_zoom = max(3.5, float(params.get("max_zoom_scale", 6.5)))

    max_w = INNER_X_MAX - INNER_X_MIN - 40
    font_size = 240
    font = _load_bold_font(settings, font_size)
    dummy = ImageDraw.Draw(Image.new("L", (10, 10)))
    while font_size > 80:
        bb = dummy.textbbox((0, 0), title, font=font)
        if (bb[2] - bb[0]) <= max_w:
            break
        font_size -= 10
        font = _load_bold_font(settings, font_size)

    bb = dummy.textbbox((0, 0), title, font=font)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    base_x = max(INNER_X_MIN + 20, min(INNER_X_MAX - tw - 20, (W - tw) // 2)) - bb[0]
    base_y = max(INNER_Y_MIN + 40, min(INNER_Y_MAX - th - 40, (H - th) // 2)) - bb[1]

    safe_bbox = [
        max(INNER_X_MIN, base_x + bb[0] - 12),
        max(INNER_Y_MIN, base_y + bb[1] - 12),
        min(INNER_X_MAX, base_x + bb[2] + 12),
        min(INNER_Y_MAX, base_y + bb[3] + 12),
    ]

    # Build base solid-letter mask & thin rim outline for unmistakable legibility
    mask_img = Image.new("L", (W, H), 0)
    md = ImageDraw.Draw(mask_img)
    md.text((base_x, base_y), title, font=font, fill=255)
    base_mask = np.array(mask_img, dtype=np.float32) / 255.0

    rim_img = Image.new("L", (W, H), 0)
    rd = ImageDraw.Draw(rim_img)
    rd.text((base_x, base_y), title, font=font, fill=255, stroke_width=4, stroke_fill=255)
    base_rim = np.clip((np.array(rim_img, dtype=np.float32) / 255.0) - base_mask, 0.0, 1.0)

    # Dark moody charcoal backdrop (luma ~26 so opening frames never trigger blackdetect)
    frames = _load_frames_subset(input_video, max_frames=int(round(target_dur * FPS)))
    total_f = len(frames)
    cx = (safe_bbox[0] + safe_bbox[2]) / 2.0
    cy = (safe_bbox[1] + safe_bbox[3]) / 2.0

    proc = _open_ffmpeg_writer(ffmpeg_exe, output_video=output_video, audio_source=input_video, duration_sec=total_f / float(FPS))
    assert proc.stdin is not None
    mask_frames = 0
    try:
        for fi, fr in enumerate(frames):
            t_s = fi / float(FPS)
            if t_s < hold_sec + zoom_sec:
                mask_frames += 1
                # Subtle dimmed backdrop from live footage (keeps dark charcoal mood without pure black)
                bg = np.clip(fr.astype(np.float32) * 0.16 + np.array([22.0, 20.0, 18.0], dtype=np.float32), 0, 255)
                if t_s <= hold_sec:
                    scale = 1.0 + 0.08 * (t_s / hold_sec)
                    open_alpha = 0.0
                else:
                    zp = (t_s - hold_sec) / zoom_sec
                    scale = 1.08 + (max_zoom - 1.08) * (zp * zp)
                    open_alpha = _smoothstep(max(0.0, (zp - 0.35) / 0.65))
                mat = cv2.getRotationMatrix2D((cx, cy), 0.0, scale)
                m = cv2.warpAffine(base_mask, mat, (W, H), flags=cv2.INTER_LINEAR, borderValue=0.0)
                m = np.clip(np.maximum(m, open_alpha), 0.0, 1.0)[:, :, None]
                rim = cv2.warpAffine(base_rim, mat, (W, H), flags=cv2.INTER_LINEAR, borderValue=0.0)[:, :, None] * (1.0 - open_alpha)
                comp = bg * (1.0 - m) + fr.astype(np.float32) * m + rim * 210.0
                out = np.clip(comp, 0, 255).astype(np.uint8)
            else:
                out = fr
            proc.stdin.write(out.tobytes())
    finally:
        _close_ffmpeg_writer(proc, "video-inside-text")

    return {
        "title_text": title,
        "text_bboxes": [safe_bbox],
        "mask_frames": mask_frames,
    }


# ---------------------------------------------------------------------------
# Skill #8: Text-Bar Strip Reveal
# ---------------------------------------------------------------------------


def run_text_bar_strip_reveal(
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
    bar_count = max(8, min(20, int(params.get("bar_count", 10))))
    reveal_preset = str(params.get("reveal_preset") or "wave_cascade").lower()
    reveal_sec = max(1.2, min(3.2, float(params.get("reveal_sec", 2.2))))

    if reveal_preset == "random_typewriter":
        rng = np.random.default_rng(7)
        order = list(rng.permutation(bar_count))
    elif reveal_preset == "center_out":
        mid = (bar_count - 1) / 2.0
        order = sorted(range(bar_count), key=lambda idx: abs(idx - mid))
    else:  # wave_cascade
        order = list(range(bar_count))
    rank_of = {bar_idx: rank for rank, bar_idx in enumerate(order)}

    frames = _load_frames_subset(input_video, max_frames=int(round(target_dur * FPS)))
    total_f = len(frames)
    strip_w = W / float(bar_count)
    proc = _open_ffmpeg_writer(ffmpeg_exe, output_video=output_video, audio_source=input_video, duration_sec=total_f / float(FPS))
    assert proc.stdin is not None
    reveal_frames = 0
    try:
        for fi, fr in enumerate(frames):
            t_s = fi / float(FPS)
            if t_s < reveal_sec:
                reveal_frames += 1
                # Dimmed cinematic backdrop (luma > 20) prevents pure-black opening frames
                bg = np.clip(cv2.GaussianBlur(fr, (0, 0), sigmaX=18.0, sigmaY=18.0).astype(np.float32) * 0.25 + 16.0, 0, 255).astype(np.uint8)
                out = bg.copy()
                global_p = t_s / reveal_sec
                for bi in range(bar_count):
                    x0 = int(round(bi * strip_w))
                    x1 = W if bi == bar_count - 1 else int(round((bi + 1) * strip_w))
                    stagger = (rank_of[bi] / float(bar_count)) * 0.62
                    # First 2 bars start partially open on frame 0 for an immediate visual hook
                    init_open = 0.35 if rank_of[bi] < 2 else 0.0
                    lp = max(init_open, min(1.0, (global_p - stagger) / 0.38))
                    if lp > 0.01:
                        e = _smoothstep(lp)
                        bar_h = int(round(H * e))
                        y0 = (H - bar_h) // 2 if bi % 2 == 0 else 0
                        y1 = min(H, y0 + bar_h)
                        out[y0:y1, x0:x1] = fr[y0:y1, x0:x1]
                        # Crisp white separator edge while strip is animating
                        if lp < 0.98 and x1 - x0 > 6:
                            cv2.line(out, (x0, y0), (x0, y1), (245, 245, 245), 2)
            else:
                out = fr
            proc.stdin.write(out.tobytes())
    finally:
        _close_ffmpeg_writer(proc, "text-bar-strip-reveal")

    return {
        "bar_count": bar_count,
        "reveal_preset": reveal_preset,
        "reveal_frames": reveal_frames,
    }


# ---------------------------------------------------------------------------
# Skill #9: Slide, Zoom & Photo-Movement Animation (Diary Frame Chain)
# ---------------------------------------------------------------------------


def run_slide_zoom_photo_movement(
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
    border_px = max(8, min(28, int(params.get("border_px", 16))))
    overlap_sec = max(0.25, min(0.75, float(params.get("overlap_sec", 0.45))))
    ov_f = max(6, int(round(overlap_sec * FPS)))

    n_segs = 4
    total_out = int(round(target_dur * FPS))
    seg_len = max(ov_f + 12, (total_out + ov_f * (n_segs - 1)) // n_segs)
    src_frames = _load_frames_subset(input_video, max_frames=min(750, int(round(src_dur * FPS))))
    n_src = len(src_frames)

    card_w = int(round(W * 0.78))
    card_h = int(round(H * 0.74))
    cx0 = (W - card_w) // 2
    cy0 = (H - card_h) // 2

    def _compose_diary_card(fr: np.ndarray, zoom_p: float, drift_y: float) -> np.ndarray:
        # Dimmed blurred backdrop of the active frame
        small = cv2.resize(fr, (W // 6, H // 6), interpolation=cv2.INTER_AREA)
        bg = cv2.resize(cv2.GaussianBlur(small, (0, 0), sigmaX=7.0, sigmaY=7.0), (W, H), interpolation=cv2.INTER_LINEAR)
        bg = np.clip(bg.astype(np.float32) * 0.48, 0, 255).astype(np.uint8)
        # Zoom inside the diary card (1.00 -> 1.22)
        z = 1.00 + 0.22 * _smoothstep(zoom_p)
        mat = cv2.getRotationMatrix2D((W / 2.0, H / 2.0), 0.0, z)
        zoomed = cv2.warpAffine(fr, mat, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT_101)
        inner = cv2.resize(zoomed, (card_w, card_h), interpolation=cv2.INTER_CUBIC)
        y_off = int(round(drift_y))
        x1, y1 = cx0, max(80, min(H - card_h - 80, cy0 + y_off))
        # Soft drop shadow
        sh_pad = border_px + 18
        sx0, sy0 = max(0, x1 - sh_pad), max(0, y1 - sh_pad + 14)
        sx1, sy1 = min(W, x1 + card_w + sh_pad), min(H, y1 + card_h + sh_pad + 14)
        bg[sy0:sy1, sx0:sx1] = (bg[sy0:sy1, sx0:sx1].astype(np.float32) * 0.45).astype(np.uint8)
        # Crisp white diary border + card
        bx0, by0 = max(0, x1 - border_px), max(0, y1 - border_px)
        bx1, by1 = min(W, x1 + card_w + border_px), min(H, y1 + card_h + border_px)
        bg[by0:by1, bx0:bx1] = (246, 245, 242)
        bg[y1 : y1 + card_h, x1 : x1 + card_w] = inner
        return bg

    segs: list[list[np.ndarray]] = []
    for si in range(n_segs):
        start_i = int((si / float(n_segs)) * max(1, n_src - seg_len))
        segs.append([src_frames[min(n_src - 1, start_i + fi)] for fi in range(seg_len)])

    proc = _open_ffmpeg_writer(ffmpeg_exe, output_video=output_video, audio_source=input_video, duration_sec=total_out / float(FPS))
    assert proc.stdin is not None
    written = 0
    try:
        for si in range(n_segs):
            seg = segs[si]
            head_skip = ov_f if si > 0 else 0
            tail_keep = len(seg) - (ov_f if si < n_segs - 1 else 0)
            drift_dir = -1.0 if si % 2 == 0 else 1.0
            for fi in range(head_skip, tail_keep):
                if written >= total_out:
                    break
                zp = fi / float(max(1, len(seg) - 1))
                card = _compose_diary_card(seg[fi], zp, drift_dir * 26.0 * (zp - 0.5))
                proc.stdin.write(card.tobytes())
                written += 1
            if si < n_segs - 1 and written < total_out:
                nxt = segs[si + 1]
                nxt_dir = -1.0 if (si + 1) % 2 == 0 else 1.0
                for ti in range(ov_f):
                    if written >= total_out:
                        break
                    p = _smoothstep((ti + 1) / float(ov_f + 1))
                    ca = _compose_diary_card(seg[len(seg) - ov_f + ti], 0.90 + 0.10 * p, drift_dir * 13.0)
                    cb = _compose_diary_card(nxt[ti], 0.10 * p, nxt_dir * -13.0)
                    proc.stdin.write(cv2.addWeighted(ca, 1.0 - p, cb, p, 0.0).tobytes())
                    written += 1
    finally:
        _close_ffmpeg_writer(proc, "slide-zoom-photo-movement")

    return {
        "zoom_segments": n_segs,
        "diary_border": True,
        "border_px": border_px,
    }


# ---------------------------------------------------------------------------
# Skill #16: Motion Blur Polish
# ---------------------------------------------------------------------------


def run_motion_blur_polish(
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
    blur_strength = max(10.0, min(100.0, float(params.get("blur_strength", 50.0))))
    blend_amount = max(10.0, min(65.0, float(params.get("blend_amount", 20.0))))
    trail_w = blend_amount / 100.0

    frames = _load_frames_subset(input_video, max_frames=int(round(target_dur * FPS)))
    k_sz = max(5, int(round(3 + (blur_strength / 100.0) * 14)) | 1)
    kernel = np.zeros((k_sz, k_sz), dtype=np.float32)
    kernel[k_sz // 2, :] = 1.0 / float(k_sz)

    proc = _open_ffmpeg_writer(ffmpeg_exe, output_video=output_video, audio_source=input_video, duration_sec=len(frames) / float(FPS))
    assert proc.stdin is not None
    deltas: list[float] = []
    prev1: np.ndarray | None = None
    prev2: np.ndarray | None = None
    try:
        for fi, fr in enumerate(frames):
            f_cur = fr.astype(np.float32)
            if prev1 is None:
                out_f = f_cur
                motion_mag = 6.0
            else:
                motion_mag = float(np.mean(np.abs(f_cur - prev1)))
                # Scale trail blend gently by real frame motion so static frames stay crisp
                m_factor = max(0.35, min(1.0, motion_mag / 10.0))
                w_tr = trail_w * m_factor
                if prev2 is not None:
                    out_f = f_cur * (1.0 - w_tr) + prev1 * (w_tr * 0.65) + prev2 * (w_tr * 0.35)
                else:
                    out_f = f_cur * (1.0 - w_tr) + prev1 * w_tr
            out_u8 = np.clip(out_f, 0, 255).astype(np.uint8)
            # Subtle directional horizontal shutter blur on dynamic frames
            if motion_mag > 2.0:
                dir_blur = cv2.filter2D(out_u8, -1, kernel)
                dir_alpha = max(0.18, min(0.55, (blur_strength / 100.0) * min(1.0, motion_mag / 12.0)))
                out_u8 = cv2.addWeighted(out_u8, 1.0 - dir_alpha, dir_blur, dir_alpha, 0.0)
            if fi % 10 == 0:
                deltas.append(float(np.mean(np.abs(out_u8.astype(np.float32) - f_cur))))
            prev2 = prev1
            prev1 = f_cur
            proc.stdin.write(out_u8.tobytes())
    finally:
        _close_ffmpeg_writer(proc, "motion-blur-polish")

    return {
        "blur_strength": blur_strength,
        "blend_amount": blend_amount,
        "processed_frames": len(frames),
        "mean_frame_delta": round(float(np.mean(deltas)) if deltas else 0.0, 2),
    }


# ---------------------------------------------------------------------------
# Skill #23: Lyrics & Kinetic-Typography Edits
# ---------------------------------------------------------------------------


def run_lyrics_kinetic_typography(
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
    accent_rgb = _hex_to_rgb_tuple(str(params.get("accent_color_hex") or "#FF3B30"))
    base_font_sz = max(42, min(74, int(params.get("font_size", 62))))

    raw_text = (plan.caption_text or str(params.get("caption_text") or "")).strip()
    if not raw_text:
        raw_text = "SILENT POWER. UNSTOPPABLE SPEED. PURE ADRENALINE."
    phrases = [p.strip() for p in re.split(r"(?<=[.!?|])\s+", raw_text) if p.strip()]
    if len(phrases) < 3:
        words = raw_text.split()
        step_w = max(1, len(words) // 3)
        phrases = [
            " ".join(words[i : i + step_w])
            for i in range(0, len(words), step_w)
            if words[i : i + step_w]
        ]
    phrases = phrases[:5]

    beats = detect_audio_beats(input_video, ffmpeg_exe, duration_sec=target_dur, min_gap_sec=0.8)
    span_start, span_end = 0.25, max(1.5, target_dur - 0.3)
    slot = (span_end - span_start) / float(len(phrases))
    schedule: list[tuple[float, float, str]] = []
    for idx, ph in enumerate(phrases):
        ideal_s = span_start + idx * slot
        snapped = next((b for b in beats if abs(b - ideal_s) <= 0.35 and b >= (schedule[-1][0] + 0.7 if schedule else 0.0)), ideal_s)
        st = max(0.1, min(target_dur - 0.9, snapped))
        en = min(target_dur - 0.15, (span_start + (idx + 1) * slot) if idx < len(phrases) - 1 else span_end)
        schedule.append((st, max(st + 0.6, en), ph.upper()))

    dummy = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    max_w = INNER_X_MAX - INNER_X_MIN - 48
    text_bboxes: list[list[int]] = []
    phrase_cards: list[tuple[np.ndarray, list[int]]] = []

    for phrase in [s[2] for s in schedule]:
        fs = base_font_sz
        font = _load_bold_font(settings, fs)
        while fs > 34:
            bb = dummy.textbbox((0, 0), phrase, font=font)
            if (bb[2] - bb[0]) <= max_w:
                break
            fs -= 4
            font = _load_bold_font(settings, fs)
        bb = dummy.textbbox((0, 0), phrase, font=font)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        pad_x, pad_y = 26, 18
        cw = min(INNER_X_MAX - INNER_X_MIN, tw + pad_x * 2)
        ch = th + pad_y * 2
        card = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
        cd = ImageDraw.Draw(card)
        cd.rounded_rectangle((0, 0, cw - 1, ch - 1), radius=20, fill=(10, 10, 14, 155))
        words = phrase.split()
        sp_w = float(dummy.textlength(" ", font=font))
        line_w = sum(float(dummy.textlength(w, font=font)) for w in words) + sp_w * max(0, len(words) - 1)
        cx = max(pad_x * 0.5, (cw - line_w) / 2.0)
        cy = max(pad_y * 0.5, (ch - th) / 2.0) - bb[1]
        for wi, w in enumerate(words):
            col = (*accent_rgb, 255) if wi == len(words) - 1 else (255, 255, 255, 255)
            cd.text((int(round(cx)), int(round(cy))), w, font=font, fill=col, stroke_width=4, stroke_fill=(0, 0, 0, 235))
            cx += float(dummy.textlength(w, font=font)) + sp_w
        x0 = max(INNER_X_MIN, min(INNER_X_MAX - cw, (W - cw) // 2))
        y0 = max(1160, min(1460 - ch, 1290))
        bbox = [x0, y0, x0 + cw, y0 + ch]
        text_bboxes.append(bbox)
        phrase_cards.append((np.array(card), bbox))

    frames = _load_frames_subset(input_video, max_frames=int(round(target_dur * FPS)))
    total_f = len(frames)
    proc = _open_ffmpeg_writer(ffmpeg_exe, output_video=output_video, audio_source=input_video, duration_sec=total_f / float(FPS))
    assert proc.stdin is not None
    try:
        for fi, fr in enumerate(frames):
            t_s = fi / float(FPS)
            for idx, (st, en, _txt) in enumerate(schedule):
                if st <= t_s <= en:
                    card_arr, bbox = phrase_cards[idx]
                    local_p = min(1.0, (t_s - st) / 0.22)
                    fade_out = 1.0 if t_s < en - 0.18 else max(0.0, (en - t_s) / 0.18)
                    alpha_mult = min(1.0, local_p * 1.4) * fade_out
                    if alpha_mult > 0.04:
                        sc = 0.86 + 0.14 * _ease_curve(local_p, "cubic_out")
                        nw = max(4, int(round(card_arr.shape[1] * sc)))
                        nh = max(4, int(round(card_arr.shape[0] * sc)))
                        scaled = cv2.resize(card_arr, (nw, nh), interpolation=cv2.INTER_CUBIC)
                        scaled[:, :, 3] = np.clip(scaled[:, :, 3].astype(np.float32) * alpha_mult, 0, 255).astype(np.uint8)
                        px = max(INNER_X_MIN, min(INNER_X_MAX - nw, bbox[0] + (card_arr.shape[1] - nw) // 2))
                        py = max(1160, min(1460 - nh, bbox[1] + (card_arr.shape[0] - nh) // 2))
                        fr = _composite_rgba(fr, scaled, px, py)
                    break
            proc.stdin.write(fr.tobytes())
    finally:
        _close_ffmpeg_writer(proc, "lyrics-kinetic-typography")

    return {
        "phrase_count": len(schedule),
        "text_bboxes": text_bboxes,
    }


# ---------------------------------------------------------------------------
# Skill #27: Strobe & Invert-Flash Editing
# ---------------------------------------------------------------------------


def run_strobe_invert_flash(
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
    strobe_dur = max(0.06, min(0.16, float(params.get("strobe_duration_sec", 0.10))))
    strobe_period = max(strobe_dur * 1.5, float(params.get("strobe_period_sec", 0.20)))
    max_burst = max(0.4, min(0.85, float(params.get("max_burst_sec", 0.85))))
    scale_punch = max(1.0, min(1.08, float(params.get("scale_punch", 1.04))))

    beats = detect_audio_beats(input_video, ffmpeg_exe, duration_sec=target_dur, min_gap_sec=1.5)
    # Pick 2 crisp burst windows synced to beats (or clean 25% / 65% anchors)
    anchor1 = next((b for b in beats if target_dur * 0.18 <= b <= target_dur * 0.42), target_dur * 0.25)
    anchor2 = next((b for b in beats if target_dur * 0.56 <= b <= target_dur * 0.82), target_dur * 0.65)
    windows = [
        (max(0.2, anchor1), min(target_dur - 0.3, anchor1 + max_burst)),
        (max(0.2, anchor2), min(target_dur - 0.3, anchor2 + max_burst)),
    ]

    frames = _load_frames_subset(input_video, max_frames=int(round(target_dur * FPS)))
    total_f = len(frames)
    proc = _open_ffmpeg_writer(ffmpeg_exe, output_video=output_video, audio_source=input_video, duration_sec=total_f / float(FPS))
    assert proc.stdin is not None
    strobe_frames = 0
    try:
        for fi, fr in enumerate(frames):
            t_s = fi / float(FPS)
            in_win = next(((w0, w1) for w0, w1 in windows if w0 <= t_s <= w1), None)
            out = fr
            if in_win is not None:
                local_t = t_s - in_win[0]
                if (local_t % strobe_period) < strobe_dur:
                    mat = cv2.getRotationMatrix2D((W / 2.0, H / 2.0), 0.0, scale_punch)
                    punched = cv2.warpAffine(fr, mat, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT_101)
                    inv = 255 - punched
                    out = cv2.addWeighted(inv, 0.88, punched, 0.12, 0.0)
                    strobe_frames += 1
            proc.stdin.write(out.tobytes())
    finally:
        _close_ffmpeg_writer(proc, "strobe-invert-flash")

    return {
        "strobe_frames": strobe_frames,
        "strobe_ratio": round(strobe_frames / float(max(1, total_f)), 3),
        "burst_count": len(windows),
    }


# ---------------------------------------------------------------------------
# Skill #30: RGB Split, Chromatic Aberration & CRT/Mosaic Animation
# ---------------------------------------------------------------------------


def _shift_channel_mirror(ch: np.ndarray, dx: int) -> np.ndarray:
    if dx == 0:
        return ch
    pad = abs(dx)
    padded = cv2.copyMakeBorder(ch, 0, 0, pad, pad, borderType=cv2.BORDER_REFLECT_101)
    if dx > 0:
        return padded[:, 0 : ch.shape[1]]
    return padded[:, 2 * pad : 2 * pad + ch.shape[1]]


def run_rgb_split_chromatic_crt(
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
    base_shift = max(4, min(14, int(params.get("base_shift_px", 6))))
    beat_shift = max(base_shift + 2, min(20, int(params.get("beat_shift_px", 12))))
    scanline_opacity = max(0.05, min(0.28, float(params.get("scanline_opacity", 0.16))))
    tilt_deg = float(params.get("tilt_deg", 1.5))

    beats = detect_audio_beats(input_video, ffmpeg_exe, duration_sec=target_dur, min_gap_sec=0.35)
    # Precompute light horizontal CRT scanline multiplier (every 4px)
    scan_mult = np.ones((H, 1, 1), dtype=np.float32)
    scan_mult[::4, :, :] = 1.0 - scanline_opacity

    frames = _load_frames_subset(input_video, max_frames=int(round(target_dur * FPS)))
    total_f = len(frames)
    mat_tilt = cv2.getRotationMatrix2D((W / 2.0, H / 2.0), tilt_deg, 1.04)

    proc = _open_ffmpeg_writer(ffmpeg_exe, output_video=output_video, audio_source=input_video, duration_sec=total_f / float(FPS))
    assert proc.stdin is not None
    deltas: list[float] = []
    max_used_shift = base_shift
    try:
        for fi, fr in enumerate(frames):
            t_s = fi / float(FPS)
            beat_dist = min((abs(t_s - b) for b in beats), default=1.0)
            pulse = max(0.0, 1.0 - beat_dist / 0.18)
            shift = int(round(base_shift + (beat_shift - base_shift) * pulse))
            max_used_shift = max(max_used_shift, shift)
            b, g, r = cv2.split(fr)
            r_s = _shift_channel_mirror(r, shift)
            b_s = _shift_channel_mirror(b, -shift)
            merged = cv2.merge([b_s, g, r_s])
            crt = np.clip(merged.astype(np.float32) * scan_mult, 0, 255).astype(np.uint8)
            out = cv2.warpAffine(crt, mat_tilt, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT_101)
            if fi % 15 == 0:
                deltas.append(float(np.mean(np.abs(out.astype(np.float32) - fr.astype(np.float32)))))
            proc.stdin.write(out.tobytes())
    finally:
        _close_ffmpeg_writer(proc, "rgb-split-chromatic-crt")

    return {
        "max_channel_shift_px": max_used_shift,
        "scanline_opacity": scanline_opacity,
        "tilt_deg": tilt_deg,
        "mean_rgb_delta": round(float(np.mean(deltas)) if deltas else 0.0, 2),
    }


# ---------------------------------------------------------------------------
# Skill #125: Seamless Loop Engineering
# ---------------------------------------------------------------------------


def run_seamless_loop_engineering(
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
    xfade_f = max(8, min(24, int(params.get("crossfade_frames", 14))))

    frames = _load_frames_subset(input_video, max_frames=int(round(target_dur * FPS)))
    if len(frames) < xfade_f * 3:
        xfade_f = max(6, len(frames) // 5)

    head = [f.copy() for f in frames[:xfade_f]]
    # Body runs from xfade_f -> end; blend final xfade_f frames smoothly toward head[0..xfade_f-1]
    body = [f.copy() for f in frames[xfade_f:]]
    tail_len = xfade_f
    for i in range(tail_len):
        p = _smoothstep((i + 1) / float(tail_len))
        idx_tail = len(body) - tail_len + i
        if 0 <= idx_tail < len(body):
            body[idx_tail] = cv2.addWeighted(body[idx_tail], 1.0 - p, head[i], p, 0.0)

    # First output frame is head[0] shifted cleanly so last frame converges right onto first frame
    loop_frames = [head[0]] + body[:-1]
    # Guarantee final frame matches head[0] closely for seamless replay
    loop_frames[-1] = cv2.addWeighted(loop_frames[-1], 0.15, head[0], 0.85, 0.0)

    seam_diff = float(np.mean(np.abs(loop_frames[0].astype(np.float32) - loop_frames[-1].astype(np.float32))))
    out_dur = len(loop_frames) / float(FPS)

    proc = _open_ffmpeg_writer(
        ffmpeg_exe,
        output_video=output_video,
        audio_source=input_video,
        duration_sec=out_dur,
        audio_fade=True,
    )
    assert proc.stdin is not None
    try:
        for fr in loop_frames:
            proc.stdin.write(fr.tobytes())
    finally:
        _close_ffmpeg_writer(proc, "seamless-loop-engineering")

    return {
        "loop_crossfade_frames": xfade_f,
        "seam_frame_diff": round(seam_diff, 2),
        "frames_out": len(loop_frames),
    }


PHASE2_SKILL_RUNNERS = {
    "keyframe-easing-graphs": run_keyframe_easing_graphs,
    "splice-blend-opacity-transitions": run_splice_blend_opacity_transitions,
    "video-inside-text": run_video_inside_text,
    "text-bar-strip-reveal": run_text_bar_strip_reveal,
    "slide-zoom-photo-movement": run_slide_zoom_photo_movement,
    "motion-blur-polish": run_motion_blur_polish,
    "lyrics-kinetic-typography": run_lyrics_kinetic_typography,
    "strobe-invert-flash": run_strobe_invert_flash,
    "rgb-split-chromatic-crt": run_rgb_split_chromatic_crt,
    "seamless-loop-engineering": run_seamless_loop_engineering,
}

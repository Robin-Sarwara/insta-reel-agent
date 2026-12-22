"""Schema-driven Motion Comic Story Engine (`integration_edit_script.json` -> 1080x1920 MP4).

Reads any Comic Story folder containing:
- `integration_edit_script.json` (timeline, camera motions, transitions, SFX cues, Hinglish/Hindi subtitles)
- Scene PNG/JPG images (`01_scene_..._9x16.png`, etc.)
- Narration voiceover WAV/MP3 (`part_X_voiceover_hi.wav`, etc.)

Generates:
- Supersampled `INTER_CUBIC` smooth camera moves (zoom, pan, dolly, micro-shake, beat impact shake)
- Cinematic transitions (fade, glitch cut, glitch slam, whip pan, impact flash, iris zoom reveal, dissolve)
- Procedural dark synth-noir suspense BGM bed + exact millisecond-synced SFX cues (₹0 cost)
- Bold word-by-word highlighted Hinglish subtitles inside the IG Reels bottom safe zone
"""

from __future__ import annotations

import json
import logging
import math
import re
import subprocess
import wave
from pathlib import Path
from typing import Any, Sequence

import cv2
import numpy as np
from google import genai
from google.genai import types
from PIL import Image, ImageDraw, ImageFont, ImageOps
from pydantic import BaseModel, Field
from scipy.signal import butter, filtfilt

from insta_agent.audio import _force_align_words_mms_onnx
from insta_agent.config import Settings, resolve_ffmpeg_exe
from insta_agent.models import LyricCue, WordTiming

logger = logging.getLogger(__name__)

STORY_W = 1080
STORY_H = 1920
SR = 44100


# ---------------------------------------------------------------------------
# Easing & Camera Transform Helpers
# ---------------------------------------------------------------------------


def _apply_easing(t: float, name: str) -> float:
    t = max(0.0, min(1.0, float(t)))
    low = (name or "ease_in_out").lower()
    if "linear" in low:
        return t
    if "ease_in_out" in low:
        return 4.0 * t * t * t if t < 0.5 else 1.0 - ((-2.0 * t + 2.0) ** 3) / 2.0
    if "ease_in" in low:
        return t * t * 0.85 + (t ** 3) * 0.15
    if "ease_out" in low:
        return 1.0 - (1.0 - t) ** 2.6
    if "pulse" in low:
        return t + 0.08 * math.sin(t * math.pi * 2.0)
    return 0.5 - 0.5 * math.cos(t * math.pi)


def _load_supersampled_bgr(img_path: Path, *, mult: float = 1.30) -> np.ndarray:
    """Load and fit a 9:16 scene image onto a supersampled BGR canvas for jitter-free cubic moves."""
    tw = int(round(STORY_W * mult))
    th = int(round(STORY_H * mult))
    with Image.open(img_path) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
        fitted = ImageOps.fit(im, (tw, th), method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))
    return cv2.cvtColor(np.array(fitted, dtype=np.uint8), cv2.COLOR_RGB2BGR)


def _render_camera_frame(
    src_hi: np.ndarray,
    *,
    scale: float,
    pan_x_norm: float = 0.0,
    pan_y_norm: float = 0.0,
    shake_x_px: float = 0.0,
    shake_y_px: float = 0.0,
    angle_deg: float = 0.0,
) -> np.ndarray:
    """Sub-pixel float64 `INTER_CUBIC` camera transform clamped cleanly inside borders."""
    sh, sw = src_hi.shape[:2]
    z = max(1.0, float(scale))
    base_scale = max(STORY_W / float(sw), STORY_H / float(sh)) * z
    half_w = (STORY_W * 0.5) / base_scale
    half_h = (STORY_H * 0.5) / base_scale
    cx = sw * 0.5 + pan_x_norm * sw * 0.06 - shake_x_px / base_scale
    cy = sh * 0.5 + pan_y_norm * sh * 0.05 - shake_y_px / base_scale
    cx = max(half_w, min(sw - half_w, cx))
    cy = max(half_h, min(sh - half_h, cy))

    if abs(angle_deg) < 0.02:
        mat = np.array(
            [
                [base_scale, 0.0, STORY_W * 0.5 - cx * base_scale],
                [0.0, base_scale, STORY_H * 0.5 - cy * base_scale],
            ],
            dtype=np.float64,
        )
    else:
        mat = cv2.getRotationMatrix2D((cx, cy), angle_deg, base_scale)
        mat[0, 2] += STORY_W * 0.5 - cx
        mat[1, 2] += STORY_H * 0.5 - cy
    return cv2.warpAffine(
        src_hi,
        mat,
        (STORY_W, STORY_H),
        flags=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_REFLECT_101,
    )


def _compute_camera_pose(
    cam_spec: Any,
    prog: float,
    t_sec: float,
    sfx_times_in_scene: Sequence[float],
) -> tuple[float, float, float, float, float]:
    """Return `(scale, pan_x_norm, pan_y_norm, shake_x_px, shake_y_px)` for the current frame."""
    if isinstance(cam_spec, str):
        cam_spec = {"type": cam_spec}
    elif not isinstance(cam_spec, dict):
        cam_spec = {}
    c_type = str(cam_spec.get("type") or "slow_zoom_in").lower()
    s0 = float(cam_spec.get("scale_start", 1.0))
    s1 = float(cam_spec.get("scale_end", 1.10))
    easing = str(cam_spec.get("easing") or "ease_in_out")
    e = _apply_easing(prog, easing)
    scale = s0 + (s1 - s0) * e
    px = 0.0
    py = 0.0
    sx = 0.0
    sy = 0.0

    if "pan_right" in c_type:
        px = -0.35 + 0.70 * e
    elif "pan_left" in c_type:
        px = 0.35 - 0.70 * e
    elif "pan_up" in c_type or "tilt_up" in c_type:
        py = 0.30 - 0.60 * e
    elif "pan_down" in c_type or "tilt_down" in c_type:
        py = -0.30 + 0.60 * e
    elif "face" in c_type:
        py = -0.18 * e
    elif "peephole" in c_type:
        py = -0.05 * e

    if "micro_shake" in c_type:
        sx += math.sin(t_sec * 29.0) * 3.8 + math.cos(t_sec * 43.0) * 2.1
        sy += math.cos(t_sec * 33.0) * 3.2
    elif "pulse" in c_type:
        scale += 0.012 * math.sin(prog * math.pi * 2.0)

    # Damped cinema impact shake triggered right on knocks / booms / blasts / slams!
    if "shake" in c_type or "impact" in c_type:
        for st in sfx_times_in_scene:
            dt = t_sec - st
            if 0.0 <= dt <= 0.42:
                amp = 22.0 * math.exp(-dt / 0.11)
                sx += math.sin(dt * 95.0) * amp
                sy += math.cos(dt * 112.0) * amp * 0.75
                scale += 0.032 * math.exp(-dt / 0.09)
    return scale, px, py, sx, sy


# ---------------------------------------------------------------------------
# Cinematic Transitions
# ---------------------------------------------------------------------------


def _apply_glitch_effect(bgr: np.ndarray, strength: float, seed_val: int) -> np.ndarray:
    """Horizontal scan-slice displacement + RGB chromatic split."""
    s = max(0.0, min(1.0, float(strength)))
    if s < 0.04:
        return bgr
    out = bgr.copy()
    shift_rgb = int(round(18.0 * s))
    if shift_rgb >= 2:
        out[:, shift_rgb:, 2] = bgr[:, :-shift_rgb, 2]
        out[:, :-shift_rgb, 0] = bgr[:, shift_rgb:, 0]
    rng = np.random.default_rng(seed_val)
    n_bands = 5 + int(s * 6)
    for _ in range(n_bands):
        by = int(rng.integers(0, STORY_H - 90))
        bh = int(rng.integers(18, 86))
        dx = int(rng.integers(-int(68 * s), int(68 * s) + 1))
        if dx != 0:
            out[by : by + bh, :] = np.roll(out[by : by + bh, :], dx, axis=1)
    # Subtle scanline flicker
    if s > 0.35:
        out[::4, :, :] = np.clip(out[::4, :, :].astype(np.float32) * (1.0 - 0.18 * s), 0, 255).astype(np.uint8)
    return out


_IRIS_RADIUS_NORM: np.ndarray | None = None


def _render_transition(
    prev_frame: np.ndarray,
    cur_frame: np.ndarray,
    kind: str,
    tp: float,
    frame_idx: int,
) -> np.ndarray:
    """Blend `prev_frame` -> `cur_frame` according to named transition `kind` in `tp in [0,1]`."""
    global _IRIS_RADIUS_NORM
    k = (kind or "hard_cut").lower()
    p = max(0.0, min(1.0, float(tp)))

    if "hard_cut" in k:
        return cur_frame

    if "fade_from_black" in k:
        e = _apply_easing(p, "ease_out")
        return np.clip(cur_frame.astype(np.float32) * e, 0, 255).astype(np.uint8)

    if "fade_to_black" in k:
        e = _apply_easing(p, "ease_in")
        return np.clip(prev_frame.astype(np.float32) * (1.0 - e), 0, 255).astype(np.uint8)

    if "glitch_slam" in k or "glitch" in k:
        base = prev_frame if p < 0.45 else cur_frame
        g_amt = math.sin(p * math.pi)
        out = _apply_glitch_effect(base, g_amt, frame_idx * 17 + 3)
        if "slam" in k and 0.32 <= p <= 0.65:
            fl = (1.0 - abs(p - 0.48) / 0.18) * 0.45
            out = np.clip(out.astype(np.float32) * (1.0 - fl) + 255.0 * fl, 0, 255).astype(np.uint8)
        return out

    if "impact_flash" in k or "flash" in k:
        if p < 0.25:
            fl = p / 0.25
            return np.clip(prev_frame.astype(np.float32) * (1.0 - fl) + 255.0 * fl, 0, 255).astype(np.uint8)
        fl = max(0.0, 1.0 - (p - 0.25) / 0.75) ** 1.4
        return np.clip(cur_frame.astype(np.float32) * (1.0 - fl * 0.85) + 255.0 * (fl * 0.85), 0, 255).astype(np.uint8)

    if "whip_tilt" in k:
        e = _apply_easing(p, "ease_in_out")
        shift_y = int(round(STORY_H * e))
        canvas = np.zeros_like(cur_frame)
        if "up" in k:
            if shift_y < STORY_H:
                canvas[: STORY_H - shift_y, :] = prev_frame[shift_y:, :]
            if shift_y > 0:
                canvas[STORY_H - shift_y :, :] = cur_frame[:shift_y, :]
        else:
            if shift_y < STORY_H:
                canvas[shift_y:, :] = prev_frame[: STORY_H - shift_y, :]
            if shift_y > 0:
                canvas[:shift_y, :] = cur_frame[STORY_H - shift_y :, :]
        blur_k = (int(round(math.sin(p * math.pi) * 29.0)) | 1)
        if blur_k >= 5:
            kern = np.zeros((blur_k, 1), dtype=np.float32)
            kern[:, 0] = 1.0 / blur_k
            canvas = cv2.filter2D(canvas, -1, kern)
        return canvas

    if "whip_pan" in k:
        e = _apply_easing(p, "ease_in_out")
        dir_s = -1 if "left" in k else 1
        shift = int(round(STORY_W * e))
        canvas = np.zeros_like(cur_frame)
        if dir_s < 0:
            if shift < STORY_W:
                canvas[:, : STORY_W - shift] = prev_frame[:, shift:]
            if shift > 0:
                canvas[:, STORY_W - shift :] = cur_frame[:, :shift]
        else:
            if shift < STORY_W:
                canvas[:, shift:] = prev_frame[:, : STORY_W - shift]
            if shift > 0:
                canvas[:, :shift] = cur_frame[:, STORY_W - shift :]
        blur_k = (int(round(math.sin(p * math.pi) * 29.0)) | 1)
        if blur_k >= 5:
            kern = np.zeros((1, blur_k), dtype=np.float32)
            kern[0, :] = 1.0 / blur_k
            canvas = cv2.filter2D(canvas, -1, kern)
        return canvas

    if "iris" in k:
        if _IRIS_RADIUS_NORM is None:
            yy, xx = np.ogrid[0:STORY_H, 0:STORY_W]
            nx = (xx - STORY_W * 0.5) / (STORY_W * 0.5)
            ny = (yy - STORY_H * 0.5) / (STORY_H * 0.5)
            _IRIS_RADIUS_NORM = np.sqrt(nx * nx + ny * ny).astype(np.float32)
        e = _apply_easing(p, "ease_in_out")
        rad = e * 1.48
        m = np.clip((rad - _IRIS_RADIUS_NORM) / 0.08, 0.0, 1.0)[:, :, None]
        out = prev_frame.astype(np.float32) * (1.0 - m) + cur_frame.astype(np.float32) * m
        return np.clip(out, 0, 255).astype(np.uint8)

    # Smooth cross-dissolve fallback
    e = _apply_easing(p, "ease_in_out")
    return cv2.addWeighted(prev_frame, 1.0 - e, cur_frame, e, 0.0)


# ---------------------------------------------------------------------------
# Procedural Dark Synth-Noir BGM & Millisecond-Synced SFX Engine (₹0 cost)
# ---------------------------------------------------------------------------


def _lowpass(sig: np.ndarray, cutoff_hz: float, sr: int = SR, order: int = 3) -> np.ndarray:
    wn = max(0.002, min(0.95, cutoff_hz / (sr * 0.5)))
    b, a = butter(order, wn, btype="low")
    return filtfilt(b, a, sig).astype(np.float32)


def _bandpass(sig: np.ndarray, lo_hz: float, hi_hz: float, sr: int = SR, order: int = 3) -> np.ndarray:
    lo = max(0.002, min(0.90, lo_hz / (sr * 0.5)))
    hi = max(lo + 0.01, min(0.98, hi_hz / (sr * 0.5)))
    b, a = butter(order, [lo, hi], btype="band")
    return filtfilt(b, a, sig).astype(np.float32)


def _mix_into(buf: np.ndarray, clip: np.ndarray, start_sec: float, gain: float) -> None:
    i0 = int(round(start_sec * SR))
    if i0 >= len(buf) or i0 + len(clip) <= 0:
        return
    src_s = max(0, -i0)
    dst_s = max(0, i0)
    n = min(len(clip) - src_s, len(buf) - dst_s)
    if n > 0:
        buf[dst_s : dst_s + n] += clip[src_s : src_s + n] * float(gain)


def _synth_sfx(name: str, rng: np.random.Generator) -> np.ndarray:
    """Synthesize a crisp cinematic procedural SFX waveform matched to `integration_edit_script.json` cue names."""
    low = (name or "").lower()

    if "rain" in low:
        dur = 5.5
        noise = rng.normal(0.0, 0.35, int(SR * dur)).astype(np.float32)
        rain = _bandpass(noise, 450.0, 5200.0)
        env = np.minimum(1.0, np.arange(len(rain)) / (SR * 0.4)) * np.minimum(1.0, np.arange(len(rain))[::-1] / (SR * 0.6))
        return rain * env * 0.45

    if "knock" in low or "thud" in low:
        dur = 0.65
        t = np.linspace(0.0, dur, int(SR * dur), endpoint=False, dtype=np.float32)
        # Heavy steel door thud: fast punchy low drop + metallic ring
        f_inst = 135.0 * np.exp(-t * 18.0) + 48.0
        body = np.sin(2.0 * np.pi * np.cumsum(f_inst) / SR) * np.exp(-t * 9.5)
        metal = (np.sin(2.0 * np.pi * 240.0 * t) * 0.30 + np.sin(2.0 * np.pi * 412.0 * t) * 0.16) * np.exp(-t * 14.0)
        hit = _lowpass(rng.normal(0.0, 0.8, len(t)).astype(np.float32), 1100.0) * np.exp(-t * 36.0)
        return np.tanh((body * 0.95 + metal * 0.55 + hit * 0.55) * 1.4).astype(np.float32)

    if "braam" in low or "horror" in low or "slam" in low:
        dur = 2.6
        t = np.linspace(0.0, dur, int(SR * dur), endpoint=False, dtype=np.float32)
        env = np.minimum(1.0, t / 0.03) * np.exp(-t * 0.95)
        # Classic dark cinematic brassy detuned BRAAM chord (D1 / A1 / F2)
        s = (
            np.sin(2.0 * np.pi * 36.7 * t) * 0.70
            + np.sin(2.0 * np.pi * 55.0 * t) * 0.45
            + np.sin(2.0 * np.pi * 73.4 * t) * 0.40
            + np.sin(2.0 * np.pi * 74.1 * t) * 0.38
            + np.sin(2.0 * np.pi * 110.2 * t) * 0.25
        )
        return np.tanh(_lowpass(s * env, 480.0) * 2.1).astype(np.float32) * 0.85

    if "sub_bass" in low or "boom" in low or "drop" in low or "impact" in low or "hit" in low or "shockwave" in low:
        dur = 1.65
        t = np.linspace(0.0, dur, int(SR * dur), endpoint=False, dtype=np.float32)
        freq = 128.0 * np.exp(-t * 9.0) + 33.0
        sig = np.sin(2.0 * np.pi * np.cumsum(freq) / SR) * np.exp(-t * 2.4)
        atk = _lowpass(rng.normal(0.0, 0.5, len(t)).astype(np.float32), 600.0) * np.exp(-t * 28.0)
        return np.tanh((sig * 1.1 + atk * 0.35) * 1.3).astype(np.float32) * 0.82

    if "static" in low or "crackle" in low or "spark" in low or "electric" in low or "glitch" in low:
        dur = 0.75 if "burst" in low else 0.55
        noise = rng.normal(0.0, 0.45, int(SR * dur)).astype(np.float32)
        cr = _bandpass(noise, 900.0, 6200.0)
        pulses = (rng.random(len(cr)) > 0.996).astype(np.float32)
        env = np.exp(-np.linspace(0.0, 2.2, len(cr)))
        return np.clip((cr * 0.65 + pulses * 0.8) * env, -1.0, 1.0).astype(np.float32)

    if "click" in low or "power" in low:
        dur = 1.3
        t = np.linspace(0.0, dur, int(SR * dur), endpoint=False, dtype=np.float32)
        click = _bandpass(rng.normal(0.0, 1.0, len(t)).astype(np.float32), 1400.0, 4800.0) * np.exp(-t * 95.0)
        hum = np.sin(2.0 * np.pi * 60.0 * t) * 0.25 + np.sin(2.0 * np.pi * 120.0 * t) * 0.14
        hum_env = np.minimum(1.0, np.maximum(0.0, (t - 0.08) / 0.35)) * np.exp(-np.maximum(0.0, t - 0.5) * 1.8)
        return np.clip(click * 0.75 + hum * hum_env, -1.0, 1.0).astype(np.float32)

    if "laser" in low or "plasma" in low:
        dur = 0.85
        t = np.linspace(0.0, dur, int(SR * dur), endpoint=False, dtype=np.float32)
        f = 1650.0 * np.exp(-t * 8.5) + 180.0
        zap = np.sin(2.0 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 6.5)
        cr = _bandpass(rng.normal(0.0, 0.45, len(t)).astype(np.float32), 1400.0, 5800.0) * np.exp(-t * 14.0)
        return np.clip((zap * 0.72 + cr * 0.35), -1.0, 1.0).astype(np.float32)

    if "chime" in low or "shimmer" in low or "emotional" in low:
        dur = 2.0
        t = np.linspace(0.0, dur, int(SR * dur), endpoint=False, dtype=np.float32)
        env = np.minimum(1.0, t / 0.05) * np.exp(-t * 1.45)
        bell = (
            np.sin(2.0 * np.pi * 587.33 * t) * 0.38
            + np.sin(2.0 * np.pi * 880.00 * t) * 0.28
            + np.sin(2.0 * np.pi * 1174.66 * t) * 0.16
        )
        return np.clip(bell * env, -1.0, 1.0).astype(np.float32) * 0.70

    if "thunder" in low or "tear" in low:
        dur = 2.4
        t = np.linspace(0.0, dur, int(SR * dur), endpoint=False, dtype=np.float32)
        rumble = _lowpass(rng.normal(0.0, 0.9, len(t)).astype(np.float32), 340.0) * np.exp(-t * 1.15)
        crack = _bandpass(rng.normal(0.0, 0.95, len(t)).astype(np.float32), 800.0, 4600.0) * np.exp(-t * 14.0)
        return np.tanh((rumble * 0.95 + crack * 0.55) * 1.5).astype(np.float32) * 0.85

    if "tick" in low or "clock" in low:
        dur = 1.6
        buf = np.zeros(int(SR * dur), dtype=np.float32)
        for rep, g in ((0.0, 0.80), (0.50, 0.55), (0.95, 0.35), (1.30, 0.20)):
            n_t = int(SR * 0.06)
            t = np.linspace(0.0, 0.06, n_t, endpoint=False, dtype=np.float32)
            tk = (np.sin(2.0 * np.pi * 2450.0 * t) * 0.6 + np.sin(2.0 * np.pi * 4100.0 * t) * 0.35) * np.exp(-t * 75.0)
            _mix_into(buf, tk, rep, g)
        return buf

    if "riser" in low or "swell" in low or "portal" in low or "rift" in low:
        dur = 2.0
        t = np.linspace(0.0, dur, int(SR * dur), endpoint=False, dtype=np.float32)
        f = 75.0 * (4.2 ** (t / dur))
        tone = np.sin(2.0 * np.pi * np.cumsum(f) / SR) * 0.45 + np.sin(2.0 * np.pi * np.cumsum(f * 1.498) / SR) * 0.22
        env = ((t / dur) ** 1.6) * np.minimum(1.0, (dur - t) / 0.12)
        air = _bandpass(rng.normal(0.0, 0.3, len(t)).astype(np.float32), 500.0, 4000.0) * env * 0.35
        return np.clip((tone * env + air), -1.0, 1.0).astype(np.float32) * 0.72

    if "drone" in low or "echo" in low or "freeze" in low:
        dur = 2.4
        t = np.linspace(0.0, dur, int(SR * dur), endpoint=False, dtype=np.float32)
        env = np.sin((t / dur) * math.pi) ** 0.85
        d = np.sin(2.0 * np.pi * 55.0 * t) * 0.55 + np.sin(2.0 * np.pi * 82.4 * t) * 0.30 + np.sin(2.0 * np.pi * 55.8 * t) * 0.25
        return _lowpass(d * env, 240.0) * 0.75

    if "hiss" in low or "steam" in low or "breath" in low or "whoosh" in low or "wind" in low:
        dur = 1.25
        t = np.linspace(0.0, dur, int(SR * dur), endpoint=False, dtype=np.float32)
        noise = rng.normal(0.0, 0.5, len(t)).astype(np.float32)
        hi = _bandpass(noise, 1200.0, 7200.0) if "hiss" in low or "steam" in low else _bandpass(noise, 350.0, 2600.0)
        env = np.sin((t / dur) * math.pi) ** 1.2
        return np.clip(hi * env * 0.65, -1.0, 1.0).astype(np.float32)

    if "footstep" in low or "creak" in low or "step" in low:
        dur = 1.5
        buf = np.zeros(int(SR * dur), dtype=np.float32)
        for st_t, g in ((0.0, 0.65), (0.62, 0.55), (1.18, 0.45)):
            n_t = int(SR * 0.14)
            t = np.linspace(0.0, 0.14, n_t, endpoint=False, dtype=np.float32)
            step = _lowpass(rng.normal(0.0, 0.9, n_t).astype(np.float32), 420.0) * np.exp(-t * 28.0)
            _mix_into(buf, step, st_t, g)
        return buf

    # Default subtle cinematic accent
    dur = 0.7
    t = np.linspace(0.0, dur, int(SR * dur), endpoint=False, dtype=np.float32)
    return (np.sin(2.0 * np.pi * 82.0 * t) * np.exp(-t * 4.0) * 0.45).astype(np.float32)


def _synth_noir_bgm(total_dur: float, *, peak_sec: float | None = None) -> np.ndarray:
    """Synthesize a rich, tense, pulsing dark synth-noir thriller BGM bed (44.1kHz mono)."""
    n = max(1, int(round(total_dur * SR)))
    t = np.linspace(0.0, total_dur, n, endpoint=False, dtype=np.float32)
    # Dark D-minor / Phrygian tension pad
    pad = (
        np.sin(2.0 * np.pi * 36.71 * t) * 0.34
        + np.sin(2.0 * np.pi * 55.00 * t) * 0.22
        + np.sin(2.0 * np.pi * 73.42 * t) * 0.20
        + np.sin(2.0 * np.pi * 77.78 * t) * 0.14  # Eb minor-second eerie noir tension!
        + np.sin(2.0 * np.pi * 110.0 * t) * 0.12
    )
    # Subtle pulsing 108 BPM suspense heartbeat / bass arpeggio
    beat_hz = 108.0 / 60.0
    pulse = 0.58 + 0.42 * (np.maximum(0.0, np.sin(2.0 * np.pi * beat_hz * t)) ** 3.2)
    pad_lp = _lowpass(pad * pulse, 280.0)

    # Gradual suspense build toward the cliffhanger peak
    p_t = peak_sec if peak_sec is not None else total_dur * 0.80
    build = np.where(t < p_t, 0.55 + 0.55 * (t / max(1.0, p_t)), 0.72 * np.exp(-(t - p_t) / 4.0) + 0.25)
    fade_in = np.minimum(1.0, t / 0.8)
    fade_out = np.minimum(1.0, (total_dur - t) / 0.7)
    return np.clip(pad_lp * build * fade_in * fade_out * 0.72, -1.0, 1.0).astype(np.float32)


def _load_wav_mono_44k(ffmpeg_exe: str, src: Path, tmp_wav: Path) -> np.ndarray:
    subprocess.run(
        [ffmpeg_exe, "-y", "-loglevel", "error", "-i", str(src), "-ac", "1", "-ar", str(SR), str(tmp_wav)],
        check=True,
    )
    with wave.open(str(tmp_wav), "rb") as wf:
        raw = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    return raw


def _normalize_sfx_cues(raw_cues: Any, scene_start: float, scene_end: float) -> list[dict[str, Any]]:
    """Normalize heterogeneous Gemini `sfx_cues` formats into `{"time_sec", "sfx", "volume_db"}` dicts.

    Supports:
    - Plain strings: `["howling_polar_wind", "snow_boots_crunch"]` (evenly spaced across the scene)
    - Dicts with relative offsets: `{"offset_sec": 1.2, "sfx": "...", "volume_db": -8.0}` or `time_offset_sec`
    - Dicts with absolute timestamps: `{"time_sec": 6.5, "sfx": "...", "volume_db": -12.0}`
    """
    if not raw_cues:
        return []
    if isinstance(raw_cues, str):
        items: list[Any] = [raw_cues]
    elif isinstance(raw_cues, (list, tuple)):
        items = list(raw_cues)
    else:
        return []

    str_positions = [i for i, it in enumerate(items) if isinstance(it, str) and it.strip()]
    str_count = len(str_positions)
    str_rank = {pos: rank for rank, pos in enumerate(str_positions)}
    span_start = float(scene_start) + 0.15
    span_end = max(span_start, float(scene_end) - 0.5)

    out: list[dict[str, Any]] = []
    for idx, cue in enumerate(items):
        if isinstance(cue, str):
            cue_name = cue.strip()
            if not cue_name:
                continue
            if str_count <= 1:
                cue_t = span_start
            else:
                frac = str_rank[idx] / float(str_count - 1)
                cue_t = span_start + (span_end - span_start) * frac
            out.append({"time_sec": round(max(0.0, cue_t), 3), "sfx": cue_name, "volume_db": -10.0})
            continue

        if not isinstance(cue, dict):
            continue

        cue_name = ""
        for k in ("sfx", "name", "sound", "cue", "type"):
            val = cue.get(k)
            if isinstance(val, str) and val.strip():
                cue_name = val.strip()
                break
        if not cue_name:
            continue

        cue_t: float | None = None
        for k in ("time_sec", "time", "at_sec", "start_sec"):
            if cue.get(k) is not None:
                try:
                    cue_t = float(cue[k])
                    break
                except (TypeError, ValueError):
                    pass
        if cue_t is None:
            for k in ("offset_sec", "time_offset_sec"):
                if cue.get(k) is not None:
                    try:
                        cue_t = float(scene_start) + float(cue[k])
                        break
                    except (TypeError, ValueError):
                        pass
        if cue_t is None:
            cue_t = float(scene_start)

        vol_db = -8.0
        if cue.get("volume_db") is not None:
            try:
                vol_db = float(cue["volume_db"])
            except (TypeError, ValueError):
                vol_db = -8.0

        out.append({"time_sec": round(max(0.0, cue_t), 3), "sfx": cue_name, "volume_db": vol_db})
    return out


def _normalize_transition_name(val: Any, default: str) -> str:
    if isinstance(val, dict):
        for k in ("type", "name"):
            v = val.get(k)
            if isinstance(v, str) and v.strip():
                return v.strip()
        return default
    if isinstance(val, str) and val.strip():
        return val.strip()
    return default


def normalize_story_timeline(timeline: Sequence[dict[str, Any]], total_dur: float) -> list[dict[str, Any]]:
    """Normalize schema drift across Gemini-generated `integration_edit_script.json` timelines."""
    out: list[dict[str, Any]] = []
    cursor = 0.0
    for i, raw_sc in enumerate(timeline):
        sc = dict(raw_sc)
        raw_sn = sc.get("scene_number") or sc.get("scene_index") or sc.get("panel_index") or (i + 1)
        try:
            sc["scene_number"] = int(raw_sn)
        except (TypeError, ValueError):
            sc["scene_number"] = i + 1

        try:
            start_sec = float(sc["start_sec"]) if sc.get("start_sec") is not None else cursor
        except (TypeError, ValueError):
            start_sec = cursor
        if sc.get("end_sec") is not None:
            try:
                end_sec = float(sc["end_sec"])
            except (TypeError, ValueError):
                end_sec = start_sec + 5.0
        elif sc.get("duration_sec") is not None:
            try:
                end_sec = start_sec + float(sc["duration_sec"])
            except (TypeError, ValueError):
                end_sec = start_sec + 5.0
        else:
            end_sec = total_dur if i == len(timeline) - 1 else start_sec + 5.0
        if end_sec < start_sec:
            end_sec = start_sec
        sc["start_sec"] = round(start_sec, 3)
        sc["end_sec"] = round(end_sec, 3)
        sc["duration_sec"] = round(end_sec - start_sec, 3)
        cursor = end_sec

        cm = sc.get("camera_motion")
        if isinstance(cm, str) and cm.strip():
            sc["camera_motion"] = {
                "type": cm.strip(),
                "scale_start": 1.0,
                "scale_end": 1.10,
                "easing": "ease_in_out",
            }
        elif isinstance(cm, dict):
            sc["camera_motion"] = dict(cm)
        else:
            sc["camera_motion"] = {
                "type": "slow_zoom_in",
                "scale_start": 1.0,
                "scale_end": 1.10,
                "easing": "ease_in_out",
            }

        sc["transition_in"] = _normalize_transition_name(sc.get("transition_in"), "hard_cut")
        sc["transition_out"] = _normalize_transition_name(sc.get("transition_out"), "cross_dissolve")
        sc["sfx_cues"] = _normalize_sfx_cues(sc.get("sfx_cues"), start_sec, end_sec)
        out.append(sc)
    return out


def build_story_audio_mix(
    ffmpeg_exe: str,
    *,
    voiceover_path: Path,
    timeline: Sequence[dict[str, Any]],
    total_dur: float,
    out_m4a: Path,
    work_dir: Path,
    bgm_volume_db: float = -16.0,
) -> Path:
    """Mix narrator voiceover + ducked suspense BGM bed + exact millisecond-synced SFX cues."""
    work_dir.mkdir(parents=True, exist_ok=True)
    vo_wav = work_dir / "_vo_44k.wav"
    vo = _load_wav_mono_44k(ffmpeg_exe, voiceover_path, vo_wav)
    n_total = max(len(vo), int(round(total_dur * SR)))

    vo_buf = np.zeros(n_total, dtype=np.float32)
    vo_buf[: len(vo)] = vo
    # Gentle voice peak normalization so narration always sits crisp and loud upfront
    vo_peak = float(np.max(np.abs(vo_buf))) if vo_buf.size else 1.0
    if vo_peak > 1e-4:
        vo_buf = vo_buf * (0.88 / vo_peak)

    # Smooth voice-activity ducking envelope for BGM (-3.5dB extra dip while narrator speaks!)
    env_win = int(SR * 0.08)
    vo_energy = np.convolve(np.abs(vo_buf), np.ones(env_win, dtype=np.float32) / env_win, mode="same")
    duck = np.where(vo_energy > 0.035, 0.68, 1.0).astype(np.float32)

    bgm_gain = 10.0 ** (float(bgm_volume_db) / 20.0)
    bgm = _synth_noir_bgm(n_total / float(SR), peak_sec=total_dur * 0.78) * bgm_gain * duck

    sfx_buf = np.zeros(n_total, dtype=np.float32)
    rng = np.random.default_rng(42)
    for sc in timeline:
        sc_start = float(sc.get("start_sec", 0.0))
        sc_end = float(sc.get("end_sec", sc_start + 10.0))
        for cue in _normalize_sfx_cues(sc.get("sfx_cues"), sc_start, sc_end):
            cue_t = float(cue["time_sec"])
            cue_name = str(cue["sfx"])
            vol_db = float(cue["volume_db"])
            gain = min(0.95, 10.0 ** (vol_db / 20.0)) * 0.68
            if "rain" in cue_name.lower():
                # Loop subtle rain gently across the opening atmospheric scene (up to 18s!)
                rain_clip = _synth_sfx(cue_name, rng)
                t_r = cue_t
                rep_i = 0
                while t_r < min(sc_end + 4.0, cue_t + 22.0):
                    _mix_into(sfx_buf, rain_clip, t_r, gain * (1.0 if rep_i == 0 else 0.78))
                    t_r += 4.6
                    rep_i += 1
            else:
                _mix_into(sfx_buf, _synth_sfx(cue_name, rng), cue_t, gain)

    mixed = np.tanh((vo_buf + bgm + sfx_buf) * 1.08) * 0.92
    pcm = np.clip(mixed * 32767.0, -32767, 32767).astype(np.int16)
    mix_wav = work_dir / "_story_mix.wav"
    with wave.open(str(mix_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())

    subprocess.run(
        [
            ffmpeg_exe,
            "-y",
            "-loglevel",
            "error",
            "-i",
            str(mix_wav),
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            str(out_m4a),
        ],
        check=True,
    )
    return out_m4a


# ---------------------------------------------------------------------------
# Verbatim Audio Transcription & 20ms MMS-300M Forced Alignment
# ---------------------------------------------------------------------------


class StoryPhraseCue(BaseModel):
    scene_number: int = Field(default=1, description="1-based scene number whose artwork matches this spoken phrase.")
    start_sec: float = Field(default=0.0, description="Exact start second in the voiceover audio.")
    end_sec: float = Field(default=1.0, description="Exact end second in the voiceover audio.")
    text: str = Field(default="", description="Exact verbatim spoken words in natural Romanized Hinglish / English (ZERO Devanagari).")


class StoryTranscriptPlan(BaseModel):
    phrases: list[StoryPhraseCue] = Field(default_factory=list)


def _normalize_hinglish_for_mms(text: str) -> str:
    """Convert digits/punctuation into clean speakable tokens while keeping display text readable."""
    cleaned = str(text or "").strip()
    cleaned = cleaned.replace("—", " ").replace("–", " ").replace('"', "").replace("'", "")
    cleaned = " ".join(cleaned.split())
    return cleaned


def _transcribe_story_audio_verbatim(
    settings: Settings,
    *,
    ffmpeg_exe: str,
    voiceover_path: Path,
    timeline: Sequence[dict[str, Any]],
    total_dur: float,
    work_dir: Path,
) -> list[StoryPhraseCue]:
    """Listen directly to the actual voiceover audio and return verbatim Hinglish phrases + real timestamps."""
    if not settings.has_gemini:
        return []
    mp3_path = work_dir / "_vo_transcribe.mp3"
    subprocess.run(
        [ffmpeg_exe, "-y", "-loglevel", "error", "-i", str(voiceover_path), "-ac", "1", "-ar", "16000", "-b:a", "48k", str(mp3_path)],
        check=True,
    )
    scene_guide = "\n".join(
        f"- Scene {sc.get('scene_number', i + 1)}: ({sc.get('image_file', '')}) — script idea: {str(sc.get('subtitle_hinglish') or sc.get('voiceover_hindi') or '')[:110]}"
        for i, sc in enumerate(timeline)
    )
    prompt = f"""
You are a professional subtitle sync engineer for a Hindi/Hinglish Motion Comic Reel ({total_dur:.2f}s total).
Listen carefully to the ENTIRE voiceover audio from 0.00s to {total_dur:.2f}s!

Rules (CRITICAL):
1. Transcribe EVERY SINGLE SPOKEN WORD VERBATIM from start to end in clean, natural Romanized Hinglish / English (ZERO Devanagari!). Spell names accurately using the scene guide below (e.g. Neo-Veridia, Kael Vance, Chrono-Enforcers, Mara).
2. Break the transcript into short, punchy subtitle phrases of **3 to 6 words each** (matching natural speaker breaths & pauses!).
3. Provide accurate `start_sec` and `end_sec` (within 0.00..{total_dur:.2f}) matching when each phrase is ACTUALLY spoken in the audio (strictly chronological, non-overlapping!).
4. Assign `scene_number` (1..{len(timeline)}) indicating which comic scene artwork from the guide below matches that spoken phrase!
5. Spell numbers in natural Hinglish words OR crisp digits matching spoken audio — do NOT skip or summarize ANY sentence!

Scene guide (for spelling & `scene_number` matching ONLY — ALWAYS trust the actual audio words & timings!):
{scene_guide}

Return JSON matching `StoryTranscriptPlan`.
"""
    client = genai.Client(api_key=settings.gemini_api_key)
    for model_name in ("gemini-2.5-flash", settings.gemini_video_editor_model, settings.gemini_text_model):
        if not model_name:
            continue
        try:
            res = client.models.generate_content(
                model=model_name,
                contents=[
                    types.Part.from_bytes(data=mp3_path.read_bytes(), mime_type="audio/mpeg"),
                    prompt,
                ],
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=StoryTranscriptPlan,
                    temperature=0.0,
                ),
            )
            plan = StoryTranscriptPlan.model_validate_json(res.text)
            valid: list[StoryPhraseCue] = []
            prev_end = 0.0
            for ph in plan.phrases:
                txt = " ".join(str(ph.text or "").split())
                if not txt:
                    continue
                s_t = max(prev_end, min(total_dur - 0.15, float(ph.start_sec)))
                e_t = max(s_t + 0.18, min(total_dur, float(ph.end_sec)))
                sc_n = max(1, min(len(timeline), int(ph.scene_number or 1)))
                valid.append(StoryPhraseCue(scene_number=sc_n, start_sec=round(s_t, 3), end_sec=round(e_t, 3), text=txt))
                prev_end = s_t + 0.08
            if valid:
                logger.info("Transcribed %d verbatim Hinglish subtitle phrases from '%s' via %s", len(valid), voiceover_path.name, model_name)
                return valid
        except Exception as exc:
            logger.warning("Story verbatim transcription failed on %s: %s", model_name, exc)
    return []


def align_story_phrases_word_by_word(
    settings: Settings,
    *,
    ffmpeg_exe: str,
    voiceover_path: Path,
    phrases: Sequence[StoryPhraseCue],
    total_dur: float,
    work_dir: Path,
) -> list[tuple[float, float, list[str], int]]:
    """Run Meta MMS-300M 20ms CTC forced alignment on chunked audio windows for rock-solid word sync!

    Returns `(word_start_sec, word_end_sec, chunk_words, active_word_idx)` tuples.
    """
    if not phrases:
        return []

    # Group phrases into ~18-24s windows for blazing fast & drift-free MMS-300M CTC Viterbi alignment!
    windows: list[list[StoryPhraseCue]] = []
    cur_win: list[StoryPhraseCue] = []
    win_start = phrases[0].start_sec
    for ph in phrases:
        if cur_win and (ph.end_sec - win_start > 22.0 or len(cur_win) >= 8):
            windows.append(cur_win)
            cur_win = [ph]
            win_start = ph.start_sec
        else:
            cur_win.append(ph)
    if cur_win:
        windows.append(cur_win)

    all_entries: list[tuple[float, float, list[str], int]] = []
    for wi, win in enumerate(windows):
        # Add generous +/-0.45s acoustic margin so first/last syllables never clip
        w_t0 = max(0.0, win[0].start_sec - 0.45)
        w_t1 = min(total_dur, win[-1].end_sec + 0.55)
        w_dur = max(0.5, w_t1 - w_t0)
        slice_wav = work_dir / f"_align_win_{wi:02d}.wav"
        try:
            subprocess.run(
                [
                    ffmpeg_exe,
                    "-y",
                    "-loglevel",
                    "error",
                    "-ss",
                    f"{w_t0:.3f}",
                    "-t",
                    f"{w_dur:.3f}",
                    "-i",
                    str(voiceover_path),
                    "-ac",
                    "1",
                    "-ar",
                    "16000",
                    str(slice_wav),
                ],
                check=True,
            )
            clean_lines = [_normalize_hinglish_for_mms(ph.text) for ph in win]
            cues: list[LyricCue] = _force_align_words_mms_onnx(
                slice_wav,
                clean_lines,
                settings=settings,
                duration_sec=w_dur,
            )
        except Exception as exc:
            logger.warning("MMS-300M window %d align failed (%s); using phrase bounds.", wi, exc)
            cues = []

        if cues and len(cues) == len(win):
            for ph, cue in zip(win, cues):
                disp_words = ph.text.split()
                if not disp_words:
                    continue
                if len(cue.words) == len(disp_words):
                    for idx_w, wt in enumerate(cue.words):
                        ws = round(w_t0 + float(wt.start_sec), 3)
                        we = round(max(ws + 0.08, w_t0 + float(wt.end_sec)), 3)
                        all_entries.append((ws, we, disp_words, idx_w))
                else:
                    # Map aligned phrase bounds proportionally across original display words
                    c_s = w_t0 + float(cue.start_sec)
                    c_e = max(c_s + 0.25, w_t0 + float(cue.end_sec))
                    step = (c_e - c_s) / len(disp_words)
                    for idx_w in range(len(disp_words)):
                        all_entries.append((round(c_s + idx_w * step, 3), round(c_s + (idx_w + 1) * step, 3), disp_words, idx_w))
        else:
            # Fallback to exact Gemini phrase bounds when MMS-300M isn't available locally
            for ph in win:
                disp_words = ph.text.split()
                if not disp_words:
                    continue
                c_s = float(ph.start_sec)
                c_e = max(c_s + 0.25, float(ph.end_sec))
                step = (c_e - c_s) / len(disp_words)
                for idx_w in range(len(disp_words)):
                    all_entries.append((round(c_s + idx_w * step, 3), round(c_s + (idx_w + 1) * step, 3), disp_words, idx_w))

    # Guarantee strictly chronological, non-flickering word spans across phrase joins!
    all_entries.sort(key=lambda x: x[0])
    smoothed: list[tuple[float, float, list[str], int]] = []
    for i, (ws, we, cw, ai) in enumerate(all_entries):
        if i + 1 < len(all_entries):
            nxt_ws = all_entries[i + 1][0]
            # Extend slightly across tiny inter-word breath gaps (<= 0.35s) for silky reading
            we_adj = max(we, nxt_ws) if (nxt_ws - we) <= 0.35 else we
            we_adj = min(we_adj, max(ws + 0.05, nxt_ws))
        else:
            we_adj = min(total_dur, max(we, ws + 0.35))
        smoothed.append((ws, we_adj, cw, ai))
    return smoothed


def snap_timeline_to_spoken_scenes(
    timeline: Sequence[dict[str, Any]],
    phrases: Sequence[StoryPhraseCue],
    total_dur: float,
) -> list[dict[str, Any]]:
    """Gently realign scene cut boundaries to the ACTUAL first spoken timestamp of each scene."""
    if not phrases or len(timeline) < 2:
        return [dict(sc) for sc in timeline]

    # Earliest phrase belonging to each scene_number
    first_by_scene: dict[int, float] = {}
    for ph in phrases:
        sn = int(ph.scene_number)
        if sn not in first_by_scene:
            first_by_scene[sn] = float(ph.start_sec)

    out = [dict(sc) for sc in timeline]
    orig_bounds = [
        (float(sc.get("start_sec", 0.0)), float(sc.get("end_sec", total_dur)))
        for sc in out
    ]
    out[0]["start_sec"] = 0.0
    prev_cut = 0.0
    for i in range(1, len(out)):
        sn = int(out[i].get("scene_number") or out[i].get("scene_index") or out[i].get("panel_index") or (i + 1))
        orig_t = float(out[i].get("start_sec", prev_cut + 2.0))
        real_t = first_by_scene.get(sn)
        if real_t is not None and real_t > prev_cut + 1.2 and real_t < total_dur - 0.8 and abs(real_t - orig_t) <= 10.0:
            new_cut = round(real_t, 2)
        else:
            new_cut = round(max(prev_cut + 1.2, min(total_dur - 0.8, orig_t)), 2)
        out[i - 1]["end_sec"] = new_cut
        out[i - 1]["duration_sec"] = round(new_cut - float(out[i - 1]["start_sec"]), 2)
        out[i]["start_sec"] = new_cut
        prev_cut = new_cut
    out[-1]["end_sec"] = round(total_dur, 2)
    out[-1]["duration_sec"] = round(total_dur - float(out[-1]["start_sec"]), 2)

    # Shift normalized SFX cue timestamps by each scene's cut delta so cues stay synced!
    for sc, (orig_s, orig_e) in zip(out, orig_bounds):
        new_s = float(sc["start_sec"])
        new_e = float(sc["end_sec"])
        delta = new_s - orig_s
        norm_cues = _normalize_sfx_cues(sc.get("sfx_cues"), orig_s, orig_e)
        shifted: list[dict[str, Any]] = []
        for cue in norm_cues:
            new_t = max(new_s, min(new_e, float(cue["time_sec"]) + delta))
            shifted.append({**cue, "time_sec": round(new_t, 3)})
        sc["sfx_cues"] = shifted
    return out


# ---------------------------------------------------------------------------
# Bold Word-by-Word Highlighted Hinglish Subtitles (Safe Zone!)
# ---------------------------------------------------------------------------


def _wrap_words_to_lines(words: list[str], font: ImageFont.FreeTypeFont, draw: ImageDraw.ImageDraw, max_w: int) -> list[list[str]]:
    lines: list[list[str]] = []
    cur: list[str] = []
    for w in words:
        test = " ".join([*cur, w])
        bb = draw.textbbox((0, 0), test, font=font)
        if cur and (bb[2] - bb[0]) > max_w:
            lines.append(cur)
            cur = [w]
        else:
            cur.append(w)
    if cur:
        lines.append(cur)
    return lines


def _render_subtitle_chunk_rgba(
    words: list[str],
    active_idx: int,
    *,
    font: ImageFont.FreeTypeFont,
    y_offset_pct: float = 18.0,
) -> np.ndarray:
    """Render a crisp translucent-pill subtitle block with active word glowing amber-gold."""
    # Draw strictly onto a bottom strip canvas (fast!) then return (strip_bgra, y_top)
    strip_h = 340
    canvas = Image.new("RGBA", (STORY_W, strip_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    max_text_w = int(STORY_W * 0.84)
    lines = _wrap_words_to_lines(words, font, draw, max_text_w)
    if not lines:
        return np.zeros((1, STORY_W, 4), dtype=np.uint8)

    line_h = 68
    total_h = len(lines) * line_h
    pad_x, pad_y = 28, 18
    # Measure widest line for snug dark frosted pill
    widest = max(draw.textbbox((0, 0), " ".join(ln), font=font)[2] for ln in lines)
    box_x0 = max(32, (STORY_W - widest) // 2 - pad_x)
    box_x1 = min(STORY_W - 32, (STORY_W + widest) // 2 + pad_x)
    y_base = max(12, (strip_h - total_h) // 2)
    draw.rounded_rectangle(
        [box_x0, y_base - pad_y, box_x1, y_base + total_h - 6 + pad_y],
        radius=20,
        fill=(6, 9, 14, 152),
    )

    global_i = 0
    for li, ln in enumerate(lines):
        line_str = " ".join(ln)
        lw = draw.textbbox((0, 0), line_str, font=font)[2]
        x = (STORY_W - lw) // 2
        y = y_base + li * line_h
        for w_i, w_tok in enumerate(ln):
            is_active = global_i == active_idx
            fill_col = (255, 212, 72, 255) if is_active else (246, 248, 250, 255)
            # Crisp dark outline shadow for pop readability
            draw.text((x, y + 3), w_tok, font=font, fill=(0, 0, 0, 220))
            draw.text((x, y), w_tok, font=font, fill=fill_col, stroke_width=2, stroke_fill=(0, 0, 0, 215))
            space_w = draw.textbbox((0, 0), w_tok + " ", font=font)[2]
            x += space_w
            global_i += 1

    rgba = np.array(canvas, dtype=np.uint8)
    bgr = cv2.cvtColor(rgba[:, :, :3], cv2.COLOR_RGB2BGR)
    return np.dstack([bgr, rgba[:, :, 3]])


def _composite_strip(frame_bgr: np.ndarray, strip_bgra: np.ndarray, y_top: int) -> np.ndarray:
    sh = strip_bgra.shape[0]
    y0 = max(0, min(STORY_H - sh, y_top))
    roi = frame_bgr[y0 : y0 + sh, :].astype(np.float32)
    a = (strip_bgra[:, :, 3:4].astype(np.float32)) / 255.0
    fg = strip_bgra[:, :, :3].astype(np.float32)
    frame_bgr[y0 : y0 + sh, :] = np.clip(roi * (1.0 - a) + fg * a, 0, 255).astype(np.uint8)
    return frame_bgr


# ---------------------------------------------------------------------------
# Public Entry Point
# ---------------------------------------------------------------------------


def expand_long_scenes_with_subcuts(
    timeline: Sequence[dict[str, Any]],
    *,
    max_scene_sec: float = 6.8,
) -> list[dict[str, Any]]:
    """Split long comic scenes (> `max_scene_sec`) into dynamic wide -> medium -> detail punch-in sub-cuts!

    Keeps the exact same artwork & audio duration while changing framing every ~3.5-5.5s so 1-2 min
    stories feel crisp and cinematic with zero static drag (skips endcards automatically).
    """
    sub_camera_cycle: tuple[dict[str, Any], ...] = (
        {"type": "slow_zoom_in", "scale_start": 1.00, "scale_end": 1.09, "easing": "ease_in_out"},
        {"type": "dramatic_push_in_on_face", "scale_start": 1.18, "scale_end": 1.26, "easing": "ease_out"},
        {"type": "pan_right", "scale_start": 1.14, "scale_end": 1.20, "easing": "ease_in_out"},
        {"type": "slow_zoom_out", "scale_start": 1.22, "scale_end": 1.06, "easing": "ease_in_out"},
        {"type": "pan_left", "scale_start": 1.15, "scale_end": 1.22, "easing": "ease_in_out"},
    )
    expanded: list[dict[str, Any]] = []
    for sc in timeline:
        t0 = float(sc["start_sec"])
        t1 = float(sc["end_sec"])
        dur_s = max(0.0, t1 - t0)
        img_low = str(sc.get("image_file") or "").lower()
        if dur_s <= max_scene_sec or "endcard" in img_low:
            expanded.append(dict(sc))
            continue

        n_cuts = max(2, int(math.ceil(dur_s / 5.2)))
        cut_dur = dur_s / float(n_cuts)
        sfx_all = _normalize_sfx_cues(sc.get("sfx_cues"), t0, t1)
        for ci in range(n_cuts):
            st = round(t0 + ci * cut_dur, 3)
            en = round(t1 if ci == n_cuts - 1 else (t0 + (ci + 1) * cut_dur), 3)
            sub_sc = dict(sc)
            sub_sc["start_sec"] = st
            sub_sc["end_sec"] = en
            sub_sc["duration_sec"] = round(en - st, 3)
            sub_sc["is_subcut"] = ci > 0
            # Keep original camera move on opening beat, then cycle punch-in / pan sub-cuts!
            if ci > 0:
                sub_sc["camera_motion"] = dict(sub_camera_cycle[ci % len(sub_camera_cycle)])
                sub_sc["transition_in"] = "hard_cut" if ci % 2 == 1 else "cross_dissolve"
                sub_sc["transition_duration_sec"] = 0.14 if ci % 2 == 1 else 0.24
            if ci < n_cuts - 1:
                sub_sc["transition_out"] = "hard_cut"
            # Preserve SFX cues only inside the sub-cut holding their timestamp (no duplicate booms!)
            sub_sc["sfx_cues"] = [
                c
                for c in sfx_all
                if (st - 0.01) <= float(c["time_sec"]) < (en + (0.05 if ci == n_cuts - 1 else -0.01))
            ]
            expanded.append(sub_sc)
    return expanded


def render_comic_story_part(
    settings: Settings,
    *,
    part_dir: Path,
    output_mp4: Path,
    work_dir: Path,
    script_filename: str = "integration_edit_script.json",
    subtitle_lang: str = "hinglish",
    fps: int = 30,
    sync_subtitles: bool = True,
) -> dict[str, object]:
    """Assemble a complete Motion Comic Story Reel part from a Drive/local story folder."""
    ffmpeg_exe = resolve_ffmpeg_exe(settings)
    part_dir = Path(part_dir)
    script_path = part_dir / script_filename
    if not script_path.exists():
        raise FileNotFoundError(f"Missing {script_filename} in {part_dir}")

    spec = json.loads(script_path.read_text(encoding="utf-8"))
    meta = spec.get("project_meta") or {}
    timeline = list(spec.get("timeline") or [])
    if not timeline:
        raise ValueError(f"Empty timeline in {script_path}")

    vo_file = part_dir / str(meta.get("voiceover_file") or "")
    if not vo_file.exists():
        wavs = sorted(part_dir.glob("*.wav")) + sorted(part_dir.glob("*.mp3"))
        if not wavs:
            raise FileNotFoundError(f"No voiceover audio found in {part_dir}")
        vo_file = wavs[0]

    work_dir.mkdir(parents=True, exist_ok=True)
    output_mp4.parent.mkdir(parents=True, exist_ok=True)

    total_dur = float(meta.get("total_duration_sec") or timeline[-1].get("end_sec") or 30.0)
    timeline = normalize_story_timeline(timeline, total_dur)
    total_frames = int(round(total_dur * fps))
    bgm_db = float(meta.get("bgm_volume_db") if meta.get("bgm_volume_db") is not None else -16.0)
    sub_style = meta.get("subtitle_style") if isinstance(meta.get("subtitle_style"), dict) else {}
    y_offset_pct = float(sub_style.get("y_offset_pct") or 18.0)
    sub_y_top = max(0, min(STORY_H - 340, int(STORY_H * (1.0 - y_offset_pct / 100.0)) - 220))

    # 1. REAL verbatim transcription + 20ms MMS-300M CTC forced alignment + scene cut snapping!
    aligned_sub_entries: list[tuple[float, float, list[str], int]] = []
    cache_path = work_dir / "_aligned_subtitles.json"
    used_real_sync = False
    if sync_subtitles and settings.has_gemini:
        phrases: list[StoryPhraseCue] = []
        if cache_path.exists():
            try:
                cached = json.loads(cache_path.read_text(encoding="utf-8"))
                phrases = [StoryPhraseCue.model_validate(x) for x in cached.get("phrases", [])]
                aligned_sub_entries = [
                    (float(e[0]), float(e[1]), list(e[2]), int(e[3]))
                    for e in cached.get("word_entries", [])
                ]
            except Exception:
                phrases = []
                aligned_sub_entries = []
        if not phrases:
            phrases = _transcribe_story_audio_verbatim(
                settings,
                ffmpeg_exe=ffmpeg_exe,
                voiceover_path=vo_file,
                timeline=timeline,
                total_dur=total_dur,
                work_dir=work_dir,
            )
        if phrases and not aligned_sub_entries:
            aligned_sub_entries = align_story_phrases_word_by_word(
                settings,
                ffmpeg_exe=ffmpeg_exe,
                voiceover_path=vo_file,
                phrases=phrases,
                total_dur=total_dur,
                work_dir=work_dir,
            )
            cache_path.write_text(
                json.dumps(
                    {
                        "phrases": [p.model_dump() for p in phrases],
                        "word_entries": aligned_sub_entries,
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )
        if phrases:
            timeline = snap_timeline_to_spoken_scenes(timeline, phrases, total_dur)
            used_real_sync = bool(aligned_sub_entries)
            logger.info(
                "Comic Story audio sync active: %d verbatim phrases -> %d aligned word cues (scene cuts snapped to real voice!)",
                len(phrases),
                len(aligned_sub_entries),
            )

    # 2. Build synced voiceover + suspense BGM + exact millisecond SFX cues (before sub-cutting so SFX stay exact!)
    mixed_audio = build_story_audio_mix(
        ffmpeg_exe,
        voiceover_path=vo_file,
        timeline=timeline,
        total_dur=total_dur,
        out_m4a=work_dir / "story_mixed_audio.m4a",
        work_dir=work_dir,
        bgm_volume_db=bgm_db,
    )

    # 2B. Auto punch-in sub-cuts on long scenes (> 6.8s) so 1-2 min stories change framing every ~4-5s!
    timeline = expand_long_scenes_with_subcuts(timeline, max_scene_sec=6.8)
    logger.info("Comic Story visual shot count after auto sub-cuts: %d shots", len(timeline))

    # 3. Preload unique supersampled 9:16 scene images (fast cache when sub-cuts share the same panel!)
    img_cache: dict[str, np.ndarray] = {}
    scene_hi: list[np.ndarray] = []
    for sc in timeline:
        fname = str(sc["image_file"])
        if fname not in img_cache:
            img_p = part_dir / fname
            if not img_p.exists():
                m_pref = re.match(r"^(\d+)[_-]", fname)
                fallback_matches: list[Path] = []
                if m_pref:
                    prefix = m_pref.group(1)
                    for ext in ("png", "jpg", "jpeg", "webp"):
                        fallback_matches.extend(sorted(part_dir.glob(f"{prefix}_*.{ext}")))
                        fallback_matches.extend(sorted(part_dir.glob(f"{prefix}-*.{ext}")))
                if fallback_matches:
                    img_p = fallback_matches[0]
                    logger.warning("Scene image '%s' missing; using prefix match '%s'.", fname, img_p.name)
                else:
                    raise FileNotFoundError(f"Missing scene image: {img_p}")
            img_cache[fname] = _load_supersampled_bgr(img_p, mult=1.28)
        scene_hi.append(img_cache[fname])

    # 4. Prepare crisp subtitle font & fallback entries if real sync was disabled/offline
    font_path = settings.assets_dir / "fonts" / "Poppins-SemiBold.ttf"
    if not font_path.exists():
        font_path = settings.assets_dir / "fonts" / "Montserrat-Medium.ttf"
    try:
        sub_font = ImageFont.truetype(str(font_path), 46)
    except OSError:
        sub_font = ImageFont.load_default()

    # Track endcard scenes so baked-in PART X SOON art stays clean with zero subtitle clutter!
    endcard_ranges: list[tuple[float, float]] = [
        (float(sc["start_sec"]), float(sc["end_sec"]))
        for sc in timeline
        if "endcard" in str(sc.get("image_file") or "").lower()
    ]

    if not aligned_sub_entries:
        for sc in timeline:
            t0 = float(sc["start_sec"])
            t1 = float(sc["end_sec"])
            raw_txt = str(sc.get("subtitle_hinglish") or sc.get("subtitle_english") or "").strip()
            img_low = str(sc.get("image_file") or "").lower()
            if "endcard" in img_low or raw_txt.upper() in {"PART 2 SOON", "PART 3 SOON", "THE END"}:
                continue
            words = raw_txt.split()
            if not words:
                continue
            span_t = max(0.4, t1 - t0 - 0.14)
            w_dur = span_t / len(words)
            chunk_sz = 6
            for wi, _w in enumerate(words):
                c_idx = wi // chunk_sz
                chunk_words = words[c_idx * chunk_sz : (c_idx + 1) * chunk_sz]
                ws = t0 + 0.06 + wi * w_dur
                we = ws + w_dur
                aligned_sub_entries.append((ws, we, chunk_words, wi % chunk_sz))

    sub_cache: dict[int, np.ndarray] = {}

    def _scene_frame_at(s_idx: int, t_sec: float) -> np.ndarray:
        sc = timeline[s_idx]
        t0 = float(sc["start_sec"])
        t1 = float(sc["end_sec"])
        prog = max(0.0, min(1.0, (t_sec - t0) / max(0.1, t1 - t0)))
        sfx_ts = [float(c["time_sec"]) for c in _normalize_sfx_cues(sc.get("sfx_cues"), t0, t1)]
        scale, px, py, sx, sy = _compute_camera_pose(sc.get("camera_motion") or {}, prog, t_sec, sfx_ts)
        return _render_camera_frame(scene_hi[s_idx], scale=scale, pan_x_norm=px, pan_y_norm=py, shake_x_px=sx, shake_y_px=sy)

    # 4. Stream raw 30fps BGR frames straight into FFmpeg H.264 encoder
    # Keep long 1-2 min Reels crisp yet guaranteed under Telegram's 50 MB upload cap!
    vid_rate_args = (
        ["-crf", "23", "-maxrate", "3100k", "-bufsize", "6200k"]
        if total_dur > 45.0
        else ["-crf", "18"]
    )
    ff_cmd = [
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
        f"{STORY_W}x{STORY_H}",
        "-r",
        str(fps),
        "-i",
        "-",
        "-i",
        str(mixed_audio),
        "-map",
        "0:v:0",
        "-map",
        "1:a:0",
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        *vid_rate_args,
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "160k",
        "-shortest",
        "-movflags",
        "+faststart",
        str(output_mp4),
    ]
    proc = subprocess.Popen(ff_cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    assert proc.stdin is not None

    try:
        for f_idx in range(total_frames):
            t_sec = f_idx / float(fps)
            s_idx = len(timeline) - 1
            for cand_i, sc in enumerate(timeline):
                if float(sc["start_sec"]) <= t_sec < float(sc["end_sec"]):
                    s_idx = cand_i
                    break
            sc = timeline[s_idx]
            t0 = float(sc["start_sec"])
            t1 = float(sc["end_sec"])
            trans_dur = max(0.08, min(0.45, float(sc.get("transition_duration_sec") or 0.18)))

            cur_frame = _scene_frame_at(s_idx, t_sec)
            if s_idx == 0 and (t_sec - t0) < trans_dur and "fade" in str(sc.get("transition_in") or "").lower():
                frame = _render_transition(cur_frame, cur_frame, "fade_from_black", (t_sec - t0) / trans_dur, f_idx)
            elif s_idx > 0 and (t_sec - t0) < trans_dur:
                prev_frame = _scene_frame_at(s_idx - 1, t_sec)
                frame = _render_transition(prev_frame, cur_frame, str(sc.get("transition_in") or "hard_cut"), (t_sec - t0) / trans_dur, f_idx)
            elif s_idx == len(timeline) - 1 and (t1 - t_sec) < trans_dur and "fade" in str(sc.get("transition_out") or "").lower():
                tp_out = 1.0 - max(0.0, t1 - t_sec) / trans_dur
                frame = _render_transition(cur_frame, cur_frame, "fade_to_black", tp_out, f_idx)
            else:
                frame = cur_frame

            # Composite exact 20ms word-by-word highlighted Hinglish subtitle (hidden on clean endcards!)
            on_endcard = any(es <= t_sec <= ee for es, ee in endcard_ranges)
            if not on_endcard and aligned_sub_entries:
                active_wi = -1
                for ei, (ws, we, _cw, _ai) in enumerate(aligned_sub_entries):
                    if ws <= t_sec <= we:
                        active_wi = ei
                        break
                if active_wi >= 0:
                    strip = sub_cache.get(active_wi)
                    if strip is None:
                        _ws, _we, chunk_words, local_ai = aligned_sub_entries[active_wi]
                        strip = _render_subtitle_chunk_rgba(chunk_words, local_ai, font=sub_font, y_offset_pct=y_offset_pct)
                        sub_cache[active_wi] = strip
                    frame = _composite_strip(frame, strip, sub_y_top)

            proc.stdin.write(frame.tobytes())
    finally:
        try:
            proc.stdin.close()
        except Exception:
            pass
        stderr_out = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
        rc = proc.wait()
        if rc != 0:
            raise RuntimeError(f"FFmpeg comic story render failed (rc={rc}): {stderr_out[:600]}")

    return {
        "status": "RENDERED",
        "engine": "comic_story_30fps",
        "series_title": str(meta.get("series_title") or part_dir.parent.name),
        "part_number": int(meta.get("part_number") or 1),
        "total_parts": int(meta.get("total_parts") or 1),
        "video_path": str(output_mp4),
        "duration_sec": round(total_dur, 2),
        "fps": fps,
        "resolution": f"{STORY_W}x{STORY_H}",
        "scenes_count": len(timeline),
        "real_audio_sync": used_real_sync,
        "word_cues_count": len(aligned_sub_entries),
        "size_mb": round(output_mp4.stat().st_size / (1024 * 1024), 2),
    }

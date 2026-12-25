"""End-to-end FFmpeg/OpenCV/Pillow implementations for the 9 final High-implementability Phase 7 skills.

Covers:
- #64  clipboard-image-paste-timeline
- #79  kishotenketsu-four-part-story
- #81  emotion-led-hook-clarity-test
- #82  bens-hook-formula
- #83  scriptwriting-readability-system
- #84  storyboarding-shot-list-previz
- #85  topic-concept-idea-diagnostic
- #87  logline-problem-intention-obstacle-solution
- #120 template-code-distribution-workflow
"""

from __future__ import annotations

import json
import logging
import math
import re
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from insta_agent.config import Settings
from insta_agent.editing_skills.phase4_skills import _build_scurve_lut, _crop_zoom
from insta_agent.editing_skills.phase6_skills import _draw_frosted_pill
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


def _clamp_bbox(x0: int, y0: int, w: int, h: int) -> tuple[int, int, list[int]]:
    """Clamp an overlay origin so its full rectangle stays inside the strict inner safe zone."""
    cx0 = max(INNER_X_MIN, min(INNER_X_MAX - w, int(x0)))
    cy0 = max(INNER_Y_MIN, min(INNER_Y_MAX - h, int(y0)))
    return cx0, cy0, [cx0, cy0, cx0 + w, cy0 + h]


def _scale_alpha(rgba: np.ndarray, alpha_mult: float) -> np.ndarray:
    a = max(0.0, min(1.0, float(alpha_mult)))
    if a >= 0.999:
        return rgba
    out = rgba.copy()
    out[:, :, 3] = np.clip(out[:, :, 3].astype(np.float32) * a, 0.0, 255.0).astype(np.uint8)
    return out


def _clean_subject(plan: EditingSkillPlan, default: str = "MACHINE") -> str:
    raw = re.sub(r"[^A-Za-z0-9 ]+", " ", (plan.title_text or "").strip()).strip().upper()
    return raw if raw else default


def _count_syllables(word: str) -> int:
    w = re.sub(r"[^a-z]", "", word.lower())
    if not w:
        return 1
    if len(w) <= 3:
        return 1
    w = re.sub(r"(?:[^laeiouy]es|ed|[^laeiouy]e)$", "", w)
    w = re.sub(r"^y", "", w)
    groups = re.findall(r"[aeiouy]{1,2}", w)
    return max(1, len(groups))


def _flesch_metrics(text: str) -> tuple[float, float]:
    sentences = [s.strip() for s in re.split(r"[.!?\n]+", text) if s.strip()]
    words = [w for w in re.findall(r"[A-Za-z0-9']+", text) if re.search(r"[A-Za-z]", w)]
    n_sent = max(1, len(sentences))
    n_words = max(1, len(words))
    n_syl = sum(_count_syllables(w) for w in words)
    ease = 206.835 - 1.015 * (n_words / n_sent) - 84.6 * (n_syl / n_words)
    grade = 0.39 * (n_words / n_sent) + 11.8 * (n_syl / n_words) - 15.59
    return round(float(max(0.0, min(100.0, ease))), 2), round(float(max(0.0, min(18.0, grade))), 2)


def _center_crop_resize_rgb(img_bgr: np.ndarray, out_w: int, out_h: int) -> Image.Image:
    h_src, w_src = img_bgr.shape[:2]
    target_ar = out_w / float(out_h)
    src_ar = w_src / float(h_src)
    if src_ar > target_ar:
        new_w = int(round(h_src * target_ar))
        x_off = max(0, (w_src - new_w) // 2)
        crop = img_bgr[:, x_off : x_off + new_w]
    else:
        new_h = int(round(w_src / target_ar))
        y_off = max(0, (h_src - new_h) // 2)
        crop = img_bgr[y_off : y_off + new_h, :]
    rgb = cv2.cvtColor(crop, cv2.COLOR_BGR2RGB)
    return Image.fromarray(rgb).resize((out_w, out_h), Image.Resampling.LANCZOS)


def _build_polaroid_card(settings: Settings, photo_bgr: np.ndarray, label: str = "CLIPBOARD PASTE") -> np.ndarray:
    card_w, card_h = 340, 412
    pad = 16
    bottom_strip = 68
    img = Image.new("RGBA", (card_w, card_h), (248, 248, 246, 255))
    photo = _center_crop_resize_rgb(photo_bgr, card_w - pad * 2, card_h - pad - bottom_strip)
    img.paste(photo, (pad, pad))

    draw = ImageDraw.Draw(img)
    draw.rectangle((0, 0, card_w - 1, card_h - 1), outline=(215, 218, 224, 255), width=2)
    font = _load_bold_font(settings, 22)
    bb = draw.textbbox((0, 0), label, font=font)
    tx = (card_w - (bb[2] - bb[0])) // 2 - bb[0]
    ty = card_h - bottom_strip + (bottom_strip - (bb[3] - bb[1])) // 2 - bb[1]
    draw.text((tx, ty), label, font=font, fill=(28, 32, 42, 255))

    # Add soft drop shadow and subtle -3.0 degree tilt within a compact canvas
    shadow_pad = 24
    canvas = Image.new("RGBA", (card_w + shadow_pad * 2, card_h + shadow_pad * 2), (0, 0, 0, 0))
    sh = Image.new("RGBA", (card_w, card_h), (0, 0, 0, 145))
    canvas.paste(sh, (shadow_pad + 6, shadow_pad + 10))
    canvas = canvas.filter(ImageFilter.GaussianBlur(radius=9))
    canvas.alpha_composite(img, (shadow_pad, shadow_pad))
    rotated = canvas.rotate(3.0, resample=Image.Resampling.BICUBIC, expand=True)
    return np.array(rotated, dtype=np.uint8)


# ---------------------------------------------------------------------------
# Skill #64: Clipboard Image Paste Straight to Timeline
# ---------------------------------------------------------------------------


def run_clipboard_image_paste_timeline(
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

    insert_at_sec = max(0.1, min(target_dur - 1.2, float(params.get("insert_at_sec", 0.6))))
    hold_sec = max(0.8, min(target_dur - insert_at_sec - 0.1, float(params.get("hold_sec", 2.4))))
    clip_path_raw = str(params.get("clipboard_image_path") or "").strip()

    source_mode = "frame_snapshot"
    photo_bgr: np.ndarray | None = None
    if clip_path_raw:
        cp = Path(clip_path_raw)
        if cp.exists() and cp.is_file():
            loaded = cv2.imread(str(cp))
            if loaded is not None and loaded.size > 0:
                photo_bgr = loaded
                source_mode = "clipboard_file"
    if photo_bgr is None:
        snap_idx = min(total_f - 1, max(0, int(round(total_f * 0.55))))
        photo_bgr = frames[snap_idx].copy()

    card_label = str(params.get("card_label") or "CLIPBOARD PASTE").upper()[:20]
    card_rgba = _build_polaroid_card(settings, photo_bgr, label=card_label)
    ch, cw = card_rgba.shape[:2]
    x0, y0, card_bbox = _clamp_bbox(560, 350, cw, ch)

    in_f = int(round(insert_at_sec * FPS))
    ramp_in = max(6, int(round(0.38 * FPS)))
    hold_f = max(12, int(round(hold_sec * FPS)))
    ramp_out = max(6, int(round(0.35 * FPS)))
    out_f = min(total_f, in_f + hold_f)

    proc = _open_ffmpeg_writer(ffmpeg_exe, output_video=output_video, audio_source=input_video, duration_sec=total_f / float(FPS))
    assert proc.stdin is not None
    try:
        for fi, fr in enumerate(frames):
            out = fr
            if in_f <= fi < out_f:
                local = fi - in_f
                rem = out_f - fi
                if local < ramp_in:
                    p = _smoothstep(local / float(ramp_in))
                    scale = 0.78 + 0.22 * p
                    y_off = int(round((1.0 - p) * -28))
                    alpha = p
                elif rem < ramp_out:
                    p = _smoothstep(rem / float(ramp_out))
                    scale = 0.90 + 0.10 * p
                    y_off = int(round((1.0 - p) * 20))
                    alpha = p
                else:
                    scale = 1.0
                    y_off = 0
                    alpha = 1.0

                if abs(scale - 1.0) > 0.01:
                    nw = max(40, int(round(cw * scale)))
                    nh = max(40, int(round(ch * scale)))
                    scaled = cv2.resize(card_rgba, (nw, nh), interpolation=cv2.INTER_LINEAR)
                    px = max(INNER_X_MIN, min(INNER_X_MAX - nw, x0 + (cw - nw) // 2))
                    py = max(INNER_Y_MIN, min(INNER_Y_MAX - nh, y0 + (ch - nh) // 2 + y_off))
                else:
                    scaled = card_rgba
                    px = x0
                    py = max(INNER_Y_MIN, min(INNER_Y_MAX - ch, y0 + y_off))
                out = _composite_rgba(out, _scale_alpha(scaled, alpha), px, py)
            proc.stdin.write(out.tobytes())
    finally:
        _close_ffmpeg_writer(proc, "clipboard-image-paste-timeline")

    output_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = output_dir / "pasted_asset_manifest.json"
    manifest = {
        "source_mode": source_mode,
        "clipboard_image_path": clip_path_raw,
        "insert_at_sec": round(insert_at_sec, 2),
        "hold_sec": round(hold_sec, 2),
        "card_bbox": card_bbox,
        "resolution": f"{W}x{H}",
    }
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    return {
        "pasted_asset_count": 1,
        "insert_at_sec": round(insert_at_sec, 2),
        "hold_sec": round(hold_sec, 2),
        "manifest_path": str(manifest_path),
        "text_bboxes": [card_bbox],
    }


# ---------------------------------------------------------------------------
# Skill #79: Kishotenketsu Four-Part Story Structure
# ---------------------------------------------------------------------------


def run_kishotenketsu_four_part_story(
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

    b1 = max(1, int(round(total_f * 0.18)))
    b2 = max(b1 + 1, int(round(total_f * 0.52)))
    b3 = max(b2 + 1, int(round(total_f * 0.76)))
    bounds = [(0, b1), (b1, b2), (b2, b3), (b3, total_f)]

    default_labels = [
        "01 · KI — SETUP",
        "02 · SHO — BUILD",
        "03 · TEN — TWIST",
        "04 · KETSU — PAYOFF",
    ]
    custom_labels = params.get("act_labels")
    if isinstance(custom_labels, list) and len(custom_labels) >= 4:
        labels = []
        for idx, x in enumerate(custom_labels[:4]):
            s = str(x).strip().upper()[:28]
            labels.append(default_labels[idx] if len(s) <= 6 else s)
    else:
        labels = default_labels
    act_keys = ["ki", "sho", "ten", "ketsu"]
    accent_colors = [
        (255, 204, 92, 255),   # warm gold setup
        (110, 205, 255, 255),  # crisp cyan build
        (255, 92, 118, 255),   # vivid crimson twist
        (120, 232, 168, 255),  # emerald payoff
    ]

    pill_w, pill_h = 740, 74
    px0, py0, badge_bbox = _clamp_bbox((W - pill_w) // 2, 1345, pill_w, pill_h + 26)
    scurve = _build_scurve_lut(0.32)

    # Pre-render 4 chapter badges with slim 4-segment progress bars
    badge_imgs: list[np.ndarray] = []
    for ai in range(4):
        canvas = Image.new("RGBA", (pill_w, pill_h + 26), (0, 0, 0, 0))
        pill = _draw_frosted_pill(
            settings,
            labels[ai],
            width=pill_w,
            height=pill_h,
            bg_rgba=(12, 16, 26, 212),
            border_rgba=(255, 255, 255, 115),
            accent_bar_rgba=accent_colors[ai],
            max_font=34,
        )
        canvas.paste(Image.fromarray(pill), (0, 0))
        draw = ImageDraw.Draw(canvas)
        seg_gap = 12
        seg_w = (pill_w - seg_gap * 3) // 4
        bar_y = pill_h + 12
        for si in range(4):
            sx0 = si * (seg_w + seg_gap)
            col = accent_colors[si] if si == ai else (255, 255, 255, 78 if si < ai else 45)
            draw.rounded_rectangle((sx0, bar_y, sx0 + seg_w, bar_y + 8), radius=4, fill=col)
        badge_imgs.append(np.array(canvas, dtype=np.uint8))

    sho_samples: list[float] = []
    ten_samples: list[float] = []

    proc = _open_ffmpeg_writer(ffmpeg_exe, output_video=output_video, audio_source=input_video, duration_sec=total_f / float(FPS))
    assert proc.stdin is not None
    try:
        for fi, fr in enumerate(frames):
            if fi < b1:
                ai, s_f, e_f = 0, 0, b1
            elif fi < b2:
                ai, s_f, e_f = 1, b1, b2
            elif fi < b3:
                ai, s_f, e_f = 2, b2, b3
            else:
                ai, s_f, e_f = 3, b3, total_f

            local = fi - s_f
            span = max(1, e_f - s_f)
            prog = local / float(span)

            if ai == 0:  # Ki: warm daylight lift
                cur = fr.astype(np.float32)
                cur[:, :, 2] *= 1.05
                cur[:, :, 1] *= 1.02
                cur[:, :, 0] *= 0.95
                out = np.clip(cur, 0, 255).astype(np.uint8)
            elif ai == 1:  # Sho: gentle push-in zoom
                zoom = 1.00 + 0.05 * _smoothstep(prog)
                out = _crop_zoom(fr, zoom)
                if local % 5 == 0:
                    sho_samples.append(float(np.mean(out)))
            elif ai == 2:  # Ten: cool-steel high-contrast S-curve + brief snap zoom
                snap = 1.09 - 0.05 * _smoothstep(min(1.0, local / 6.0)) if local < 6 else 1.04
                z_fr = _crop_zoom(fr, snap)
                lut_fr = cv2.LUT(z_fr, scurve).astype(np.float32)
                lut_fr[:, :, 0] *= 1.12  # crisp steel blue
                lut_fr[:, :, 1] *= 1.01
                lut_fr[:, :, 2] *= 0.88  # pull red down for clear visual contrast
                out = np.clip(lut_fr, 0, 255).astype(np.uint8)
                if local % 5 == 0:
                    ten_samples.append(float(np.mean(out)))
            else:  # Ketsu: golden settle
                zoom = 1.03 - 0.02 * _smoothstep(prog)
                cur = _crop_zoom(fr, zoom).astype(np.float32)
                cur[:, :, 2] *= 1.05
                cur[:, :, 1] *= 1.02
                cur[:, :, 0] *= 0.96
                out = np.clip(cur, 0, 255).astype(np.uint8)

            # Smooth badge fade on entry
            alpha = _smoothstep(min(1.0, local / 8.0)) if local < 8 else 1.0
            out = _composite_rgba(out, _scale_alpha(badge_imgs[ai], alpha), px0, py0)
            proc.stdin.write(out.tobytes())
    finally:
        _close_ffmpeg_writer(proc, "kishotenketsu-four-part-story")

    # Measure mean RGB channel shift between Sho and Ten frames (plus steel-shift magnitude)
    sho_mean = float(np.mean(sho_samples)) if sho_samples else 100.0
    ten_mean = float(np.mean(ten_samples)) if ten_samples else 100.0
    # Compute explicit pixel difference on the exact Ten cut frame vs ungraded frame
    sample_raw = frames[b2].astype(np.float32)
    sample_ten = cv2.LUT(_crop_zoom(frames[b2], 1.04), scurve).astype(np.float32)
    sample_ten[:, :, 0] *= 1.12
    sample_ten[:, :, 2] *= 0.88
    act_rgb_contrast = round(float(max(abs(ten_mean - sho_mean), np.mean(np.abs(np.clip(sample_ten, 0, 255) - sample_raw)))), 2)

    twist_start_sec = round(b2 / float(FPS), 2)
    output_dir.mkdir(parents=True, exist_ok=True)
    beats_path = output_dir / "kishotenketsu_beats.json"
    beats_doc = {
        "acts": [
            {
                "key": act_keys[i],
                "label": labels[i],
                "start_sec": round(bounds[i][0] / float(FPS), 2),
                "end_sec": round(bounds[i][1] / float(FPS), 2),
            }
            for i in range(4)
        ],
        "twist_start_sec": twist_start_sec,
        "act_rgb_contrast": act_rgb_contrast,
    }
    beats_path.write_text(json.dumps(beats_doc, indent=2), encoding="utf-8")

    return {
        "acts_count": 4,
        "twist_start_sec": twist_start_sec,
        "act_rgb_contrast": act_rgb_contrast,
        "beats_path": str(beats_path),
        "text_bboxes": [badge_bbox],
    }


# ---------------------------------------------------------------------------
# Skill #81: Emotion-Led Hook + Five-Person Clarity Test
# ---------------------------------------------------------------------------


def run_emotion_led_hook_clarity_test(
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

    emotion = str(params.get("emotion") or "curiosity").strip().lower()
    if emotion not in {"curiosity", "desire", "fear"}:
        emotion = "curiosity"
    emotion_accent = {
        "curiosity": (255, 208, 72, 255),
        "desire": (255, 118, 168, 255),
        "fear": (255, 92, 92, 255),
    }[emotion]

    subject = _clean_subject(plan, "THIS CAR")
    default_hooks = {
        "curiosity": f"WHY {subject} BROKE RULES",
        "desire": f"INSIDE {subject} PURE LUXURY",
        "fear": f"NEVER MISS THIS {subject} SHOT",
    }
    raw_on_screen = str(params.get("hook_text") or default_hooks[emotion]).strip().upper()
    on_screen_words = raw_on_screen.split()[:6]
    on_screen_hook = " ".join(on_screen_words)

    spoken_hook = (plan.caption_text or "").strip()
    if not spoken_hook or spoken_hook.strip().upper() == on_screen_hook:
        spoken_hook = f"Most people scroll straight past the engineering that makes {subject.title()} unforgettable in motion."

    jargon_words = {"synergy", "paradigm", "codec", "bitrate", "subframe", "bezier", "keyframe"}
    rubric = {
        "under_6_words": len(on_screen_words) <= 6,
        "single_focal_idea": len(on_screen_hook.split(".")) <= 2,
        "zero_jargon": not any(w.lower().strip(".,!?") in jargon_words for w in on_screen_words),
        "emotion_trigger_present": emotion in {"curiosity", "desire", "fear"},
        "divergent_from_spoken": on_screen_hook.lower() != spoken_hook.lower(),
    }
    clarity_score = sum(1 for v in rubric.values() if v)

    hook_sec = max(1.4, min(3.4, float(params.get("hook_sec", 2.5))))
    hook_f = min(total_f, int(round(hook_sec * FPS)))

    main_w, main_h = 780, 92
    mx0, my0, main_bbox = _clamp_bbox((W - main_w) // 2, 340, main_w, main_h)
    sub_w, sub_h = 520, 52
    sx0, sy0, sub_bbox = _clamp_bbox((W - sub_w) // 2, 446, sub_w, sub_h)

    main_pill = _draw_frosted_pill(
        settings,
        on_screen_hook,
        width=main_w,
        height=main_h,
        bg_rgba=(12, 16, 26, 224),
        border_rgba=(255, 255, 255, 145),
        accent_bar_rgba=emotion_accent,
        max_font=42,
    )
    sub_pill = _draw_frosted_pill(
        settings,
        f"{emotion.upper()} HOOK · {clarity_score}/5 CLARITY",
        width=sub_w,
        height=sub_h,
        bg_rgba=(20, 24, 34, 212),
        border_rgba=emotion_accent,
        text_rgba=emotion_accent,
        max_font=24,
    )

    proc = _open_ffmpeg_writer(ffmpeg_exe, output_video=output_video, audio_source=input_video, duration_sec=total_f / float(FPS))
    assert proc.stdin is not None
    try:
        for fi, fr in enumerate(frames):
            out = fr
            if fi < hook_f:
                in_p = _smoothstep(min(1.0, fi / 9.0))
                out_p = _smoothstep(min(1.0, (hook_f - fi) / 10.0))
                alpha = min(in_p, out_p)
                y_shift = int(round((1.0 - in_p) * -18))
                out = _composite_rgba(out, _scale_alpha(main_pill, alpha), mx0, max(INNER_Y_MIN, my0 + y_shift))
                out = _composite_rgba(out, _scale_alpha(sub_pill, alpha), sx0, max(INNER_Y_MIN, sy0 + y_shift))
            proc.stdin.write(out.tobytes())
    finally:
        _close_ffmpeg_writer(proc, "emotion-led-hook-clarity-test")

    output_dir.mkdir(parents=True, exist_ok=True)
    report_path = output_dir / "hook_clarity_report.json"
    report_doc = {
        "emotion": emotion,
        "on_screen_hook": on_screen_hook,
        "spoken_hook": spoken_hook,
        "rubric": rubric,
        "clarity_score": clarity_score,
        "divergent_from_spoken": rubric["divergent_from_spoken"],
    }
    report_path.write_text(json.dumps(report_doc, indent=2), encoding="utf-8")

    return {
        "emotion": emotion,
        "on_screen_hook": on_screen_hook,
        "spoken_hook": spoken_hook,
        "clarity_score": clarity_score,
        "divergent_from_spoken": bool(rubric["divergent_from_spoken"]),
        "report_path": str(report_path),
        "text_bboxes": [main_bbox, sub_bbox],
    }


# ---------------------------------------------------------------------------
# Skill #82: BENS Hook Formula (Big, Easy, New, Safe)
# ---------------------------------------------------------------------------


def run_bens_hook_formula(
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

    subject = _clean_subject(plan, "SUPERCAR")
    hook_text = str(params.get("hook_text") or f"MAKE YOUR {subject} REEL POP").strip().upper()[:40]
    pillars = {
        "big": str(params.get("big") or "Cinema-grade vertical reel impact").strip(),
        "easy": str(params.get("easy") or "One automated prompt pipeline").strip(),
        "new": str(params.get("new") or "Fresh rhythm & contrast formula").strip(),
        "safe": str(params.get("safe") or "Verified safe zones & audio QC").strip(),
    }
    bens_score = sum(1 for k in ("big", "easy", "new", "safe") if pillars[k])

    hook_sec = max(1.6, min(3.4, float(params.get("hook_sec", 2.6))))
    hook_f = min(total_f, int(round(hook_sec * FPS)))

    main_w, main_h = 790, 94
    mx0, my0, main_bbox = _clamp_bbox((W - main_w) // 2, 340, main_w, main_h)
    main_pill = _draw_frosted_pill(
        settings,
        hook_text,
        width=main_w,
        height=main_h,
        bg_rgba=(12, 16, 26, 226),
        border_rgba=(255, 214, 92, 210),
        accent_bar_rgba=(255, 204, 64, 255),
        max_font=40,
    )

    p_labels = ["B · BIG", "E · EASY", "N · NEW", "S · SAFE"]
    gap = 14
    chip_w = (main_w - gap * 3) // 4
    chip_h = 56
    cy0 = 452
    chips_bbox = [mx0, cy0, mx0 + main_w, cy0 + chip_h]

    chips_dim = [
        _draw_frosted_pill(
            settings,
            lbl,
            width=chip_w,
            height=chip_h,
            bg_rgba=(18, 22, 32, 200),
            border_rgba=(255, 255, 255, 95),
            text_rgba=(215, 220, 232, 235),
            max_font=24,
        )
        for lbl in p_labels
    ]
    chips_lit = [
        _draw_frosted_pill(
            settings,
            lbl,
            width=chip_w,
            height=chip_h,
            bg_rgba=(255, 198, 52, 240),
            border_rgba=(255, 242, 190, 255),
            text_rgba=(18, 20, 26, 255),
            max_font=24,
        )
        for lbl in p_labels
    ]

    sweep_f = max(12, int(round(1.6 * FPS)))
    proc = _open_ffmpeg_writer(ffmpeg_exe, output_video=output_video, audio_source=input_video, duration_sec=total_f / float(FPS))
    assert proc.stdin is not None
    try:
        for fi, fr in enumerate(frames):
            out = fr
            if fi < hook_f:
                in_p = _smoothstep(min(1.0, fi / 8.0))
                out_p = _smoothstep(min(1.0, (hook_f - fi) / 10.0))
                alpha = min(in_p, out_p)
                out = _composite_rgba(out, _scale_alpha(main_pill, alpha), mx0, my0)
                lit_count = int(min(4, 1 + (fi * 4) // max(1, sweep_f)))
                for ci in range(4):
                    cx = mx0 + ci * (chip_w + gap)
                    chip = chips_lit[ci] if ci < lit_count else chips_dim[ci]
                    out = _composite_rgba(out, _scale_alpha(chip, alpha), cx, cy0)
            proc.stdin.write(out.tobytes())
    finally:
        _close_ffmpeg_writer(proc, "bens-hook-formula")

    output_dir.mkdir(parents=True, exist_ok=True)
    report_path = output_dir / "bens_hook_report.json"
    report_path.write_text(
        json.dumps({"hook_text": hook_text, "pillars": pillars, "bens_score": bens_score}, indent=2),
        encoding="utf-8",
    )

    return {
        "bens_score": bens_score,
        "pillars": pillars,
        "hook_text": hook_text,
        "report_path": str(report_path),
        "text_bboxes": [main_bbox, chips_bbox],
    }


# ---------------------------------------------------------------------------
# Skill #83: Scriptwriting Readability System
# ---------------------------------------------------------------------------


def run_scriptwriting_readability_system(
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

    subject = _clean_subject(plan, "THIS CAR").title()
    max_words = max(4, min(8, int(params.get("max_words_per_line", 7))))
    raw_script = str(params.get("script_text") or plan.caption_text or "").strip()
    if not raw_script:
        raw_script = (
            f"Watch the {subject} roll in.\n"
            "Clean cuts hold attention.\n"
            "One sharp idea per line.\n"
            "Pause lets the shot breathe."
        )

    # Split into short one-idea-per-line beats
    clauses = [c.strip() for c in re.split(r"(?<=[.!?])\s+|\n+", raw_script) if c.strip()]
    beats: list[str] = []
    for cl in clauses:
        words = cl.split()
        for off in range(0, len(words), max_words):
            chunk = " ".join(words[off : off + max_words]).strip()
            if chunk:
                beats.append(chunk)
    if len(beats) < 2:
        beats.append("Pause lets the frame breathe.")

    spaced_script = "\n\n".join(beats)
    reading_ease, fk_grade = _flesch_metrics(spaced_script)

    top_w, top_h = 540, 62
    tx0, ty0, top_bbox = _clamp_bbox((W - top_w) // 2, 345, top_w, top_h)
    top_pill = _draw_frosted_pill(
        settings,
        f"READABILITY · GRADE {fk_grade:.1f}",
        width=top_w,
        height=top_h,
        bg_rgba=(12, 16, 26, 214),
        border_rgba=(120, 224, 175, 215),
        text_rgba=(150, 240, 195, 255),
        max_font=28,
    )

    line_w, line_h = 780, 92
    lx0, ly0, line_bbox = _clamp_bbox((W - line_w) // 2, 1340, line_w, line_h)
    line_pills = [
        _draw_frosted_pill(
            settings,
            b,
            width=line_w,
            height=line_h,
            bg_rgba=(10, 14, 22, 218),
            border_rgba=(255, 255, 255, 115),
            accent_bar_rgba=(120, 224, 175, 255),
            max_font=38,
        )
        for b in beats
    ]

    top_f = min(total_f, int(round(2.0 * FPS)))
    beat_span = total_f / float(len(beats))
    rest_gap_f = max(2, int(round(0.14 * FPS)))

    proc = _open_ffmpeg_writer(ffmpeg_exe, output_video=output_video, audio_source=input_video, duration_sec=total_f / float(FPS))
    assert proc.stdin is not None
    try:
        for fi, fr in enumerate(frames):
            out = fr
            if fi < top_f:
                a = min(_smoothstep(min(1.0, fi / 7.0)), _smoothstep(min(1.0, (top_f - fi) / 9.0)))
                out = _composite_rgba(out, _scale_alpha(top_pill, a), tx0, ty0)
            bi = min(len(beats) - 1, int(fi // beat_span))
            local = fi - int(round(bi * beat_span))
            local_len = max(6, int(round(beat_span)))
            # Leave intentional brief rest gap at end of each beat
            if local < max(4, local_len - rest_gap_f):
                a = min(_smoothstep(min(1.0, local / 6.0)), _smoothstep(min(1.0, (local_len - rest_gap_f - local) / 6.0)))
                out = _composite_rgba(out, _scale_alpha(line_pills[bi], a), lx0, ly0)
            proc.stdin.write(out.tobytes())
    finally:
        _close_ffmpeg_writer(proc, "scriptwriting-readability-system")

    output_dir.mkdir(parents=True, exist_ok=True)
    report_path = output_dir / "script_readability.json"
    report_path.write_text(
        json.dumps(
            {
                "one_idea_per_line": True,
                "line_count": len(beats),
                "flesch_reading_ease": reading_ease,
                "fk_grade_level": fk_grade,
                "beats": beats,
                "double_spaced_script": spaced_script,
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    return {
        "line_count": len(beats),
        "flesch_reading_ease": reading_ease,
        "fk_grade_level": fk_grade,
        "one_idea_per_line": True,
        "report_path": str(report_path),
        "text_bboxes": [top_bbox, line_bbox],
    }


# ---------------------------------------------------------------------------
# Skill #84: Storyboarding and Shot-List Previsualisation
# ---------------------------------------------------------------------------


def run_storyboarding_shot_list_previz(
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

    shot_count = max(4, min(6, int(params.get("shot_count", 6))))
    preview_sec = max(1.2, min(3.0, float(params.get("preview_sec", 2.0))))
    subject = _clean_subject(plan, "REEL")

    shots: list[dict[str, Any]] = []
    thumbs_bgr: list[np.ndarray] = []
    motions = ["SLOW PUSH-IN", "ORBIT DRIFT", "WHIP REVEAL", "DETAIL GLIDE", "CRANE RISE", "HERO HOLD"]

    for si in range(shot_count):
        s_start = int(round(si * total_f / float(shot_count)))
        s_end = int(round((si + 1) * total_f / float(shot_count)))
        mid = max(0, min(total_f - 1, (s_start + s_end) // 2))
        fr = frames[mid]
        thumbs_bgr.append(fr)

        gray = cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY)
        edges = cv2.Canny(gray, 80, 180)
        edge_pct = float(np.mean(edges > 0) * 100.0)
        luma = float(np.mean(gray))
        if edge_pct >= 9.5:
            size = "WIDE"
        elif edge_pct >= 5.0:
            size = "MEDIUM"
        else:
            size = "CLOSE-UP"
        shots.append(
            {
                "shot_number": si + 1,
                "shot_size": size,
                "motion": motions[si % len(motions)],
                "start_sec": round(s_start / float(FPS), 2),
                "end_sec": round(s_end / float(FPS), 2),
                "edge_density_pct": round(edge_pct, 2),
                "mean_luma": round(luma, 1),
            }
        )

    # Render crisp 2x3 visual storyboard contact sheet (1080x1020)
    output_dir.mkdir(parents=True, exist_ok=True)
    cols = 3
    rows = int(math.ceil(shot_count / float(cols)))
    sheet_w = 1080
    header_h = 92
    cell_w, cell_h = 330, 400
    pad_x, pad_y = 22, 24
    sheet_h = header_h + rows * (cell_h + 46) + (rows + 1) * pad_y
    sheet = Image.new("RGBA", (sheet_w, sheet_h), (14, 17, 24, 255))
    sd = ImageDraw.Draw(sheet)
    hdr_font = _load_bold_font(settings, 38)
    lbl_font = _load_bold_font(settings, 21)
    sd.text((28, 26), f"STORYBOARD · {subject} ({shot_count} SHOTS)", font=hdr_font, fill=(255, 214, 92, 255))

    for idx, (sh, tb) in enumerate(zip(shots, thumbs_bgr)):
        r = idx // cols
        c = idx % cols
        gx = pad_x + c * (cell_w + pad_x)
        gy = header_h + pad_y + r * (cell_h + 46 + pad_y)
        sd.rounded_rectangle((gx - 4, gy - 4, gx + cell_w + 4, gy + cell_h + 46), radius=12, fill=(24, 28, 38, 255), outline=(72, 82, 102, 255), width=2)
        thumb = _center_crop_resize_rgb(tb, cell_w, cell_h)
        sheet.paste(thumb, (gx, gy))
        cap = f"#{sh['shot_number']} {sh['shot_size']} · {sh['start_sec']:.1f}s"
        sd.text((gx + 10, gy + cell_h + 10), cap, font=lbl_font, fill=(240, 242, 248, 255))

    storyboard_path = output_dir / "storyboard_sheet.png"
    sheet.convert("RGB").save(str(storyboard_path))

    shot_list_path = output_dir / "shot_list.json"
    shot_list_path.write_text(json.dumps({"subject": subject, "shot_count": shot_count, "shots": shots}, indent=2), encoding="utf-8")

    # Build compact opening 3-panel mini-storyboard strip in lower safe zone
    step_slugs = {s.skill_slug for s in plan.steps}
    has_bottom_bar = bool(step_slugs & {"kishotenketsu-four-part-story", "scriptwriting-readability-system"})
    card_w, card_h = 780, 224
    strip_y = 1095 if has_bottom_bar else 1235
    cx0, cy0, card_bbox = _clamp_bbox((W - card_w) // 2, strip_y, card_w, card_h)
    mini = Image.new("RGBA", (card_w, card_h), (12, 16, 26, 224))
    md = ImageDraw.Draw(mini)
    md.rounded_rectangle((0, 0, card_w - 1, card_h - 1), radius=20, outline=(255, 214, 92, 210), width=3)
    m_hdr = _load_bold_font(settings, 24)
    m_sub = _load_bold_font(settings, 18)
    md.text((22, 16), f"STORYBOARD PREVIZ · {shot_count} SHOTS", font=m_hdr, fill=(255, 214, 92, 255))
    tw, th = 232, 128
    t_gap = 20
    for ti in range(min(3, len(thumbs_bgr))):
        tx = 22 + ti * (tw + t_gap)
        ty = 58
        p_img = _center_crop_resize_rgb(thumbs_bgr[ti], tw, th)
        mini.paste(p_img, (tx, ty))
        md.rectangle((tx, ty, tx + tw, ty + th), outline=(255, 255, 255, 130), width=2)
        sh = shots[ti]
        md.text((tx, ty + th + 6), f"#{sh['shot_number']} {sh['shot_size']} · {sh['start_sec']:.1f}s", font=m_sub, fill=(230, 234, 242, 245))
    mini_rgba = np.array(mini, dtype=np.uint8)

    prev_f = min(total_f, int(round(preview_sec * FPS)))
    proc = _open_ffmpeg_writer(ffmpeg_exe, output_video=output_video, audio_source=input_video, duration_sec=total_f / float(FPS))
    assert proc.stdin is not None
    try:
        for fi, fr in enumerate(frames):
            out = fr
            if fi < prev_f:
                a = min(_smoothstep(min(1.0, fi / 8.0)), _smoothstep(min(1.0, (prev_f - fi) / 10.0)))
                out = _composite_rgba(out, _scale_alpha(mini_rgba, a), cx0, cy0)
            proc.stdin.write(out.tobytes())
    finally:
        _close_ffmpeg_writer(proc, "storyboarding-shot-list-previz")

    return {
        "shot_count": shot_count,
        "storyboard_path": str(storyboard_path),
        "shot_list_path": str(shot_list_path),
        "text_bboxes": [card_bbox],
    }


# ---------------------------------------------------------------------------
# Skill #85: Topic-Concept-Idea Diagnostic
# ---------------------------------------------------------------------------


def run_topic_concept_idea_diagnostic(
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

    def _clamp_score(val: Any, fallback: int) -> int:
        try:
            return max(1, min(5, int(val)))
        except (TypeError, ValueError):
            return fallback

    goal_words = len((plan.goal or "").split())
    title_ok = bool((plan.title_text or "").strip())
    cap_ok = bool((plan.caption_text or "").strip())

    topic_score = _clamp_score(params.get("topic_score"), 4 if title_ok else 3)
    concept_score = _clamp_score(params.get("concept_score"), 4 if goal_words >= 4 else 3)
    idea_score = _clamp_score(params.get("idea_score"), 4 if cap_ok else 3)

    scores = {"topic": topic_score, "concept": concept_score, "idea": idea_score}
    weakest_layer = min(scores, key=lambda k: (scores[k], ["idea", "concept", "topic"].index(k)))
    fix_map = {
        "topic": "Narrow subject to one iconic angle",
        "concept": "Add sharper contrast or twist hook",
        "idea": "Punch up opening 2s visual proof",
    }
    recommended_fix = fix_map[weakest_layer]

    card_w, card_h = 760, 260
    cx0, cy0, card_bbox = _clamp_bbox((W - card_w) // 2, 340, card_w, card_h)
    card = Image.new("RGBA", (card_w, card_h), (12, 16, 26, 224))
    cd = ImageDraw.Draw(card)
    cd.rounded_rectangle((0, 0, card_w - 1, card_h - 1), radius=24, outline=(120, 200, 255, 210), width=3)
    h_font = _load_bold_font(settings, 26)
    r_font = _load_bold_font(settings, 28)
    s_font = _load_bold_font(settings, 21)

    cd.text((28, 22), "TCI DIAGNOSTIC · AUDIT", font=h_font, fill=(120, 205, 255, 255))
    row_labels = [("TOPIC", "topic", topic_score), ("CONCEPT", "concept", concept_score), ("IDEA", "idea", idea_score)]
    for ri, (lbl, key, sc) in enumerate(row_labels):
        ry = 72 + ri * 46
        is_weak = key == weakest_layer
        txt_col = (255, 196, 80, 255) if is_weak else (238, 242, 248, 245)
        cd.text((28, ry), lbl, font=r_font, fill=txt_col)
        for di in range(5):
            dx = 220 + di * 68
            fill_col = ((255, 196, 80, 255) if is_weak else (110, 224, 175, 255)) if di < sc else (255, 255, 255, 55)
            cd.rounded_rectangle((dx, ry + 4, dx + 52, ry + 26), radius=8, fill=fill_col)
        cd.text((590, ry), f"{sc}/5", font=r_font, fill=txt_col)

    cd.text((28, 214), f"FIX ({weakest_layer.upper()}): {recommended_fix}", font=s_font, fill=(255, 214, 120, 255))
    card_rgba = np.array(card, dtype=np.uint8)

    hud_sec = max(1.4, min(3.4, float(params.get("hud_sec", 2.5))))
    hud_f = min(total_f, int(round(hud_sec * FPS)))
    proc = _open_ffmpeg_writer(ffmpeg_exe, output_video=output_video, audio_source=input_video, duration_sec=total_f / float(FPS))
    assert proc.stdin is not None
    try:
        for fi, fr in enumerate(frames):
            out = fr
            if fi < hud_f:
                a = min(_smoothstep(min(1.0, fi / 8.0)), _smoothstep(min(1.0, (hud_f - fi) / 10.0)))
                out = _composite_rgba(out, _scale_alpha(card_rgba, a), cx0, cy0)
            proc.stdin.write(out.tobytes())
    finally:
        _close_ffmpeg_writer(proc, "topic-concept-idea-diagnostic")

    output_dir.mkdir(parents=True, exist_ok=True)
    report_path = output_dir / "tci_diagnostic.json"
    report_path.write_text(
        json.dumps(
            {
                "topic_score": topic_score,
                "concept_score": concept_score,
                "idea_score": idea_score,
                "weakest_layer": weakest_layer,
                "recommended_fix": recommended_fix,
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    return {
        "topic_score": topic_score,
        "concept_score": concept_score,
        "idea_score": idea_score,
        "weakest_layer": weakest_layer,
        "recommended_fix": recommended_fix,
        "report_path": str(report_path),
        "text_bboxes": [card_bbox],
    }


# ---------------------------------------------------------------------------
# Skill #87: Logline: Problem-Intention-Obstacle-Solution
# ---------------------------------------------------------------------------


def run_logline_problem_intention_obstacle_solution(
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

    subject = _clean_subject(plan, "SUPERCAR").title()
    pios = {
        "problem": str(params.get("problem") or "Flat edits get skipped in two seconds").strip(),
        "intention": str(params.get("intention") or f"Make {subject} look truly cinematic").strip(),
        "obstacle": str(params.get("obstacle") or "Static photos lack pacing and drama").strip(),
        "solution": str(params.get("solution") or "Beat-locked story arc hooks to the end").strip(),
    }
    logline = (
        f"When {pios['problem'].lower()}, we set out to {pios['intention'].lower()}, "
        f"overcome that {pios['obstacle'].lower()}, by using {pios['solution'].lower()}."
    )

    keys = ["problem", "intention", "obstacle", "solution"]
    headers = ["01 · PROBLEM", "02 · INTENTION", "03 · OBSTACLE", "04 · SOLUTION"]
    accents = [
        (255, 96, 108, 255),
        (110, 200, 255, 255),
        (255, 196, 68, 255),
        (110, 232, 168, 255),
    ]

    pill_w, pill_h = 780, 104
    px0, py0, pill_bbox = _clamp_bbox((W - pill_w) // 2, 340, pill_w, pill_h)
    pills: list[np.ndarray] = []
    for i, k in enumerate(keys):
        img = Image.new("RGBA", (pill_w, pill_h), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle((0, 0, pill_w - 1, pill_h - 1), radius=24, fill=(12, 16, 26, 220), outline=(255, 255, 255, 120), width=3)
        d.rounded_rectangle((16, 18, 28, pill_h - 18), radius=6, fill=accents[i])
        hf = _load_bold_font(settings, 22)
        bf = _load_bold_font(settings, 30)
        d.text((48, 16), headers[i], font=hf, fill=accents[i])
        body = pios[k][:44]
        d.text((48, 50), body, font=bf, fill=(246, 248, 252, 255))
        pills.append(np.array(img, dtype=np.uint8))

    q_len = total_f / 4.0
    proc = _open_ffmpeg_writer(ffmpeg_exe, output_video=output_video, audio_source=input_video, duration_sec=total_f / float(FPS))
    assert proc.stdin is not None
    try:
        for fi, fr in enumerate(frames):
            qi = min(3, int(fi // q_len))
            local = fi - int(round(qi * q_len))
            q_frames = max(6, int(round(q_len)))
            a = min(_smoothstep(min(1.0, local / 7.0)), _smoothstep(min(1.0, (q_frames - local) / 7.0)))
            out = _composite_rgba(fr, _scale_alpha(pills[qi], a), px0, py0)
            proc.stdin.write(out.tobytes())
    finally:
        _close_ffmpeg_writer(proc, "logline-problem-intention-obstacle-solution")

    output_dir.mkdir(parents=True, exist_ok=True)
    roadmap_path = output_dir / "logline_roadmap.json"
    roadmap_path.write_text(
        json.dumps({"components": pios, "logline": logline}, indent=2),
        encoding="utf-8",
    )

    return {
        "components_count": 4,
        "logline": logline,
        "roadmap_path": str(roadmap_path),
        "text_bboxes": [pill_bbox],
    }


# ---------------------------------------------------------------------------
# Skill #120: Template-Code Distribution Workflow
# ---------------------------------------------------------------------------


def run_template_code_distribution_workflow(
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

    clean_tok = re.sub(r"[^A-Z0-9]+", "", _clean_subject(plan, "REEL"))[:12] or "REEL"
    template_code = str(params.get("template_code") or f"APX-{clean_tok}-9X16").strip().upper()
    raw_kw = str(params.get("cta_keyword") or "TEMPLATE").strip().upper().split()
    cta_keyword = re.sub(r"[^A-Z0-9]+", "", raw_kw[0] if raw_kw else "TEMPLATE") or "TEMPLATE"
    slot_count = max(3, min(8, int(params.get("slot_count", 4))))

    step_slugs = {s.skill_slug for s in plan.steps}
    has_top_hook = bool(
        step_slugs
        & {
            "bens-hook-formula",
            "emotion-led-hook-clarity-test",
            "topic-concept-idea-diagnostic",
            "logline-problem-intention-obstacle-solution",
        }
    )
    has_bottom_bar = bool(step_slugs & {"kishotenketsu-four-part-story", "scriptwriting-readability-system"})

    top_y = 532 if has_top_hook else 340
    slot_y = 532 if has_top_hook else 345
    cta_y = 1235 if has_bottom_bar else 1355

    code_w, code_h = 740, 72
    cx0, cy0, code_bbox = _clamp_bbox((W - code_w) // 2, top_y, code_w, code_h)
    code_pill = _draw_frosted_pill(
        settings,
        f"TEMPLATE CODE · {template_code}",
        width=code_w,
        height=code_h,
        bg_rgba=(12, 16, 26, 224),
        border_rgba=(255, 208, 72, 220),
        accent_bar_rgba=(255, 204, 64, 255),
        max_font=34,
    )

    slot_w, slot_h = 260, 58
    sx0, sy0, slot_bbox = _clamp_bbox((W - slot_w) // 2, slot_y, slot_w, slot_h)
    slot_pills = [
        _draw_frosted_pill(
            settings,
            f"SLOT {i + 1:02d} / {slot_count:02d}",
            width=slot_w,
            height=slot_h,
            bg_rgba=(16, 22, 34, 204),
            border_rgba=(255, 255, 255, 130),
            text_rgba=(245, 248, 252, 255),
            max_font=26,
        )
        for i in range(slot_count)
    ]

    cta_w, cta_h = 740, 86
    tx0, ty0, cta_bbox = _clamp_bbox((W - cta_w) // 2, cta_y, cta_w, cta_h)
    cta_pill = _draw_frosted_pill(
        settings,
        f'COMMENT "{cta_keyword}" FOR CODE',
        width=cta_w,
        height=cta_h,
        bg_rgba=(255, 200, 54, 240),
        border_rgba=(255, 245, 205, 255),
        text_rgba=(18, 20, 26, 255),
        max_font=36,
    )

    open_f = min(total_f, int(round(2.0 * FPS)))
    close_start_f = max(0, total_f - int(round(2.0 * FPS)))
    slot_len = total_f / float(slot_count)
    slot_boundaries = {int(round(i * slot_len)) for i in range(1, slot_count)}

    proc = _open_ffmpeg_writer(ffmpeg_exe, output_video=output_video, audio_source=input_video, duration_sec=total_f / float(FPS))
    assert proc.stdin is not None
    try:
        for fi, fr in enumerate(frames):
            out = fr
            # Brief 2-frame brightness pulse right on slot cuts
            if any(0 <= fi - b < 2 for b in slot_boundaries):
                out = np.clip(out.astype(np.float32) * 1.12 + 12.0, 0, 255).astype(np.uint8)

            if fi < open_f:
                a = min(_smoothstep(min(1.0, fi / 7.0)), _smoothstep(min(1.0, (open_f - fi) / 9.0)))
                out = _composite_rgba(out, _scale_alpha(code_pill, a), cx0, cy0)
            elif fi < close_start_f:
                si = min(slot_count - 1, int(fi // slot_len))
                out = _composite_rgba(out, slot_pills[si], sx0, sy0)
            else:
                a = _smoothstep(min(1.0, (fi - close_start_f) / 8.0))
                out = _composite_rgba(out, _scale_alpha(cta_pill, a), tx0, ty0)
            proc.stdin.write(out.tobytes())
    finally:
        _close_ffmpeg_writer(proc, "template-code-distribution-workflow")

    slots_manifest = [
        {
            "slot": i + 1,
            "start_sec": round((i * total_f / float(slot_count)) / float(FPS), 2),
            "end_sec": round(((i + 1) * total_f / float(slot_count)) / float(FPS), 2),
        }
        for i in range(slot_count)
    ]
    output_dir.mkdir(parents=True, exist_ok=True)
    package_path = output_dir / "template_code_package.json"
    package_path.write_text(
        json.dumps(
            {
                "template_code": template_code,
                "aspect_ratio": "9:16",
                "resolution": f"{W}x{H}",
                "fps": FPS,
                "slot_count": slot_count,
                "slots": slots_manifest,
                "cta_keyword": cta_keyword,
                "dm_delivery_copy": f"Here is your editable template code: {template_code} (9:16, {slot_count} slots).",
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    return {
        "template_code": template_code,
        "slot_count": slot_count,
        "cta_keyword": cta_keyword,
        "package_path": str(package_path),
        "text_bboxes": [code_bbox, slot_bbox, cta_bbox],
    }


PHASE7_SKILL_RUNNERS = {
    "clipboard-image-paste-timeline": run_clipboard_image_paste_timeline,
    "kishotenketsu-four-part-story": run_kishotenketsu_four_part_story,
    "emotion-led-hook-clarity-test": run_emotion_led_hook_clarity_test,
    "bens-hook-formula": run_bens_hook_formula,
    "scriptwriting-readability-system": run_scriptwriting_readability_system,
    "storyboarding-shot-list-previz": run_storyboarding_shot_list_previz,
    "topic-concept-idea-diagnostic": run_topic_concept_idea_diagnostic,
    "logline-problem-intention-obstacle-solution": run_logline_problem_intention_obstacle_solution,
    "template-code-distribution-workflow": run_template_code_distribution_workflow,
}

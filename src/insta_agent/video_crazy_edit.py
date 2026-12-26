"""Real multi-video crazy cut & VFX editing engine (no screenshot slideshows).

When a user supplies video clip(s), this module:
1. Scores every 0.5s window locally (sharpness, motion energy, exposure sanity)
   and trims dead/black/blurry/shaky segments — fused with Gemini's
   `VideoUnderstandingReport` when available.
2. Interleaves ALL input videos into one beat-locked, drop-aligned timeline
   with speed-ramps (`buildup_slowmo`, `speed_ramp`, `fast_punch`).
3. Adapts both vertical and landscape videos cleanly to 1080x1920 without
   cropping off vehicles or leaving black letterbox bars.
4. Decodes real moving frames from every curated cut and applies beat-locked
   whip-pan blur, zoom-punch + RGB split + damped shake, drop flash hit,
   continuous 100Hz bass-reactive micro-pulse, one neural `rembg` neon
   freeze-outline climax hit, unified cinema grading, safe-zone opening title,
   and procedural sub-bass drop + whip whoosh SFX mastered to -14 LUFS.
"""

from __future__ import annotations

import json
import logging
import math
import re
import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Sequence

import cv2
import numpy as np
from PIL import Image, ImageDraw

from insta_agent.config import Settings, resolve_ffmpeg_exe
from insta_agent.editing_skills.skills_impl import (
    H,
    INNER_X_MAX,
    INNER_X_MIN,
    INNER_Y_MAX,
    INNER_Y_MIN,
    W,
    _composite_rgba,
    _load_bold_font,
    _smoothstep,
)
from insta_agent.editing_skills.phase4_skills import (
    _build_scurve_lut,
    _build_vignette_mask,
    _crop_zoom,
    _decode_pcm_f32,
    _write_wav_f32,
)
from insta_agent.editing_skills.phase8_skills import _segment_hero_subject_mask
from insta_agent.models import VideoUnderstandingReport
from insta_agent.viral_vfx import analyze_music_drop_and_beats

logger = logging.getLogger(__name__)

OUT_FPS = 30


@dataclass
class ScoredVideoWindow:
    video_path: Path
    media_id: str
    start_sec: float
    end_sec: float
    sharpness: float
    motion: float
    luma: float
    score: float
    is_good: bool
    reject_reason: str = ""


@dataclass
class CrazyVideoCut:
    index: int
    source_video: str
    source_name: str
    media_id: str
    source_start_sec: float
    source_end_sec: float
    reel_start_sec: float
    reel_duration_sec: float
    speed_profile: str
    transition_in: str
    reason: str = ""
    rotation_cw_deg: int = 0


def _rotate_frame_cw(frame: np.ndarray, deg_cw: int) -> np.ndarray:
    """Rotate a BGR frame clockwise by 0, 90, 180, or 270 degrees."""
    deg = int(deg_cw) % 360
    if deg == 90:
        return cv2.rotate(frame, cv2.ROTATE_90_CLOCKWISE)
    if deg == 180:
        return cv2.rotate(frame, cv2.ROTATE_180)
    if deg == 270:
        return cv2.rotate(frame, cv2.ROTATE_90_COUNTERCLOCKWISE)
    return frame


def detect_baked_rotation_degrees(
    settings: Settings,
    video_path: Path,
    *,
    mock: bool = False,
) -> tuple[int, float, str]:
    """Detect baked-in sideways/upside-down rotation (0/90/180/270 CW needed to make video upright).

    Only returns a non-zero rotation when Gemini Vision confidence >= 0.85 so upright
    clips are never accidentally rotated.
    """
    if mock or not settings.has_gemini:
        return 0, 1.0, "mock_or_offline"

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        return 0, 0.0, "cannot_open"
    total_f = max(1, int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 1))
    candidates: list[tuple[float, bytes]] = []
    for frac in (0.15, 0.35, 0.55, 0.72, 0.88):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(total_f * frac))
        ok, fr = cap.read()
        if not ok or fr is None:
            continue
        luma = float(np.mean(cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY)))
        if luma < 8.0:
            continue
        h, w = fr.shape[:2]
        scale = min(1.0, 384.0 / float(max(h, w, 1)))
        if scale < 1.0:
            fr = cv2.resize(fr, (max(1, int(w * scale)), max(1, int(h * scale))), interpolation=cv2.INTER_AREA)
        ok_enc, buf = cv2.imencode(".jpg", fr, [cv2.IMWRITE_JPEG_QUALITY, 80])
        if ok_enc:
            candidates.append((luma, bytes(buf.tobytes())))
    cap.release()
    if not candidates:
        return 0, 0.0, "no_bright_frames"
    candidates.sort(key=lambda x: -x[0])
    jpegs = [jb for _l, jb in candidates[:3]]

    from typing import Literal as _Lit
    from google import genai
    from google.genai import types as gtypes
    from pydantic import BaseModel

    class _RotationCheck(BaseModel):
        rotation_cw_needed: _Lit["0", "90", "180", "270"]
        confidence: float
        reason: str

    prompt = (
        "Determine whether these video frames are already upright (0) or recorded sideways/upside-down. "
        "Return the clockwise rotation in degrees needed so vehicles/people/ground/horizon/text are right-side-up "
        "(0, 90, 180, or 270). "
        "Example: if the sky/top of the bike is on the LEFT edge and wheels/ground are on the RIGHT edge, "
        "return 90 (rotate 90 degrees clockwise). "
        "If the top is on the RIGHT edge and wheels/ground are on the LEFT edge, "
        "return 270 (rotate 90 degrees counter-clockwise). "
        "Return 0 unless confidence >= 0.85."
    )
    parts: list[Any] = [gtypes.Part.from_bytes(data=jb, mime_type="image/jpeg") for jb in jpegs]
    parts.append(prompt)
    client = genai.Client(api_key=settings.gemini_api_key)
    for model_name in dict.fromkeys([settings.gemini_utility_model, "gemini-2.5-flash", settings.gemini_text_model]):
        if not model_name:
            continue
        try:
            res = client.models.generate_content(
                model=model_name,
                contents=parts,
                config=gtypes.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=_RotationCheck,
                    temperature=0.0,
                ),
            )
            parsed = _RotationCheck.model_validate_json(res.text)
            deg = int(parsed.rotation_cw_needed)
            conf = float(parsed.confidence)
            if deg in {90, 180, 270} and conf >= 0.85:
                return deg, conf, parsed.reason.strip()
            return 0, conf, parsed.reason.strip()
        except Exception as exc:
            logger.warning("Baked rotation check failed on %s for %s: %s", model_name, video_path.name, exc)
    return 0, 0.0, "vision_error"


# ---------------------------------------------------------------------------
# 1. Local Shot Quality & Dead-Segment Scorer
# ---------------------------------------------------------------------------


def _probe_video_duration_and_fps(vp: Path) -> tuple[float, float, int, int]:
    cap = cv2.VideoCapture(str(vp))
    if not cap.isOpened():
        return 0.0, 30.0, 0, 0
    fps = float(cap.get(cv2.CAP_PROP_FPS) or 30.0)
    if fps <= 1.0 or fps > 120.0:
        fps = 30.0
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
    cap.release()
    return total / fps if total > 0 else 0.0, fps, w, h


def score_video_windows_local(
    video_path: Path,
    *,
    media_id: str,
    window_sec: float = 0.5,
) -> tuple[list[ScoredVideoWindow], list[str]]:
    """Scan a video at 4fps in 0.5s windows; reject black, blown, blurry, or frozen segments."""
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        return [], [f"{video_path.name}: could not open video"]

    fps = float(cap.get(cv2.CAP_PROP_FPS) or 30.0)
    if fps <= 1.0 or fps > 120.0:
        fps = 30.0
    total_f = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    dur = total_f / fps if total_f > 0 else 0.0
    if dur < 0.6:
        cap.release()
        return [], [f"{video_path.name}: clip too short ({dur:.2f}s)"]

    trim_edge = 0.35 if dur > 3.2 else 0.0
    step_f = max(1, int(round(fps * 0.25)))  # 4fps sample
    windows: list[ScoredVideoWindow] = []
    removed_notes: list[str] = []

    t_cur = 0.0
    try:
        while t_cur + window_sec <= dur + 1e-3:
            t_end = min(dur, t_cur + window_sec)
            s_idx = int(round(t_cur * fps))
            e_idx = max(s_idx + 1, int(round(t_end * fps)))
            sample_idxs = sorted(set(list(range(s_idx, min(total_f, e_idx), step_f))[:3] or [min(total_f - 1, s_idx)]))
            grays: list[np.ndarray] = []
            lumas: list[float] = []
            laps: list[float] = []
            for fi in sample_idxs:
                cap.set(cv2.CAP_PROP_POS_FRAMES, fi)
                ok, fr = cap.read()
                if not ok or fr is None:
                    continue
                small = cv2.resize(fr, (240, 240), interpolation=cv2.INTER_AREA)
                g = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
                grays.append(g)
                lumas.append(float(np.mean(g)))
                laps.append(float(cv2.Laplacian(g, cv2.CV_64F).var()))

            if not grays:
                t_cur += window_sec
                continue

            luma = float(np.mean(lumas))
            sharp = float(np.mean(laps))
            if len(grays) >= 2:
                diffs = [float(np.mean(np.abs(grays[i + 1].astype(np.float32) - grays[i].astype(np.float32)))) for i in range(len(grays) - 1)]
                motion = float(np.mean(diffs))
            else:
                motion = 6.0

            reason = ""
            if luma < 18.0:
                reason = "dark/black dead frame"
            elif luma > 246.0:
                reason = "blown-out white frame"
            elif sharp < 18.0:
                reason = "blurry/out-of-focus"
            elif motion > 72.0:
                reason = "excessive chaotic shake"
            elif t_cur < trim_edge and dur > 3.2:
                reason = "shaky start trim"
            elif t_end > dur - trim_edge and dur > 3.2:
                reason = "shaky end trim"

            # Balanced score favoring sharp footage with lively smooth motion (never frozen or chaotic)
            motion_bonus = 1.0 - min(1.0, abs(motion - 16.0) / 34.0)
            sharp_norm = min(1.0, sharp / 240.0)
            exp_bonus = 1.0 - min(1.0, abs(luma - 122.0) / 110.0)
            score = round(sharp_norm * 0.45 + motion_bonus * 0.35 + exp_bonus * 0.20, 4)

            windows.append(
                ScoredVideoWindow(
                    video_path=video_path,
                    media_id=media_id,
                    start_sec=round(t_cur, 2),
                    end_sec=round(t_end, 2),
                    sharpness=round(sharp, 1),
                    motion=round(motion, 1),
                    luma=round(luma, 1),
                    score=score,
                    is_good=(reason == ""),
                    reject_reason=reason,
                )
            )
            t_cur += window_sec
    finally:
        cap.release()

    # Merge contiguous rejected windows into crisp human-readable notes
    bad_runs: list[tuple[float, float, str]] = []
    for w in windows:
        if not w.is_good:
            if bad_runs and abs(w.start_sec - bad_runs[-1][1]) < 0.08 and bad_runs[-1][2] == w.reject_reason:
                bad_runs[-1] = (bad_runs[-1][0], w.end_sec, w.reject_reason)
            else:
                bad_runs.append((w.start_sec, w.end_sec, w.reject_reason))
    for s0, e0, rsn in bad_runs[:6]:
        removed_notes.append(f"{video_path.name} [{s0:.1f}s-{e0:.1f}s]: trimmed ({rsn})")

    # If everything was rejected (e.g. dark moody night clip), keep non-black sharpest half
    if not any(w.is_good for w in windows):
        non_black = [w for w in windows if w.luma >= 12.0] or windows
        non_black.sort(key=lambda x: x.score, reverse=True)
        for w in non_black[: max(1, len(non_black) // 2)]:
            w.is_good = True
            w.reject_reason = ""

    return windows, removed_notes


def _best_subspans_for_video(
    windows: list[ScoredVideoWindow],
    *,
    min_span_sec: float = 1.4,
    max_span_sec: float = 3.2,
    max_spans: int = 8,
) -> list[tuple[float, float, float]]:
    """Convert good 0.5s windows into non-overlapping high-scoring active source subspans."""
    good_runs: list[list[ScoredVideoWindow]] = []
    for w in windows:
        if w.is_good:
            if good_runs and abs(w.start_sec - good_runs[-1][-1].end_sec) < 0.08:
                good_runs[-1].append(w)
            else:
                good_runs.append([w])

    candidates: list[tuple[float, float, float]] = []
    for run in good_runs:
        if not run:
            continue
        run_dur = run[-1].end_sec - run[0].start_sec
        if run_dur < 0.8:
            continue
        step_n = max(2, int(round(2.0 / 0.5)))  # ~2.0s stride
        win_n = max(2, min(len(run), int(round(max_span_sec / 0.5))))
        if len(run) <= win_n:
            sc = float(np.mean([x.score for x in run]))
            candidates.append((run[0].start_sec, run[-1].end_sec, sc))
        else:
            for start_i in range(0, len(run) - 1, max(2, step_n - 1)):
                sub = run[start_i : start_i + win_n]
                sd = sub[-1].end_sec - sub[0].start_sec
                if sd < min_span_sec and start_i > 0:
                    continue
                sc = float(np.mean([x.score for x in sub]))
                candidates.append((sub[0].start_sec, sub[-1].end_sec, sc))

    candidates.sort(key=lambda c: c[2], reverse=True)
    picked: list[tuple[float, float, float]] = []
    for s0, e0, sc in candidates:
        # Keep non-overlapping (allow tiny 0.2s graze) so cuts never replay identical frames
        if all(e0 <= ps + 0.2 or s0 >= pe - 0.2 for ps, pe, _ in picked):
            picked.append((round(s0, 2), round(e0, 2), round(sc, 4)))
            if len(picked) >= max_spans:
                break
    return sorted(picked, key=lambda c: c[0])


# ---------------------------------------------------------------------------
# 2. Multi-Video Highlight & Beat-Locked Timeline Planner
# ---------------------------------------------------------------------------


def _parse_forbidden_ranges(cut_out_notes: Sequence[str], media_id: str) -> list[tuple[float, float]]:
    """Parse explicit Gemini cut-out timestamps like `Cut m2 0.00s-4.00s (...)` into forbidden ranges."""
    ranges: list[tuple[float, float]] = []
    pat = re.compile(rf"\b{re.escape(media_id)}\b[^\d]{{0,18}}(\d+(?:\.\d+)?)\s*s?\s*(?:-|–|to)\s*(\d+(?:\.\d+)?)\s*s?", re.I)
    for note in cut_out_notes:
        for m in pat.finditer(str(note)):
            s0, e0 = float(m.group(1)), float(m.group(2))
            if e0 > s0:
                ranges.append((s0, e0))
    return ranges


def _trim_span_to_clean_windows(
    s0: float,
    e0: float,
    wins: list[ScoredVideoWindow],
    forbidden: list[tuple[float, float]],
) -> tuple[float, float] | None:
    """Trim out any forbidden Gemini cut-out range OR black/dead frame inside `[s0, e0]`."""
    def _is_forbidden(ts: float, te: float) -> bool:
        return any(te > fs + 0.05 and ts < fe - 0.05 for fs, fe in forbidden)

    # First clip edges against forbidden ranges
    cs, ce = s0, e0
    for fs, fe in forbidden:
        if fs <= cs < fe:
            cs = fe
        if fs < ce <= fe:
            ce = fs
    if ce - cs < 0.75:
        return None

    # Keep longest contiguous non-black, non-forbidden run of local windows inside [cs, ce]
    inside = [w for w in wins if w.end_sec > cs + 0.05 and w.start_sec < ce - 0.05]
    if not inside:
        return (round(cs, 2), round(ce, 2))
    best_run: list[ScoredVideoWindow] = []
    cur_run: list[ScoredVideoWindow] = []
    for w in inside:
        # Reject hard black frames (< 16 luma) or explicitly forbidden Gemini ranges
        bad = (w.luma < 16.0) or _is_forbidden(w.start_sec, w.end_sec)
        if not bad:
            cur_run.append(w)
            if len(cur_run) > len(best_run):
                best_run = list(cur_run)
        else:
            cur_run = []
    if best_run:
        ns = max(cs, best_run[0].start_sec)
        ne = min(ce, best_run[-1].end_sec)
        if ne - ns >= 0.75:
            return (round(ns, 2), round(ne, 2))
    return None


def build_crazy_video_cuts(
    video_paths: Sequence[Path],
    *,
    video_report: VideoUnderstandingReport | None = None,
    target_duration_sec: float = 15.0,
    drop_sec: float = 3.0,
    beat_times: Sequence[float] = (),
) -> tuple[list[CrazyVideoCut], list[str]]:
    """Fuse Gemini highlights + local quality scoring into beat-locked interleaved cuts across ALL videos."""
    per_video_spans: list[tuple[Path, str, list[tuple[float, float, str]]]] = []
    all_removed_notes: list[str] = []
    gemini_notes = [str(n) for n in (video_report.cut_out_notes if video_report else [])]
    if gemini_notes:
        all_removed_notes.extend(gemini_notes[:8])

    windows_by_mid: dict[str, list[ScoredVideoWindow]] = {}
    for idx, vp in enumerate(video_paths):
        mid = f"m{idx + 1}"
        wins, rnotes = score_video_windows_local(vp, media_id=mid)
        windows_by_mid[mid] = wins
        all_removed_notes.extend(rnotes)
        forbidden = _parse_forbidden_ranges(gemini_notes, mid)

        dur, _fps, _w, _h = _probe_video_duration_and_fps(vp)
        # Filter Gemini highlights belonging to this video and strictly trim out black/forbidden frames
        gem_spans: list[tuple[float, float, str]] = []
        if video_report and video_report.highlights:
            for h in video_report.highlights:
                if h.media_id != mid:
                    continue
                s0 = max(0.0, min(max(0.0, dur - 0.8), float(h.start_sec)))
                e0 = max(s0 + 0.8, min(dur, float(h.end_sec)))
                trimmed = _trim_span_to_clean_windows(s0, e0, wins, forbidden)
                if trimmed is None:
                    all_removed_notes.append(f"{vp.name} [{s0:.1f}s-{e0:.1f}s]: dropped (black/forbidden trim)")
                    continue
                ts, te = trimmed
                if te - ts > 3.4:
                    cur = ts
                    while cur + 1.1 <= te + 0.05:
                        nxt = min(te, cur + 2.2)
                        gem_spans.append((round(cur, 2), round(nxt, 2), h.reason or f"Gemini {h.shot_role}"))
                        cur = nxt
                else:
                    gem_spans.append((ts, te, h.reason or f"Gemini {h.shot_role}"))

        # Local auto-fill spans MUST strictly obey Gemini's forbidden cut-out ranges!
        local_spans_raw = _best_subspans_for_video(wins, max_spans=8)
        local_spans: list[tuple[float, float, str]] = []
        for s0, e0, sc in local_spans_raw:
            trimmed = _trim_span_to_clean_windows(s0, e0, wins, forbidden)
            if trimmed is not None:
                local_spans.append((trimmed[0], trimmed[1], f"Auto high-score ({sc:.2f})"))

        # Fuse: prioritize Gemini curated spans first, then fill with non-overlapping clean local spans
        merged = list(gem_spans)
        for s0, e0, rsn in local_spans:
            if all(e0 <= gs + 0.35 or s0 >= ge - 0.35 for gs, ge, _ in merged):
                merged.append((s0, e0, rsn))
        if not merged and dur > 0.6:
            # Ultimate fallback: pick non-black, non-forbidden slice
            fallback_ok = [w for w in wins if w.luma >= 18.0 and not any(w.end_sec > fs and w.start_sec < fe for fs, fe in forbidden)]
            if fallback_ok:
                merged.append((fallback_ok[0].start_sec, fallback_ok[-1].end_sec, "Fallback clean slice"))
            else:
                merged.append((0.0, round(min(dur, 3.0), 2), "Fallback best slice"))
        per_video_spans.append((vp, mid, merged))

    # Build beat-locked reel timeline cut durations
    # Opening buildup: 2 crisp cuts before the drop (totalling `drop_sec`)
    t_marks: list[float] = [0.0]
    buildup_split = round(drop_sec * 0.52, 2)
    t_marks.append(max(0.8, min(drop_sec - 0.8, buildup_split)))
    t_marks.append(round(drop_sec, 2))

    # Post-drop: energetic beat-synced cuts (1.1s–1.8s each) right to `target_duration_sec`
    clean_beats = sorted([float(b) for b in beat_times if drop_sec + 0.65 <= float(b) <= target_duration_sec - 0.7])
    last_t = float(t_marks[-1])
    for b in clean_beats:
        gap = b - last_t
        if gap >= 1.10:
            t_marks.append(round(b, 2))
            last_t = b
    # Fill evenly if track gave too few post-drop beats
    while target_duration_sec - last_t > 1.85:
        nxt = round(last_t + 1.45, 2)
        t_marks.append(nxt)
        last_t = nxt
    if target_duration_sec - last_t < 0.75 and len(t_marks) > 3:
        t_marks[-1] = round(target_duration_sec, 2)
    else:
        t_marks.append(round(target_duration_sec, 2))

    # Strictly round-robin interleave ALL videos so every input clip gets star time!
    pointers = [0 for _ in per_video_spans]
    transitions_post_drop = ["whip_left", "zoom_punch_rgb", "whip_right", "flash_strobe", "glitch_slice"]
    cuts: list[CrazyVideoCut] = []
    n_cuts = len(t_marks) - 1

    for ci in range(n_cuts):
        v_idx = ci % len(per_video_spans)
        vp, mid, spans = per_video_spans[v_idx]
        ptr = pointers[v_idx] % len(spans)
        pointers[v_idx] += 1
        s0, e0, rsn = spans[ptr]

        r_start = t_marks[ci]
        r_dur = round(max(0.65, t_marks[ci + 1] - r_start), 3)
        if abs(r_start - drop_sec) < 0.15:
            speed_prof = "speed_ramp"
            trans = "drop_impact"
        elif r_start < drop_sec:
            speed_prof = "buildup_slowmo"
            trans = "cut" if ci == 0 else "whip_right"
        else:
            speed_prof = "speed_ramp" if (ci % 3 == 0) else "fast_punch"
            trans = transitions_post_drop[(ci - 2) % len(transitions_post_drop)]

        cuts.append(
            CrazyVideoCut(
                index=ci,
                source_video=str(vp),
                source_name=vp.name,
                media_id=mid,
                source_start_sec=s0,
                source_end_sec=e0,
                reel_start_sec=round(r_start, 3),
                reel_duration_sec=r_dur,
                speed_profile=speed_prof,
                transition_in=trans,
                reason=rsn,
            )
        )

    return cuts, all_removed_notes


# ---------------------------------------------------------------------------
# 3. Smart 9:16 Aspect Adapter (Zero Cropped Bikes, Zero Black Bars)
# ---------------------------------------------------------------------------


def _frame_to_9x16_smart(fr: np.ndarray) -> np.ndarray:
    """Vertical -> crisp 1080x1920 cover. Landscape -> full-width sharp subject over live blurred fill."""
    sh, sw = fr.shape[:2]
    if sw <= 0 or sh <= 0:
        return np.zeros((H, W, 3), dtype=np.uint8)
    src_ar = sw / float(sh)
    tgt_ar = W / float(H)

    if src_ar <= 0.85:
        # Vertical/near-vertical: crisp cover crop to 1080x1920
        if src_ar > tgt_ar:
            new_w = int(round(sh * tgt_ar))
            x0 = max(0, (sw - new_w) // 2)
            crop = fr[:, x0 : x0 + new_w]
        else:
            new_h = int(round(sw / tgt_ar))
            y0 = max(0, (sh - new_h) // 2)
            crop = fr[y0 : y0 + new_h, :]
        return cv2.resize(crop, (W, H), interpolation=cv2.INTER_CUBIC)

    # Landscape clip (e.g. 720x400 wide riding shot):
    # Live blurred background fill (darkened for cinema depth) + FULL uncropped sharp bike frame centered!
    bg_h = H
    bg_w = int(round(bg_h * src_ar))
    bg_scaled = cv2.resize(fr, (max(W, bg_w), bg_h), interpolation=cv2.INTER_LINEAR)
    bx0 = max(0, (bg_scaled.shape[1] - W) // 2)
    bg_crop = bg_scaled[:, bx0 : bx0 + W]
    bg_blur = cv2.GaussianBlur(bg_crop, (0, 0), 28.0)
    bg_dark = np.clip(bg_blur.astype(np.float32) * 0.56, 0, 255)

    # Slight vertical generosity (up to 1.08x zoom capped so full bike body stays visible)
    fg_w = W
    fg_h = min(int(H * 0.72), max(460, int(round(fg_w / max(0.5, src_ar)))))
    fg_sharp = cv2.resize(fr, (fg_w, fg_h), interpolation=cv2.INTER_CUBIC).astype(np.float32)
    y0 = (H - fg_h) // 2

    # Soft feathered vertical seam (48px) so background and foreground melt seamlessly
    feather = min(48, fg_h // 6)
    alpha = np.ones((fg_h, fg_w), dtype=np.float32)
    ramp = np.linspace(0.0, 1.0, feather, dtype=np.float32)
    alpha[:feather, :] = ramp[:, None]
    alpha[-feather:, :] = ramp[::-1, None]
    a3 = alpha[:, :, None]

    bg_dark[y0 : y0 + fg_h, :] = bg_dark[y0 : y0 + fg_h, :] * (1.0 - a3) + fg_sharp * a3
    return np.clip(bg_dark, 0, 255).astype(np.uint8)


# ---------------------------------------------------------------------------
# 4. Real Moving Frame Decoder + Speed-Ramp Sampler + VFX Primitives
# ---------------------------------------------------------------------------


def _sample_cut_frames(cut: CrazyVideoCut, n_out: int) -> list[np.ndarray]:
    """Decode REAL moving video frames from `(source_video, s0, e0)` using smooth speed-ramp sampling."""
    cap = cv2.VideoCapture(cut.source_video)
    if not cap.isOpened():
        return [np.zeros((H, W, 3), dtype=np.uint8) for _ in range(n_out)]

    fps = float(cap.get(cv2.CAP_PROP_FPS) or 30.0)
    if fps <= 1.0 or fps > 120.0:
        fps = 30.0
    total_f = max(1, int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 1))
    s_idx = max(0, min(total_f - 1, int(round(cut.source_start_sec * fps))))
    e_idx = max(s_idx + 1, min(total_f - 1, int(round(cut.source_end_sec * fps))))

    # Read entire curated range once sequentially (way faster & smoother than random seeks!)
    raw_pool: list[np.ndarray] = []
    cap.set(cv2.CAP_PROP_POS_FRAMES, s_idx)
    while len(raw_pool) < max(2, e_idx - s_idx + 1):
        ok, fr = cap.read()
        if not ok or fr is None:
            break
        raw_pool.append(fr)
    cap.release()

    if not raw_pool:
        return [np.zeros((H, W, 3), dtype=np.uint8) for _ in range(n_out)]

    # Pre-adapt unique frames on demand
    adapted_cache: dict[int, np.ndarray] = {}
    out: list[np.ndarray] = []
    max_i = len(raw_pool) - 1

    for k in range(n_out):
        u = k / float(max(1, n_out - 1))
        if cut.speed_profile == "buildup_slowmo":
            # Buttery slow start accelerating cleanly into the drop
            p = 0.55 * u + 0.45 * (u * u)
        elif cut.speed_profile == "speed_ramp":
            # Monotonic S-curve whip-in -> buttery slow-mo hero peak -> rush-out!
            p = u + 0.14 * math.sin(2.0 * math.pi * u)
        else:  # fast_punch
            p = u
        p = max(0.0, min(1.0, p))
        src_i = int(round(p * max_i))
        if src_i not in adapted_cache:
            fr_raw = _rotate_frame_cw(raw_pool[src_i], cut.rotation_cw_deg)
            adapted_cache[src_i] = _frame_to_9x16_smart(fr_raw)
        out.append(adapted_cache[src_i])
    return out


def _directional_motion_blur(fr: np.ndarray, ksize: int, direction: str) -> np.ndarray:
    k = max(3, int(ksize))
    if k % 2 == 0:
        k += 1
    kernel = np.zeros((k, k), dtype=np.float32)
    if direction in {"left", "right"}:
        kernel[k // 2, :] = 1.0 / k
    else:
        kernel[:, k // 2] = 1.0 / k
    return cv2.filter2D(fr, -1, kernel)


def _apply_rgb_split(fr: np.ndarray, shift_px: int) -> np.ndarray:
    s = max(1, int(shift_px))
    out = fr.copy()
    out[:, s:, 2] = fr[:, :-s, 2]  # Red shift right
    out[:, :-s, 0] = fr[:, s:, 0]  # Blue shift left
    return out


def _apply_unified_grade(fr: np.ndarray, scurve: np.ndarray, vig: np.ndarray, grade_mode: str) -> np.ndarray:
    f = cv2.LUT(fr, scurve).astype(np.float32) / 255.0
    if grade_mode == "midnight_crimson":
        sh, hi = np.array([1.14, 0.94, 0.96]), np.array([0.92, 0.96, 1.18])
    elif grade_mode == "emerald_gold":
        sh, hi = np.array([1.02, 1.08, 0.92]), np.array([0.88, 1.06, 1.15])
    else:  # cinematic teal-orange / moody night contrast
        sh, hi = np.array([1.12, 1.01, 0.92]), np.array([0.90, 1.02, 1.16])
    luma = (0.114 * f[:, :, 0] + 0.587 * f[:, :, 1] + 0.299 * f[:, :, 2])[:, :, None]
    f = np.clip(f * (sh * (1.0 - luma) + hi * luma), 0.0, 1.0)
    # Mild saturation boost via HSV
    u8 = (f * 255.0).astype(np.uint8)
    hsv = cv2.cvtColor(u8, cv2.COLOR_BGR2HSV).astype(np.float32)
    hsv[:, :, 1] = np.clip(hsv[:, :, 1] * 1.18, 0, 255)
    graded = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR).astype(np.float32)
    return np.clip(graded * vig, 0, 255).astype(np.uint8)


def _render_title_card_rgba(settings: Settings, title_main: str, title_sub: str, accent_rgb: tuple[int, int, int]) -> tuple[np.ndarray, int, int]:
    w_box, h_box = 780, 178
    img = Image.new("RGBA", (w_box, h_box), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    main_txt = (title_main or "EDIT").strip().upper()[:16]
    sub_txt = (title_sub or "").strip().upper()[:24]

    f_main = _load_bold_font(settings, 88)
    while f_main.size > 44:
        bb = d.textbbox((0, 0), main_txt, font=f_main)
        if bb[2] - bb[0] <= w_box - 40:
            break
        f_main = _load_bold_font(settings, f_main.size - 4)

    bb_m = d.textbbox((0, 0), main_txt, font=f_main)
    tw_m, th_m = bb_m[2] - bb_m[0], bb_m[3] - bb_m[1]
    tx_m = (w_box - tw_m) // 2 - bb_m[0]
    ty_m = 16 if sub_txt else (h_box - th_m) // 2 - bb_m[1]
    d.text((tx_m + 5, ty_m + 6), main_txt, font=f_main, fill=(0, 0, 0, 190))
    d.text((tx_m, ty_m), main_txt, font=f_main, fill=(255, 255, 255, 255), stroke_width=4, stroke_fill=(0, 0, 0, 220))

    if sub_txt:
        f_sub = _load_bold_font(settings, 34)
        bb_s = d.textbbox((0, 0), sub_txt, font=f_sub)
        tw_s = bb_s[2] - bb_s[0]
        pill_w = min(w_box - 60, tw_s + 52)
        px0 = (w_box - pill_w) // 2
        py0 = ty_m + th_m + 22
        d.rounded_rectangle((px0, py0, px0 + pill_w, py0 + 48), radius=24, fill=(10, 12, 18, 210), outline=(*accent_rgb, 240), width=3)
        sx = (w_box - tw_s) // 2 - bb_s[0]
        d.text((sx, py0 + 7 - bb_s[1] + 2), sub_txt, font=f_sub, fill=(*accent_rgb, 255))

    x0 = max(INNER_X_MIN, min(INNER_X_MAX - w_box, (W - w_box) // 2))
    y0 = max(INNER_Y_MIN, min(INNER_Y_MAX - h_box, 360))
    return np.array(img, dtype=np.uint8), x0, y0


def _mix_drop_and_whoosh_sfx(
    ffmpeg_exe: str,
    sliced_audio: Path,
    out_wav: Path,
    duration_sec: float,
    drop_sec: float,
    whip_times: Sequence[float],
) -> None:
    sr = 44100
    base = _decode_pcm_f32(ffmpeg_exe, sliced_audio, sample_rate=sr, channels=2, duration_sec=duration_sec)
    n_s = int(round(duration_sec * sr))
    base = np.vstack([base, np.zeros((max(0, n_s - len(base)), 2), dtype=np.float32)])[:n_s]

    rng = np.random.default_rng(771)
    # 1) Sub-bass drop impact boom (105Hz -> 36Hz pitch drop + crisp transient)
    b_len = int(0.65 * sr)
    tb = np.arange(b_len, dtype=np.float32) / float(sr)
    f_boom = 108.0 * np.exp(-tb * 7.0) + 36.0
    boom = np.sin(2.0 * math.pi * np.cumsum(f_boom) / sr) * np.exp(-tb * 4.5) * 0.48
    d_idx = max(0, int(round((drop_sec - 0.03) * sr)))
    ln = min(b_len, n_s - d_idx)
    if ln > 0:
        base[d_idx : d_idx + ln, 0] += boom[:ln]
        base[d_idx : d_idx + ln, 1] += boom[:ln]

    # 2) Subtle whip-pan whoosh SFX 2 frames before whip transitions
    w_len = int(0.28 * sr)
    tw = np.arange(w_len, dtype=np.float32) / float(sr)
    env = np.maximum(0.0, np.sin(np.linspace(0.0, math.pi, w_len, dtype=np.float32))) ** 1.8
    raw_n = rng.standard_normal(w_len).astype(np.float32)
    whoosh = np.convolve(raw_n, np.ones(14, dtype=np.float32) / 14.0, mode="same") * env * 0.24
    for wt in whip_times:
        s0 = max(0, int(round((wt - 0.06) * sr)))
        l2 = min(w_len, n_s - s0)
        if l2 > 0:
            base[s0 : s0 + l2, 0] += whoosh[:l2] * 0.85
            base[s0 : s0 + l2, 1] += whoosh[:l2] * 1.00

    _write_wav_f32(out_wav, np.clip(base, -0.96, 0.96), sr)


# ---------------------------------------------------------------------------
# 5. Main Entry Point: Real Multi-Video Crazy Edit Montage
# ---------------------------------------------------------------------------


def render_crazy_video_montage(
    settings: Settings,
    *,
    video_paths: Sequence[Path],
    audio_path: Path,
    output_mp4: Path,
    work_dir: Path,
    video_report: VideoUnderstandingReport | None = None,
    title_main: str = "",
    title_sub: str = "",
    accent_rgb: tuple[int, int, int] = (255, 208, 72),
    style: str = "viral_mashup",
    grade_mode: str = "teal_orange",
    no_title: bool = False,
    target_duration_sec: float = 15.0,
    buildup_sec: float = 3.0,
    song_title: str = "",
    mock: bool = False,
) -> dict[str, Any]:
    """Render a real moving-video crazy cut Reel from one or more uploaded videos."""
    valid_videos = [Path(p) for p in video_paths if Path(p).exists()]
    if not valid_videos:
        raise ValueError("render_crazy_video_montage requires at least one existing video file.")

    work_dir.mkdir(parents=True, exist_ok=True)
    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    ff = resolve_ffmpeg_exe(settings)

    # 1) Music drop & 100Hz sub-bass envelope analysis
    drop_info = analyze_music_drop_and_beats(
        audio_path,
        ffmpeg_exe=ff,
        work_dir=work_dir / "_music_analysis",
        target_duration_sec=target_duration_sec,
        buildup_sec=buildup_sec,
    )
    eff_dur = float(drop_info.window_duration_sec)
    drop_sec = float(drop_info.drop_time_in_window_sec)
    beats = list(drop_info.beat_times_sec)
    strong_beats = set(round(float(b), 1) for b in (drop_info.strong_beat_times_sec or beats[::2]))
    bass_env = np.array(drop_info.bass_env_100hz, dtype=np.float32) if drop_info.bass_env_100hz else np.zeros(int(eff_dur * 100), dtype=np.float32)

    # 2) Fuse Gemini report + local dead-segment scoring into beat-locked multi-video cuts
    cuts, removed_notes = build_crazy_video_cuts(
        valid_videos,
        video_report=video_report,
        target_duration_sec=eff_dur,
        drop_sec=drop_sec,
        beat_times=beats,
    )

    # 2b) Auto-detect & correct baked-in sideways/upside-down phone clips before rendering
    rot_by_path: dict[str, int] = {}
    for vp in valid_videos:
        deg, conf, r_why = detect_baked_rotation_degrees(settings, vp, mock=mock)
        rot_by_path[str(vp)] = deg
        if deg:
            logger.info("Auto-rotating sideways clip %s by %d° CW (conf=%.2f: %s)", vp.name, deg, conf, r_why)
    for cut in cuts:
        cut.rotation_cw_deg = rot_by_path.get(cut.source_video, 0)

    # 3) Mix sub-bass drop thump + whip-pan whoosh SFX cleanly onto sliced audio
    whip_times = [c.reel_start_sec for c in cuts if c.transition_in in {"whip_left", "whip_right"}]
    sfx_wav = work_dir / "_crazy_sfx_mix.wav"
    _mix_drop_and_whoosh_sfx(ff, drop_info.sliced_audio_path, sfx_wav, eff_dur, drop_sec, whip_times)

    # 4) Precompute grade LUT, vignette, title card, and choose climax neon freeze-outline cut
    scurve = _build_scurve_lut(0.28)
    vig = _build_vignette_mask(0.30)
    title_rgba, tx0, ty0 = _render_title_card_rgba(settings, title_main, title_sub, accent_rgb) if (not no_title and title_main.strip()) else (None, 0, 0)
    outline_cut_idx = min(len(cuts) - 1, max(2, len(cuts) // 2)) if len(cuts) >= 4 else -1
    outline_hold_f = 13  # ~0.43s punchy neural neon freeze-outline hit

    # 5) Stream real moving edited frames directly into FFmpeg (high quality + loudnorm -14 LUFS)
    fade_out_st = max(0.2, eff_dur - 0.35)
    cmd = [
        ff, "-y", "-loglevel", "error",
        "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "bgr24",
        "-s", f"{W}x{H}", "-r", str(OUT_FPS), "-i", "-",
        "-i", str(sfx_wav),
        "-map", "0:v:0", "-map", "1:a:0",
        "-af", f"loudnorm=I=-14:TP=-1.5:LRA=11,afade=t=in:st=0:d=0.08,afade=t=out:st={fade_out_st:.2f}:d=0.32",
        "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-profile:v", "high", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "160k", "-ar", "44100",
        "-t", f"{eff_dur:.3f}", "-movflags", "+faststart",
        str(output_mp4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    assert proc.stdin is not None

    prev_tail_frame: np.ndarray | None = None
    prev_out_small: np.ndarray | None = None
    interframe_diffs: list[float] = []
    global_fi = 0
    drop_f = int(round(drop_sec * OUT_FPS))
    rng = np.random.default_rng(2026)

    try:
        for ci, cut in enumerate(cuts):
            n_out = max(12, int(round(cut.reel_duration_sec * OUT_FPS)))
            cut_frames = _sample_cut_frames(cut, n_out)

            # Prepare one crisp neural `rembg` freeze-outline contour on climax cut (skip in fast mock unit tests)
            outline_poly: np.ndarray | None = None
            outline_ref: np.ndarray | None = None
            if ci == outline_cut_idx and not mock:
                ref_raw = _apply_unified_grade(cut_frames[0], scurve, vig, grade_mode)
                mk = _segment_hero_subject_mask(cut_frames[0])
                hard = (mk >= 0.45).astype(np.uint8) * 255
                cnts, _ = cv2.findContours(hard, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
                if cnts:
                    lg = max(cnts, key=cv2.contourArea)
                    eps = 0.0028 * cv2.arcLength(lg, True)
                    outline_poly = cv2.approxPolyDP(lg, eps, True).reshape(-1, 2).astype(np.int32)
                    outline_ref = ref_raw

            for li, raw_fr in enumerate(cut_frames):
                t_s = global_fi / float(OUT_FPS)
                fr = _apply_unified_grade(raw_fr, scurve, vig, grade_mode)

                # A) Climax neural `rembg` freeze-step neon outline hit -> snaps back to live motion!
                if outline_poly is not None and outline_ref is not None and li < outline_hold_f:
                    p = _smoothstep(li / float(max(1, outline_hold_f - 2)))
                    dark = (outline_ref.astype(np.float32) * 0.50).astype(np.uint8)
                    n_d = max(2, int(round(p * len(outline_poly))))
                    glow_l = np.zeros_like(dark)
                    col_bgr = (accent_rgb[2], accent_rgb[1], accent_rgb[0])
                    cv2.polylines(glow_l, [outline_poly[:n_d]], isClosed=(p >= 0.99), color=col_bgr, thickness=8, lineType=cv2.LINE_AA)
                    glow = cv2.GaussianBlur(glow_l, (0, 0), 10.0)
                    core = np.zeros_like(dark)
                    cv2.polylines(core, [outline_poly[:n_d]], isClosed=(p >= 0.99), color=(255, 255, 255), thickness=2, lineType=cv2.LINE_AA)
                    fr = np.clip(dark.astype(np.float32) + glow.astype(np.float32) * 1.2 + core.astype(np.float32) * 0.9, 0, 255).astype(np.uint8)

                # B) Continuous 100Hz bass-reactive micro-pulse post-drop
                e_idx = min(len(bass_env) - 1, int(round(t_s * 100))) if len(bass_env) > 0 else 0
                bass_lvl = float(bass_env[e_idx]) if len(bass_env) > 0 else 0.0
                if t_s >= drop_sec:
                    pulse = 1.0 + min(0.036, bass_lvl * 0.038)
                    if pulse > 1.003:
                        fr = _crop_zoom(fr, pulse)

                # C) Cut-seam transitions directly on live motion
                if ci > 0 and li < 6:
                    tp = _smoothstep(li / 5.0)
                    if cut.transition_in in {"whip_left", "whip_right"}:
                        dir_s = "left" if cut.transition_in == "whip_left" else "right"
                        sign = -1 if dir_s == "left" else 1
                        shift = int(round((1.0 - tp) * 180 * sign))
                        m_sh = np.float32([[1.0, 0.0, shift], [0.0, 1.0, 0.0]])
                        moved = cv2.warpAffine(fr, m_sh, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
                        fr = _directional_motion_blur(moved, int(round(19 * (1.0 - tp) + 3)), dir_s)
                    elif cut.transition_in == "zoom_punch_rgb":
                        zp = 1.0 + (1.0 - tp) * 0.16
                        fr = _crop_zoom(fr, zp, dx=float(rng.uniform(-8, 8) * (1 - tp)), dy=float(rng.uniform(-6, 6) * (1 - tp)))
                        if li < 4:
                            fr = _apply_rgb_split(fr, int(round(14 * (1.0 - li / 4.0) + 3)))
                    elif cut.transition_in == "flash_strobe" and li < 2:
                        fr = np.clip(fr.astype(np.float32) * 1.48 + 52.0, 0, 255).astype(np.uint8)
                    elif cut.transition_in == "glitch_slice" and li < 4:
                        fr = _apply_rgb_split(fr, 10)
                        for _ in range(3):
                            by0 = int(rng.integers(0, H - 120))
                            bh = int(rng.integers(32, 96))
                            fr[by0 : by0 + bh] = np.roll(fr[by0 : by0 + bh], int(rng.integers(-50, 50)), axis=1)
                    elif cut.transition_in == "drop_impact":
                        if li < 2:
                            fr = np.clip(fr.astype(np.float32) * 1.65 + 75.0, 0, 255).astype(np.uint8)
                        else:
                            zp = 1.0 + (1.0 - tp) * 0.20
                            fr = _apply_rgb_split(_crop_zoom(fr, zp), 12)

                # Brief extra white flash punch right at exact beat drop frame
                if abs(global_fi - drop_f) == 0 and ci == 0:
                    fr = np.clip(fr.astype(np.float32) * 1.55 + 65.0, 0, 255).astype(np.uint8)

                # D) Subtle beat shake on strong post-drop hits
                if t_s >= drop_sec + 0.3 and round(t_s, 1) in strong_beats and li >= 6 and (global_fi % 15 == 0):
                    fr = _crop_zoom(fr, 1.03, dx=float(rng.uniform(-7, 7)), dy=float(rng.uniform(-5, 5)))

                # E) Sleek safe-zone opening title card during buildup
                if title_rgba is not None and 0.20 <= t_s <= max(0.9, drop_sec - 0.12):
                    tin = _smoothstep(min(1.0, (t_s - 0.20) / 0.35))
                    tout = _smoothstep(min(1.0, (drop_sec - 0.12 - t_s) / 0.28))
                    a_mult = min(tin, tout)
                    ov = title_rgba.copy()
                    ov[:, :, 3] = np.clip(ov[:, :, 3].astype(np.float32) * a_mult, 0, 255).astype(np.uint8)
                    y_shift = int(round((1.0 - tin) * -22))
                    fr = _composite_rgba(fr, ov, tx0, max(INNER_Y_MIN, ty0 + y_shift))

                cur_s = cv2.resize(fr, (135, 240), interpolation=cv2.INTER_AREA).astype(np.float32)
                if prev_out_small is not None:
                    interframe_diffs.append(float(np.mean(np.abs(cur_s - prev_out_small))))
                prev_out_small = cur_s
                prev_tail_frame = fr
                proc.stdin.write(fr.tobytes())
                global_fi += 1

        # Pad final frames gently if rounding left us short of target frames
        target_f = int(round(eff_dur * OUT_FPS))
        while global_fi < target_f and prev_tail_frame is not None:
            proc.stdin.write(prev_tail_frame.tobytes())
            global_fi += 1
    finally:
        if proc.stdin:
            proc.stdin.close()
        stderr = (proc.stderr.read() if proc.stderr else b"").decode("utf-8", errors="ignore")
        rc = proc.wait()
        if rc != 0:
            raise RuntimeError(f"FFmpeg failed in render_crazy_video_montage: {stderr[-800:]}")

    mean_motion = round(float(np.mean(interframe_diffs)) if interframe_diffs else 0.0, 2)
    sources_used = sorted({c.source_name for c in cuts})
    report_path = output_mp4.parent / "video_edit_report.json"
    report_data = {
        "engine": "video_crazy_edit",
        "style": style,
        "grade_mode": grade_mode,
        "music_title": song_title or audio_path.stem,
        "music_window_start_sec": round(float(drop_info.window_start_sec), 2),
        "music_drop_in_reel_sec": round(drop_sec, 2),
        "bpm": round(float(drop_info.bpm), 1),
        "duration_sec": round(global_fi / float(OUT_FPS), 2),
        "fps": OUT_FPS,
        "resolution": f"{W}x{H}",
        "sources_used": sources_used,
        "scenes_count": len(cuts),
        "mean_interframe_motion": mean_motion,
        "rotations_applied": {Path(k).name: v for k, v in rot_by_path.items()},
        "cut_out_notes": removed_notes,
        "cuts": [asdict(c) for c in cuts],
    }
    report_path.write_text(json.dumps(report_data, indent=2), encoding="utf-8")

    return {
        "engine": "video_crazy_edit",
        "video_path": str(output_mp4),
        "style": style,
        "duration_sec": report_data["duration_sec"],
        "scenes_count": len(cuts),
        "music_window_start_sec": report_data["music_window_start_sec"],
        "music_drop_in_reel_sec": report_data["music_drop_in_reel_sec"],
        "bpm": report_data["bpm"],
        "size_mb": round(output_mp4.stat().st_size / (1024 * 1024), 2),
        "sources_used": sources_used,
        "rotations_applied": report_data["rotations_applied"],
        "cut_out_notes": removed_notes,
        "cuts": report_data["cuts"],
        "mean_interframe_motion": mean_motion,
        "report_path": str(report_path),
    }

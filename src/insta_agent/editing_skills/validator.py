"""Honest QC validator: universal media checks + per-skill checklists."""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from insta_agent.config import Settings, resolve_ffmpeg_exe
from insta_agent.editing_skills.planner import EditingSkillPlan

# Instagram Reels safe zones on a 1080x1920 canvas (~10% sides, above bottom UI)
SAFE_X_MIN = 100
SAFE_X_MAX = 980
SAFE_Y_MIN = 180
SAFE_Y_MAX = 1560


@dataclass(frozen=True)
class ValidationCheck:
    name: str
    passed: bool
    detail: str


@dataclass
class ValidationReport:
    passed: bool
    checks: list[ValidationCheck] = field(default_factory=list)
    repair_hints: list[str] = field(default_factory=list)


def _probe_video(ffmpeg_exe: str, video_path: Path) -> dict[str, Any]:
    proc = subprocess.run([ffmpeg_exe, "-i", str(video_path)], capture_output=True, text=True, check=False)
    stderr = proc.stderr or ""
    width, height = 0, 0
    has_audio = False
    dur = 0.0
    vm = re.search(r"Stream\s+#\d+:\d+.*?Video:.*?\b(\d{2,5})x(\d{2,5})\b", stderr)
    if vm:
        width, height = int(vm.group(1)), int(vm.group(2))
    if re.search(r"Stream\s+#\d+:\d+.*?Audio:", stderr):
        has_audio = True
    dm = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", stderr)
    if dm:
        dur = int(dm.group(1)) * 3600 + int(dm.group(2)) * 60 + float(dm.group(3))
    return {"width": width, "height": height, "has_audio": has_audio, "duration_sec": dur}


def _detect_volume(ffmpeg_exe: str, video_path: Path) -> tuple[float | None, float | None]:
    proc = subprocess.run(
        [ffmpeg_exe, "-i", str(video_path), "-af", "volumedetect", "-vn", "-sn", "-dn", "-f", "null", "-"],
        capture_output=True,
        text=True,
        check=False,
    )
    stderr = proc.stderr or ""
    mean_m = re.search(r"mean_volume:\s*([-\d.]+)\s*dB", stderr)
    max_m = re.search(r"max_volume:\s*([-\d.]+)\s*dB", stderr)
    mean_db = float(mean_m.group(1)) if mean_m else None
    max_db = float(max_m.group(1)) if max_m else None
    return mean_db, max_db


def _detect_black_segments(ffmpeg_exe: str, video_path: Path) -> list[str]:
    proc = subprocess.run(
        [
            ffmpeg_exe,
            "-i",
            str(video_path),
            "-vf",
            "blackdetect=d=0.5:pix_th=0.10",
            "-an",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    stderr = proc.stderr or ""
    return re.findall(r"black_start:[\d.]+\s+black_end:[\d.]+\s+black_duration:[\d.]+", stderr)


def _sample_brightness_ok(video_path: Path) -> tuple[bool, list[float]]:
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        return False, []
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    vals: list[float] = []
    try:
        for frac in (0.10, 0.30, 0.50, 0.70, 0.90):
            idx = max(0, min(max(0, total - 1), int(round(total * frac)))) if total > 0 else 0
            cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
            ok, frame = cap.read()
            if not ok or frame is None:
                continue
            vals.append(round(float(np.mean(frame)), 2))
    finally:
        cap.release()
    if not vals:
        return False, []
    return all(v > 12.0 for v in vals), vals


def _check_bboxes_safe(bboxes: Any) -> tuple[bool, str]:
    if not isinstance(bboxes, list) or not bboxes:
        return False, "No bounding boxes recorded."
    for i, bb in enumerate(bboxes):
        if not isinstance(bb, (list, tuple)) or len(bb) != 4:
            return False, f"Malformed bbox at index {i}: {bb!r}"
        x0, y0, x1, y1 = [float(v) for v in bb]
        if x0 < SAFE_X_MIN or x1 > SAFE_X_MAX or y0 < SAFE_Y_MIN or y1 > SAFE_Y_MAX:
            return (
                False,
                f"Bbox {i} ({x0:.0f},{y0:.0f},{x1:.0f},{y1:.0f}) outside safe zone "
                f"[{SAFE_X_MIN},{SAFE_Y_MIN},{SAFE_X_MAX},{SAFE_Y_MAX}]",
            )
    return True, f"{len(bboxes)} bbox(es) inside IG safe zone."


def validate_edit_output(
    settings: Settings,
    video_path: Path,
    *,
    plan: EditingSkillPlan,
    step_metadata: dict[str, dict[str, Any]],
    input_video: Path | None = None,
) -> ValidationReport:
    """Run universal Reel QC checks plus per-skill checklists. Never fakes a pass."""
    checks: list[ValidationCheck] = []
    hints: list[str] = []

    if not video_path.exists() or video_path.stat().st_size <= 10_000:
        size = video_path.stat().st_size if video_path.exists() else 0
        checks.append(ValidationCheck("file_exists", False, f"Missing or tiny output MP4 ({size} bytes)."))
        return ValidationReport(passed=False, checks=checks, repair_hints=["reencode_base"])

    checks.append(ValidationCheck("file_exists", True, f"{video_path.stat().st_size / (1024 * 1024):.2f} MB"))

    ffmpeg_exe = resolve_ffmpeg_exe(settings)
    info = _probe_video(ffmpeg_exe, video_path)
    w, h, dur, has_audio = int(info["width"]), int(info["height"]), float(info["duration_sec"]), bool(info["has_audio"])

    res_ok = (w == 1080 and h == 1920)
    checks.append(ValidationCheck("resolution_aspect", res_ok, f"{w}x{h} (expected 1080x1920 9:16)"))
    if not res_ok:
        hints.append("fix_resolution")

    dur_ok = 3.0 <= dur <= 90.0
    checks.append(ValidationCheck("duration", dur_ok, f"{dur:.2f}s (target ~{plan.target_duration_sec:.1f}s)"))
    if not dur_ok:
        hints.append("fix_duration")

    if not has_audio:
        checks.append(ValidationCheck("audio_present", False, "No audio stream present."))
        hints.append("fix_audio_loudnorm")
    else:
        mean_db, max_db = _detect_volume(ffmpeg_exe, video_path)
        aud_ok = mean_db is not None and max_db is not None and mean_db > -55.0 and max_db > -45.0
        checks.append(
            ValidationCheck(
                "audio_present",
                aud_ok,
                f"mean={mean_db} dB, max={max_db} dB",
            )
        )
        if not aud_ok:
            hints.append("fix_audio_loudnorm")

    black_segs = _detect_black_segments(ffmpeg_exe, video_path)
    bright_ok, sample_vals = _sample_brightness_ok(video_path)
    no_black_ok = (len(black_segs) == 0) and bright_ok
    checks.append(
        ValidationCheck(
            "no_black_frames",
            no_black_ok,
            f"black_segments={len(black_segs)}, sample_luma={sample_vals}",
        )
    )
    if not no_black_ok:
        hints.append("fix_black_frames")

    # Universal safe-zone audit across any step emitting text/caption bboxes
    all_bboxes: list[Any] = []
    for meta in step_metadata.values():
        for key in ("text_bboxes", "caption_bboxes"):
            b = meta.get(key)
            if isinstance(b, list):
                all_bboxes.extend(b)
    if all_bboxes:
        sz_ok, sz_detail = _check_bboxes_safe(all_bboxes)
        checks.append(ValidationCheck("safe_zones", sz_ok, sz_detail))
        if not sz_ok:
            hints.append("fix_safe_zones")
    else:
        checks.append(ValidationCheck("safe_zones", True, "No text/caption overlays in this edit."))

    # Per-skill checklist verification
    for st in plan.steps:
        slug = st.skill_slug
        meta = step_metadata.get(slug) or {}
        if slug == "beat-sync-montage":
            cuts = int(meta.get("beat_cuts_count") or 0)
            ok = cuts >= 4
            checks.append(ValidationCheck("skill:beat-sync-montage", ok, f"beat_cuts_count={cuts} (need >=4)"))
        elif slug == "masking-feathered-reveals":
            fp = float(meta.get("feather_px") or 0.0)
            rf = int(meta.get("reveal_frames") or 0)
            ok = fp >= 10.0 and rf >= 10
            checks.append(ValidationCheck("skill:masking-feathered-reveals", ok, f"feather_px={fp}, reveal_frames={rf}"))
        elif slug == "text-animation-presets":
            ok, det = _check_bboxes_safe(meta.get("text_bboxes"))
            checks.append(ValidationCheck("skill:text-animation-presets", ok, det))
            if not ok:
                hints.append("fix_safe_zones")
        elif slug == "speed-ramping-slow-motion":
            min_s = float(meta.get("min_speed") if meta.get("min_speed") is not None else 1.0)
            max_s = float(meta.get("max_speed") if meta.get("max_speed") is not None else 1.0)
            ok = min_s < 0.7 and max_s > 1.2
            checks.append(ValidationCheck("skill:speed-ramping-slow-motion", ok, f"min_speed={min_s:.2f}, max_speed={max_s:.2f}"))
        elif slug == "colour-grading-glow-curves":
            delta = float(meta.get("mean_rgb_delta") or 0.0)
            ok = delta >= 1.5
            checks.append(ValidationCheck("skill:colour-grading-glow-curves", ok, f"mean_rgb_delta={delta:.2f} (need >=1.5)"))
        elif slug == "procedural-transitions":
            tc = int(meta.get("transition_count") or 0)
            ok = tc >= 2
            checks.append(ValidationCheck("skill:procedural-transitions", ok, f"transition_count={tc} (need >=2)"))
        elif slug == "word-by-word-auto-captions":
            wc = int(meta.get("word_count") or 0)
            bb_ok, bb_det = _check_bboxes_safe(meta.get("caption_bboxes"))
            ok = wc >= 3 and bb_ok
            checks.append(ValidationCheck("skill:word-by-word-auto-captions", ok, f"word_count={wc}; {bb_det}"))
            if not bb_ok:
                hints.append("fix_safe_zones")
        elif slug == "final-polish-qc-pass":
            cp_raw = str(meta.get("cover_path") or "")
            cp = Path(cp_raw) if cp_raw else None
            cover_ok = False
            cover_luma = 0.0
            if cp is not None and cp.exists():
                img = cv2.imread(str(cp))
                if img is not None:
                    cover_luma = float(np.mean(img))
                    cover_ok = cover_luma > 12.0
            lufs = meta.get("integrated_lufs")
            lufs_ok = lufs is not None and (-20.0 <= float(lufs) <= -10.0)
            ok = cover_ok and lufs_ok
            checks.append(
                ValidationCheck(
                    "skill:final-polish-qc-pass",
                    ok,
                    f"cover_ok={cover_ok} (luma={cover_luma:.1f}), integrated_lufs={lufs}",
                )
            )
            if not lufs_ok:
                hints.append("fix_audio_loudnorm")
        # --- Phase 2 skill checklists ---
        elif slug == "keyframe-easing-graphs":
            kc = int(meta.get("keyframe_count") or 0)
            msd = float(meta.get("max_scale_delta") or 0.0)
            mpan = float(meta.get("max_pan_px") or 0.0)
            ok = kc >= 3 and (msd >= 0.05 or mpan >= 15.0)
            checks.append(ValidationCheck("skill:keyframe-easing-graphs", ok, f"keyframes={kc}, scale_delta={msd}, max_pan={mpan}"))
        elif slug == "splice-blend-opacity-transitions":
            st = int(meta.get("splice_transitions") or 0)
            ok = st >= 2
            checks.append(ValidationCheck("skill:splice-blend-opacity-transitions", ok, f"splice_transitions={st} (need >=2)"))
        elif slug == "video-inside-text":
            mf = int(meta.get("mask_frames") or 0)
            bb_ok, bb_det = _check_bboxes_safe(meta.get("text_bboxes"))
            ok = mf >= 15 and bb_ok
            checks.append(ValidationCheck("skill:video-inside-text", ok, f"mask_frames={mf}; {bb_det}"))
            if not bb_ok:
                hints.append("fix_safe_zones")
        elif slug == "text-bar-strip-reveal":
            bc = int(meta.get("bar_count") or 0)
            rf = int(meta.get("reveal_frames") or 0)
            ok = bc >= 8 and rf >= 15
            checks.append(ValidationCheck("skill:text-bar-strip-reveal", ok, f"bar_count={bc}, reveal_frames={rf}"))
        elif slug == "slide-zoom-photo-movement":
            zs = int(meta.get("zoom_segments") or 0)
            ok = zs >= 3
            checks.append(ValidationCheck("skill:slide-zoom-photo-movement", ok, f"zoom_segments={zs} (need >=3)"))
        elif slug == "motion-blur-polish":
            pf = int(meta.get("processed_frames") or 0)
            mfd = float(meta.get("mean_frame_delta") or 0.0)
            ok = pf >= 60 and mfd >= 0.3
            checks.append(ValidationCheck("skill:motion-blur-polish", ok, f"processed_frames={pf}, mean_frame_delta={mfd}"))
        elif slug == "lyrics-kinetic-typography":
            pc = int(meta.get("phrase_count") or 0)
            bb_ok, bb_det = _check_bboxes_safe(meta.get("text_bboxes"))
            ok = pc >= 3 and bb_ok
            checks.append(ValidationCheck("skill:lyrics-kinetic-typography", ok, f"phrase_count={pc}; {bb_det}"))
            if not bb_ok:
                hints.append("fix_safe_zones")
        elif slug == "strobe-invert-flash":
            sf = int(meta.get("strobe_frames") or 0)
            sr = float(meta.get("strobe_ratio") if meta.get("strobe_ratio") is not None else 1.0)
            ok = sf >= 4 and sr <= 0.30
            checks.append(ValidationCheck("skill:strobe-invert-flash", ok, f"strobe_frames={sf}, strobe_ratio={sr:.3f}"))
        elif slug == "rgb-split-chromatic-crt":
            mx = int(meta.get("max_channel_shift_px") or 0)
            so = float(meta.get("scanline_opacity") if meta.get("scanline_opacity") is not None else 1.0)
            md = float(meta.get("mean_rgb_delta") or 0.0)
            ok = mx >= 4 and so <= 0.30 and md >= 1.5
            checks.append(ValidationCheck("skill:rgb-split-chromatic-crt", ok, f"max_shift={mx}px, scanline={so}, rgb_delta={md}"))
        elif slug == "seamless-loop-engineering":
            lcf = int(meta.get("loop_crossfade_frames") or 0)
            sfd = float(meta.get("seam_frame_diff") if meta.get("seam_frame_diff") is not None else 999.0)
            ok = lcf >= 6 and sfd <= 18.0
            checks.append(ValidationCheck("skill:seamless-loop-engineering", ok, f"xfade_frames={lcf}, seam_frame_diff={sfd:.2f}"))
        # --- Phase 3 skill checklists ---
        elif slug == "movie-carousel-curved-panels":
            pc = int(meta.get("panel_count") or 0)
            hr = bool(meta.get("has_reflection"))
            ok = pc >= 3 and hr
            checks.append(ValidationCheck("skill:movie-carousel-curved-panels", ok, f"panel_count={pc}, has_reflection={hr}"))
        elif slug == "chroma-key-green-screen":
            kp = float(meta.get("keyed_pixels_pct") or 0.0)
            sc = bool(meta.get("spill_cleaned"))
            ok = kp > 1.0 and sc
            checks.append(ValidationCheck("skill:chroma-key-green-screen", ok, f"keyed_pixels_pct={kp:.2f}%, spill_cleaned={sc}"))
        elif slug == "reverse-boomerang-utility":
            rf = int(meta.get("reversed_frames") or 0)
            ok = rf >= 30
            checks.append(ValidationCheck("skill:reverse-boomerang-utility", ok, f"reversed_frames={rf} (need >=30)"))
        elif slug == "scrolling-strip-calendar-template":
            sp = int(meta.get("strip_panels") or 0)
            ok = sp >= 3
            checks.append(ValidationCheck("skill:scrolling-strip-calendar-template", ok, f"strip_panels={sp} (need >=3)"))
        elif slug == "pixel-stretch-effect":
            swp = float(meta.get("strip_width_pct") or 0.0)
            md = float(meta.get("mean_rgb_delta") or 0.0)
            ok = 0.5 <= swp <= 6.0 and md >= 3.0
            checks.append(ValidationCheck("skill:pixel-stretch-effect", ok, f"strip_width_pct={swp}, rgb_delta={md}"))
        elif slug == "light-simulation-halation-leaks":
            ha = bool(meta.get("halation_applied"))
            gp = float(meta.get("grain_pct") or 0.0)
            md = float(meta.get("mean_rgb_delta") or 0.0)
            ok = ha and gp > 0.0 and md >= 1.5
            checks.append(ValidationCheck("skill:light-simulation-halation-leaks", ok, f"halation={ha}, grain={gp}%, rgb_delta={md}"))
        elif slug == "focus-blur-bokeh-tilt-shift":
            fp = int(meta.get("focus_pull_frames") or 0)
            fe = int(meta.get("feather") or 0)
            ok = fp >= 20 and fe >= 40
            checks.append(ValidationCheck("skill:focus-blur-bokeh-tilt-shift", ok, f"focus_pull_frames={fp}, feather={fe}"))
        elif slug == "halftone-pop-art-batch":
            dc = int(meta.get("dot_cell_px") or 0)
            ef = int(meta.get("effective_fps") or 99)
            md = float(meta.get("mean_rgb_delta") or 0.0)
            ok = dc >= 4 and ef <= 15 and md >= 5.0
            checks.append(ValidationCheck("skill:halftone-pop-art-batch", ok, f"dot_cell={dc}px, eff_fps={ef}, rgb_delta={md}"))
        elif slug == "split-screen-rounded-borders":
            pc = int(meta.get("panel_count") or 0)
            cr = int(meta.get("corner_radius_px") or 0)
            ok = pc >= 2 and cr >= 12
            checks.append(ValidationCheck("skill:split-screen-rounded-borders", ok, f"panel_count={pc}, corner_radius={cr}px"))
        elif slug == "impact-shake-trend-rhythm":
            sh = int(meta.get("shake_hits") or 0)
            ps = float(meta.get("pre_scale") or 0.0)
            ok = sh >= 4 and ps >= 1.05
            checks.append(ValidationCheck("skill:impact-shake-trend-rhythm", ok, f"shake_hits={sh}, pre_scale={ps}"))
        # --- Phase 4 skill checklists ---
        elif slug == "procedural-motion-graphics":
            cc = int(meta.get("clone_count") or 0)
            bb_ok, bb_det = _check_bboxes_safe(meta.get("text_bboxes"))
            ok = cc >= 2 and bb_ok
            checks.append(ValidationCheck("skill:procedural-motion-graphics", ok, f"clone_count={cc}; {bb_det}"))
            if not bb_ok:
                hints.append("fix_safe_zones")
        elif slug == "audio-lowpass-muffle-transition":
            sw = bool(meta.get("sweep_applied"))
            cf = float(meta.get("cutoff_hz") or 0.0)
            ms = float(meta.get("muffle_sec") or 0.0)
            ok = sw and (200.0 <= cf <= 1500.0) and ms >= 0.8
            checks.append(ValidationCheck("skill:audio-lowpass-muffle-transition", ok, f"sweep={sw}, cutoff={cf:.0f}Hz, muffle={ms:.2f}s"))
        elif slug == "professional-colour-log-lut-scopes":
            sc = bool(meta.get("scopes_checked"))
            md = float(meta.get("mean_rgb_delta") or 0.0)
            ok = sc and md >= 4.0
            checks.append(ValidationCheck("skill:professional-colour-log-lut-scopes", ok, f"scopes={sc}, rgb_delta={md}"))
        elif slug == "audio-event-curve-reactive":
            pk = int(meta.get("peak_count") or 0)
            md = float(meta.get("mean_rgb_delta") or 0.0)
            ok = pk >= 4 and md >= 1.5
            checks.append(ValidationCheck("skill:audio-event-curve-reactive", ok, f"peak_count={pk}, rgb_delta={md}"))
        elif slug == "liquid-glass-ui-title":
            gb = float(meta.get("glass_blur_sigma") or 0.0)
            bb_ok, bb_det = _check_bboxes_safe(meta.get("text_bboxes"))
            ok = gb >= 10.0 and bb_ok
            checks.append(ValidationCheck("skill:liquid-glass-ui-title", ok, f"blur_sigma={gb}; {bb_det}"))
            if not bb_ok:
                hints.append("fix_safe_zones")
        elif slug == "music-restructure-riser-hook":
            ra = bool(meta.get("riser_applied"))
            ds = float(meta.get("duplicated_section_sec") or 0.0)
            hs = float(meta.get("hook_sec") or 0.0)
            ok = ra and ds >= 0.4 and hs >= 1.0
            checks.append(ValidationCheck("skill:music-restructure-riser-hook", ok, f"riser={ra}, dup={ds:.2f}s, hook={hs:.2f}s"))
        elif slug == "infinite-echo-motion-trail":
            ec = int(meta.get("echo_count") or 0)
            md = float(meta.get("mean_rgb_delta") or 0.0)
            ok = ec >= 3 and md >= 2.0
            checks.append(ValidationCheck("skill:infinite-echo-motion-trail", ok, f"echo_count={ec}, rgb_delta={md}"))
        elif slug == "localized-detail-isolation-enhance":
            sf = int(meta.get("sweep_frames") or 0)
            md = float(meta.get("mean_rgb_delta") or 0.0)
            ok = sf >= 20 and md >= 2.0
            checks.append(ValidationCheck("skill:localized-detail-isolation-enhance", ok, f"sweep_frames={sf}, rgb_delta={md}"))
        elif slug == "scan-outline-tracing-holoscan":
            ss = int(meta.get("scan_sweeps") or 0)
            md = float(meta.get("mean_rgb_delta") or 0.0)
            ok = ss >= 1 and md >= 2.5
            checks.append(ValidationCheck("skill:scan-outline-tracing-holoscan", ok, f"scan_sweeps={ss}, rgb_delta={md}"))
        elif slug == "particle-environment-vfx":
            pc = int(meta.get("particle_count") or 0)
            md = float(meta.get("mean_rgb_delta") or 0.0)
            ok = pc >= 30 and md >= 1.5
            checks.append(ValidationCheck("skill:particle-environment-vfx", ok, f"particle_count={pc}, rgb_delta={md}"))
        # --- Phase 5 skill checklists ---
        elif slug == "alpha-fake-png-knockout":
            rp = float(meta.get("removed_bg_pct") or 0.0)
            ef = bool(meta.get("edge_feathered"))
            ok = rp >= 25.0 and ef
            checks.append(ValidationCheck("skill:alpha-fake-png-knockout", ok, f"removed_bg_pct={rp:.2f}%, feathered={ef}"))
        elif slug == "boomerang-seamless-loop":
            cy = int(meta.get("cycles") or 0)
            rc = int(meta.get("reversed_cycles") or 0)
            sd = float(meta.get("seam_frame_diff") if meta.get("seam_frame_diff") is not None else 999.0)
            ok = cy >= 3 and rc >= 2 and sd <= 25.0
            checks.append(ValidationCheck("skill:boomerang-seamless-loop", ok, f"cycles={cy}, rev={rc}, seam={sd:.2f}"))
        elif slug == "masked-region-wheel-spin-hue":
            wr = int(meta.get("wheel_radius") or 0)
            sp = float(meta.get("spin_deg_per_sec") or 0.0)
            md = float(meta.get("mean_rgb_delta") or 0.0)
            ok = wr >= 35 and sp >= 90.0 and md >= 1.5
            checks.append(ValidationCheck("skill:masked-region-wheel-spin-hue", ok, f"r={wr}px, spin={sp}, rgb_delta={md}"))
        elif slug == "bake-reimport-mask-composite":
            sc = int(meta.get("sweep_cycles") or 0)
            fe = int(meta.get("feather_px") or 0)
            md = float(meta.get("mean_rgb_delta") or 0.0)
            ok = sc >= 1 and fe >= 10 and md >= 3.0
            checks.append(ValidationCheck("skill:bake-reimport-mask-composite", ok, f"sweeps={sc}, feather={fe}, rgb_delta={md}"))
        elif slug == "sfx-spotting-sync-transitions":
            ev = int(meta.get("sfx_events_spotted") or 0)
            st = meta.get("sfx_types") or []
            ok = ev >= 3 and len(st) >= 2
            checks.append(ValidationCheck("skill:sfx-spotting-sync-transitions", ok, f"events={ev}, types={st}"))
        elif slug == "annular-rolling-text-orbit":
            og = int(meta.get("orbit_glyphs") or 0)
            oc = bool(meta.get("occluded_back_arc"))
            bb_ok, bb_det = _check_bboxes_safe(meta.get("text_bboxes"))
            ok = og >= 6 and oc and bb_ok
            checks.append(ValidationCheck("skill:annular-rolling-text-orbit", ok, f"glyphs={og}, occluded={oc}; {bb_det}"))
            if not bb_ok:
                hints.append("fix_safe_zones")
        elif slug == "hand-drawn-order-in-stroke-matte":
            sc = int(meta.get("stroke_count") or 0)
            rf = int(meta.get("reveal_frames") or 0)
            bw = int(meta.get("brush_width_px") or 0)
            ok = sc >= 3 and rf >= 30 and bw >= 40
            checks.append(ValidationCheck("skill:hand-drawn-order-in-stroke-matte", ok, f"strokes={sc}, reveal_f={rf}, brush={bw}px"))
        elif slug == "circular-mask-tunnel-zoom-loop":
            at = int(meta.get("aperture_transitions") or 0)
            ls = float(meta.get("loop_seam_diff") if meta.get("loop_seam_diff") is not None else 999.0)
            ok = at >= 2 and ls <= 25.0
            checks.append(ValidationCheck("skill:circular-mask-tunnel-zoom-loop", ok, f"transitions={at}, seam={ls:.2f}"))
        elif slug == "pinch-zoom-gesture-text-reveal":
            mn = float(meta.get("min_scale") if meta.get("min_scale") is not None else 1.0)
            mx = float(meta.get("max_scale") or 0.0)
            pf = int(meta.get("pinch_frames") or 0)
            bb_ok, bb_det = _check_bboxes_safe(meta.get("text_bboxes"))
            ok = mn <= 0.45 and mx >= 0.95 and pf >= 20 and bb_ok
            checks.append(ValidationCheck("skill:pinch-zoom-gesture-text-reveal", ok, f"scale={mn:.2f}->{mx:.2f}, f={pf}; {bb_det}"))
            if not bb_ok:
                hints.append("fix_safe_zones")
        elif slug == "gesture-matched-transition-system":
            gt = int(meta.get("gesture_transitions") or 0)
            tm = meta.get("transition_modes") or []
            ok = gt >= 2 and len(tm) >= 2
            checks.append(ValidationCheck("skill:gesture-matched-transition-system", ok, f"transitions={gt}, modes={tm}"))
        # --- Phase 6 skill checklists ---
        elif slug == "capcut-timeline-basics-workflow":
            ar = str(meta.get("aspect_ratio") or "")
            sp = int(meta.get("split_segments") or 0)
            oa = bool(meta.get("overlay_applied"))
            ok = ar == "9:16" and sp >= 3 and oa
            checks.append(ValidationCheck("skill:capcut-timeline-basics-workflow", ok, f"ar={ar}, splits={sp}, overlay={oa}"))
        elif slug == "premiere-workflow-system":
            sm = bool(meta.get("safe_margins_verified"))
            nc = int(meta.get("nested_clips") or 0)
            pp = Path(str(meta.get("preset_path") or "")).exists()
            ok = sm and nc >= 1 and pp
            checks.append(ValidationCheck("skill:premiere-workflow-system", ok, f"safe={sm}, nests={nc}, preset_ok={pp}"))
        elif slug == "transcript-profanity-censor":
            cc = int(meta.get("censored_count") or 0)
            cm = str(meta.get("censor_mode") or "")
            bb_ok, bb_det = _check_bboxes_safe(meta.get("text_bboxes"))
            ok = cc >= 1 and cm in {"bleep", "mute"} and bb_ok
            checks.append(ValidationCheck("skill:transcript-profanity-censor", ok, f"count={cc}, mode={cm}; {bb_det}"))
            if not bb_ok:
                hints.append("fix_safe_zones")
        elif slug == "auto-project-panel-sorter":
            ac = int(meta.get("assets_scanned") or 0)
            bp = int(meta.get("bins_populated") or 0)
            mp = Path(str(meta.get("manifest_path") or "")).exists()
            bb_ok, bb_det = _check_bboxes_safe(meta.get("text_bboxes"))
            ok = ac >= 1 and bp >= 1 and mp and bb_ok
            checks.append(ValidationCheck("skill:auto-project-panel-sorter", ok, f"assets={ac}, bins={bp}, manifest={mp}; {bb_det}"))
            if not bb_ok:
                hints.append("fix_safe_zones")
        elif slug == "distant-pa-speaker-voice-chain":
            pa = bool(meta.get("pa_chain_applied"))
            lp = float(meta.get("lowpass_hz") or 9999.0)
            rt = int(meta.get("reverb_taps") or 0)
            ok = pa and lp <= 4500.0 and rt >= 2
            checks.append(ValidationCheck("skill:distant-pa-speaker-voice-chain", ok, f"pa={pa}, lp={lp:.0f}Hz, taps={rt}"))
        elif slug == "monster-demon-voice-chain":
            ps = float(meta.get("pitch_semitones") or 0.0)
            fl = bool(meta.get("flanger_applied"))
            lc = float(meta.get("limiter_ceiling") or 9.0)
            ok = ps <= -4.0 and fl and lc <= 0.95
            checks.append(ValidationCheck("skill:monster-demon-voice-chain", ok, f"pitch={ps:.1f}st, flanger={fl}, lim={lc:.2f}"))
        elif slug == "auto-silence-pause-removal":
            sk = int(meta.get("segments_kept") or 0)
            rs = float(meta.get("removed_sec") or 0.0)
            hm = int(meta.get("handle_ms") or 0)
            ok = sk >= 2 and rs >= 0.15 and hm >= 50
            checks.append(ValidationCheck("skill:auto-silence-pause-removal", ok, f"kept={sk}, removed={rs:.2f}s, handle={hm}ms"))
        elif slug == "template-pre-conditioning-crop-trim":
            cr = str(meta.get("pre_crop_ratio") or "")
            sc = bool(meta.get("subject_centered"))
            ts = float(meta.get("trimmed_sec") or 0.0)
            ok = cr == "3:4" and sc and ts >= 3.0
            checks.append(ValidationCheck("skill:template-pre-conditioning-crop-trim", ok, f"ratio={cr}, centered={sc}, dur={ts:.2f}s"))
        elif slug == "replace-media-slot-cloning-montage":
            sc = int(meta.get("slot_count") or 0)
            ov = float(meta.get("overlap_ratio") or 0.0)
            im = bool(meta.get("identical_motion_curve"))
            ok = sc >= 4 and (0.35 <= ov <= 0.65) and im
            checks.append(ValidationCheck("skill:replace-media-slot-cloning-montage", ok, f"slots={sc}, overlap={ov:.2f}, identical={im}"))
        elif slug == "viral-tutorial-packaging-system":
            hk_n = len(str(meta.get("hook_text") or "").split())
            kw_n = len(str(meta.get("cta_keyword") or "").split())
            bp = Path(str(meta.get("bundle_path") or "")).exists()
            bb_ok, bb_det = _check_bboxes_safe(meta.get("text_bboxes"))
            ok = (1 <= hk_n <= 7) and (kw_n == 1) and bp and bb_ok
            checks.append(ValidationCheck("skill:viral-tutorial-packaging-system", ok, f"hook_w={hk_n}, kw_w={kw_n}, bundle={bp}; {bb_det}"))
            if not bb_ok:
                hints.append("fix_safe_zones")
        # --- Phase 7 skill checklists (final 9 High-implementability skills) ---
        elif slug == "clipboard-image-paste-timeline":
            pc = int(meta.get("pasted_asset_count") or 0)
            mp = Path(str(meta.get("manifest_path") or "")).exists()
            bb_ok, bb_det = _check_bboxes_safe(meta.get("text_bboxes"))
            ok = pc >= 1 and mp and bb_ok
            checks.append(ValidationCheck("skill:clipboard-image-paste-timeline", ok, f"assets={pc}, manifest={mp}; {bb_det}"))
            if not bb_ok:
                hints.append("fix_safe_zones")
        elif slug == "kishotenketsu-four-part-story":
            ac = int(meta.get("acts_count") or 0)
            ts = float(meta.get("twist_start_sec") or 0.0)
            bp = Path(str(meta.get("beats_path") or "")).exists()
            rc = float(meta.get("act_rgb_contrast") or 0.0)
            bb_ok, bb_det = _check_bboxes_safe(meta.get("text_bboxes"))
            ok = ac == 4 and ts > 0.0 and bp and rc >= 1.5 and bb_ok
            checks.append(ValidationCheck("skill:kishotenketsu-four-part-story", ok, f"acts={ac}, twist={ts:.2f}s, contrast={rc:.2f}, beats={bp}; {bb_det}"))
            if not bb_ok:
                hints.append("fix_safe_zones")
        elif slug == "emotion-led-hook-clarity-test":
            em = str(meta.get("emotion") or "")
            cs = int(meta.get("clarity_score") or 0)
            dv = bool(meta.get("divergent_from_spoken"))
            rp = Path(str(meta.get("report_path") or "")).exists()
            bb_ok, bb_det = _check_bboxes_safe(meta.get("text_bboxes"))
            ok = em in {"curiosity", "desire", "fear"} and cs >= 4 and dv and rp and bb_ok
            checks.append(ValidationCheck("skill:emotion-led-hook-clarity-test", ok, f"emotion={em}, clarity={cs}/5, div={dv}, report={rp}; {bb_det}"))
            if not bb_ok:
                hints.append("fix_safe_zones")
        elif slug == "bens-hook-formula":
            bs = int(meta.get("bens_score") or 0)
            pl = meta.get("pillars") or {}
            rp = Path(str(meta.get("report_path") or "")).exists()
            bb_ok, bb_det = _check_bboxes_safe(meta.get("text_bboxes"))
            ok = bs == 4 and len(pl) == 4 and rp and bb_ok
            checks.append(ValidationCheck("skill:bens-hook-formula", ok, f"bens={bs}/4, pillars={len(pl)}, report={rp}; {bb_det}"))
            if not bb_ok:
                hints.append("fix_safe_zones")
        elif slug == "scriptwriting-readability-system":
            lc = int(meta.get("line_count") or 0)
            fe = float(meta.get("flesch_reading_ease") or 0.0)
            ol = bool(meta.get("one_idea_per_line"))
            rp = Path(str(meta.get("report_path") or "")).exists()
            bb_ok, bb_det = _check_bboxes_safe(meta.get("text_bboxes"))
            ok = lc >= 2 and fe >= 35.0 and ol and rp and bb_ok
            checks.append(ValidationCheck("skill:scriptwriting-readability-system", ok, f"lines={lc}, flesch={fe:.1f}, one_line={ol}, report={rp}; {bb_det}"))
            if not bb_ok:
                hints.append("fix_safe_zones")
        elif slug == "storyboarding-shot-list-previz":
            sc = int(meta.get("shot_count") or 0)
            sb = Path(str(meta.get("storyboard_path") or "")).exists()
            sl = Path(str(meta.get("shot_list_path") or "")).exists()
            bb_ok, bb_det = _check_bboxes_safe(meta.get("text_bboxes"))
            ok = sc >= 4 and sb and sl and bb_ok
            checks.append(ValidationCheck("skill:storyboarding-shot-list-previz", ok, f"shots={sc}, sheet={sb}, list={sl}; {bb_det}"))
            if not bb_ok:
                hints.append("fix_safe_zones")
        elif slug == "topic-concept-idea-diagnostic":
            t_s = int(meta.get("topic_score") or 0)
            c_s = int(meta.get("concept_score") or 0)
            i_s = int(meta.get("idea_score") or 0)
            wl = str(meta.get("weakest_layer") or "")
            rp = Path(str(meta.get("report_path") or "")).exists()
            bb_ok, bb_det = _check_bboxes_safe(meta.get("text_bboxes"))
            ok = all(1 <= v <= 5 for v in (t_s, c_s, i_s)) and wl in {"topic", "concept", "idea"} and rp and bb_ok
            checks.append(ValidationCheck("skill:topic-concept-idea-diagnostic", ok, f"T={t_s}, C={c_s}, I={i_s}, weak={wl}, report={rp}; {bb_det}"))
            if not bb_ok:
                hints.append("fix_safe_zones")
        elif slug == "logline-problem-intention-obstacle-solution":
            cc = int(meta.get("components_count") or 0)
            ll = str(meta.get("logline") or "")
            rp = Path(str(meta.get("roadmap_path") or "")).exists()
            bb_ok, bb_det = _check_bboxes_safe(meta.get("text_bboxes"))
            ok = cc == 4 and len(ll) >= 20 and rp and bb_ok
            checks.append(ValidationCheck("skill:logline-problem-intention-obstacle-solution", ok, f"parts={cc}, len={len(ll)}, roadmap={rp}; {bb_det}"))
            if not bb_ok:
                hints.append("fix_safe_zones")
        elif slug == "template-code-distribution-workflow":
            tc = str(meta.get("template_code") or "").strip()
            sc = int(meta.get("slot_count") or 0)
            kw_n = len(str(meta.get("cta_keyword") or "").split())
            pp = Path(str(meta.get("package_path") or "")).exists()
            bb_ok, bb_det = _check_bboxes_safe(meta.get("text_bboxes"))
            ok = bool(tc) and sc >= 3 and kw_n == 1 and pp and bb_ok
            checks.append(ValidationCheck("skill:template-code-distribution-workflow", ok, f"code={tc}, slots={sc}, kw_w={kw_n}, pkg={pp}; {bb_det}"))
            if not bb_ok:
                hints.append("fix_safe_zones")
        # --- Phase 8 skill checklists (first 10 Medium VFX & compositing skills) ---
        elif slug == "cutout-background-stroke-outline":
            cov = float(meta.get("fg_coverage_pct") or 0.0)
            sw = int(meta.get("stroke_width_px") or 0)
            md = float(meta.get("mean_rgb_delta") or 0.0)
            ok = cov >= 8.0 and sw >= 3 and md >= 8.0
            checks.append(ValidationCheck("skill:cutout-background-stroke-outline", ok, f"fg={cov:.1f}%, stroke={sw}px, delta={md:.2f}"))
        elif slug == "privacy-face-blur-tracking":
            tf = int(meta.get("tracked_frames") or 0)
            tm = str(meta.get("tracking_mode") or "")
            br = float(meta.get("roi_blur_ratio") or 0.0)
            ok = tf >= 30 and tm in {"haar_face", "tracked_roi"} and br >= 1.8
            checks.append(ValidationCheck("skill:privacy-face-blur-tracking", ok, f"frames={tf}, mode={tm}, blur_ratio={br:.2f}"))
        elif slug == "clone-dual-video-effect":
            cc = int(meta.get("clone_count") or 0)
            ca = float(meta.get("clone_area_pct") or 0.0)
            md = float(meta.get("mean_rgb_delta") or 0.0)
            ok = cc >= 2 and ca >= 5.0 and md >= 3.0
            checks.append(ValidationCheck("skill:clone-dual-video-effect", ok, f"clones={cc}, area={ca:.1f}%, delta={md:.2f}"))
        elif slug == "eye-masking-composite":
            pr = int(meta.get("pupil_radius_px") or 0)
            inf = int(meta.get("insert_frames") or 0)
            gr = bool(meta.get("golden_rays_applied"))
            md = float(meta.get("mean_rgb_delta") or 0.0)
            ok = pr >= 80 and inf >= 30 and gr and md >= 6.0
            checks.append(ValidationCheck("skill:eye-masking-composite", ok, f"r={pr}px, frames={inf}, rays={gr}, delta={md:.2f}"))
        elif slug == "depth-graph-silhouette":
            sc = float(meta.get("silhouette_coverage_pct") or 0.0)
            sm = bool(meta.get("smoke_applied"))
            fc = int(meta.get("flash_count") or 0)
            cr = float(meta.get("contrast_ratio") or 0.0)
            ok = sc >= 8.0 and sm and fc >= 2 and cr >= 3.0
            checks.append(ValidationCheck("skill:depth-graph-silhouette", ok, f"sil={sc:.1f}%, smoke={sm}, flashes={fc}, cr={cr:.2f}"))
        elif slug == "double-exposure-silhouette":
            sp = float(meta.get("silhouette_pct") or 0.0)
            ff = int(meta.get("fill_frames") or 0)
            md = float(meta.get("mean_rgb_delta") or 0.0)
            ok = sp >= 8.0 and ff >= 30 and md >= 8.0
            checks.append(ValidationCheck("skill:double-exposure-silhouette", ok, f"sil={sp:.1f}%, frames={ff}, delta={md:.2f}"))
        elif slug == "gta-sliver-track-matte-intro":
            sc = int(meta.get("sliver_count") or 0)
            hk = bool(meta.get("hold_keyframes_used"))
            bb_ok, bb_det = _check_bboxes_safe(meta.get("text_bboxes"))
            ok = (5 <= sc <= 9) and hk and bb_ok
            checks.append(ValidationCheck("skill:gta-sliver-track-matte-intro", ok, f"slivers={sc}, hold={hk}; {bb_det}"))
            if not bb_ok:
                hints.append("fix_safe_zones")
        elif slug == "puzzle-shatter-glass-transition":
            tc = int(meta.get("transition_count") or 0)
            sh = int(meta.get("shard_count") or 0)
            sfx = bool(meta.get("glass_sfx_spotted"))
            md = float(meta.get("mean_rgb_delta") or 0.0)
            ok = tc >= 2 and sh >= 12 and sfx and md >= 1.0
            checks.append(ValidationCheck("skill:puzzle-shatter-glass-transition", ok, f"cuts={tc}, shards={sh}, sfx={sfx}, delta={md:.2f}"))
        elif slug == "invisible-liquid-refraction-subject":
            rs = float(meta.get("refraction_strength_px") or 0.0)
            rf = int(meta.get("refraction_frames") or 0)
            rp = bool(meta.get("reveal_payoff_applied"))
            md = float(meta.get("mean_rgb_delta") or 0.0)
            ok = rs >= 10.0 and rf >= 30 and rp and md >= 3.0
            checks.append(ValidationCheck("skill:invisible-liquid-refraction-subject", ok, f"str={rs:.1f}px, frames={rf}, payoff={rp}, delta={md:.2f}"))
        elif slug == "player3-pseudo-3d-tilt-overlay":
            td = float(meta.get("tilt_deg") or 0.0)
            tl = int(meta.get("texture_level", 1))
            pw = bool(meta.get("perspective_warped"))
            bb_ok, bb_det = _check_bboxes_safe(meta.get("text_bboxes"))
            ok = td >= 8.0 and tl == 0 and pw and bb_ok
            checks.append(ValidationCheck("skill:player3-pseudo-3d-tilt-overlay", ok, f"tilt={td:.1f}deg, tex={tl}, warp={pw}; {bb_det}"))
            if not bb_ok:
                hints.append("fix_safe_zones")
        # --- Final Phase 9 skill checklists (10 best crazy-edit skills) ---
        elif slug == "export-quality-sharpen-mastering":
            sg = float(meta.get("sharpness_gain") or 0.0)
            crf = int(meta.get("crf") or 99)
            ok = sg >= 1.15 and crf <= 18
            checks.append(ValidationCheck("skill:export-quality-sharpen-mastering", ok, f"sharp_gain={sg:.2f}, crf={crf}"))
        elif slug == "freeze-step-outline-reveal":
            fs = int(meta.get("freeze_steps") or 0)
            cp = int(meta.get("contour_points") or 0)
            nt = bool(meta.get("neon_trace_applied"))
            md = float(meta.get("mean_rgb_delta") or 0.0)
            ok = fs >= 2 and cp >= 20 and nt and md >= 2.0
            checks.append(ValidationCheck("skill:freeze-step-outline-reveal", ok, f"steps={fs}, pts={cp}, trace={nt}, delta={md:.2f}"))
        elif slug == "marker-alignment-match-cut-montage":
            ac = int(meta.get("aligned_cuts") or 0)
            raw_dr = meta.get("max_anchor_drift_px")
            dr = 999.0 if raw_dr is None else float(raw_dr)
            mh = bool(meta.get("marker_hidden"))
            ok = ac >= 3 and dr <= 12.0 and mh
            checks.append(ValidationCheck("skill:marker-alignment-match-cut-montage", ok, f"cuts={ac}, drift={dr:.1f}px, hidden={mh}"))
        elif slug == "alternating-scene-flicker-cuts":
            sw = int(meta.get("flicker_switches") or 0)
            cf = int(meta.get("chunk_frames") or 0)
            sp = float(meta.get("scene_pair_contrast") or 0.0)
            ok = sw >= 12 and cf >= 2 and sp >= 5.0
            checks.append(ValidationCheck("skill:alternating-scene-flicker-cuts", ok, f"switches={sw}, chunk={cf}, contrast={sp:.1f}"))
        elif slug == "music-remix-natural-ending":
            ne = bool(meta.get("natural_ending_applied"))
            pp = Path(str(meta.get("plan_path") or "")).exists()
            sp = float(meta.get("splice_sec") or 0.0)
            ok = ne and pp and sp > 0.0
            checks.append(ValidationCheck("skill:music-remix-natural-ending", ok, f"ending={ne}, splice={sp:.2f}s, plan={pp}"))
        elif slug == "camera-3d-target-flythrough":
            lc = int(meta.get("layer_count") or 0)
            cz = float(meta.get("camera_travel_z") or 0.0)
            db = bool(meta.get("dof_blur_applied"))
            md = float(meta.get("mean_rgb_delta") or 0.0)
            ok = lc >= 4 and cz > 0.0 and db and md >= 8.0
            checks.append(ValidationCheck("skill:camera-3d-target-flythrough", ok, f"layers={lc}, travel_z={cz:.0f}, dof={db}, delta={md:.2f}"))
        elif slug == "camera-tracking-anchored-callout":
            tf = int(meta.get("tracked_frames") or 0)
            of = bool(meta.get("optical_flow_locked"))
            bb_ok, bb_det = _check_bboxes_safe(meta.get("text_bboxes"))
            ok = tf >= 30 and of and bb_ok
            checks.append(ValidationCheck("skill:camera-tracking-anchored-callout", ok, f"frames={tf}, flow={of}; {bb_det}"))
            if not bb_ok:
                hints.append("fix_safe_zones")
        elif slug == "action-sequence-freeze-composite":
            pc = int(meta.get("pose_count") or 0)
            fh = int(meta.get("flash_hits") or 0)
            nc = bool(meta.get("neural_cutout_used"))
            md = float(meta.get("mean_rgb_delta") or 0.0)
            ok = pc >= 3 and fh >= 3 and nc and md >= 5.0
            checks.append(ValidationCheck("skill:action-sequence-freeze-composite", ok, f"poses={pc}, flashes={fh}, neural={nc}, delta={md:.2f}"))
        elif slug == "davinci-node-tree-colour-pipeline":
            nc = int(meta.get("node_count") or 0)
            rp = Path(str(meta.get("recipe_path") or "")).exists()
            md = float(meta.get("mean_rgb_delta") or 0.0)
            ok = nc == 6 and rp and md >= 5.0
            checks.append(ValidationCheck("skill:davinci-node-tree-colour-pipeline", ok, f"nodes={nc}, recipe={rp}, delta={md:.2f}"))
        elif slug == "energy-beam-projectile-vfx":
            bc = int(meta.get("burst_count") or 0)
            bf = int(meta.get("beam_frames") or 0)
            sm = bool(meta.get("sfx_mixed"))
            md = float(meta.get("mean_rgb_delta") or 0.0)
            ok = bc >= 2 and bf >= 12 and sm and md >= 2.0
            checks.append(ValidationCheck("skill:energy-beam-projectile-vfx", ok, f"bursts={bc}, beam_f={bf}, sfx={sm}, delta={md:.2f}"))

    passed = all(c.passed for c in checks)
    return ValidationReport(passed=passed, checks=checks, repair_hints=list(dict.fromkeys(hints)))

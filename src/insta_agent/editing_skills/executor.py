"""Executor running planned skill chains + single repair pass + honest reporting."""

from __future__ import annotations

import json
import logging
import shutil
import subprocess
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Callable, Sequence

import cv2
import numpy as np

from insta_agent.config import Settings, resolve_ffmpeg_exe
from insta_agent.editing_skills.planner import EditingSkillPlan, PlanResult
from insta_agent.editing_skills.validator import ValidationReport, validate_edit_output

logger = logging.getLogger(__name__)

TARGET_W = 1080
TARGET_H = 1920
TARGET_FPS = 30

SkillRunner = Callable[..., dict[str, Any]]


@dataclass
class ExecutionResult:
    passed: bool
    output_mp4: Path
    cover_png: Path | None
    plan: EditingSkillPlan
    validation: ValidationReport
    repair_attempted: bool
    repaired: bool
    step_metadata: dict[str, dict[str, Any]]
    elapsed_sec: float
    plan_result: PlanResult | None = None


def build_video_from_images(
    ffmpeg_exe: str,
    image_paths: Sequence[Path],
    audio_path: Path,
    out_mp4: Path,
    *,
    duration_sec: float = 12.0,
    fps: int = TARGET_FPS,
) -> Path:
    """Assemble multiple still photos (9:16 cover-cropped) + audio drop into a clean 1080x1920 MP4."""
    valid_imgs = [Path(p) for p in image_paths if Path(p).exists()]
    if not valid_imgs:
        raise ValueError("build_video_from_images requires at least one existing image.")
    out_mp4.parent.mkdir(parents=True, exist_ok=True)

    # Probe audio duration and optionally jump to the track's energy drop window
    aud_probe = subprocess.run([ffmpeg_exe, "-i", str(audio_path)], capture_output=True, text=True, check=False)
    import re as _re

    m_dur = _re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", aud_probe.stderr or "")
    aud_dur = (
        int(m_dur.group(1)) * 3600 + int(m_dur.group(2)) * 60 + float(m_dur.group(3))
        if m_dur
        else duration_sec
    )
    aud_start = 0.0
    if aud_dur > duration_sec + 4.0:
        try:
            from insta_agent.viral_vfx import analyze_music_drop_and_beats

            drop_work = out_mp4.parent / "_drop_tmp"
            drop_info = analyze_music_drop_and_beats(
                audio_path,
                ffmpeg_exe=ffmpeg_exe,
                work_dir=drop_work,
                target_duration_sec=duration_sec,
                buildup_sec=2.0,
            )
            shutil.rmtree(drop_work, ignore_errors=True)
            aud_start = max(0.0, min(max(0.0, aud_dur - duration_sec), float(drop_info.window_start_sec)))
        except Exception as exc:
            logger.debug("Music drop analysis fallback (%s); starting at 0.0s", exc)
            aud_start = 0.0

    # Pre-load cover-cropped supersampled frames (full centered subject preserved)
    loaded: list[np.ndarray] = []
    sw, sh = int(round(TARGET_W * 1.12)), int(round(TARGET_H * 1.12))
    for img_p in valid_imgs:
        arr = cv2.imread(str(img_p), cv2.IMREAD_COLOR)
        if arr is None:
            continue
        ih, iw = arr.shape[:2]
        scale_fit = max(sw / float(iw), sh / float(ih))
        nw, nh = int(round(iw * scale_fit)), int(round(ih * scale_fit))
        resized = cv2.resize(arr, (nw, nh), interpolation=cv2.INTER_CUBIC)
        x0 = max(0, (nw - sw) // 2)
        y0 = max(0, (nh - sh) // 2)
        loaded.append(resized[y0 : y0 + sh, x0 : x0 + sw])
    if not loaded:
        raise RuntimeError("No readable images decoded for build_video_from_images.")

    total_frames = max(fps * 3, int(round(duration_sec * fps)))
    per_img = max(1, total_frames // len(loaded))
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
        f"{TARGET_W}x{TARGET_H}",
        "-r",
        str(fps),
        "-i",
        "-",
        "-ss",
        f"{aud_start:.3f}",
        "-i",
        str(audio_path),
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
        "19",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "160k",
        "-shortest",
        "-movflags",
        "+faststart",
        str(out_mp4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    assert proc.stdin is not None
    try:
        for fi in range(total_frames):
            img_idx = min(len(loaded) - 1, fi // per_img)
            local_i = fi - img_idx * per_img
            local_n = (total_frames - img_idx * per_img) if img_idx == len(loaded) - 1 else per_img
            prog = local_i / float(max(1, local_n - 1))
            # Gentle alternating slow zoom-in / zoom-out drift per angle
            z = (1.00 + 0.08 * prog) if img_idx % 2 == 0 else (1.08 - 0.08 * prog)
            src = loaded[img_idx]
            cx = (src.shape[1] - TARGET_W / z) / 2.0
            cy = (src.shape[0] - TARGET_H / z) / 2.0
            cw = TARGET_W / z
            ch = TARGET_H / z
            x0, y0 = max(0, int(round(cx))), max(0, int(round(cy)))
            x1, y1 = min(src.shape[1], int(round(cx + cw))), min(src.shape[0], int(round(cy + ch)))
            crop = src[y0:y1, x0:x1]
            frame = cv2.resize(crop, (TARGET_W, TARGET_H), interpolation=cv2.INTER_CUBIC)
            proc.stdin.write(frame.tobytes())
    finally:
        try:
            proc.stdin.close()
        except Exception:
            pass
        stderr = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
        rc = proc.wait()
        if rc != 0:
            raise RuntimeError(f"build_video_from_images failed (rc={rc}): {stderr[:600]}")
    return out_mp4


def normalize_input_to_9x16(
    ffmpeg_exe: str,
    src_video: Path,
    out_mp4: Path,
    *,
    max_duration_sec: float | None = None,
) -> Path:
    """Scale/crop input video cleanly to 1080x1920 @ 30fps H.264/AAC (with silent audio if missing)."""
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    probe = subprocess.run([ffmpeg_exe, "-i", str(src_video)], capture_output=True, text=True, check=False)
    has_audio = "Audio:" in (probe.stderr or "")
    vf = (
        f"scale={TARGET_W}:{TARGET_H}:force_original_aspect_ratio=increase,"
        f"crop={TARGET_W}:{TARGET_H},fps={TARGET_FPS},format=yuv420p"
    )
    cmd = [ffmpeg_exe, "-y", "-loglevel", "error", "-i", str(src_video)]
    if not has_audio:
        cmd.extend(["-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100"])
    if max_duration_sec is not None and max_duration_sec > 0:
        cmd.extend(["-t", f"{max_duration_sec:.2f}"])
    cmd.extend(["-vf", vf, "-map", "0:v:0", "-map", ("0:a:0" if has_audio else "1:a:0")])
    if not has_audio:
        cmd.append("-shortest")
    cmd.extend(
        [
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-crf",
            "19",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "160k",
            "-movflags",
            "+faststart",
            str(out_mp4),
        ]
    )
    subprocess.run(cmd, check=True)
    return out_mp4


def _attempt_single_repair(
    ffmpeg_exe: str,
    current_mp4: Path,
    repaired_mp4: Path,
    hints: list[str],
) -> bool:
    """Apply ONE deterministic FFmpeg repair pass for fixable QC failures (resolution/loudnorm/black trim)."""
    if not current_mp4.exists() or not hints:
        return False
    vf_parts: list[str] = []
    af_parts: list[str] = []
    if "fix_resolution" in hints or "reencode_base" in hints:
        vf_parts.append(
            f"scale={TARGET_W}:{TARGET_H}:force_original_aspect_ratio=increase,"
            f"crop={TARGET_W}:{TARGET_H},fps={TARGET_FPS}"
        )
    if "fix_black_frames" in hints:
        vf_parts.append("eq=brightness=0.04")
    if "fix_audio_loudnorm" in hints:
        af_parts.append("loudnorm=I=-14:TP=-1.5:LRA=11")
    if not vf_parts and not af_parts:
        return False

    cmd = [ffmpeg_exe, "-y", "-loglevel", "error", "-i", str(current_mp4)]
    if vf_parts:
        cmd.extend(["-vf", ",".join(vf_parts)])
    if af_parts:
        cmd.extend(["-af", ",".join(af_parts)])
    cmd.extend(
        [
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-crf",
            "19",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "160k",
            "-movflags",
            "+faststart",
            str(repaired_mp4),
        ]
    )
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    return proc.returncode == 0 and repaired_mp4.exists() and repaired_mp4.stat().st_size > 10_000


def execute_skill_plan(
    settings: Settings,
    *,
    input_video: Path,
    plan: EditingSkillPlan,
    output_dir: Path,
    plan_result: PlanResult | None = None,
    runners: dict[str, SkillRunner] | None = None,
) -> ExecutionResult:
    """Execute a structured `EditingSkillPlan`, validate, attempt 1 repair if needed, report honestly."""
    if runners is None:
        from insta_agent.editing_skills.skills_impl import SKILL_RUNNERS

        runners = SKILL_RUNNERS

    t0 = time.monotonic()
    ffmpeg_exe = resolve_ffmpeg_exe(settings)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    work_dir = output_dir / "_work"
    work_dir.mkdir(parents=True, exist_ok=True)

    final_mp4 = output_dir / "final_edit.mp4"
    cover_png: Path | None = None
    step_metadata: dict[str, dict[str, Any]] = {}

    # Normalize full input once (leave extra headroom for beat-sync & transition slices)
    base_mp4 = normalize_input_to_9x16(ffmpeg_exe, input_video, work_dir / "base_1080x1920.mp4")
    current_mp4 = base_mp4

    try:
        for idx, step in enumerate(plan.steps):
            runner = runners.get(step.skill_slug)
            if runner is None:
                logger.warning("Skipping unknown skill slug '%s' (no runner registered).", step.skill_slug)
                step_metadata[step.skill_slug] = {"error": "no_runner_registered"}
                continue
            step_out = work_dir / f"step_{idx:02d}_{step.skill_slug}.mp4"
            meta = runner(
                settings=settings,
                ffmpeg_exe=ffmpeg_exe,
                input_video=current_mp4,
                output_video=step_out,
                work_dir=work_dir / f"tmp_{idx:02d}_{step.skill_slug}",
                plan=plan,
                params=step.params or {},
                output_dir=output_dir,
            )
            step_metadata[step.skill_slug] = dict(meta or {})
            if step_out.exists() and step_out.stat().st_size > 10_000:
                current_mp4 = step_out
            if step_metadata[step.skill_slug].get("cover_path"):
                cover_png = Path(str(step_metadata[step.skill_slug]["cover_path"]))

        shutil.copy2(current_mp4, final_mp4)

        report = validate_edit_output(
            settings,
            final_mp4,
            plan=plan,
            step_metadata=step_metadata,
            input_video=input_video,
        )

        repair_attempted = False
        repaired = False
        if not report.passed and report.repair_hints:
            repair_attempted = True
            rep_mp4 = work_dir / "repaired_once.mp4"
            did_rep = _attempt_single_repair(ffmpeg_exe, final_mp4, rep_mp4, report.repair_hints)
            if did_rep:
                rep_report = validate_edit_output(
                    settings,
                    rep_mp4,
                    plan=plan,
                    step_metadata=step_metadata,
                    input_video=input_video,
                )
                if rep_report.passed or (
                    sum(c.passed for c in rep_report.checks) >= sum(c.passed for c in report.checks)
                ):
                    shutil.copy2(rep_mp4, final_mp4)
                    report = rep_report
                    repaired = rep_report.passed
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)

    elapsed = round(time.monotonic() - t0, 2)
    exec_report = {
        "passed": report.passed,
        "repair_attempted": repair_attempted,
        "repaired": repaired,
        "elapsed_sec": elapsed,
        "output_mp4": str(final_mp4),
        "cover_png": str(cover_png) if cover_png else "",
        "plan": plan.model_dump(),
        "planner_usage": (
            {
                "retrieved_slugs": plan_result.retrieved_slugs,
                "model_used": plan_result.model_used,
                "input_tokens": plan_result.input_tokens,
                "output_tokens": plan_result.output_tokens,
                "estimated_cost_usd": plan_result.estimated_cost_usd,
                "used_fallback": plan_result.used_fallback,
            }
            if plan_result is not None
            else None
        ),
        "validation": asdict(report),
        "step_metadata": step_metadata,
    }
    (output_dir / "execution_report.json").write_text(json.dumps(exec_report, indent=2), encoding="utf-8")

    return ExecutionResult(
        passed=report.passed,
        output_mp4=final_mp4,
        cover_png=cover_png,
        plan=plan,
        validation=report,
        repair_attempted=repair_attempted,
        repaired=repaired,
        step_metadata=step_metadata,
        elapsed_sec=elapsed,
        plan_result=plan_result,
    )

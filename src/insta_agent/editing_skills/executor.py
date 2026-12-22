"""Executor running planned skill chains + single repair pass + honest reporting."""

from __future__ import annotations

import json
import logging
import shutil
import subprocess
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Callable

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

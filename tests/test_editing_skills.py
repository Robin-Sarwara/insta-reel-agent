"""Acceptance tests for Phase 1 modular editing skills engine."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from insta_agent.config import Settings, resolve_ffmpeg_exe
from insta_agent.editing_skills import (
    EditingSkillPlan,
    SkillRegistry,
    SkillStepPlan,
    execute_skill_plan,
    plan_edit_with_gemini,
    validate_edit_output,
)


def _make_sample_video(ffmpeg_exe: str, out_mp4: Path, *, duration_sec: float = 6.0, black: bool = False) -> Path:
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    if black:
        vsrc = f"color=c=black:s=540x960:r=30:d={duration_sec:.1f}"
    else:
        vsrc = f"testsrc2=size=540x960:rate=30:duration={duration_sec:.1f}"
    cmd = [
        ffmpeg_exe,
        "-y",
        "-loglevel",
        "error",
        "-f",
        "lavfi",
        "-i",
        vsrc,
        "-f",
        "lavfi",
        "-i",
        f"sine=frequency=440:sample_rate=44100:duration={duration_sec:.1f}",
        "-c:v",
        "libx264",
        "-preset",
        "ultrafast",
        "-crf",
        "24",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "128k",
        "-shortest",
        str(out_mp4),
    ]
    subprocess.run(cmd, check=True)
    return out_mp4


def test_registry_loads_8_skills_and_retrieves_selectively() -> None:
    reg = SkillRegistry()
    assert len(reg.all_skills()) == 8
    hits = reg.retrieve("beat sync montage with rapid cuts", max_skills=2)
    slugs = [s.slug for s in hits]
    assert "beat-sync-montage" in slugs
    assert len(slugs) <= 2
    assert len(slugs) < len(reg.all_skills())

    cap_hits = reg.retrieve("word by word captions", max_skills=1)
    assert [s.slug for s in cap_hits] == ["word-by-word-auto-captions"]


def test_planner_schema_and_mock_plan_uses_only_retrieved_skills() -> None:
    reg = SkillRegistry()
    res = plan_edit_with_gemini(
        Settings(),
        reg,
        user_prompt="colour grade black gold and beat sync montage",
        video_meta={"width": 576, "height": 1024, "duration_sec": 12.0},
        max_skills=2,
        mock=True,
    )
    assert res.used_fallback is True
    assert len(res.retrieved_slugs) <= 2
    step_slugs = [s.skill_slug for s in res.plan.steps]
    assert step_slugs and all(s in res.retrieved_slugs for s in step_slugs)


def test_validator_catches_safe_zone_and_black_frame_violations(tmp_path: Path) -> None:
    settings = Settings()
    ff = resolve_ffmpeg_exe(settings)
    black_mp4 = _make_sample_video(ff, tmp_path / "black.mp4", duration_sec=4.0, black=True)
    plan = EditingSkillPlan(
        goal="Check failure honesty",
        target_duration_sec=4.0,
        steps=[SkillStepPlan(skill_slug="text-animation-presets", params={})],
    )
    report = validate_edit_output(
        settings,
        black_mp4,
        plan=plan,
        step_metadata={"text-animation-presets": {"text_bboxes": [[10, 50, 1070, 1850]]}},
    )
    assert report.passed is False
    failed = {c.name for c in report.checks if not c.passed}
    assert "resolution_aspect" in failed
    assert "no_black_frames" in failed
    assert "safe_zones" in failed
    assert "skill:text-animation-presets" in failed


def test_executor_single_repair_attempt_and_honest_failure(tmp_path: Path) -> None:
    settings = Settings()
    ff = resolve_ffmpeg_exe(settings)
    src = _make_sample_video(ff, tmp_path / "src.mp4", duration_sec=4.0)

    def _failing_runner(**kw):
        import shutil

        shutil.copy2(kw["input_video"], kw["output_video"])
        # Return impossible metadata (0 cuts) so validator must fail honestly even after 1 repair
        return {"beat_cuts_count": 0}

    plan = EditingSkillPlan(
        goal="Honest failure test",
        target_duration_sec=4.0,
        steps=[SkillStepPlan(skill_slug="beat-sync-montage", params={})],
    )
    res = execute_skill_plan(
        settings,
        input_video=src,
        plan=plan,
        output_dir=tmp_path / "out_fail",
        runners={"beat-sync-montage": _failing_runner},
    )
    assert res.passed is False
    assert res.repaired is False
    # Check executor never fakes success
    assert any(not c.passed and c.name == "skill:beat-sync-montage" for c in res.validation.checks)


@pytest.mark.parametrize(
    "slug,params",
    [
        ("beat-sync-montage", {"min_shot_sec": 0.22, "max_shot_sec": 0.45}),
        ("masking-feathered-reveals", {"mask_shape": "diagonal", "feather_px": 70}),
        ("text-animation-presets", {"preset": "jumping_note"}),
        ("speed-ramping-slow-motion", {"fast_speed": 1.75, "slow_speed": 0.35, "exit_speed": 1.65}),
        ("colour-grading-glow-curves", {"preset": "black_gold", "curves_strength": 0.45, "glow_strength": 0.35}),
        ("procedural-transitions", {"transitions": ["whip_pan", "glitch_cut", "flash_white"]}),
        ("word-by-word-auto-captions", {"try_transcribe": False}),
        ("final-polish-qc-pass", {"target_lufs": -14.0}),
    ],
)
def test_each_of_8_skills_renders_and_passes_validation(tmp_path: Path, slug: str, params: dict) -> None:
    settings = Settings()
    ff = resolve_ffmpeg_exe(settings)
    src = _make_sample_video(ff, tmp_path / "src.mp4", duration_sec=6.0)
    plan = EditingSkillPlan(
        goal=f"Test skill {slug}",
        target_duration_sec=5.0,
        title_text="TEST TITLE",
        caption_text="Speed feels insane on every beat.",
        steps=[SkillStepPlan(skill_slug=slug, params=params)],
    )
    res = execute_skill_plan(settings, input_video=src, plan=plan, output_dir=tmp_path / f"out_{slug}")
    assert res.output_mp4.exists()
    assert res.passed is True, [(c.name, c.passed, c.detail) for c in res.validation.checks if not c.passed]


def test_combined_multi_skill_edit_passes_validation(tmp_path: Path) -> None:
    settings = Settings()
    ff = resolve_ffmpeg_exe(settings)
    src = _make_sample_video(ff, tmp_path / "src.mp4", duration_sec=7.0)
    plan = EditingSkillPlan(
        goal="Combined beat-sync + colour grade + captions + QC",
        target_duration_sec=5.5,
        title_text="APEX EDIT",
        caption_text="Built for speed. Feel every beat.",
        steps=[
            SkillStepPlan(skill_slug="beat-sync-montage", params={}),
            SkillStepPlan(skill_slug="colour-grading-glow-curves", params={"preset": "teal_orange"}),
            SkillStepPlan(skill_slug="word-by-word-auto-captions", params={"try_transcribe": False}),
            SkillStepPlan(skill_slug="final-polish-qc-pass", params={"target_lufs": -14.0}),
        ],
    )
    res = execute_skill_plan(settings, input_video=src, plan=plan, output_dir=tmp_path / "out_combined")
    assert res.passed is True, [(c.name, c.passed, c.detail) for c in res.validation.checks if not c.passed]
    assert len(res.step_metadata) == 4

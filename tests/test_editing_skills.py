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


def test_registry_loads_87_skills_and_retrieves_selectively() -> None:
    reg = SkillRegistry()
    assert len(reg.all_skills()) == 87
    hits = reg.retrieve("beat sync montage with rapid cuts", max_skills=2)
    slugs = [s.slug for s in hits]
    assert "beat-sync-montage" in slugs
    assert len(slugs) <= 2
    assert len(slugs) < len(reg.all_skills())

    cap_hits = reg.retrieve("word by word captions", max_skills=1)
    assert [s.slug for s in cap_hits] == ["word-by-word-auto-captions"]

    vit_hits = reg.retrieve("video inside text matte title", max_skills=1)
    assert [s.slug for s in vit_hits] == ["video-inside-text"]

    strobe_hits = reg.retrieve("strobe invert flash burst", max_skills=1)
    assert [s.slug for s in strobe_hits] == ["strobe-invert-flash"]

    loop_hits = reg.retrieve("seamless loop replay seam", max_skills=1)
    assert [s.slug for s in loop_hits] == ["seamless-loop-engineering"]

    ps_hits = reg.retrieve("pixel stretch light streaks", max_skills=1)
    assert [s.slug for s in ps_hits] == ["pixel-stretch-effect"]

    hal_hits = reg.retrieve("film halation light leaks", max_skills=1)
    assert [s.slug for s in hal_hits] == ["light-simulation-halation-leaks"]

    shk_hits = reg.retrieve("impact shake beat shake", max_skills=1)
    assert [s.slug for s in shk_hits] == ["impact-shake-trend-rhythm"]

    lp_hits = reg.retrieve("low pass muffled audio transition", max_skills=1)
    assert [s.slug for s in lp_hits] == ["audio-lowpass-muffle-transition"]

    lg_hits = reg.retrieve("liquid glass frosted title", max_skills=1)
    assert [s.slug for s in lg_hits] == ["liquid-glass-ui-title"]

    hs_hits = reg.retrieve("holoscan neon outline trace", max_skills=1)
    assert [s.slug for s in hs_hits] == ["scan-outline-tracing-holoscan"]

    pt_hits = reg.retrieve("fire embers particles overlay", max_skills=1)
    assert [s.slug for s in pt_hits] == ["particle-environment-vfx"]

    fp_hits = reg.retrieve("fake png checkerboard alpha knockout", max_skills=1)
    assert [s.slug for s in fp_hits] == ["alpha-fake-png-knockout"]

    ao_hits = reg.retrieve("annular rolling 3d text orbit", max_skills=1)
    assert [s.slug for s in ao_hits] == ["annular-rolling-text-orbit"]

    tz_hits = reg.retrieve("wheel aperture tunnel zoom loop", max_skills=1)
    assert [s.slug for s in tz_hits] == ["circular-mask-tunnel-zoom-loop"]

    sfx_hits = reg.retrieve("sfx spotting whoosh transition", max_skills=1)
    assert [s.slug for s in sfx_hits] == ["sfx-spotting-sync-transitions"]

    pf_hits = reg.retrieve("profanity bleep censor audio", max_skills=1)
    assert [s.slug for s in pf_hits] == ["transcript-profanity-censor"]

    pa_hits = reg.retrieve("airport pa speaker voice", max_skills=1)
    assert [s.slug for s in pa_hits] == ["distant-pa-speaker-voice-chain"]

    sl_hits = reg.retrieve("replace media photo montage slot cloning", max_skills=1)
    assert [s.slug for s in sl_hits] == ["replace-media-slot-cloning-montage"]

    ks_hits = reg.retrieve("kishotenketsu four part story", max_skills=1)
    assert [s.slug for s in ks_hits] == ["kishotenketsu-four-part-story"]

    bn_hits = reg.retrieve("bens hook big easy new safe", max_skills=1)
    assert [s.slug for s in bn_hits] == ["bens-hook-formula"]

    sb_hits = reg.retrieve("storyboard shot list previz", max_skills=1)
    assert [s.slug for s in sb_hits] == ["storyboarding-shot-list-previz"]

    tc_hits = reg.retrieve("template code distribution", max_skills=1)
    assert [s.slug for s in tc_hits] == ["template-code-distribution-workflow"]

    cs_hits = reg.retrieve("cutout stroke background replacement", max_skills=1)
    assert [s.slug for s in cs_hits] == ["cutout-background-stroke-outline"]

    gta_hits = reg.retrieve("gta sliver track matte intro", max_skills=1)
    assert [s.slug for s in gta_hits] == ["gta-sliver-track-matte-intro"]

    sh_hits = reg.retrieve("broken glass shatter transition", max_skills=1)
    assert [s.slug for s in sh_hits] == ["puzzle-shatter-glass-transition"]

    p3_hits = reg.retrieve("player 3 pseudo 3d tilt overlay", max_skills=1)
    assert [s.slug for s in p3_hits] == ["player3-pseudo-3d-tilt-overlay"]

    fs_hits = reg.retrieve("freeze step hand drawn outline reveal", max_skills=1)
    assert [s.slug for s in fs_hits] == ["freeze-step-outline-reveal"]

    c3_hits = reg.retrieve("3d camera target layer flythrough", max_skills=1)
    assert [s.slug for s in c3_hits] == ["camera-3d-target-flythrough"]

    dv_hits = reg.retrieve("davinci node tree colour pipeline", max_skills=1)
    assert [s.slug for s in dv_hits] == ["davinci-node-tree-colour-pipeline"]

    eb_hits = reg.retrieve("energy beam projectile vfx", max_skills=1)
    assert [s.slug for s in eb_hits] == ["energy-beam-projectile-vfx"]

    vp_hits = reg.retrieve("viral tutorial packaging comment keyword cta", max_skills=1)
    assert [s.slug for s in vp_hits] == ["viral-tutorial-packaging-system"]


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


@pytest.mark.parametrize(
    "slug,params",
    [
        ("keyframe-easing-graphs", {"easing": "ease_in_out"}),
        ("splice-blend-opacity-transitions", {"blend_mode": "screen", "overlap_sec": 0.9}),
        ("video-inside-text", {"hold_sec": 2.0, "zoom_sec": 0.9}),
        ("text-bar-strip-reveal", {"bar_count": 10, "reveal_preset": "wave_cascade"}),
        ("slide-zoom-photo-movement", {"border_px": 16, "overlap_sec": 0.4}),
        ("motion-blur-polish", {"blur_strength": 50, "blend_amount": 20}),
        ("lyrics-kinetic-typography", {"accent_color_hex": "#FF3B30"}),
        ("strobe-invert-flash", {"strobe_duration_sec": 0.10, "strobe_period_sec": 0.20}),
        ("rgb-split-chromatic-crt", {"base_shift_px": 6, "beat_shift_px": 12, "scanline_opacity": 0.16}),
        ("seamless-loop-engineering", {"crossfade_frames": 14}),
    ],
)
def test_each_of_10_phase2_skills_renders_and_passes_validation(tmp_path: Path, slug: str, params: dict) -> None:
    settings = Settings()
    ff = resolve_ffmpeg_exe(settings)
    src = _make_sample_video(ff, tmp_path / "src.mp4", duration_sec=6.0)
    plan = EditingSkillPlan(
        goal=f"Test Phase 2 skill {slug}",
        target_duration_sec=5.0,
        title_text="JESKO",
        caption_text="SILENT POWER. UNSTOPPABLE SPEED. PURE ADRENALINE.",
        steps=[SkillStepPlan(skill_slug=slug, params=params)],
    )
    res = execute_skill_plan(settings, input_video=src, plan=plan, output_dir=tmp_path / f"p2_{slug}")
    assert res.output_mp4.exists()
    assert res.passed is True, [(c.name, c.passed, c.detail) for c in res.validation.checks if not c.passed]


def test_phase2_combined_chain_passes_validation(tmp_path: Path) -> None:
    settings = Settings()
    ff = resolve_ffmpeg_exe(settings)
    src = _make_sample_video(ff, tmp_path / "src.mp4", duration_sec=7.0)
    plan = EditingSkillPlan(
        goal="Phase 2 combined: video-inside-text + rgb-split + seamless loop + QC",
        target_duration_sec=5.5,
        title_text="JESKO",
        steps=[
            SkillStepPlan(skill_slug="video-inside-text", params={"hold_sec": 1.8, "zoom_sec": 0.8}),
            SkillStepPlan(skill_slug="rgb-split-chromatic-crt", params={"base_shift_px": 6, "beat_shift_px": 12}),
            SkillStepPlan(skill_slug="seamless-loop-engineering", params={"crossfade_frames": 12}),
            SkillStepPlan(skill_slug="final-polish-qc-pass", params={"target_lufs": -14.0}),
        ],
    )
    res = execute_skill_plan(settings, input_video=src, plan=plan, output_dir=tmp_path / "p2_combined")
    assert res.passed is True, [(c.name, c.passed, c.detail) for c in res.validation.checks if not c.passed]
    assert len(res.step_metadata) == 4


@pytest.mark.parametrize(
    "slug,params",
    [
        ("movie-carousel-curved-panels", {"panel_count": 3, "has_reflection": True}),
        ("chroma-key-green-screen", {}),
        ("reverse-boomerang-utility", {"mode": "boomerang"}),
        ("scrolling-strip-calendar-template", {"template_mode": "scrolling_strip", "strip_panels": 4}),
        ("pixel-stretch-effect", {"strip_width_pct": 2.0}),
        ("light-simulation-halation-leaks", {"halation_strength": 0.55, "grain_pct": 4.5}),
        ("focus-blur-bokeh-tilt-shift", {"focus_pull_sec": 1.6, "feather": 88}),
        ("halftone-pop-art-batch", {"dot_cell_px": 8, "effective_fps": 10}),
        ("split-screen-rounded-borders", {"panel_count": 3, "corner_radius_px": 34}),
        ("impact-shake-trend-rhythm", {"pre_scale": 1.07, "punch_scale": 1.13}),
    ],
)
def test_each_of_10_phase3_skills_renders_and_passes_validation(tmp_path: Path, slug: str, params: dict) -> None:
    settings = Settings()
    ff = resolve_ffmpeg_exe(settings)
    src = _make_sample_video(ff, tmp_path / "src.mp4", duration_sec=6.0)
    plan = EditingSkillPlan(
        goal=f"Test Phase 3 skill {slug}",
        target_duration_sec=5.0,
        title_text="UTOPIA",
        steps=[SkillStepPlan(skill_slug=slug, params=params)],
    )
    res = execute_skill_plan(settings, input_video=src, plan=plan, output_dir=tmp_path / f"p3_{slug}")
    assert res.output_mp4.exists()
    assert res.passed is True, [(c.name, c.passed, c.detail) for c in res.validation.checks if not c.passed]


def test_phase3_combined_chain_passes_validation(tmp_path: Path) -> None:
    settings = Settings()
    ff = resolve_ffmpeg_exe(settings)
    src = _make_sample_video(ff, tmp_path / "src.mp4", duration_sec=7.0)
    plan = EditingSkillPlan(
        goal="Phase 3 combined: bokeh focus-pull + film halation + impact shake + QC",
        target_duration_sec=5.5,
        title_text="UTOPIA",
        steps=[
            SkillStepPlan(skill_slug="focus-blur-bokeh-tilt-shift", params={"focus_pull_sec": 1.5, "feather": 88}),
            SkillStepPlan(skill_slug="light-simulation-halation-leaks", params={"halation_strength": 0.55, "grain_pct": 4.5}),
            SkillStepPlan(skill_slug="impact-shake-trend-rhythm", params={"pre_scale": 1.07, "punch_scale": 1.13}),
            SkillStepPlan(skill_slug="final-polish-qc-pass", params={"target_lufs": -14.0}),
        ],
    )
    res = execute_skill_plan(settings, input_video=src, plan=plan, output_dir=tmp_path / "p3_combined")
    assert res.passed is True, [(c.name, c.passed, c.detail) for c in res.validation.checks if not c.passed]
    assert len(res.step_metadata) == 4


@pytest.mark.parametrize(
    "slug,params",
    [
        ("alpha-fake-png-knockout", {"feather_px": 2}),
        ("boomerang-seamless-loop", {"segment_sec": 0.65, "cycles": 5}),
        ("masked-region-wheel-spin-hue", {"spin_deg_per_sec": 360.0, "hue_cycle": True}),
        ("bake-reimport-mask-composite", {"effect_layer": "negative_cyber", "sweep_cycles": 2}),
        ("sfx-spotting-sync-transitions", {"duck_db": -4.5, "pre_roll_frames": 2}),
        ("annular-rolling-text-orbit", {"orbit_cycles": 1.6, "rx": 340, "ry": 82}),
        ("hand-drawn-order-in-stroke-matte", {"reveal_sec": 2.2, "brush_width_px": 84, "stroke_count": 4}),
        ("circular-mask-tunnel-zoom-loop", {"aperture_transitions": 3, "feather_px": 18}),
        ("pinch-zoom-gesture-text-reveal", {"min_scale": 0.28, "max_scale": 1.02, "pinch_sec": 1.3}),
        ("gesture-matched-transition-system", {"transition_frames": 16}),
    ],
)
def test_each_of_10_phase5_skills_renders_and_passes_validation(tmp_path: Path, slug: str, params: dict) -> None:
    settings = Settings()
    ff = resolve_ffmpeg_exe(settings)
    src = _make_sample_video(ff, tmp_path / "src.mp4", duration_sec=6.0)
    plan = EditingSkillPlan(
        goal=f"Test Phase 5 skill {slug}",
        target_duration_sec=5.0,
        title_text="CHIRON",
        steps=[SkillStepPlan(skill_slug=slug, params=params)],
    )
    res = execute_skill_plan(settings, input_video=src, plan=plan, output_dir=tmp_path / f"p5_{slug}")
    assert res.output_mp4.exists()
    assert res.passed is True, [(c.name, c.passed, c.detail) for c in res.validation.checks if not c.passed]


def test_phase5_combined_chain_passes_validation(tmp_path: Path) -> None:
    settings = Settings()
    ff = resolve_ffmpeg_exe(settings)
    src = _make_sample_video(ff, tmp_path / "src.mp4", duration_sec=7.0)
    plan = EditingSkillPlan(
        goal="Phase 5 combined: tunnel zoom + negative stripe + annular text + sfx spotting + QC",
        target_duration_sec=5.5,
        title_text="CHIRON",
        steps=[
            SkillStepPlan(skill_slug="circular-mask-tunnel-zoom-loop", params={"aperture_transitions": 3}),
            SkillStepPlan(skill_slug="bake-reimport-mask-composite", params={"effect_layer": "negative_cyber", "sweep_cycles": 2}),
            SkillStepPlan(skill_slug="annular-rolling-text-orbit", params={"orbit_cycles": 1.6}),
            SkillStepPlan(skill_slug="sfx-spotting-sync-transitions", params={"duck_db": -4.5}),
            SkillStepPlan(skill_slug="final-polish-qc-pass", params={"target_lufs": -14.0}),
        ],
    )
    res = execute_skill_plan(settings, input_video=src, plan=plan, output_dir=tmp_path / "p5_combined")
    assert res.passed is True, [(c.name, c.passed, c.detail) for c in res.validation.checks if not c.passed]
    assert len(res.step_metadata) == 5


@pytest.mark.parametrize(
    "slug,params",
    [
        ("capcut-timeline-basics-workflow", {"split_segments": 3, "entrance_sec": 0.5}),
        ("premiere-workflow-system", {"nested_clips": 2, "show_guides": True}),
        ("transcript-profanity-censor", {"censor_mode": "bleep", "bleep_hz": 1000.0}),
        ("auto-project-panel-sorter", {"hud_sec": 2.4}),
        ("distant-pa-speaker-voice-chain", {"highpass_hz": 380.0, "lowpass_hz": 3200.0}),
        ("monster-demon-voice-chain", {"pitch_semitones": -6.0, "limiter_ceiling": 0.85}),
        ("auto-silence-pause-removal", {"silence_threshold_db": -32.0, "handle_ms": 100}),
        ("template-pre-conditioning-crop-trim", {"pre_crop_ratio": "3:4", "border_px": 3}),
        ("replace-media-slot-cloning-montage", {"slot_count": 6, "overlap_ratio": 0.5}),
        ("viral-tutorial-packaging-system", {"hook_text": "WAIT FOR THIS RESULT", "cta_keyword": "EDIT"}),
    ],
)
def test_each_of_10_phase6_skills_renders_and_passes_validation(tmp_path: Path, slug: str, params: dict) -> None:
    settings = Settings()
    ff = resolve_ffmpeg_exe(settings)
    src = _make_sample_video(ff, tmp_path / "src.mp4", duration_sec=6.0)
    plan = EditingSkillPlan(
        goal=f"Test Phase 6 skill {slug}",
        target_duration_sec=5.0,
        title_text="MCLAREN P1",
        caption_text="That damn transition hits hard every single time.",
        steps=[SkillStepPlan(skill_slug=slug, params=params)],
    )
    res = execute_skill_plan(settings, input_video=src, plan=plan, output_dir=tmp_path / f"p6_{slug}")
    assert res.output_mp4.exists()
    assert res.passed is True, [(c.name, c.passed, c.detail) for c in res.validation.checks if not c.passed]


def test_phase6_combined_chain_passes_validation(tmp_path: Path) -> None:
    settings = Settings()
    ff = resolve_ffmpeg_exe(settings)
    src = _make_sample_video(ff, tmp_path / "src.mp4", duration_sec=7.0)
    plan = EditingSkillPlan(
        goal="Phase 6 combined: 3:4 pre-crop + slot cloning + PA speaker + viral packaging + QC",
        target_duration_sec=5.5,
        title_text="MCLAREN P1",
        steps=[
            SkillStepPlan(skill_slug="template-pre-conditioning-crop-trim", params={"pre_crop_ratio": "3:4"}),
            SkillStepPlan(skill_slug="replace-media-slot-cloning-montage", params={"slot_count": 6, "overlap_ratio": 0.5}),
            SkillStepPlan(skill_slug="distant-pa-speaker-voice-chain", params={"lowpass_hz": 3200.0}),
            SkillStepPlan(skill_slug="viral-tutorial-packaging-system", params={"hook_text": "WAIT FOR THIS RESULT", "cta_keyword": "P1"}),
            SkillStepPlan(skill_slug="final-polish-qc-pass", params={"target_lufs": -14.0}),
        ],
    )
    res = execute_skill_plan(settings, input_video=src, plan=plan, output_dir=tmp_path / "p6_combined")
    assert res.passed is True, [(c.name, c.passed, c.detail) for c in res.validation.checks if not c.passed]
    assert len(res.step_metadata) == 5


@pytest.mark.parametrize(
    "slug,params",
    [
        ("procedural-motion-graphics", {"mode": "wiggle_clone_spacer", "clone_count": 4, "wiggle_px": 14.0}),
        ("audio-lowpass-muffle-transition", {"cutoff_hz": 650.0, "muffle_sec": 2.0, "reverb_wet": 0.22}),
        ("professional-colour-log-lut-scopes", {"preset": "selective_pop", "vignette_strength": 0.34}),
        ("audio-event-curve-reactive", {"sensitivity": 1.0, "pulse_scale": 0.045, "glow_intensity": 0.38}),
        ("liquid-glass-ui-title", {"glass_blur_sigma": 18.0, "refraction_px": 10}),
        ("music-restructure-riser-hook", {"hook_sec": 2.4, "riser_sec": 1.3, "dup_section_sec": 1.0}),
        ("infinite-echo-motion-trail", {"echo_count": 5, "echo_spacing_frames": 3, "decay": 0.64}),
        ("localized-detail-isolation-enhance", {"mode": "shine_neon", "sweep_sec": 1.2, "zoom_boost": 1.06}),
        ("scan-outline-tracing-holoscan", {"sweep_cycles": 2, "line_thickness": 3}),
        ("particle-environment-vfx", {"preset": "fire_embers", "particle_count": 85, "seed": 77}),
    ],
)
def test_each_of_10_phase4_skills_renders_and_passes_validation(tmp_path: Path, slug: str, params: dict) -> None:
    settings = Settings()
    ff = resolve_ffmpeg_exe(settings)
    src = _make_sample_video(ff, tmp_path / "src.mp4", duration_sec=6.0)
    plan = EditingSkillPlan(
        goal=f"Test Phase 4 skill {slug}",
        target_duration_sec=5.0,
        title_text="REVUELTO",
        steps=[SkillStepPlan(skill_slug=slug, params=params)],
    )
    res = execute_skill_plan(settings, input_video=src, plan=plan, output_dir=tmp_path / f"p4_{slug}")
    assert res.output_mp4.exists()
    assert res.passed is True, [(c.name, c.passed, c.detail) for c in res.validation.checks if not c.passed]


def test_phase4_combined_chain_passes_validation(tmp_path: Path) -> None:
    settings = Settings()
    ff = resolve_ffmpeg_exe(settings)
    src = _make_sample_video(ff, tmp_path / "src.mp4", duration_sec=7.0)
    plan = EditingSkillPlan(
        goal="Phase 4 combined: lowpass muffle + holoscan + fire embers + liquid glass + QC",
        target_duration_sec=5.5,
        title_text="REVUELTO",
        steps=[
            SkillStepPlan(skill_slug="audio-lowpass-muffle-transition", params={"cutoff_hz": 650.0, "muffle_sec": 2.0}),
            SkillStepPlan(skill_slug="scan-outline-tracing-holoscan", params={"sweep_cycles": 2, "line_thickness": 3}),
            SkillStepPlan(skill_slug="particle-environment-vfx", params={"preset": "fire_embers", "particle_count": 85}),
            SkillStepPlan(skill_slug="liquid-glass-ui-title", params={"glass_blur_sigma": 18.0, "refraction_px": 10}),
            SkillStepPlan(skill_slug="final-polish-qc-pass", params={"target_lufs": -14.0}),
        ],
    )
    res = execute_skill_plan(settings, input_video=src, plan=plan, output_dir=tmp_path / "p4_combined")
    assert res.passed is True, [(c.name, c.passed, c.detail) for c in res.validation.checks if not c.passed]
    assert len(res.step_metadata) == 5


@pytest.mark.parametrize(
    "slug,params",
    [
        ("clipboard-image-paste-timeline", {"insert_at_sec": 0.6, "hold_sec": 2.2}),
        ("kishotenketsu-four-part-story", {}),
        ("emotion-led-hook-clarity-test", {"emotion": "curiosity", "hook_sec": 2.2}),
        ("bens-hook-formula", {"hook_sec": 2.4}),
        ("scriptwriting-readability-system", {"max_words_per_line": 7}),
        ("storyboarding-shot-list-previz", {"shot_count": 6, "preview_sec": 1.8}),
        ("topic-concept-idea-diagnostic", {"topic_score": 5, "concept_score": 3, "idea_score": 4}),
        ("logline-problem-intention-obstacle-solution", {}),
        ("template-code-distribution-workflow", {"cta_keyword": "CODE", "slot_count": 4}),
    ],
)
def test_each_of_9_phase7_skills_renders_and_passes_validation(tmp_path: Path, slug: str, params: dict) -> None:
    settings = Settings()
    ff = resolve_ffmpeg_exe(settings)
    src = _make_sample_video(ff, tmp_path / "src.mp4", duration_sec=6.0)
    plan = EditingSkillPlan(
        goal=f"Test Phase 7 skill {slug}",
        target_duration_sec=5.0,
        title_text="LAFERRARI",
        caption_text="Watch the LaFerrari roll in. Clean cuts hold attention. One idea per line.",
        steps=[SkillStepPlan(skill_slug=slug, params=params)],
    )
    res = execute_skill_plan(settings, input_video=src, plan=plan, output_dir=tmp_path / f"p7_{slug}")
    assert res.output_mp4.exists()
    assert res.passed is True, [(c.name, c.passed, c.detail) for c in res.validation.checks if not c.passed]


def test_phase7_combined_chain_passes_validation(tmp_path: Path) -> None:
    settings = Settings()
    ff = resolve_ffmpeg_exe(settings)
    src = _make_sample_video(ff, tmp_path / "src.mp4", duration_sec=7.0)
    plan = EditingSkillPlan(
        goal="Phase 7 combined: bens hook + kishotenketsu + storyboard + template code + QC",
        target_duration_sec=5.5,
        title_text="LAFERRARI",
        steps=[
            SkillStepPlan(skill_slug="bens-hook-formula", params={"hook_sec": 2.2}),
            SkillStepPlan(skill_slug="kishotenketsu-four-part-story", params={}),
            SkillStepPlan(skill_slug="storyboarding-shot-list-previz", params={"shot_count": 6, "preview_sec": 1.8}),
            SkillStepPlan(skill_slug="template-code-distribution-workflow", params={"cta_keyword": "V12", "slot_count": 4}),
            SkillStepPlan(skill_slug="final-polish-qc-pass", params={"target_lufs": -14.0}),
        ],
    )
    res = execute_skill_plan(settings, input_video=src, plan=plan, output_dir=tmp_path / "p7_combined")
    assert res.passed is True, [(c.name, c.passed, c.detail) for c in res.validation.checks if not c.passed]
    assert len(res.step_metadata) == 5


@pytest.mark.parametrize(
    "slug,params",
    [
        ("cutout-background-stroke-outline", {"bg_style": "cyber_sunset", "stroke_width_px": 8}),
        ("privacy-face-blur-tracking", {"blur_strength": 61, "mosaic_px": 14}),
        ("clone-dual-video-effect", {"time_offset_sec": 2.0, "clone_shift_px": 200}),
        ("eye-masking-composite", {"pupil_radius_px": 175, "reveal_zoom_sec": 1.0}),
        ("depth-graph-silhouette", {"smoke_opacity": 0.58}),
        ("double-exposure-silhouette", {"blend_mode": "screen", "softness_px": 12}),
        ("gta-sliver-track-matte-intro", {"sliver_count": 7, "stagger_sec": 0.32}),
        ("puzzle-shatter-glass-transition", {"transition_count": 2, "shard_count": 20}),
        ("invisible-liquid-refraction-subject", {"refraction_strength_px": 26.0}),
        ("player3-pseudo-3d-tilt-overlay", {"tilt_deg": 18.0}),
    ],
)
def test_each_of_10_phase8_skills_renders_and_passes_validation(tmp_path: Path, slug: str, params: dict) -> None:
    settings = Settings()
    ff = resolve_ffmpeg_exe(settings)
    src = _make_sample_video(ff, tmp_path / "src.mp4", duration_sec=6.0)
    plan = EditingSkillPlan(
        goal=f"Test Phase 8 skill {slug}",
        target_duration_sec=5.0,
        title_text="VALKYRIE",
        steps=[SkillStepPlan(skill_slug=slug, params=params)],
    )
    res = execute_skill_plan(settings, input_video=src, plan=plan, output_dir=tmp_path / f"p8_{slug}")
    assert res.output_mp4.exists()
    assert res.passed is True, [(c.name, c.passed, c.detail) for c in res.validation.checks if not c.passed]


def test_phase8_combined_chain_passes_validation(tmp_path: Path) -> None:
    settings = Settings()
    ff = resolve_ffmpeg_exe(settings)
    src = _make_sample_video(ff, tmp_path / "src.mp4", duration_sec=7.0)
    plan = EditingSkillPlan(
        goal="Phase 8 combined: gta sliver intro + shatter glass + player3 tilt + QC",
        target_duration_sec=5.5,
        title_text="VALKYRIE",
        steps=[
            SkillStepPlan(skill_slug="gta-sliver-track-matte-intro", params={"sliver_count": 7, "stagger_sec": 0.30}),
            SkillStepPlan(skill_slug="puzzle-shatter-glass-transition", params={"transition_count": 2, "shard_count": 20}),
            SkillStepPlan(skill_slug="player3-pseudo-3d-tilt-overlay", params={"tilt_deg": 18.0}),
            SkillStepPlan(skill_slug="final-polish-qc-pass", params={"target_lufs": -14.0}),
        ],
    )
    res = execute_skill_plan(settings, input_video=src, plan=plan, output_dir=tmp_path / "p8_combined")
    assert res.passed is True, [(c.name, c.passed, c.detail) for c in res.validation.checks if not c.passed]
    assert len(res.step_metadata) == 4


@pytest.mark.parametrize(
    "slug,params",
    [
        ("export-quality-sharpen-mastering", {"sharpen_amount": 0.65, "crf": 17}),
        ("freeze-step-outline-reveal", {"step_count": 2, "freeze_sec": 0.60}),
        ("marker-alignment-match-cut-montage", {}),
        ("alternating-scene-flicker-cuts", {"chunk_frames": 3}),
        ("music-remix-natural-ending", {"ending_tail_sec": 1.2}),
        ("camera-3d-target-flythrough", {"layer_count": 4}),
        ("camera-tracking-anchored-callout", {"callout_label": "SF90 · 1000 HP"}),
        ("action-sequence-freeze-composite", {"pose_count": 3}),
        ("davinci-node-tree-colour-pipeline", {"look_preset": "teal_orange"}),
        ("energy-beam-projectile-vfx", {"burst_count": 2}),
    ],
)
def test_each_of_10_phase9_skills_renders_and_passes_validation(tmp_path: Path, slug: str, params: dict) -> None:
    settings = Settings()
    ff = resolve_ffmpeg_exe(settings)
    src = _make_sample_video(ff, tmp_path / "src.mp4", duration_sec=6.0)
    plan = EditingSkillPlan(
        goal=f"Test Phase 9 skill {slug}",
        target_duration_sec=5.0,
        title_text="SF90",
        steps=[SkillStepPlan(skill_slug=slug, params=params)],
    )
    res = execute_skill_plan(settings, input_video=src, plan=plan, output_dir=tmp_path / f"p9_{slug}")
    assert res.output_mp4.exists()
    assert res.passed is True, [(c.name, c.passed, c.detail) for c in res.validation.checks if not c.passed]


def test_phase9_combined_chain_passes_validation(tmp_path: Path) -> None:
    settings = Settings()
    ff = resolve_ffmpeg_exe(settings)
    src = _make_sample_video(ff, tmp_path / "src.mp4", duration_sec=7.0)
    plan = EditingSkillPlan(
        goal="Phase 9 combined: davinci node grade + freeze outline + tracking callout + sharpen + QC",
        target_duration_sec=5.5,
        title_text="SF90",
        steps=[
            SkillStepPlan(skill_slug="davinci-node-tree-colour-pipeline", params={"look_preset": "teal_orange"}),
            SkillStepPlan(skill_slug="freeze-step-outline-reveal", params={"step_count": 2, "freeze_sec": 0.55}),
            SkillStepPlan(skill_slug="camera-tracking-anchored-callout", params={"callout_label": "SF90 · 1000 HP"}),
            SkillStepPlan(skill_slug="export-quality-sharpen-mastering", params={"sharpen_amount": 0.65, "crf": 17}),
            SkillStepPlan(skill_slug="final-polish-qc-pass", params={"target_lufs": -14.0}),
        ],
    )
    res = execute_skill_plan(settings, input_video=src, plan=plan, output_dir=tmp_path / "p9_combined")
    assert res.passed is True, [(c.name, c.passed, c.detail) for c in res.validation.checks if not c.passed]
    assert len(res.step_metadata) == 5

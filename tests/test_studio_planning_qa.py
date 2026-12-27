"""Phases 5, 6, and 7 tests: planning, TimelineCompiler, real rendering, and targeted QA refinement."""

from __future__ import annotations

from pathlib import Path

from insta_agent.studio.agent_base import UsageAccumulator
from insta_agent.studio.creative_agents import run_creative_intelligence_layer
from insta_agent.studio.executor import RenderInput, VideoRenderingExecutor
from insta_agent.studio.media_analysts import probe_media_ffmpeg, run_media_intelligence_layer
from insta_agent.studio.orchestrator import MasterOrchestrator
from insta_agent.studio.planning_agents import CompilerInput, TimelineCompiler, run_planning_layer
from insta_agent.studio.project_store import ProjectStore, compute_file_sha256
from insta_agent.studio.providers import HeuristicFallbackProvider
from insta_agent.studio.qa_critic import ProfessionalEditorQACritic, QAInput
from insta_agent.studio.schemas import (
    AssetRecord,
    AssetRole,
    AssetType,
    OutputSettings,
    ProjectStage,
    QACriterionScore,
    QAIssue,
    QAReport,
    Storyboard,
    StoryboardScene,
    SpecialistPlans,
    TransitionDecision,
    TransitionPlan,
    UserInstructions,
)
from studio_fixtures import create_beat_music_wav, create_test_image, create_test_video


def _mk_asset(aid: str, path: Path, atype: AssetType, role: AssetRole = AssetRole.AUTO) -> AssetRecord:
    return AssetRecord(
        asset_id=aid,
        path=str(path),
        filename=path.name,
        asset_type=atype,
        role=role,
        size_bytes=path.stat().st_size,
        sha256=compute_file_sha256(path),
    )


def test_timeline_compiler_rejects_corrupted_asset_and_clamps_transitions(tmp_path: Path) -> None:
    vid = create_test_video(tmp_path / "v1.mp4", duration_sec=2.0)
    store = ProjectStore(workspace_root=tmp_path / "ws", db_path=tmp_path / "db.sqlite")
    assets = [_mk_asset("v1", vid, AssetType.VIDEO)]
    mr, _ = run_media_intelligence_layer(assets, provider=HeuristicFallbackProvider(), store=store)
    strat, _ = run_creative_intelligence_layer(
        mr, UserInstructions(), OutputSettings(target_duration_sec=4.0, width=540, height=960), provider=HeuristicFallbackProvider()
    )

    # Mark a fake missing asset to confirm explicit validation failure
    bad_sb = Storyboard(
        scenes=[StoryboardScene(scene_id="s1", asset_id="missing_999", asset_type=AssetType.VIDEO, role="hook", source_start=0.0, source_end=1.5, timeline_duration=1.5)],
        total_duration_sec=1.5,
    )
    compiler = TimelineCompiler()
    tl_bad, _ = compiler.run(
        CompilerInput(assets=assets, media_report=mr, creative_strategy=strat, storyboard=bad_sb, specialist_plans=SpecialistPlans()),
        stage="TIMELINE_VALIDATION",
    )
    assert tl_bad.validation_passed is False
    assert any("missing_999" in e for e in tl_bad.validation_errors)

    # Over-long transition must be clamped deterministically
    good_sb = Storyboard(
        scenes=[
            StoryboardScene(scene_id="s1", asset_id="v1", asset_type=AssetType.VIDEO, role="hook", source_start=0.0, source_end=1.0, timeline_duration=1.0),
            StoryboardScene(scene_id="s2", asset_id="v1", asset_type=AssetType.VIDEO, role="outro", source_start=1.0, source_end=2.0, timeline_duration=1.0),
        ],
        total_duration_sec=2.0,
    )
    sp = SpecialistPlans(
        transition_plan=TransitionPlan(
            transitions=[TransitionDecision(transition_id="t1", between_scenes=("s1", "s2"), at_time_sec=1.0, duration_sec=0.95, technique="dissolve")]
        )
    )
    tl_clamped, _ = compiler.run(
        CompilerInput(assets=assets, media_report=mr, creative_strategy=strat, storyboard=good_sb, specialist_plans=sp),
        stage="TIMELINE_VALIDATION",
    )
    assert tl_clamped.validation_passed is True
    assert tl_clamped.transitions[0].duration_sec <= 0.41
    assert any("Trimmed" in r for r in tl_clamped.conflict_resolutions)


def test_executor_renders_playable_mixed_media_mp4(tmp_path: Path) -> None:
    vid = create_test_video(tmp_path / "clip.mp4", width=640, height=360, fps=24.0, duration_sec=2.5)
    img = create_test_image(tmp_path / "photo.jpg", sharp_subject=True)
    music = create_beat_music_wav(tmp_path / "music.wav", duration_sec=6.0, bpm=120.0)
    store = ProjectStore(workspace_root=tmp_path / "ws", db_path=tmp_path / "db.sqlite")
    assets = [
        _mk_asset("v1", vid, AssetType.VIDEO),
        _mk_asset("i1", img, AssetType.IMAGE),
        _mk_asset("m1", music, AssetType.AUDIO, AssetRole.MUSIC),
    ]
    mr, _ = run_media_intelligence_layer(assets, provider=HeuristicFallbackProvider(), store=store)
    oset = OutputSettings(target_duration_sec=5.0, aspect_ratio="9:16", width=540, height=960, fps=24.0)
    ui = UserInstructions(title_text="Studio Demo")
    strat, _ = run_creative_intelligence_layer(mr, ui, oset, provider=HeuristicFallbackProvider())
    _, _, tl, _ = run_planning_layer(assets, mr, strat, ui, provider=HeuristicFallbackProvider())
    assert tl.validation_passed is True

    out_mp4 = tmp_path / "rendered.mp4"
    executor = VideoRenderingExecutor()
    res, _ = executor.run(RenderInput(timeline=tl, work_dir=str(tmp_path / "work"), output_path=str(out_mp4)), stage="RENDERING")
    assert res.success is True, res.error_message
    assert out_mp4.exists() and out_mp4.stat().st_size > 10_000
    probe = probe_media_ffmpeg(out_mp4)
    assert probe["width"] == 540
    assert probe["height"] == 960
    assert probe["has_audio"] is True
    assert probe["duration_sec"] >= 2.0


class _FailOnceQACritic(ProfessionalEditorQACritic):
    """Fails revision 1 with a transition defect to verify targeted refinement + segment caching."""

    def __init__(self) -> None:
        super().__init__(provider=HeuristicFallbackProvider())
        self.calls = 0

    def _execute(self, payload: QAInput, usage: UsageAccumulator) -> QAReport:
        self.calls += 1
        if self.calls == 1:
            return QAReport(
                revision=payload.revision,
                overall_quality_score=62.0,
                criteria_scores=[
                    QACriterionScore(criterion="visual_quality", score=88.0, weight=0.30),
                    QACriterionScore(criterion="audio_quality", score=88.0, weight=0.25),
                    QACriterionScore(criterion="pacing", score=45.0, weight=0.20),
                    QACriterionScore(criterion="storytelling", score=80.0, weight=0.15),
                    QACriterionScore(criterion="presentation", score=85.0, weight=0.10),
                ],
                issues=[
                    QAIssue(
                        issue_id="qa_forced_transition",
                        issue="Excessive animated transitions",
                        severity="medium",
                        reason="Simulated QA defect on pass 1.",
                        recommended_fix="Replace transition with direct cut.",
                        target_component="transition_001",
                        owning_agent_id="transition_motion_specialist",
                    )
                ],
                approved=False,
            )
        return super()._execute(payload, usage)


def test_orchestrator_targeted_refinement_loop_and_segment_cache(tmp_path: Path) -> None:
    v1 = create_test_video(tmp_path / "a.mp4", duration_sec=2.5, color_bgr=(50, 180, 90))
    v2 = create_test_video(tmp_path / "b.mp4", duration_sec=2.5, color_bgr=(210, 90, 50))
    store = ProjectStore(workspace_root=tmp_path / "ws", db_path=tmp_path / "db.sqlite")
    stages_seen: list[ProjectStage] = []

    orch = MasterOrchestrator(
        offline=True,
        store=store,
        qa_critic=_FailOnceQACritic(),
        on_progress=lambda st, lbl, det: stages_seen.append(st),
    )
    state = orch.run_project(
        media_paths=[v1, v2],
        output_settings=OutputSettings(target_duration_sec=5.0, aspect_ratio="9:16", width=540, height=960, fps=24.0, max_refinements=2),
    )
    assert state.stage == ProjectStage.COMPLETED, state.error_message
    assert ProjectStage.REFINEMENT in stages_seen
    assert len(state.revision_history) == 1
    assert state.revision_history[0].agents_rerun == ["transition_motion_specialist"]
    assert state.render_status is not None
    # On revision 2, all unchanged video segments must hit the cache!
    assert state.render_status.segments_cached >= 2
    assert state.qa_report is not None and state.qa_report.approved is True

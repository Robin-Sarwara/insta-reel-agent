"""Tests bridging all 87 taught skills, Telegram feedback quarantine, and Gemini research pack imports."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from insta_agent.db import Database
from insta_agent.studio.creative_agents import run_creative_intelligence_layer
from insta_agent.studio.knowledge import KnowledgeBase
from insta_agent.studio.media_analysts import probe_media_ffmpeg, run_media_intelligence_layer
from insta_agent.studio.orchestrator import MasterOrchestrator
from insta_agent.studio.project_store import ProjectStore, compute_file_sha256
from insta_agent.studio.providers import HeuristicFallbackProvider
from insta_agent.studio.schemas import AssetRecord, AssetType, OutputSettings, ProjectStage, UserInstructions
from studio_fixtures import create_beat_music_wav, create_test_video


def _mk_asset(aid: str, p: Path, atype: AssetType) -> AssetRecord:
    return AssetRecord(
        asset_id=aid,
        path=str(p),
        filename=p.name,
        asset_type=atype,
        size_bytes=p.stat().st_size,
        sha256=compute_file_sha256(p),
    )


def test_kb_loads_all_87_taught_skills_and_imports_research_pack(tmp_path: Path) -> None:
    # Copy real knowledge_base to tmp_path so research import test never mutates repo files
    kb_copy = tmp_path / "kb"
    shutil.copytree(Path("knowledge_base"), kb_copy)
    kb = KnowledgeBase(kb_root=kb_copy)
    summary = kb.validate_all()
    assert summary["valid"], f"KB validation failed: {summary['errors']}"
    assert summary["seed_skills_count"] == 12
    assert summary["taught_skills_count"] == 87
    assert summary["research_skills_count"] == 13
    assert summary["skills_count"] == 112

    # Create a mock Gemini Deep Research pack with 1 valid skill + 1 invalid file
    pack = tmp_path / "gemini_research"
    (pack / "skills").mkdir(parents=True)
    valid_skill = {
        "id": "match-action-whip-cut",
        "name": "Match Action Whip Cut",
        "category": "transition",
        "version": "1.0.0",
        "source": "sample_seed",  # importer must overwrite to gemini_deep_research
        "description": "Matches motion vector across a fast whip cut.",
        "supported_asset_types": ["video"],
        "required_inputs": [],
        "parameters": {"blur_strength": 0.4},
        "tags": ["match", "action", "whip", "transition"],
    }
    (pack / "skills" / "match-action-whip-cut.json").write_text(json.dumps(valid_skill), encoding="utf-8")
    (pack / "skills" / "broken.json").write_text('{"id": "bad"}', encoding="utf-8")

    imp = kb.import_research_pack(pack)
    assert imp["imported_count"] == 1
    assert imp["skipped_count"] == 1
    assert imp["kb_valid"] is True
    loaded = kb.get_skill("match-action-whip-cut")
    assert loaded is not None and loaded["source"] == "gemini_deep_research"
    assert kb.validate_all()["research_skills_count"] == 14


def test_strategist_picks_taught_skills_and_respects_telegram_worst_blocks(tmp_path: Path) -> None:
    db_path = tmp_path / "agent.db"
    db = Database(db_path)
    # Record 2 "worst" ratings on colour-grading-glow-curves to quarantine it
    p1 = db.record_edit_pattern(
        category_name="cars",
        subject_name="Test 1",
        base_engine="viral_vfx",
        base_style="viral_mashup",
        timeline_pattern="drop_climax",
        hero_skill="colour-grading-glow-curves",
        polish_skill="",
        skills=["colour-grading-glow-curves"],
    )
    p2 = db.record_edit_pattern(
        category_name="cars",
        subject_name="Test 2",
        base_engine="viral_vfx",
        base_style="viral_mashup",
        timeline_pattern="instant_hook",
        hero_skill="colour-grading-glow-curves",
        polish_skill="",
        skills=["colour-grading-glow-curves"],
    )
    db.save_edit_rating(p1, rating="worst", review_text="Too muddy")
    db.save_edit_rating(p2, rating="worst", review_text="Still bad")

    vid = create_test_video(tmp_path / "clip.mp4", duration_sec=3.0)
    store = ProjectStore(workspace_root=tmp_path / "ws", db_path=db_path)
    mr, _ = run_media_intelligence_layer([_mk_asset("v1", vid, AssetType.VIDEO)], provider=HeuristicFallbackProvider(), store=store)

    # Blocked skill must be excluded with clear reason even when requested
    strat_blocked, _ = run_creative_intelligence_layer(
        mr,
        UserInstructions(requested_skills=["colour-grading-glow-curves"]),
        OutputSettings(target_duration_sec=3.0, width=360, height=640),
        provider=HeuristicFallbackProvider(),
        db_path=db_path,
    )
    selected_blocked = {s.skill_id for s in strat_blocked.recipe_plan.selected_skills}
    excluded_blocked = {e.skill_id: e.reason for e in strat_blocked.recipe_plan.excluded_skills}
    assert "colour-grading-glow-curves" not in selected_blocked
    assert "colour-grading-glow-curves" in excluded_blocked
    assert "Worst" in excluded_blocked["colour-grading-glow-curves"]

    # Any non-blocked taught skill (even specialized ones) can be explicitly selected
    strat_ok, _ = run_creative_intelligence_layer(
        mr,
        UserInstructions(requested_skills=["liquid-glass-ui-title", "export-quality-sharpen-mastering"]),
        OutputSettings(target_duration_sec=3.0, width=360, height=640),
        provider=HeuristicFallbackProvider(),
        db_path=db_path,
    )
    selected_ok = {s.skill_id: s.source for s in strat_ok.recipe_plan.selected_skills}
    assert selected_ok.get("liquid-glass-ui-title") == "local_skill_bridge"
    assert selected_ok.get("export-quality-sharpen-mastering") == "local_skill_bridge"


def test_end_to_end_orchestrator_executes_taught_skill_runner(tmp_path: Path) -> None:
    v1 = create_test_video(tmp_path / "demo.mp4", width=480, height=854, fps=24.0, duration_sec=3.0)
    m1 = create_beat_music_wav(tmp_path / "beat.wav", duration_sec=4.0, bpm=120.0)
    store = ProjectStore(workspace_root=tmp_path / "ws", db_path=tmp_path / "studio.db")
    orch = MasterOrchestrator(offline=True, store=store)

    state = orch.run_project(
        media_paths=[v1],
        music_paths=[m1],
        user_instructions=UserInstructions(
            prompt="Cinematic color grade demo",
            requested_skills=["colour-grading-glow-curves"],
            title_text="Taught Skill",
        ),
        output_settings=OutputSettings(
            target_duration_sec=3.0,
            aspect_ratio="9:16",
            width=360,
            height=640,
            fps=24.0,
            max_refinements=1,
        ),
        project_id="test_taught_exec",
    )
    assert state.stage == ProjectStage.COMPLETED, state.error_message
    assert state.timeline is not None
    assert any(p.skill_slug == "colour-grading-glow-curves" for p in state.timeline.taught_skill_passes)
    assert state.render_status is not None
    assert "colour-grading-glow-curves" in state.render_status.taught_skills_applied
    assert any(
        op.operation == "taught_skill:colour-grading-glow-curves" and op.status == "ok"
        for op in state.render_status.operations
    )
    out_mp4 = Path(state.render_status.output_path)
    probe = probe_media_ffmpeg(out_mp4)
    assert probe["width"] == 360 and probe["height"] == 640 and probe["has_audio"] is True
    assert state.qa_report is not None and state.qa_report.approved is True

"""Comprehensive integration tests for the imported ai_video_editing_research_package."""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from insta_agent.studio.creative_agents import run_creative_intelligence_layer
from insta_agent.studio.knowledge import REVIEWED_SKILL_ALIASES, KnowledgeBase
from insta_agent.studio.media_analysts import probe_media_ffmpeg, run_media_intelligence_layer
from insta_agent.studio.orchestrator import MasterOrchestrator
from insta_agent.studio.project_store import ProjectStore, compute_file_sha256
from insta_agent.studio.providers import HeuristicFallbackProvider
from insta_agent.studio.schemas import AssetRecord, AssetRole, AssetType, OutputSettings, ProjectStage, UserInstructions
from studio_fixtures import create_beat_music_wav, create_test_image, create_test_video


def _mk_asset(aid: str, p: Path, atype: AssetType, role: AssetRole = AssetRole.AUTO) -> AssetRecord:
    return AssetRecord(
        asset_id=aid,
        path=str(p),
        filename=p.name,
        asset_type=atype,
        role=role,
        size_bytes=p.stat().st_size,
        sha256=compute_file_sha256(p),
    )


def _create_railing_hazard_image(out_path: Path, width: int = 1080, height: int = 1350) -> Path:
    """Image with dense straight railing lines + bright specular glass area to trigger parallax hazard."""
    img = np.full((height, width, 3), (252, 252, 252), dtype=np.uint8)
    # Dense vertical thin lines mimicking stair/balcony railings
    for x in range(0, width, 16):
        cv2.line(img, (x, 0), (x, height), (20, 20, 25), 2)
    for y in range(0, height, 60):
        cv2.line(img, (0, y), (width, y), (30, 30, 35), 2)
    cv2.imwrite(str(out_path), img, [cv2.IMWRITE_JPEG_QUALITY, 92])
    return out_path


def test_research_package_fully_validated_and_catalogue_non_executable() -> None:
    kb = KnowledgeBase()
    val = kb.validate_all()
    assert val["valid"] is True, val["errors"]
    assert val["research_detailed_skills_12"] == 12
    assert val["executable_research_recipes_count"] == 6
    assert val["descriptive_catalogue_recipes_count"] == 36
    assert val["decision_matrix_rows_count"] == 12
    assert val["research_anti_patterns_count"] == 17
    assert val["research_compatibility_rows_count"] == 8
    assert val["postproduction_workflow_stages_count"] == 14
    assert val["analysis_modules_count"] == 14

    # All 36 descriptive catalogue recipes must remain strictly non-executable
    assert all(rec["executable"] is False for rec in kb.descriptive_catalogue_recipes.values())
    # All 6 executable research recipes resolve cleanly with zero unresolved skills
    unres = val["unresolved_report"]
    assert unres["unresolved_in_executable_recipes"] == []
    # Unmapped matrix IDs are reported & blocked (never silently executed)
    assert unres["blocked_count"] > 0
    is_exec, reason = kb.is_skill_executable("interp_rife_ai")
    assert is_exec is False
    assert "blocked" in reason.lower()
    # Reviewed aliases resolve cleanly
    for raw_id, target in REVIEWED_SKILL_ALIASES.items():
        ok, resolved = kb.is_skill_executable(raw_id)
        assert ok is True and resolved == target


def test_recipe_ranking_and_research_fallbacks_fps_and_parallax_hazard(tmp_path: Path) -> None:
    # 1) 30fps video must disable speed_bezier_ramp and log fallback
    v30 = create_test_video(tmp_path / "v30.mp4", fps=30.0, duration_sec=3.0)
    hazard_img = _create_railing_hazard_image(tmp_path / "hazard.jpg")
    store = ProjectStore(workspace_root=tmp_path / "ws", db_path=tmp_path / "db.sqlite")
    assets = [_mk_asset("v30", v30, AssetType.VIDEO), _mk_asset("ihz", hazard_img, AssetType.IMAGE)]
    mr, _ = run_media_intelligence_layer(assets, provider=HeuristicFallbackProvider(), store=store)

    ihz = next(i for i in mr.image_analyses if i.asset_id == "ihz")
    assert ihz.has_parallax_hazard is True
    assert ihz.recommended_animation != "parallax_2_5d"

    strat, _ = run_creative_intelligence_layer(
        mr,
        UserInstructions(preferred_style="recipe_cinematic_travel_visual_poem", prompt="Cinematic travel visual poem"),
        OutputSettings(target_duration_sec=6.0, aspect_ratio="9:16", width=360, height=640, fps=30.0),
        provider=HeuristicFallbackProvider(),
        db_path=tmp_path / "db.sqlite",
    )
    rp = strat.recipe_plan
    assert rp.executable is True
    assert rp.source == "gemini_deep_research"
    assert rp.inspiration_catalogue_recipe_id is not None
    assert len(rp.candidate_recipes_considered) >= 3
    selected_ids = {s.skill_id for s in rp.selected_skills}
    assert "speed_bezier_ramp" not in selected_ids
    assert any("speed_bezier_ramp" in fb for fb in rp.fallback_substitutions)


def test_4_gate_culling_dedup_and_research_recipes_end_to_end_render(tmp_path: Path) -> None:
    # Duplicate take videos (identical color/structure) + 60fps hero clip + sharp photo + beat music
    v_60 = create_test_video(tmp_path / "hero60.mp4", width=640, height=360, fps=60.0, duration_sec=3.0, color_bgr=(30, 130, 210))
    v_dup = create_test_video(tmp_path / "hero_dup.mp4", width=640, height=360, fps=30.0, duration_sec=2.5, color_bgr=(30, 130, 210))
    v_other = create_test_video(tmp_path / "other.mp4", width=640, height=360, fps=30.0, duration_sec=3.0, color_bgr=(180, 70, 90))
    photo = create_test_image(tmp_path / "sharp.jpg", sharp_subject=True)
    music = create_beat_music_wav(tmp_path / "music.wav", duration_sec=8.0, bpm=120.0)

    # 1) Cinematic Travel Visual Poem (60fps + photo + music)
    store1 = ProjectStore(workspace_root=tmp_path / "ws1", db_path=tmp_path / "t1.db")
    st1 = MasterOrchestrator(offline=True, store=store1).run_project(
        media_paths=[v_60, v_dup, v_other, photo],
        music_paths=[music],
        user_instructions=UserInstructions(
            prompt="Cinematic travel visual poem",
            preferred_style="recipe_cinematic_travel_visual_poem",
            title_text="Visual Poem",
            enable_taught_skills=False,
        ),
        output_settings=OutputSettings(target_duration_sec=7.0, aspect_ratio="9:16", width=360, height=640, fps=24.0, max_refinements=1),
        project_id="res_travel_poem",
    )
    assert st1.stage == ProjectStage.COMPLETED, st1.error_message
    assert st1.timeline is not None
    assert st1.timeline.picture_locked is True
    assert "picture_lock_gate" in st1.timeline.finishing_stage_order
    assert len(st1.edit_decision_log) >= len(st1.timeline.video_clips)
    assert st1.qa_report is not None
    assert st1.qa_report.technical_approved is True
    assert st1.qa_report.creative_approved is True
    assert st1.qa_report.technical_qa_score > 0 and st1.qa_report.creative_qa_score > 0
    probe1 = probe_media_ffmpeg(Path(st1.render_status.output_path))
    assert probe1["width"] == 360 and probe1["height"] == 640 and probe1["has_audio"] is True

    # 2) Documentary Vérité Interview (16:9 speech + music + OTT subtitles)
    v_talk = create_test_video(tmp_path / "talk.mp4", width=640, height=360, fps=30.0, duration_sec=4.0, with_audio=True, speech_audio=True)
    store2 = ProjectStore(workspace_root=tmp_path / "ws2", db_path=tmp_path / "t2.db")
    st2 = MasterOrchestrator(offline=True, store=store2).run_project(
        media_paths=[v_talk],
        music_paths=[music],
        user_instructions=UserInstructions(
            prompt="Documentary interview narrative",
            preferred_style="recipe_documentary_verite_interview",
            title_text="Documentary",
            enable_taught_skills=False,
        ),
        output_settings=OutputSettings(target_duration_sec=4.0, aspect_ratio="16:9", width=640, height=360, fps=24.0, max_refinements=1),
        project_id="res_doc_verite",
    )
    assert st2.stage == ProjectStage.COMPLETED, st2.error_message
    assert st2.qa_report is not None and st2.qa_report.approved is True
    doc_skills = {s.skill_id for s in st2.editing_recipe.selected_skills}
    assert "typo_ott_subtitles" in doc_skills
    assert "word_by_word_captions" not in doc_skills

    # 3) Luxury Brand Craftsmanship (editorial restraint logged as first-class decision)
    store3 = ProjectStore(workspace_root=tmp_path / "ws3", db_path=tmp_path / "t3.db")
    st3 = MasterOrchestrator(offline=True, store=store3).run_project(
        media_paths=[v_other, photo],
        music_paths=[music],
        user_instructions=UserInstructions(
            prompt="Luxury brand craftsmanship showcase",
            preferred_style="recipe_luxury_brand_craftsmanship",
            title_text="Craft",
            enable_taught_skills=False,
        ),
        output_settings=OutputSettings(target_duration_sec=5.5, aspect_ratio="9:16", width=360, height=640, fps=24.0, max_refinements=1),
        project_id="res_luxury_craft",
    )
    assert st3.stage == ProjectStage.COMPLETED, st3.error_message
    lux_skills = {s.skill_id for s in st3.editing_recipe.selected_skills}
    assert "editorial_restraint_hold" in lux_skills
    assert st3.qa_report is not None and st3.qa_report.approved is True
    assert all(t.technique == "cut" for t in st3.timeline.transitions)

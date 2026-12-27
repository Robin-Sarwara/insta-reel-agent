"""Tests for self-improving edit rating, written review distillation, and closed-loop Smart Vision learning."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from insta_agent.config import Settings
from insta_agent.db import Database
from insta_agent.editing_skills.feedback_learner import process_edit_feedback
from insta_agent.editing_skills.planner import plan_edit_with_gemini
from insta_agent.editing_skills.registry import SkillRegistry
from insta_agent.editing_skills.smart_vision import MediaVisionProfile, route_smart_vision_edit
from insta_agent.editing_skills.vector_index import LocalVectorIndex, edit_recipes_from_db_rows
from insta_agent.upload_reel import ReelCaptionAnalyzerAgent


def test_db_feedback_migration_rating_quarantine_and_recipes(tmp_path: Path) -> None:
    db = Database(tmp_path / "machines.db")
    p1 = db.record_edit_pattern(
        category_name="Cars",
        subject_name="Bugatti Chiron",
        base_engine="viral_vfx",
        base_style="split_panel_velocity",
        timeline_pattern="drop_climax",
        hero_skill="audio-event-curve-reactive",
        polish_skill="motion-blur-polish",
        skills=["audio-event-curve-reactive", "motion-blur-polish", "final-polish-qc-pass"],
    )
    p2 = db.record_edit_pattern(
        category_name="Cars",
        subject_name="McLaren 750S",
        base_engine="viral_vfx",
        base_style="split_panel_velocity",
        timeline_pattern="double_peak",
        hero_skill="impact-shake-trend-rhythm",
        polish_skill="motion-blur-polish",
        skills=["impact-shake-trend-rhythm", "motion-blur-polish", "final-polish-qc-pass"],
    )
    p3 = db.record_edit_pattern(
        category_name="Cars",
        subject_name="Porsche 911 GT3",
        base_engine="viral_vfx",
        base_style="soft_cinema_slowmo",
        timeline_pattern="slow_burn",
        hero_skill="light-simulation-halation-leaks",
        polish_skill="music-remix-natural-ending",
    )

    s = Settings(data_dir=tmp_path, gemini_api_key="")
    r1 = process_edit_feedback(
        s, db, pattern_id=p1, rating="worst", review_text="motion blur made the car fuzzy", mock=True, notify_telegram=False
    )
    assert r1["status"] == "RECORDED" and r1["blocked"] is True
    assert r1["performance_score"] == 0.05

    process_edit_feedback(s, db, pattern_id=p2, rating="worst", mock=True, notify_telegram=False)
    process_edit_feedback(s, db, pattern_id=p3, rating="excellent", review_text="buttery clean!", mock=True, notify_telegram=False)

    prof = db.get_feedback_profile()
    assert "split_panel_velocity|drop_climax|audio-event-curve-reactive|motion-blur-polish" in prof["blocked_signatures"]  # type: ignore[operator]
    # motion-blur-polish & split_panel_velocity got 2 worst and 0 positive -> quarantined!
    assert "motion-blur-polish" in prof["quarantined_skills"]  # type: ignore[operator]
    assert "split_panel_velocity" in prof["quarantined_styles"]  # type: ignore[operator]
    assert len(prof["taste_lessons"]) >= 3  # type: ignore[arg-type]

    # Excellent recipe promoted into learned_edit_recipes and ranks #1 in LocalVectorIndex
    learned = db.get_learned_edit_recipes()
    assert any(x["recipe_id"] == f"learned_{p3}" and x["performance_score"] == 1.85 for x in learned)
    v_idx = LocalVectorIndex(s, mock=True, cache_dir=tmp_path, extra_recipes=edit_recipes_from_db_rows(learned))
    hits = v_idx.search_recipes("Porsche 911 GT3 soft cinema slowmo buttery clean", media_mode="photos", subject_type="car", top_k=3)
    assert hits[0][0].recipe_id == f"learned_{p3}"


def test_smart_vision_permanently_blocks_worst_and_cools_down_average(tmp_path: Path) -> None:
    s = Settings(data_dir=tmp_path, gemini_api_key="")
    db = Database(tmp_path / "machines.db")
    fake_img = tmp_path / "car.png"
    fake_img.write_bytes(b"IMG")

    profile = MediaVisionProfile(
        media_mode="photos",
        subject_type="car",
        energy_level="hype_aggressive",
        lighting_mood="dark_neon",
        has_speech=False,
        clean_cutout_subject=True,
        visual_summary="Dark studio supercar shots.",
        vibe_search_query="dark moody studio supercar phonk drop bass",
    )
    with patch("insta_agent.editing_skills.smart_vision.analyze_media_with_vision", return_value=profile):
        first = route_smart_vision_edit(s, image_paths=[fake_img], category_name="Cars", subject_name="Bugatti Chiron", mock=True)
        pid_first = db.record_edit_pattern(
            category_name="Cars",
            subject_name="Bugatti Chiron",
            base_engine=first.base_engine,
            base_style=first.base_style,
            timeline_pattern=first.timeline_pattern,
            hero_skill=first.hero_skill,
            polish_skill=first.polish_skill,
        )
        process_edit_feedback(s, db, pattern_id=pid_first, rating="worst", mock=True, notify_telegram=False)

        second = route_smart_vision_edit(
            s,
            image_paths=[fake_img],
            category_name="Cars",
            subject_name="Bugatti Chiron",
            feedback_profile=db.get_feedback_profile(),  # type: ignore[arg-type]
            learned_recipes=db.get_learned_edit_recipes(),
            mock=True,
        )
        assert second.pattern_signature != first.pattern_signature

        # Mark second combo as average -> also avoided in rare_signatures
        pid_second = db.record_edit_pattern(
            category_name="Cars",
            subject_name="Bugatti Chiron",
            base_engine=second.base_engine,
            base_style=second.base_style,
            timeline_pattern=second.timeline_pattern,
            hero_skill=second.hero_skill,
            polish_skill=second.polish_skill,
        )
        process_edit_feedback(s, db, pattern_id=pid_second, rating="average", mock=True, notify_telegram=False)
        fb = db.get_feedback_profile()
        assert second.pattern_signature in fb["rare_signatures"]  # type: ignore[operator]

        for _ in range(8):
            nxt = route_smart_vision_edit(
                s,
                image_paths=[fake_img],
                category_name="Cars",
                subject_name="Bugatti Chiron",
                feedback_profile=fb,  # type: ignore[arg-type]
                learned_recipes=db.get_learned_edit_recipes(),
                mock=True,
            )
            assert nxt.pattern_signature != first.pattern_signature
            assert nxt.pattern_signature != second.pattern_signature


def test_planner_injects_user_taste_rules_into_gemini_prompt(tmp_path: Path) -> None:
    s = Settings(data_dir=tmp_path, gemini_api_key="fake-key")
    reg = SkillRegistry()
    captured_prompt = ""

    class _FakeResp:
        text = '{"goal":"ok","target_duration_sec":10,"target_resolution":"1080x1920","target_fps":30,"steps":[{"skill_slug":"final-polish-qc-pass","reason":"qc","params_json":"{}"}]}'
        usage_metadata = None

    class _FakeModels:
        def generate_content(self, **kw):
            nonlocal captured_prompt
            captured_prompt = str(kw.get("contents") or "")
            return _FakeResp()

    class _FakeClient:
        def __init__(self, **_kw) -> None:
            self.models = _FakeModels()

    with patch("insta_agent.editing_skills.planner.genai.Client", _FakeClient):
        plan_edit_with_gemini(
            s,
            reg,
            user_prompt="luxury car edit",
            video_meta={"media_mode": "photos"},
            requested_slugs=["final-polish-qc-pass"],
            user_taste_rules=["AVOID motion-blur-polish on luxury cars; keep paint crisp."],
            mock=False,
        )
    assert "Owner's STRICT Taste Rules" in captured_prompt
    assert "AVOID motion-blur-polish on luxury cars" in captured_prompt


def test_apex_editss_bugatti_caption_uses_supercar_tags_not_quotes() -> None:
    meta = ReelCaptionAnalyzerAgent._fallback_metadata(
        Settings(),
        user_note="Cars Bugatti Chiron CHIRON",
        variant=0,
    )
    assert meta.detected_language == "en"
    assert "relatable" not in meta.hashtags
    assert "peace" not in meta.hashtags
    assert "deepquotes" not in meta.hashtags
    assert "supercars" in meta.hashtags or "caredits" in meta.hashtags

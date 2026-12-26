"""Unit tests for Smart Vision Auto-Router and Local Vector Skill & Recipe Index."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from insta_agent.config import Settings
from insta_agent.editing_skills.smart_vision import MediaVisionProfile, route_smart_vision_edit
from insta_agent.editing_skills.vector_index import (
    EditRecipe,
    LocalVectorIndex,
    get_skill_slot_rule,
)


def test_local_vector_index_builds_and_persists_custom_recipe(tmp_path: Path) -> None:
    s = Settings(data_dir=tmp_path, gemini_api_key="")
    idx = LocalVectorIndex(s, mock=True, cache_dir=tmp_path)
    assert len(idx.skills) == 87
    assert len(idx.recipes) >= 8

    # Semantic search returns video recipe for bike real cuts
    recs = idx.search_recipes("aggressive superbike wheelie moving video bass drop", media_mode="videos", subject_type="bike", top_k=3)
    assert recs
    assert recs[0][0].base_engine == "video_crazy_edit"

    # Never surfaces specialized/destructive skills into hero_vfx or polish_grade slots
    skills = idx.search_skills("car edit bass drop monster voice blur scriptwriting", allowed_slots=("hero_vfx", "polish_grade"), top_k=10)
    returned_slugs = {sp.slug for sp, _slot, _sc in skills}
    assert "monster-demon-voice-chain" not in returned_slugs
    assert "privacy-face-blur-tracking" not in returned_slugs
    assert "scriptwriting-readability-system" not in returned_slugs

    # Custom winning recipe persists across reloads
    custom = EditRecipe(
        recipe_id="win_night_gtr_01",
        title="Winning Night GTR Cutout Drop",
        description="midnight rain nissan gtr neon dark phonk winner high saves",
        media_mode="photos",
        subject_types=("car",),
        energy_level="hype_aggressive",
        base_engine="viral_vfx",
        base_style="viral_mashup",
        grade_mode="black_gold",
        flutter_intensity="high",
        preferred_hero_skills=("freeze-step-outline-reveal",),
        preferred_polish_skills=("colour-grading-glow-curves",),
        performance_score=1.8,
    )
    idx.record_winning_recipe(custom)
    idx2 = LocalVectorIndex(s, mock=True, cache_dir=tmp_path)
    hits = idx2.search_recipes("midnight rain nissan gtr neon dark phonk", media_mode="photos", subject_type="car", top_k=2)
    assert hits[0][0].recipe_id == "win_night_gtr_01"


def test_smart_vision_routing_conflict_free_slots_and_cutout_guard(tmp_path: Path) -> None:
    s = Settings(data_dir=tmp_path, gemini_api_key="")
    fake_img = tmp_path / "car.png"
    fake_img.write_bytes(b"IMG")
    fake_vid = tmp_path / "bike.mp4"
    fake_vid.write_bytes(b"VID")

    # 1. Real Bike video -> video_crazy_edit + clean_cutout_subject=False skips rembg cutout skills
    bad_cutout_profile = MediaVisionProfile(
        media_mode="videos",
        subject_type="bike",
        energy_level="hype_aggressive",
        lighting_mood="dark_neon",
        has_speech=False,
        clean_cutout_subject=False,
        visual_summary="Fast moving shaky bike POV clips.",
        vibe_search_query="aggressive superbike real moving video bass drop shake",
    )
    with patch("insta_agent.editing_skills.smart_vision.analyze_media_with_vision", return_value=bad_cutout_profile):
        dec_vid = route_smart_vision_edit(
            s,
            video_paths=[fake_vid],
            category_name="Bikes",
            subject_name="Kawasaki Ninja H2R",
            mock=True,
        )
    assert dec_vid.base_engine == "video_crazy_edit"
    slots_vid = [get_skill_slot_rule(st.skill_slug).slot for st in dec_vid.skill_plan.steps]
    assert slots_vid[-1] == "qc"
    assert slots_vid.count("hero_vfx") <= 1
    assert slots_vid.count("polish_grade") <= 1
    assert get_skill_slot_rule(dec_vid.hero_skill).requires_clean_cutout is False

    # 2. Car photos with clean cutout -> viral_vfx + rotates away from recent hero skill & base style
    clean_car_profile = MediaVisionProfile(
        media_mode="photos",
        subject_type="car",
        energy_level="hype_aggressive",
        lighting_mood="studio_high_contrast",
        has_speech=False,
        clean_cutout_subject=True,
        visual_summary="Crisp studio supercar angles.",
        vibe_search_query="dark moody studio supercar phonk drop black gold cutout",
    )
    with patch("insta_agent.editing_skills.smart_vision.analyze_media_with_vision", return_value=clean_car_profile):
        dec1 = route_smart_vision_edit(s, image_paths=[fake_img], category_name="Cars", subject_name="Ferrari SF90", mock=True)
        dec2 = route_smart_vision_edit(
            s,
            image_paths=[fake_img],
            category_name="Cars",
            subject_name="Ferrari SF90",
            recent_styles=[f"{dec1.base_style}+{dec1.hero_skill}"],
            mock=True,
        )
    assert dec1.base_engine == "viral_vfx"
    assert dec2.base_style != dec1.base_style or dec2.hero_skill != dec1.hero_skill
    assert dec2.hero_skill != dec1.hero_skill
    assert dec2.skill_plan.steps[-1].skill_slug == "final-polish-qc-pass"

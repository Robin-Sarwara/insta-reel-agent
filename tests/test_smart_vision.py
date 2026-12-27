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


def test_rotate_frame_cw_and_confidence_guard(tmp_path: Path) -> None:
    import cv2
    import numpy as np
    from insta_agent.video_crazy_edit import _rotate_frame_cw, detect_baked_rotation_degrees

    img = np.zeros((10, 20, 3), dtype=np.uint8)
    img[0, 0] = (0, 0, 255)  # top-left red marker

    assert _rotate_frame_cw(img, 0).shape == (10, 20, 3)
    r90 = _rotate_frame_cw(img, 90)
    assert r90.shape == (20, 10, 3) and tuple(r90[0, -1]) == (0, 0, 255)
    r180 = _rotate_frame_cw(img, 180)
    assert r180.shape == (10, 20, 3) and tuple(r180[-1, -1]) == (0, 0, 255)
    r270 = _rotate_frame_cw(img, 270)
    assert r270.shape == (20, 10, 3) and tuple(r270[-1, 0]) == (0, 0, 255)

    # Low confidence must return 0 (never rotate upright clips)
    vp = tmp_path / "bright.mp4"
    writer = cv2.VideoWriter(str(vp), cv2.VideoWriter_fourcc(*"mp4v"), 10.0, (64, 64))
    for _ in range(12):
        writer.write(np.full((64, 64, 3), 140, dtype=np.uint8))
    writer.release()

    s_live = Settings(gemini_api_key="fake-key", data_dir=tmp_path)

    class _FakeResp:
        def __init__(self, text: str) -> None:
            self.text = text

    class _FakeModels:
        def __init__(self, payload: str) -> None:
            self._payload = payload

        def generate_content(self, **_kw):
            return _FakeResp(self._payload)

    class _FakeClient:
        def __init__(self, payload: str) -> None:
            self.models = _FakeModels(payload)

    with patch("google.genai.Client", return_value=_FakeClient('{"rotation_cw_needed": "90", "confidence": 0.70, "reason": "unsure"}')):
        deg_low, _c, _r = detect_baked_rotation_degrees(s_live, vp, mock=False)
        assert deg_low == 0

    with patch("google.genai.Client", return_value=_FakeClient('{"rotation_cw_needed": "90", "confidence": 0.94, "reason": "sideways"}')):
        deg_hi, _c2, _r2 = detect_baked_rotation_degrees(s_live, vp, mock=False)
        assert deg_hi == 90


def test_final_polish_qc_pass_bitrate_cap_stays_compact(tmp_path: Path) -> None:
    import subprocess
    from insta_agent.config import resolve_ffmpeg_exe
    from insta_agent.editing_skills.planner import EditingSkillPlan
    from insta_agent.editing_skills.skills_impl import run_final_polish_qc_pass

    s = Settings(data_dir=tmp_path)
    ff = resolve_ffmpeg_exe(s)
    src = tmp_path / "noisy.mp4"
    out = tmp_path / "polished.mp4"
    # High-entropy noise clip to stress bitrate cap
    subprocess.run(
        [
            ff, "-y", "-loglevel", "error",
            "-f", "lavfi", "-i", "testsrc2=size=1080x1920:rate=30:duration=4",
            "-f", "lavfi", "-i", "sine=frequency=220:duration=4",
            "-vf", "noise=alls=35:allf=t",
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "16",
            "-c:a", "aac", "-shortest", str(src),
        ],
        check=True,
    )
    meta = run_final_polish_qc_pass(
        settings=s,
        ffmpeg_exe=ff,
        input_video=src,
        output_video=out,
        work_dir=tmp_path / "_w",
        plan=EditingSkillPlan(goal="cap test", target_duration_sec=4.0),
        params={},
        output_dir=tmp_path / "_out",
    )
    assert out.exists()
    assert meta["size_mb"] < 25.0


def test_smart_vision_rotates_timeline_patterns_and_never_repeats_signatures(tmp_path: Path) -> None:
    s = Settings(data_dir=tmp_path, gemini_api_key="")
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
    seen_sigs: set[str] = set()
    recent_pats: list[dict] = []
    buildups: set[float] = set()
    with patch("insta_agent.editing_skills.smart_vision.analyze_media_with_vision", return_value=profile):
        for _ in range(6):
            dec = route_smart_vision_edit(
                s,
                image_paths=[fake_img],
                category_name="Cars",
                subject_name="Porsche 911 GT3",
                recent_patterns=recent_pats,
                mock=True,
            )
            assert dec.pattern_signature not in seen_sigs, f"Repeated pattern: {dec.pattern_signature}"
            seen_sigs.add(dec.pattern_signature)
            buildups.add(dec.buildup_sec)
            if recent_pats:
                assert dec.timeline_pattern != recent_pats[0]["timeline_pattern"]
            recent_pats.insert(
                0,
                {
                    "pattern_signature": dec.pattern_signature,
                    "timeline_pattern": dec.timeline_pattern,
                    "hero_skill": dec.hero_skill,
                    "polish_skill": dec.polish_skill,
                },
            )
    assert len(seen_sigs) == 6
    assert len(buildups) >= 3

"""Phase 8: All 10 required end-to-end integration scenarios for the Multi-Agent Studio."""

from __future__ import annotations

from pathlib import Path

from insta_agent.studio.media_analysts import probe_media_ffmpeg
from insta_agent.studio.orchestrator import MasterOrchestrator
from insta_agent.studio.project_store import ProjectStore
from insta_agent.studio.schemas import OutputSettings, ProjectStage, UserInstructions
from studio_fixtures import (
    create_beat_music_wav,
    create_corrupted_audio,
    create_test_image,
    create_test_video,
)


def _run_and_assert(
    tmp_path: Path,
    name: str,
    *,
    media: list[Path],
    music: list[Path] | None = None,
    instructions: UserInstructions | None = None,
    target_duration: float = 5.0,
) -> dict:
    store = ProjectStore(workspace_root=tmp_path / f"ws_{name}", db_path=tmp_path / f"{name}.db")
    orch = MasterOrchestrator(offline=True, store=store)
    state = orch.run_project(
        media_paths=media,
        music_paths=music,
        user_instructions=instructions or UserInstructions(title_text=name.replace("_", " ").title()),
        output_settings=OutputSettings(
            target_duration_sec=target_duration,
            aspect_ratio="9:16",
            width=360,
            height=640,
            fps=24.0,
            max_refinements=1,
        ),
        project_id=f"test_{name}",
    )
    assert state.stage == ProjectStage.COMPLETED, f"[{name}] failed: {state.error_message}"
    assert state.media_intelligence_report is not None
    assert state.creative_strategy is not None
    assert state.editing_recipe is not None
    assert state.storyboard is not None and len(state.storyboard.scenes) >= 1
    assert state.timeline is not None and state.timeline.validation_passed is True
    assert state.render_status is not None and state.render_status.success is True
    assert state.qa_report is not None

    out_mp4 = Path(state.render_status.output_path)
    assert out_mp4.exists() and out_mp4.stat().st_size > 5_000
    probe = probe_media_ffmpeg(out_mp4)
    assert probe["width"] == 360 and probe["height"] == 640
    assert probe["has_audio"] is True
    assert probe["duration_sec"] >= 1.5
    return {"state": state, "probe": probe}


def test_scenario_01_single_video(tmp_path: Path) -> None:
    v1 = create_test_video(tmp_path / "s1.mp4", duration_sec=3.0)
    res = _run_and_assert(tmp_path, "s01_single_video", media=[v1], target_duration=3.0)
    assert res["state"].media_intelligence_report.media_profile == "video_only"


def test_scenario_02_multiple_videos(tmp_path: Path) -> None:
    v1 = create_test_video(tmp_path / "s2a.mp4", duration_sec=2.5, color_bgr=(40, 140, 210))
    v2 = create_test_video(tmp_path / "s2b.mp4", duration_sec=2.5, color_bgr=(60, 190, 90))
    v3 = create_test_video(tmp_path / "s2c.mp4", duration_sec=2.5, color_bgr=(200, 70, 110))
    res = _run_and_assert(tmp_path, "s02_multi_video", media=[v1, v2, v3], target_duration=6.0)
    assert len(res["state"].storyboard.scenes) >= 2


def test_scenario_03_images_only(tmp_path: Path) -> None:
    i1 = create_test_image(tmp_path / "s3a.jpg", accent_bgr=(220, 140, 40))
    i2 = create_test_image(tmp_path / "s3b.jpg", accent_bgr=(80, 200, 130))
    res = _run_and_assert(tmp_path, "s03_images_only", media=[i1, i2], target_duration=5.0)
    assert res["state"].creative_strategy.direction.editing_style == "photo_story_montage"


def test_scenario_04_video_plus_images(tmp_path: Path) -> None:
    v1 = create_test_video(tmp_path / "s4v.mp4", duration_sec=2.5)
    i1 = create_test_image(tmp_path / "s4i.jpg")
    res = _run_and_assert(tmp_path, "s04_video_plus_images", media=[v1, i1], target_duration=5.0)
    assert res["state"].media_intelligence_report.media_profile == "mixed_media"


def test_scenario_05_video_images_music(tmp_path: Path) -> None:
    v1 = create_test_video(tmp_path / "s5v.mp4", duration_sec=2.5)
    i1 = create_test_image(tmp_path / "s5i.jpg")
    m1 = create_beat_music_wav(tmp_path / "s5m.wav", duration_sec=7.0, bpm=124.0)
    res = _run_and_assert(tmp_path, "s05_video_images_music", media=[v1, i1], music=[m1], target_duration=5.5)
    assert res["state"].media_intelligence_report.has_music is True
    assert any(ac.track_role == "music" for ac in res["state"].timeline.audio_clips)


def test_scenario_06_spoken_dialogue_with_ducking(tmp_path: Path) -> None:
    v_talk = create_test_video(tmp_path / "s6talk.mp4", duration_sec=4.0, with_audio=True, speech_audio=True)
    m1 = create_beat_music_wav(tmp_path / "s6bg.wav", duration_sec=6.0, bpm=118.0)
    res = _run_and_assert(tmp_path, "s06_spoken_dialogue", media=[v_talk], music=[m1], target_duration=4.0)
    assert res["state"].media_intelligence_report.has_speech is True
    assert res["state"].creative_strategy.direction.editing_style == "talking_head_dialogue"
    assert len(res["state"].specialist_plans.audio_plan.ducking_regions) >= 1


def test_scenario_07_mixed_resolutions_and_fps(tmp_path: Path) -> None:
    v_hd = create_test_video(tmp_path / "s7_hd.mp4", width=1280, height=720, fps=30.0, duration_sec=2.0)
    v_vert = create_test_video(tmp_path / "s7_vert.mp4", width=480, height=854, fps=24.0, duration_sec=2.0)
    v_sd = create_test_video(tmp_path / "s7_sd.mp4", width=640, height=480, fps=60.0, duration_sec=2.0)
    res = _run_and_assert(tmp_path, "s07_mixed_res_fps", media=[v_hd, v_vert, v_sd], target_duration=5.5)
    assert res["probe"]["width"] == 360 and res["probe"]["height"] == 640


def test_scenario_08_poor_visual_quality(tmp_path: Path) -> None:
    v_dark = create_test_video(tmp_path / "s8_dark.mp4", duration_sec=2.5, dark=True, blurry=True)
    i_blur = create_test_image(tmp_path / "s8_blur.jpg", dark=True, blurry=True)
    res = _run_and_assert(
        tmp_path,
        "s08_poor_quality",
        media=[v_dark, i_blur],
        instructions=UserInstructions(preferred_style="fast_social_reel"),
        target_duration=4.5,
    )
    skills = {s.skill_id for s in res["state"].editing_recipe.selected_skills}
    assert "exposure_correction" in skills
    assert "speed_ramp" not in skills


def test_scenario_09_missing_or_corrupted_audio(tmp_path: Path) -> None:
    v_silent = create_test_video(tmp_path / "s9_silent.mp4", duration_sec=2.5, with_audio=False)
    bad_audio = create_corrupted_audio(tmp_path / "s9_corrupt.mp3")
    res = _run_and_assert(tmp_path, "s09_corrupted_audio", media=[v_silent], music=[bad_audio], target_duration=2.5)
    assert len(res["state"].media_intelligence_report.corrupted_asset_ids) == 1
    assert res["probe"]["has_audio"] is True  # silent fallback AAC track keeps MP4 playable


def test_scenario_10_many_clips(tmp_path: Path) -> None:
    clips: list[Path] = []
    for idx in range(6):
        clips.append(create_test_video(tmp_path / f"s10_v{idx}.mp4", width=320, height=240, duration_sec=1.5, color_bgr=(30 * idx, 100, 220 - 25 * idx)))
    for idx in range(6):
        clips.append(create_test_image(tmp_path / f"s10_i{idx}.jpg", width=480, height=640, accent_bgr=(50 + 30 * idx, 150, 80)))
    res = _run_and_assert(tmp_path, "s10_many_clips", media=clips, target_duration=9.0)
    assert len(res["state"].assets) == 12
    assert len(res["state"].storyboard.scenes) >= 4

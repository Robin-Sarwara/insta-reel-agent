"""Phases 3 & 4 tests: parallel Media Intelligence + Creative Intelligence & KB strategy."""

from __future__ import annotations

from pathlib import Path

from insta_agent.studio.creative_agents import run_creative_intelligence_layer
from insta_agent.studio.media_analysts import run_media_intelligence_layer
from insta_agent.studio.project_store import ProjectStore, compute_file_sha256
from insta_agent.studio.providers import HeuristicFallbackProvider
from insta_agent.studio.schemas import AssetRecord, AssetRole, AssetType, OutputSettings, UserInstructions

from studio_fixtures import (
    create_beat_music_wav,
    create_corrupted_audio,
    create_speech_like_wav,
    create_test_image,
    create_test_video,
)


def _asset(asset_id: str, p: Path, atype: AssetType, role: AssetRole = AssetRole.AUTO) -> AssetRecord:
    return AssetRecord(
        asset_id=asset_id,
        path=str(p),
        filename=p.name,
        asset_type=atype,
        role=role,
        size_bytes=p.stat().st_size,
        sha256=compute_file_sha256(p),
    )


def test_layer1_parallel_media_analysis_real_signals_and_corruption(tmp_path: Path) -> None:
    vid = create_test_video(tmp_path / "good.mp4", duration_sec=3.0, scene_cut=True)
    dark_vid = create_test_video(tmp_path / "dark.mp4", duration_sec=2.0, dark=True, blurry=True)
    img_good = create_test_image(tmp_path / "sharp.jpg", sharp_subject=True)
    img_blur = create_test_image(tmp_path / "blur.jpg", dark=True, blurry=True)
    music = create_beat_music_wav(tmp_path / "beats.wav", duration_sec=6.0, bpm=120.0)
    bad_aud = create_corrupted_audio(tmp_path / "bad.mp3")

    store = ProjectStore(workspace_root=tmp_path / "ws", db_path=tmp_path / "studio.db")
    assets = [
        _asset("vid_1", vid, AssetType.VIDEO),
        _asset("vid_dark", dark_vid, AssetType.VIDEO),
        _asset("img_1", img_good, AssetType.IMAGE),
        _asset("img_blur", img_blur, AssetType.IMAGE),
        _asset("aud_music", music, AssetType.AUDIO, AssetRole.MUSIC),
        _asset("aud_bad", bad_aud, AssetType.AUDIO, AssetRole.MUSIC),
    ]

    report, runs = run_media_intelligence_layer(assets, provider=HeuristicFallbackProvider(), store=store)
    assert len(runs) == 4  # Technical + Video + Image + Audio
    assert "aud_bad" in report.corrupted_asset_ids
    assert "vid_1" in report.valid_video_ids
    assert "img_1" in report.valid_image_ids
    assert report.primary_music_asset_id == "aud_music"

    v_good = next(v for v in report.video_analyses if v.asset_id == "vid_1")
    v_bad = next(v for v in report.video_analyses if v.asset_id == "vid_dark")
    assert v_good.visual_quality_score > v_bad.visual_quality_score
    assert v_bad.is_poor_quality is True
    assert len(v_good.scene_changes) >= 1

    i_good = next(i for i in report.image_analyses if i.asset_id == "img_1")
    i_bad = next(i for i in report.image_analyses if i.asset_id == "img_blur")
    assert i_good.recommended_animation in {"parallax_2_5d", "ken_burns", "cinematic_zoom", "pan"}
    assert i_bad.recommended_animation == "static"

    a_music = next(a for a in report.audio_analyses if a.asset_id == "aud_music")
    assert a_music.estimated_bpm is not None
    assert 105.0 <= a_music.estimated_bpm <= 135.0
    assert a_music.beats_confidence >= 0.45

    # Re-run to verify cache hits cleanly
    report2, _ = run_media_intelligence_layer(assets, provider=HeuristicFallbackProvider(), store=store)
    assert report2.primary_music_asset_id == "aud_music"


def test_layer2_creative_strategy_speech_ducking_and_poor_quality_rules(tmp_path: Path) -> None:
    vid = create_test_video(tmp_path / "talk.mp4", duration_sec=4.0, with_audio=True, speech_audio=True)
    music = create_beat_music_wav(tmp_path / "bg.wav", duration_sec=6.0, bpm=120.0)
    store = ProjectStore(workspace_root=tmp_path / "ws", db_path=tmp_path / "studio.db")
    assets = [
        _asset("v_talk", vid, AssetType.VIDEO),
        _asset("a_bg", music, AssetType.AUDIO, AssetRole.MUSIC),
    ]
    report, _ = run_media_intelligence_layer(assets, provider=HeuristicFallbackProvider(), store=store)
    assert report.has_speech is True

    strategy, runs = run_creative_intelligence_layer(
        report,
        UserInstructions(prompt="Explain the story clearly"),
        OutputSettings(target_duration_sec=8.0, aspect_ratio="9:16", width=540, height=960),
        provider=HeuristicFallbackProvider(),
    )
    assert len(runs) == 3
    assert strategy.direction.editing_style == "talking_head_dialogue"
    selected_ids = {s.skill_id for s in strategy.recipe_plan.selected_skills}
    assert "audio_ducking" in selected_ids
    assert "exposure_correction" in selected_ids
    assert "cinematic_color_grade" in selected_ids

    # Poor quality footage should exclude speed_ramp and whip_pan_transition
    dark_vid = create_test_video(tmp_path / "poor.mp4", duration_sec=3.0, dark=True, blurry=True)
    poor_report, _ = run_media_intelligence_layer(
        [_asset("v_poor", dark_vid, AssetType.VIDEO)],
        provider=HeuristicFallbackProvider(),
        store=store,
    )
    poor_strat, _ = run_creative_intelligence_layer(
        poor_report,
        UserInstructions(preferred_style="fast_social_reel"),
        OutputSettings(target_duration_sec=6.0, aspect_ratio="9:16", width=540, height=960),
        provider=HeuristicFallbackProvider(),
    )
    poor_selected = {s.skill_id for s in poor_strat.recipe_plan.selected_skills}
    assert "speed_ramp" not in poor_selected
    assert "whip_pan_transition" not in poor_selected
    assert "exposure_correction" in poor_selected

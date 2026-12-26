"""Unit tests for Comic Story Engine real audio-subtitle sync & scene snapping."""

from __future__ import annotations

from pathlib import Path

from insta_agent.comic_story import (
    StoryPhraseCue,
    _normalize_hinglish_for_mms,
    snap_timeline_to_spoken_scenes,
)


def test_snap_timeline_to_spoken_scenes_fixes_drifted_json_cuts() -> None:
    timeline = [
        {"scene_number": 1, "start_sec": 0.0, "end_sec": 21.5, "duration_sec": 21.5},
        {"scene_number": 2, "start_sec": 21.5, "end_sec": 34.7, "duration_sec": 13.2},
        {"scene_number": 3, "start_sec": 34.7, "end_sec": 52.5, "duration_sec": 17.8},
    ]
    # Suppose real narrator actually enters Scene 2 at 19.8s and Scene 3 at 37.2s
    phrases = [
        StoryPhraseCue(scene_number=1, start_sec=0.0, end_sec=6.0, text="Neo-Veridia mein raat ke"),
        StoryPhraseCue(scene_number=2, start_sec=19.8, end_sec=24.0, text="Woh radio ek band frequency"),
        StoryPhraseCue(scene_number=3, start_sec=37.2, end_sec=41.5, text="Darwaza mat kholna"),
    ]
    snapped = snap_timeline_to_spoken_scenes(timeline, phrases, total_dur=55.0)
    assert snapped[0]["start_sec"] == 0.0
    assert snapped[1]["start_sec"] == 19.8
    assert snapped[0]["end_sec"] == 19.8
    assert snapped[2]["start_sec"] == 37.2
    assert snapped[1]["end_sec"] == 37.2
    assert snapped[2]["end_sec"] == 55.0


def test_normalize_hinglish_for_mms_strips_em_dash_and_quotes() -> None:
    assert _normalize_hinglish_for_mms('"Kael, 2:15—mat kholna!"') == "Kael, 2:15 mat kholna!"


def test_expand_long_scenes_with_subcuts_splits_long_scenes_without_duplicating_sfx() -> None:
    from insta_agent.comic_story import expand_long_scenes_with_subcuts

    timeline = [
        {
            "scene_number": 1,
            "image_file": "01_scene_dead_radio_9x16.png",
            "start_sec": 0.0,
            "end_sec": 21.5,
            "duration_sec": 21.5,
            "camera_motion": {"type": "slow_zoom_in", "scale_start": 1.0, "scale_end": 1.12},
            "sfx_cues": [
                {"time_sec": 0.2, "sfx": "rain", "volume_db": -18},
                {"time_sec": 16.5, "sfx": "click", "volume_db": -6},
            ],
        },
        {
            "scene_number": 2,
            "image_file": "09_scene_part_2_soon_endcard_9x16.png",
            "start_sec": 21.5,
            "end_sec": 31.0,
            "duration_sec": 9.5,
            "camera_motion": {"type": "subtle_pulse_zoom", "scale_start": 1.0, "scale_end": 1.06},
            "sfx_cues": [{"time_sec": 21.6, "sfx": "boom", "volume_db": -3}],
        },
    ]
    expanded = expand_long_scenes_with_subcuts(timeline, max_scene_sec=6.8)
    s1_shots = [s for s in expanded if s["scene_number"] == 1]
    s2_shots = [s for s in expanded if s["scene_number"] == 2]
    # 21.5s scene splits into 5 dynamic shots covering exact 0.0..21.5 range
    assert len(s1_shots) >= 4
    assert s1_shots[0]["start_sec"] == 0.0
    assert s1_shots[-1]["end_sec"] == 21.5
    # Endcard stays completely intact (never chopped up!)
    assert len(s2_shots) == 1
    # Zero duplicate SFX cues across sub-cuts
    total_sfx_s1 = sum(len(s["sfx_cues"]) for s in s1_shots)
    assert total_sfx_s1 == 2


def test_comic_stories_hidden_from_edit_and_present_in_reel_type_menu(tmp_path: Path) -> None:
    from unittest.mock import patch
    from insta_agent.config import Settings
    from insta_agent.drive_queue import DriveItem, list_drive_categories
    from insta_agent.notifier import _REEL_TYPE_OPTIONS, _REEL_TYPE_TEXT_ALIASES

    assert any(k == "story" for k, _ in _REEL_TYPE_OPTIONS)
    assert _REEL_TYPE_TEXT_ALIASES["story"] == "story"
    assert _REEL_TYPE_TEXT_ALIASES["comic"] == "story"

    s = Settings(output_dir=tmp_path / "out", data_dir=tmp_path / "data")
    fake_root = [
        DriveItem(id="c1", name="Cars", is_folder=True),
        DriveItem(id="c2", name="Superheroes", is_folder=True),
        DriveItem(id="c3", name="Comic Stories", is_folder=True),
        DriveItem(id="c4", name="Ready to Delete", is_folder=True),
        DriveItem(id="c5", name="Bikes", is_folder=True),
    ]
    with patch("insta_agent.drive_queue.list_drive_children", return_value=fake_root):
        edit_cats = [c.name for c in list_drive_categories(s)]
        all_cats = [c.name for c in list_drive_categories(s, include_stories=True)]
    assert "Comic Stories" not in edit_cats
    assert "Superheroes" not in edit_cats
    assert "Ready to Delete" not in edit_cats
    assert "Cars" in edit_cats and "Bikes" in edit_cats
    assert "Comic Stories" in all_cats


def test_reel_pipeline_story_drive_flow_records_history(tmp_path: Path) -> None:
    from unittest.mock import patch
    from insta_agent import pipeline
    from insta_agent.config import Settings
    from insta_agent.db import Database
    from insta_agent.drive_queue import DriveItem

    s = Settings(telegram_bot_token="123:t", telegram_chat_id="99", output_dir=tmp_path / "out", data_dir=tmp_path / "data")
    db = Database(s.db_path)

    picks = iter([("pick", 0), ("pick", 0), ("pick", 0)])  # Bucket=Series, Story=The Last Signal, Part=Next Unedited

    def _fake_list_children(_cfg, fid):
        if fid == "b_series":
            return [DriveItem(id="st_tls", name="The Last Signal", is_folder=True)]
        if fid == "st_tls":
            return [
                DriveItem(id="p1", name="Part 1", is_folder=True),
                DriveItem(id="p2", name="Part 2", is_folder=True),
            ]
        return []

    def _fake_render(_cfg, **kw):
        kw["output_mp4"].parent.mkdir(parents=True, exist_ok=True)
        kw["output_mp4"].write_bytes(b"MP4")
        return {
            "status": "RENDERED",
            "video_path": str(kw["output_mp4"]),
            "duration_sec": 95.0,
            "scenes_count": 18,
            "word_cues_count": 210,
        }

    with (
        patch("insta_agent.drive_queue.is_drive_available", return_value=(True, "api")),
        patch("insta_agent.drive_queue.list_comic_story_buckets", return_value=[DriveItem(id="b_series", name="Series (Multi-Part)", is_folder=True)]),
        patch("insta_agent.drive_queue.list_drive_children", side_effect=_fake_list_children),
        patch("insta_agent.drive_queue.download_comic_story_part_dir", return_value=tmp_path),
        patch("insta_agent.comic_story.render_comic_story_part", side_effect=_fake_render),
        patch.object(pipeline, "request_telegram_creative_choice", side_effect=lambda *a, **k: next(picks)),
        patch.object(pipeline, "send_telegram_message"),
        patch.object(pipeline, "send_telegram_video", return_value=True),
    ):
        res = pipeline._run_comic_story_from_drive_flow(s, db, dry_run=True, use_trial=False, timeout_sec=60, mock=False)

    assert res["reel_type"] == "story"
    assert res["count"] == 1
    assert "p1" in db.get_edited_drive_folder_ids()


def test_normalize_sfx_cues_and_timeline_all_drive_formats() -> None:
    from insta_agent.comic_story import (
        _compute_camera_pose,
        _normalize_sfx_cues,
        expand_long_scenes_with_subcuts,
        normalize_story_timeline,
        snap_timeline_to_spoken_scenes,
    )

    # 1. Plain strings (Beneath the Ice Part 1 & 2, The Midnight Station)
    s_cues = _normalize_sfx_cues(["howling_polar_wind", "snow_boots_crunch"], 10.0, 18.0)
    assert len(s_cues) == 2
    assert s_cues[0] == {"time_sec": 10.15, "sfx": "howling_polar_wind", "volume_db": -10.0}
    assert s_cues[1] == {"time_sec": 17.5, "sfx": "snow_boots_crunch", "volume_db": -10.0}

    # 2. Dict with relative offset_sec (Beneath the Ice Part 3)
    o_cues = _normalize_sfx_cues(
        [{"offset_sec": 1.2, "sfx": "creature_screech_lunge", "volume_db": -8.0}],
        20.0,
        30.0,
    )
    assert o_cues == [{"time_sec": 21.2, "sfx": "creature_screech_lunge", "volume_db": -8.0}]

    # 3. Dict with relative time_offset_sec and omitted volume_db (Ashbound Blade, Zero-Day Vault)
    to_cues = _normalize_sfx_cues(
        [{"time_offset_sec": 0.6, "sfx": "hologram_projector_activate_chime"}],
        5.0,
        12.0,
    )
    assert to_cues == [{"time_sec": 5.6, "sfx": "hologram_projector_activate_chime", "volume_db": -8.0}]

    # 4. Dict with absolute time_sec (The Borrowed Mask)
    a_cues = _normalize_sfx_cues(
        [{"time_sec": 6.5, "sfx": "metallic_emblem_chime", "volume_db": -12.0}],
        0.0,
        12.82,
    )
    assert a_cues == [{"time_sec": 6.5, "sfx": "metallic_emblem_chime", "volume_db": -12.0}]

    # Full timeline normalization with panel_index, scene_index, string camera_motion, mixed sfx_cues
    raw_tl = [
        {
            "panel_index": 1,
            "start_sec": 0.0,
            "end_sec": 10.0,
            "image_file": "01_scene.png",
            "camera_motion": "slow_zoom_in",
            "transition_in": {"type": "fade_from_black"},
            "transition_out": "cross_dissolve",
            "sfx_cues": ["howling_polar_wind", "snow_boots_crunch"],
        },
        {
            "scene_index": 2,
            "start_sec": 10.0,
            "end_sec": 20.0,
            "image_file": "02_scene.png",
            "camera_motion": {"type": "pan_right", "scale_start": 1.0, "scale_end": 1.08},
            "sfx_cues": [{"offset_sec": 1.5, "sfx": "heavy_steel_bulkhead_slam"}],
        },
    ]
    norm = normalize_story_timeline(raw_tl, 20.0)
    assert [sc["scene_number"] for sc in norm] == [1, 2]
    assert isinstance(norm[0]["camera_motion"], dict)
    assert norm[0]["camera_motion"]["type"] == "slow_zoom_in"
    assert norm[0]["transition_in"] == "fade_from_black"
    assert norm[1]["sfx_cues"][0]["time_sec"] == 11.5

    # Sub-cut expansion handles raw unnormalized string sfx_cues safely
    expanded = expand_long_scenes_with_subcuts(raw_tl, max_scene_sec=6.8)
    assert len(expanded) >= 4
    assert all(isinstance(c, dict) and "time_sec" in c for sc in expanded for c in sc["sfx_cues"])

    # _compute_camera_pose accepts string camera_motion safely
    scale, px, py, sx, sy = _compute_camera_pose("pan_right", 0.5, 1.0, [])
    assert scale > 1.0 and isinstance(px, float)

    # snap_timeline_to_spoken_scenes reads panel_index/scene_index and shifts SFX cues by cut delta
    from insta_agent.comic_story import StoryPhraseCue

    snapped = snap_timeline_to_spoken_scenes(
        raw_tl,
        [
            StoryPhraseCue(scene_number=1, start_sec=0.0, end_sec=3.0, text="Line one"),
            StoryPhraseCue(scene_number=2, start_sec=12.0, end_sec=15.0, text="Line two"),
        ],
        total_dur=20.0,
    )
    assert snapped[0]["end_sec"] == 12.0
    assert snapped[1]["start_sec"] == 12.0
    # Scene 2 shifted from 10.0 -> 12.0 (+2.0s), so offset 1.5s cue shifts 11.5 -> 13.5
    assert snapped[1]["sfx_cues"][0]["time_sec"] == 13.5



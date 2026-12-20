"""Unit tests for Comic Story Engine real audio-subtitle sync & scene snapping."""

from __future__ import annotations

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

"""Unit tests for Katha Noir (stories) ordered Comic Story queue & caption tags."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from insta_agent.config import Settings
from insta_agent.db import Database
from insta_agent.drive_queue import DriveItem, choose_next_comic_story_item
from insta_agent.upload_reel import ReelCaptionAnalyzerAgent


def _f(fid: str, name: str) -> DriveItem:
    return DriveItem(id=fid, name=name, is_folder=True)


def test_comic_story_queue_enforces_strict_part_order(tmp_path: Path) -> None:
    settings = Settings(data_dir=tmp_path)
    db = Database(settings.destination_db_path("stories"))
    assert settings.destination_db_path("stories").name == "agent_stories.db"

    buckets = [_f("b_series", "Series (Multi-Part)"), _f("b_single", "Standalone (1-Part)")]
    tree = {
        "b_series": [_f("s_last", "The Last Signal")],
        "s_last": [_f("p3", "Part 3"), _f("p1", "Part 1"), _f("p2", "Part 2")],
        "b_single": [_f("st_mid", "The Midnight Station")],
        "st_mid": [],
    }
    with (
        patch("insta_agent.drive_queue.list_comic_story_buckets", return_value=buckets),
        patch("insta_agent.drive_queue.list_drive_children", side_effect=lambda _s, fid: tree.get(fid, [])),
    ):
        first = choose_next_comic_story_item(settings, db)
        assert first is not None and first.part_folder_id == "p1"
        assert first.part_index == 1 and first.total_parts == 3

        db.record_drive_edit(folder_id="p1", folder_name="The Last Signal - Part 1", category_name="Comic Stories", edit_style="comic_story")
        second = choose_next_comic_story_item(settings, db)
        assert second is not None and second.part_folder_id == "p2"
        assert second.part_index == 2 and second.total_parts == 3

        db.record_drive_edit(folder_id="p2", folder_name="The Last Signal - Part 2", category_name="Comic Stories", edit_style="comic_story")
        third = choose_next_comic_story_item(settings, db)
        assert third is not None and third.part_folder_id == "p3"
        assert third.part_index == 3 and third.total_parts == 3

        db.record_drive_edit(folder_id="p3", folder_name="The Last Signal - Part 3", category_name="Comic Stories", edit_style="comic_story")
        standalone = choose_next_comic_story_item(settings, db)
        assert standalone is not None and standalone.part_folder_id == "st_mid"
        assert standalone.is_series is False


def test_story_caption_fallback_uses_comic_noir_tags() -> None:
    meta = ReelCaptionAnalyzerAgent._fallback_metadata(
        Settings(),
        user_note="Katha Noir | The Last Signal (Part 1) | Hindi motion comic story",
        variant=0,
    )
    assert "kathanoir" in meta.hashtags
    assert "motioncomic" in meta.hashtags
    assert "songlyrics" not in meta.hashtags
    assert "supercars" not in meta.hashtags
    assert "katha.noir79" in meta.caption

"""Unit tests for Apex Editss (machines) autonomous Drive scheduler."""

from __future__ import annotations

import random
from pathlib import Path
from unittest.mock import patch

from insta_agent.config import Settings
from insta_agent.db import Database
from insta_agent.drive_queue import (
    CRAZY_GENERAL_STYLES,
    CRAZY_GROUND_STYLES,
    DriveItem,
    allowed_categories_for_destination,
    choose_next_auto_drive_job,
    pick_crazy_edit_style,
)


def _cat(cid: str, name: str) -> DriveItem:
    return DriveItem(id=cid, name=name, is_folder=True)


def _sub(sid: str, name: str) -> DriveItem:
    return DriveItem(id=sid, name=name, is_folder=True)


def test_allowed_categories_filters_machines_and_heroes() -> None:
    cats = [
        _cat("1", "Cars"),
        _cat("2", "Bikes"),
        _cat("3", "Luxury SUVs"),
        _cat("4", "Trucks"),
        _cat("5", "Fighter Jets"),
        _cat("6", "Yachts"),
        _cat("7", "Superheroes"),
        _cat("8", "Comic Stories"),
        _cat("9", "Ready to Delete"),
    ]
    mach = [c.name for c in allowed_categories_for_destination(cats, "machines")]
    assert mach == ["Cars", "Bikes", "Luxury SUVs", "Trucks", "Fighter Jets", "Yachts"]

    heroes = [c.name for c in allowed_categories_for_destination(cats, "heroes")]
    assert heroes == ["Superheroes"]


def test_pick_crazy_edit_style_never_repeats_recent_and_skips_calm() -> None:
    rng = random.Random(42)
    recent = ["part_flash_glow", "portal_slide_reveal", "car_cutout_funk"]
    for _ in range(30):
        pick = pick_crazy_edit_style(is_ground_vehicle=True, recent_styles=recent, rng=rng)
        assert pick in CRAZY_GROUND_STYLES
        assert pick not in recent
        assert pick != "soft_cinema_slowmo"

    for _ in range(30):
        pick_air = pick_crazy_edit_style(is_ground_vehicle=False, recent_styles=["portal_slide_reveal"], rng=rng)
        assert pick_air in CRAZY_GENERAL_STYLES
        assert pick_air != "part_flash_glow"
        assert pick_air != "portal_slide_reveal"
        assert pick_air != "soft_cinema_slowmo"


def test_choose_next_auto_drive_job_rotates_category_and_style(tmp_path: Path) -> None:
    settings = Settings(data_dir=tmp_path)
    db = Database(settings.destination_db_path("machines"))
    assert settings.destination_db_path("machines").name == "agent_machines.db"

    # Seed Ferrari SF90 in Cars using part_flash_glow
    db.record_drive_edit(
        folder_id="sf90_id",
        folder_name="Ferrari SF90 Stradale",
        category_name="Cars",
        edit_style="part_flash_glow",
        destination="machines",
    )

    cats = [_cat("c_cars", "Cars"), _cat("c_bikes", "Bikes"), _cat("c_heroes", "Superheroes")]
    subs_map = {
        "c_cars": [_sub("sf90_id", "Ferrari SF90 Stradale"), _sub("gt3_id", "Porsche 911 GT3")],
        "c_bikes": [_sub("h2r_id", "Kawasaki Ninja H2R")],
    }
    with (
        patch("insta_agent.drive_queue.list_drive_categories", return_value=cats),
        patch("insta_agent.drive_queue.list_drive_subfolders", side_effect=lambda _s, cid: subs_map[cid]),
    ):
        job = choose_next_auto_drive_job(settings, db, account_dest="machines", rng=random.Random(7))

    assert job is not None
    # Avoids repeating last category ("Cars") when "Bikes" has an unedited folder!
    assert job.category_name == "Bikes"
    assert job.folder_id == "h2r_id"
    assert job.viral_style != "part_flash_glow"
    assert job.viral_style in CRAZY_GROUND_STYLES


def test_machine_edit_caption_fallback_uses_supercar_tags_not_lyrics() -> None:
    from insta_agent.upload_reel import ReelCaptionAnalyzerAgent

    meta = ReelCaptionAnalyzerAgent._fallback_metadata(
        Settings(),
        user_note="Cars Ferrari SF90 Stradale | part_flash_glow",
        variant=0,
    )
    assert meta.detected_language == "en"
    assert "songlyrics" not in meta.hashtags
    assert "musicvibes" not in meta.hashtags
    assert "supercars" in meta.hashtags or "caredits" in meta.hashtags

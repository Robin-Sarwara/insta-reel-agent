"""Tests for Katha Noir 3x/day Real Stories biography queue, seeding, and caption parsing."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from insta_agent.config import get_settings
from insta_agent.db import Database
from insta_agent.drive_queue import (
    SEEDED_KATHA_NOIR_BIOGRAPHIES,
    DriveItem,
    choose_next_katha_biography,
    ensure_seeded_katha_biographies,
)
from insta_agent.katha_noir_bio import write_katha_biography_tracker_csv
from insta_agent.realsarcastic_drive import parse_2d_reel_info


def test_seed_katha_biographies_idempotent_and_csv(tmp_path: Path) -> None:
    db = Database(tmp_path / "stories.db")
    inserted_first = ensure_seeded_katha_biographies(db)
    inserted_second = ensure_seeded_katha_biographies(db)
    assert inserted_first == 21
    assert inserted_second == 0

    csv_path = tmp_path / "katha_noir_biography_tracker.csv"
    write_katha_biography_tracker_csv(db, csv_path)
    lines = csv_path.read_text(encoding="utf-8").strip().splitlines()
    assert lines[0] == "uploaded_at,person_folder,folder_id,status"
    assert len(lines) == 22  # header + 21 seeded rows
    assert any("Sidhu-MooseWala-TEST" in ln for ln in lines)
    assert any("CarryMinati" in ln for ln in lines)
    assert any("ScoutOP" in ln for ln in lines)


def test_choose_next_katha_biography_skips_seeded_and_test_and_supports_override(tmp_path: Path) -> None:
    db = Database(tmp_path / "stories.db")
    settings = get_settings().model_copy(update={"drive_root_folder_id": "root_123"})

    root_children = [DriveItem(id="rs_root", name="Real Stories", is_folder=True)]
    bio_folders = [
        DriveItem(id=rec["folder_id"], name=rec["folder_name"], is_folder=True)
        for rec in SEEDED_KATHA_NOIR_BIOGRAPHIES
    ] + [
        DriveItem(id="fake_test_id", name="Bhagat-Singh-TEST", is_folder=True),
        DriveItem(id="pankaj_id", name="Pankaj-Tripathi", is_folder=True),
        DriveItem(id="karan_id", name="Karan-Aujla", is_folder=True),
    ]

    pankaj_files = [
        DriveItem(id="pankaj_vid", name="biography_reel.mp4", is_folder=False, mime_type="video/mp4"),
    ]
    karan_files = [
        DriveItem(id="karan_vid", name="biography_reel.mp4", is_folder=False, mime_type="video/mp4"),
        DriveItem(id="karan_cap", name="script_and_caption.md", is_folder=False, mime_type="text/markdown"),
        DriveItem(id="karan_cov", name="cover.jpg", is_folder=False, mime_type="image/jpeg"),
        DriveItem(id="karan_yt", name="youtube_info.md", is_folder=False, mime_type="text/markdown"),
    ]

    def fake_ls(_settings: object, folder_id: str) -> list[DriveItem]:
        if folder_id == "root_123":
            return root_children
        if folder_id == "rs_root":
            return bio_folders
        if folder_id == "pankaj_id":
            return pankaj_files
        if folder_id == "karan_id":
            return karan_files
        return []

    with patch("insta_agent.drive_queue.list_drive_children", side_effect=fake_ls):
        # Default next pick skips all 21 seeded + Bhagat-Singh-TEST, picks Karan-Aujla (alphabetically before Pankaj)
        exists, item = choose_next_katha_biography(settings, db)
        assert exists is True
        assert item is not None
        assert item.folder_name == "Karan-Aujla"
        assert item.caption_file_name == "script_and_caption.md"
        assert item.cover_file_name == "cover.jpg"

        # Explicit folder_override picks Pankaj-Tripathi cleanly
        exists_ov, item_ov = choose_next_katha_biography(settings, db, folder_override="Pankaj-Tripathi")
        assert exists_ov is True
        assert item_ov is not None
        assert item_ov.folder_id == "pankaj_id"
        assert item_ov.video_file_name == "biography_reel.mp4"
        assert item_ov.caption_file_id == ""
        assert item_ov.cover_file_id == ""

        # Once Karan-Aujla is recorded as uploaded, next pick automatically advances to Pankaj-Tripathi
        db.record_drive_edit(
            folder_id="karan_id",
            folder_name="Karan-Aujla",
            category_name="katha_bio",
            edit_style="katha_noir_biography",
            destination="stories",
        )
        exists2, item2 = choose_next_katha_biography(settings, db)
        assert exists2 is True
        assert item2 is not None
        assert item2.folder_name == "Pankaj-Tripathi"


def test_parse_2d_reel_info_handles_biography_script_and_caption_md() -> None:
    sample_md = (
        "# Karan Aujla — Biography Reel\n\n"
        "## Caption\n"
        "Punjab ke chhote se gaon se global stages tak ka safar.\n"
        "Karan Aujla ki mehnat aur kalam ne itihaas rach diya.\n\n"
        "#KaranAujla #PunjabiMusic #Biography #RealStory #KathaNoir\n\n"
        "Pinned comment: Aapka favourite Karan Aujla track kaunsa hai?\n"
    )
    parsed = parse_2d_reel_info(sample_md, fallback_title="Karan-Aujla")
    assert "global stages tak ka safar" in parsed.caption_body
    assert "Pinned comment" not in parsed.caption_body
    assert "#" not in parsed.caption_body
    assert parsed.hashtags == ["KaranAujla", "PunjabiMusic", "Biography", "RealStory", "KathaNoir"]

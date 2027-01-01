"""Tests for Katha Noir 4x/day Real Stories (3x Bio + 1x Documentary) queue, seeding, and YouTube compatibility."""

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
    list_daily_youtube_jobs,
)
from insta_agent.katha_noir_bio import _generate_biography_caption, write_katha_biography_tracker_csv
from insta_agent.realsarcastic_drive import parse_2d_reel_info


def test_seed_katha_biographies_idempotent_and_csv(tmp_path: Path) -> None:
    db = Database(tmp_path / "stories.db")
    inserted_first = ensure_seeded_katha_biographies(db)
    inserted_second = ensure_seeded_katha_biographies(db)
    assert inserted_first == 21
    assert inserted_second == 0

    # Record a documentary upload too and confirm both types export accurately
    db.record_drive_edit(
        folder_id="gaza_doc_id",
        folder_name="Gaza-Conflict",
        category_name="katha_doc",
        edit_style="katha_noir_documentary",
        destination="stories",
    )

    csv_path = tmp_path / "katha_noir_biography_tracker.csv"
    write_katha_biography_tracker_csv(db, csv_path)
    lines = csv_path.read_text(encoding="utf-8").strip().splitlines()
    assert lines[0] == "uploaded_at,content_type,folder_name,folder_id,status"
    assert len(lines) == 23  # header + 21 seeded bios + 1 doc
    assert any(",biography,Sidhu-MooseWala-TEST," in ln for ln in lines)
    assert any(",biography,CarryMinati," in ln for ln in lines)
    assert any(",documentary,Gaza-Conflict,gaza_doc_id,UPLOADED" in ln for ln in lines)


def test_choose_next_katha_nested_biography_and_documentary(tmp_path: Path) -> None:
    db = Database(tmp_path / "stories.db")
    settings = get_settings().model_copy(update={"drive_root_folder_id": "root_123"})

    root_children = [DriveItem(id="rs_root", name="Real Stories", is_folder=True)]
    rs_children = [
        DriveItem(id="bio_bucket", name="Biography", is_folder=True),
        DriveItem(id="doc_bucket", name="Real Documentaries", is_folder=True),
    ]
    bio_folders = [
        DriveItem(id=rec["folder_id"], name=rec["folder_name"], is_folder=True)
        for rec in SEEDED_KATHA_NOIR_BIOGRAPHIES
    ] + [
        DriveItem(id="fake_test_id", name="Bhagat-Singh-TEST", is_folder=True),
        DriveItem(id="pankaj_id", name="Pankaj-Tripathi", is_folder=True),
        DriveItem(id="karan_id", name="Karan-Aujla", is_folder=True),
    ]
    doc_folders = [
        DriveItem(id="gaza_id", name="Gaza-Conflict", is_folder=True),
        DriveItem(id="isro_id", name="ISRO-Mangalyaan", is_folder=True),
    ]

    files_map = {
        "pankaj_id": [
            DriveItem(id="pankaj_vid", name="biography_reel.mp4", is_folder=False, mime_type="video/mp4"),
        ],
        "karan_id": [
            DriveItem(id="karan_vid", name="biography_reel.mp4", is_folder=False, mime_type="video/mp4"),
            DriveItem(id="karan_cap", name="script_and_caption.md", is_folder=False, mime_type="text/markdown"),
            DriveItem(id="karan_cov", name="cover.jpg", is_folder=False, mime_type="image/jpeg"),
            DriveItem(id="karan_yt", name="youtube_info.md", is_folder=False, mime_type="text/markdown"),
        ],
        "gaza_id": [
            DriveItem(id="gaza_vid", name="documentary_reel.mp4", is_folder=False, mime_type="video/mp4"),
        ],
        "isro_id": [
            DriveItem(id="isro_vid", name="documentary_reel.mp4", is_folder=False, mime_type="video/mp4"),
            DriveItem(id="isro_cap", name="script_and_caption.md", is_folder=False, mime_type="text/markdown"),
        ],
    }

    def fake_ls(_settings: object, folder_id: str) -> list[DriveItem]:
        if folder_id == "root_123":
            return root_children
        if folder_id == "rs_root":
            return rs_children
        if folder_id == "bio_bucket":
            return bio_folders
        if folder_id == "doc_bucket":
            return doc_folders
        return files_map.get(folder_id, [])

    with patch("insta_agent.drive_queue.list_drive_children", side_effect=fake_ls):
        # Biography skips seeded + TEST, picks Karan-Aujla
        exists_b, item_b = choose_next_katha_biography(settings, db, content_type="biography")
        assert exists_b is True and item_b is not None
        assert item_b.content_type == "biography"
        assert item_b.bucket_folder_name == "Biography"
        assert item_b.folder_name == "Karan-Aujla"
        assert item_b.caption_file_name == "script_and_caption.md"
        assert item_b.cover_file_name == "cover.jpg"

        # Documentary picks Gaza-Conflict from Real Documentaries
        exists_d, item_d = choose_next_katha_biography(settings, db, content_type="documentary")
        assert exists_d is True and item_d is not None
        assert item_d.content_type == "documentary"
        assert item_d.bucket_folder_name == "Real Documentaries"
        assert item_d.folder_name == "Gaza-Conflict"
        assert item_d.video_file_name == "documentary_reel.mp4"

        # Once Gaza-Conflict is uploaded, next documentary advances to ISRO-Mangalyaan
        db.record_drive_edit(
            folder_id="gaza_id",
            folder_name="Gaza-Conflict",
            category_name="katha_doc",
            edit_style="katha_noir_documentary",
            destination="stories",
        )
        exists_d2, item_d2 = choose_next_katha_biography(settings, db, content_type="documentary")
        assert exists_d2 is True and item_d2 is not None
        assert item_d2.folder_name == "ISRO-Mangalyaan"

        # Override still works for biographies
        exists_ov, item_ov = choose_next_katha_biography(settings, db, content_type="biography", folder_override="Pankaj-Tripathi")
        assert exists_ov is True and item_ov is not None
        assert item_ov.folder_id == "pankaj_id"

        # YouTube Shorts Case 2 descends into Biography/ and Real Documentaries/ seamlessly
        yt_root, yt_jobs = list_daily_youtube_jobs(settings)
        assert yt_root is not None and yt_root.id == "rs_root"
        job_names = {j.date_folder_name for j in yt_jobs}
        assert "Biography/Karan-Aujla" in job_names
        assert "Biography/Pankaj-Tripathi" in job_names
        assert "Real Documentaries/Gaza-Conflict" in job_names
        assert "Real Documentaries/ISRO-Mangalyaan" in job_names
        assert all("TEST" not in name for name in job_names)


def test_documentary_caption_fallback_mock() -> None:
    settings = get_settings()
    cap, tags = _generate_biography_caption(settings, "ISRO-Mangalyaan", content_type="documentary", mock=True)
    assert "ISRO Mangalyaan" in cap
    assert "asli ghatna" in cap
    assert "Documentary" in tags
    assert "KathaNoir" in tags
    assert all(not t.startswith("#") for t in tags)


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

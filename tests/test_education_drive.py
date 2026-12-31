"""Unit tests for the 5x/day Education Reels round-robin scheduler & tracker."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from insta_agent.config import Settings
from insta_agent.db import Database
from insta_agent.drive_queue import (
    SEEDED_UPLOADED_EDUCATION_REELS,
    DriveItem,
    choose_next_education_reel,
    ensure_seeded_education_uploads,
)
from insta_agent.education_drive import write_education_tracker_csv


def _folder(fid: str, name: str) -> DriveItem:
    return DriveItem(id=fid, name=name, is_folder=True)


def _file(fid: str, name: str, mime: str = "video/mp4") -> DriveItem:
    return DriveItem(id=fid, name=name, is_folder=False, mime_type=mime)


def _build_mock_tree() -> dict[str, list[DriveItem]]:
    categories = [
        "business_case_studies",
        "history_mysteries",
        "how_things_work",
        "human_body_health",
        "money_finance",
        "myth_busters",
        "news",
        "psychology_mind",
        "scam_cyber_alerts",
        "science",
        "space_universe",
        "tech",
    ]
    tree: dict[str, list[DriveItem]] = {
        "root": [_folder("edu_root", "education reels")],
        "edu_root": [_folder(f"cat_{c}", c) for c in categories],
    }
    for c in categories:
        if c == "tech":
            tree["cat_tech"] = [
                _folder("1fOR6kJ6Shw73MHfxaf9ihUWszXWdRNTT", "Science_Behind_Phone_Calls"),
                _folder("tech_ai", "How_AI_Agents_Work"),
            ]
            tree["1fOR6kJ6Shw73MHfxaf9ihUWszXWdRNTT"] = [
                _file("17Xz8LplXgwCqL1EEryBAX1YLGsBeVjQO", "science_behind_phone_calls_2d.mp4"),
                _file("doc_phone", "reel_info", "application/vnd.google-apps.document"),
            ]
            tree["tech_ai"] = [
                _file("vid_ai", "how_ai_agents_work_2d.mp4"),
                _file("doc_ai", "reel_info", "application/vnd.google-apps.document"),
            ]
        elif c == "myth_busters":
            tree["cat_myth_busters"] = [
                _folder("myth_1", "Cracking_Knuckles_Arthritis_Myth"),
                _folder("myth_2", "Great_Wall_From_Space_Myth"),
            ]
            for sid in ("myth_1", "myth_2"):
                tree[sid] = [
                    _file(f"vid_{sid}", f"{sid}.mp4"),
                    _file(f"doc_{sid}", "reel_info", "application/vnd.google-apps.document"),
                ]
        else:
            sid = f"reel_{c}"
            tree[f"cat_{c}"] = [_folder(sid, f"Sample_{c}")]
            tree[sid] = [
                _file(f"vid_{c}", f"{c}.mp4"),
                _file(f"doc_{c}", "reel_info", "application/vnd.google-apps.document"),
            ]
    return tree


def test_ensure_seeded_education_uploads_is_idempotent(tmp_path: Path) -> None:
    db = Database(tmp_path / "edu.db")
    assert ensure_seeded_education_uploads(db) == len(SEEDED_UPLOADED_EDUCATION_REELS)
    assert ensure_seeded_education_uploads(db) == 0
    stats = db.get_drive_category_upload_stats(prefix="edu_reel:")
    assert stats["tech"][0] == 1
    assert "1fOR6kJ6Shw73MHfxaf9ihUWszXWdRNTT" in db.get_edited_drive_folder_ids()

    csv_path = write_education_tracker_csv(db, tmp_path / "tracker.csv")
    csv_txt = csv_path.read_text(encoding="utf-8")
    assert "tech,tech/Science_Behind_Phone_Calls,1fOR6kJ6Shw73MHfxaf9ihUWszXWdRNTT,UPLOADED" in csv_txt


def test_round_robin_covers_all_11_other_categories_before_repeating_tech(tmp_path: Path) -> None:
    settings = Settings(data_dir=tmp_path, drive_root_folder_id="root")
    db = Database(tmp_path / "edu.db")
    tree = _build_mock_tree()

    with patch("insta_agent.drive_queue.list_drive_children", side_effect=lambda _s, fid: tree.get(fid, [])):
        picked_cats: list[str] = []
        picked_folders: list[str] = []
        for _ in range(13):
            ok, item, _stats = choose_next_education_reel(settings, db)
            assert ok and item is not None
            picked_cats.append(item.category_folder_name)
            picked_folders.append(item.folder_name)
            db.record_drive_edit(
                folder_id=item.folder_id,
                folder_name=f"{item.category_folder_name}/{item.folder_name}",
                category_name=f"edu_reel:{item.category_folder_name}",
                edit_style="education_drive_reel",
                destination="machines",
            )

    # First 11 picks cover every non-tech category ONCE before tech appears again!
    assert len(set(picked_cats[:11])) == 11
    assert "tech" not in picked_cats[:11]
    assert "Science_Behind_Phone_Calls" not in picked_folders
    # Next 2 picks move cleanly into Cycle 2 (only myth_busters & tech still have unuploaded reels)
    assert set(picked_cats[11:13]) == {"myth_busters", "tech"}
    assert "How_AI_Agents_Work" in picked_folders


def test_new_category_is_prioritized_and_overrides_work(tmp_path: Path) -> None:
    settings = Settings(data_dir=tmp_path, drive_root_folder_id="root")
    db = Database(tmp_path / "edu.db")
    tree = _build_mock_tree()
    # Mark all 12 categories as count=1 so a new 13th category (count=0) must go next
    for cat_item in tree["edu_root"]:
        if cat_item.name != "tech":
            db.record_drive_edit(
                folder_id=f"done_{cat_item.name}",
                folder_name=f"{cat_item.name}/old",
                category_name=f"edu_reel:{cat_item.name}",
                edit_style="education_drive_reel",
                destination="machines",
            )
    tree["edu_root"].append(_folder("cat_geo", "geography_facts"))
    tree["cat_geo"] = [_folder("geo_1", "Why_Deserts_Freeze_At_Night")]
    tree["geo_1"] = [_file("vid_geo", "deserts.mp4")]

    with patch("insta_agent.drive_queue.list_drive_children", side_effect=lambda _s, fid: tree.get(fid, [])):
        ok, item, _ = choose_next_education_reel(settings, db)
        assert ok and item is not None
        assert item.category_folder_name == "geography_facts"
        assert item.folder_name == "Why_Deserts_Freeze_At_Night"

        ok2, item2, _ = choose_next_education_reel(
            settings,
            db,
            category_override="myth_busters",
            folder_override="great_wall_from_space",
        )
        assert ok2 and item2 is not None
        assert item2.category_folder_name == "myth_busters"
        assert item2.folder_name == "Great_Wall_From_Space_Myth"

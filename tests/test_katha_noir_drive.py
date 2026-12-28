"""Tests for autonomous daily Katha Noir (`Comic Stories/<YYYY-MM-DD>`) Drive Reel publishing."""

from __future__ import annotations

import subprocess
from pathlib import Path
from unittest.mock import patch

from insta_agent.config import get_settings, resolve_ffmpeg_exe
from insta_agent.db import Database
from insta_agent.drive_queue import DailyDriveReelItem, DriveItem, choose_next_daily_comic_story_reel
from insta_agent.katha_noir_drive import (
    parse_comic_story_script_and_caption,
    run_katha_noir_drive_publish,
)

DOC_2026_12_25 = (
    "\ufeffDay 1 (2026-12-25) — NH-44 Ka Aakhiri Dhaba\r\n"
    "Format: Ready-to-publish 1080x1920 MP4 Reel (~1m 51s)\r\n"
    "Instagram Caption & Tags (Copy-Paste Ready — 5 Hashtags Max)\r\n"
    "Raat ke 2 baje NH-44 par agar koi purana dhaba dikhe, toh rukne se pehle ek baar soch lena... 🌫️🚗 "
    "Aakhiri twist ne aapke rongte khade kiye? Comment mein batao! 👇 "
    "#HindiHorror #HorrorStories #ScaryReels #GhostStory #PlotTwist\r\n"
    "Full Hinglish Script (8 Beats)\r\n"
    "1. Panel 1 (Hook): Raat ke 2 baje... NH-44 par ghana kohra tha.\r\n"
)

DOC_2026_12_26 = (
    "\ufeffLift Ka Sheesha (लिफ्ट का शीशा) — Day 2 Horror Story Reel\r\n"
    "Date: 2026-12-26  |  Duration: 1m 40s (100s)  |  Format: 9:16 Vertical MP4 (30 fps)\r\n"
    "Instagram Caption (Copy-Paste Ready — 5 Hashtags)\r\n"
    "Raat 2:15 baje Tower C ki sunsaan lift mein Aarav ne sheeshe mein dekha—safed kapdon mein woh aurat dikh rahi thi, "
    "par uska apna aks gayab tha! Jab watchman ke CCTV aur akhbaar ne sach dikhaya, toh rongte khade ho gaye... "
    "Aapne twist guess kar liya tha ya end mein shock laga? Comment karo aur raat ko akeli lift lene wale dost ko tag karo! "
    "#HindiHorrorStory #HorrorReels #ScaryTwist #BhootiyaKahani #IndianHorror\r\n"
    "Full Hindi Script (Devanagari — Narration)\r\n"
    "रात के दो बजकर पंद्रह मिनट।\r\n"
)


def test_parse_comic_story_script_and_caption_both_real_docs() -> None:
    p1 = parse_comic_story_script_and_caption(DOC_2026_12_25)
    assert p1 is not None
    assert "NH-44 Ka Aakhiri Dhaba" in p1.title
    assert "Comment mein batao!" in p1.caption_body
    assert "#" not in p1.caption_body
    assert "Full Hinglish Script" not in p1.caption_body
    assert p1.hashtags == ["HindiHorror", "HorrorStories", "ScaryReels", "GhostStory", "PlotTwist"]

    p2 = parse_comic_story_script_and_caption(DOC_2026_12_26)
    assert p2 is not None
    assert "Lift Ka Sheesha" in p2.title
    assert "Tower C ki sunsaan lift" in p2.caption_body
    assert "Full Hindi Script" not in p2.caption_body
    assert "#" not in p2.caption_body
    assert p2.hashtags == ["HindiHorrorStory", "HorrorReels", "ScaryTwist", "BhootiyaKahani", "IndianHorror"]


def test_parse_comic_story_strips_pinned_comment_upload_info_and_qc() -> None:
    doc = (
        "Raat Ka Station — Day 3 Horror Story\n"
        "Instagram Caption (Copy-Paste Ready)\n"
        "Aakhiri train ke baad platform 4 par koi nahi tha... par awaaz aayi! #HindiHorror #KathaNoir #GhostStory #ScaryReels #PlotTwist\n"
        "Pinned comment (app): Kya aap akeli train mein baithoge?\n"
        "**Pinned comment:** Backup note\n"
        "Upload info: Post at 9 PM\n"
        "## QC\n"
        "- [ ] Audio checked\n"
    )
    parsed = parse_comic_story_script_and_caption(doc)
    assert parsed is not None
    assert "platform 4 par koi nahi tha" in parsed.caption_body
    for bad in ("pinned comment", "upload info", "qc", "- [ ]"):
        assert bad not in parsed.caption_body.lower()
    assert parsed.hashtags == ["HindiHorror", "KathaNoir", "GhostStory", "ScaryReels", "PlotTwist"]


def test_choose_next_daily_comic_story_reel_idempotent(tmp_path: Path) -> None:
    db = Database(tmp_path / "stories.db")
    settings = get_settings()
    folder = DriveItem(id="df_26", name="2026-12-26", is_folder=True)
    items = [
        DailyDriveReelItem("2026-12-26", "df_26", 1, 1, "vid_26", "horror_reel_2026-12-26.mp4", "doc_26", "application/vnd.google-apps.document"),
    ]

    with patch("insta_agent.drive_queue.list_daily_comic_story_reels", return_value=(folder, items)):
        d, exists, pick = choose_next_daily_comic_story_reel(settings, db, date_str="2026-12-26")
        assert d == "2026-12-26" and exists and pick is not None and pick.file_id == "vid_26"

        db.record_drive_edit(
            folder_id="vid_26",
            folder_name="2026-12-26/horror_reel_2026-12-26.mp4",
            category_name="Comic Stories",
            edit_style="comic_story_drive",
            destination="stories",
        )
        _d, exists2, pick2 = choose_next_daily_comic_story_reel(settings, db, date_str="2026-12-26")
        assert exists2 and pick2 is None

        _d, exists3, pick3 = choose_next_daily_comic_story_reel(settings, db, date_str="2026-12-26", force=True)
        assert exists3 and pick3 is not None and pick3.file_id == "vid_26"

    with patch("insta_agent.drive_queue.list_daily_comic_story_reels", return_value=(None, [])):
        _d, exists_miss, pick_miss = choose_next_daily_comic_story_reel(settings, db, date_str="2099-01-01")
        assert not exists_miss and pick_miss is None


def test_run_katha_noir_drive_publish_dry_run_preserves_audio(tmp_path: Path) -> None:
    settings = get_settings().model_copy(update={"output_dir": tmp_path / "out"})
    ffmpeg_exe = resolve_ffmpeg_exe(settings)
    src_mp4 = tmp_path / "horror_reel_2026-12-26.mp4"
    subprocess.run(
        [
            ffmpeg_exe, "-y", "-loglevel", "error",
            "-f", "lavfi", "-i", "color=c=black:s=720x1280:d=4:r=30",
            "-f", "lavfi", "-i", "sine=frequency=330:duration=4",
            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-shortest", str(src_mp4),
        ],
        check=True,
    )
    db = Database(tmp_path / "stories.db")
    item = DailyDriveReelItem(
        date_str="2026-12-26",
        date_folder_id="df_26",
        slot_index=1,
        total_in_folder=1,
        file_id="vid_26",
        file_name="horror_reel_2026-12-26.mp4",
        captions_doc_id="doc_26",
        captions_doc_mime="application/vnd.google-apps.document",
    )

    with (
        patch("insta_agent.katha_noir_drive.choose_next_daily_comic_story_reel", return_value=("2026-12-26", True, item)),
        patch("insta_agent.katha_noir_drive.download_daily_drive_reel", return_value=(src_mp4, DOC_2026_12_26, None)),
    ):
        res = run_katha_noir_drive_publish(
            settings,
            db,
            date_str="2026-12-26",
            dry_run=True,
            mock=True,
            notify_telegram=False,
        )

    assert res["status"] == "DRY_RUN"
    assert "Lift Ka Sheesha" in str(res["story_title"])
    assert "Tower C ki sunsaan lift" in str(res["caption"])
    assert res["hashtags"] == ["HindiHorrorStory", "HorrorReels", "ScaryTwist", "BhootiyaKahani", "IndianHorror"]
    assert Path(str(res["video_path"])).exists()
    info = res["mp4_info"]
    assert isinstance(info, dict) and info["audio_codec"] == "aac" and info["video_codec"] == "h264"

"""Tests for autonomous daily RealSarcastic (`hindiquotes`) Drive Reel publishing."""

from __future__ import annotations

import subprocess
from pathlib import Path
from unittest.mock import patch

from insta_agent.config import get_settings, resolve_ffmpeg_exe
from insta_agent.db import Database
from insta_agent.drive_queue import DailyDriveReelItem, DriveItem, choose_next_daily_drive_reel
from insta_agent.realsarcastic_drive import (
    apply_background_music_to_reel,
    parse_captions_and_tags,
    run_realsarcastic_drive_publish,
)
from insta_agent.upload_reel import _probe_video_streams

REAL_2026_12_26_CAPTIONS = (
    "\ufeffRealSarcastic (@realsarcastic) — Daily Quote Reels (2026-12-26)\r\n\r\n\r\n"
    "Reel 1 (reel-1.mp4)\r\n"
    'Quote: "2026 ke sirf 5 din bache hain..." / "ab toh bas yahi dua hai ki bina naye drama ke nikal jaaye."\r\n'
    "Caption:\r\n"
    "2026 ke sirf 5 din bache hain... ab toh bas yahi dua hai ki bina naye drama ke nikal jaaye. "
    "Tag that friend jiski life mein December mein bhi season finale chal raha hai! "
    "#Bye2026 #RelatableReels #HindiQuotes #SarcasmIndia #NewYearVibes\r\n\r\n\r\n"
    "Reel 2 (reel-2.mp4)\r\n"
    'Quote: "Sardi mein garam paani se nahane ke baad bahar nikalna..." / "Khatron Ke Khiladi ke finale se kam nahi lagta."\r\n'
    "Caption:\r\n"
    "Sardi mein garam paani se nahane ke baad bahar nikalna... Khatron Ke Khiladi ke finale se kam nahi lagta. "
    "Tag your winter-hater dost! #WinterHumor #DesiMemes #RelatableIndia #SardiVibes #HindiQuotes\r\n\r\n\r\n"
    "Reel 3 (reel-3.mp4)\r\n"
    'Quote: "31st December ka plan sab bade josh se bana rahe hain..." / "pata sabko hai ki aakhir mein ghar par hi sona hai."\r\n'
    "Caption:\r\n"
    "31st December ka plan sab bade josh se bana rahe hain... pata sabko hai ki aakhir mein ghar par hi sona hai. "
    "Tag your group chat ke fake planners! #NewYearPlan #31stDecember #DesiSarcasm #RelatableReels #HindiQuotes\r\n\r\n\r\n"
    "Reel 4 (reel-4.mp4)\r\n"
    'Quote: "Saturday subah socha tha pura din productive rahunga..." / "ab shaam ke 5 baj rahe hain aur main abhi bhi bed par hoon."\r\n'
    "Caption:\r\n"
    "Saturday subah socha tha pura din productive rahunga... ab shaam ke 5 baj rahe hain aur main abhi bhi bed par hoon. "
    "Agree? Drop a relatable emoji below! #SaturdayMood #LazyWeekend #RelatableQuotes #SarcasticIndia #HindiQuotes"
)


def test_parse_captions_and_tags_all_four_reels() -> None:
    expected = {
        "reel-1.mp4": ("Bye2026", "NewYearVibes", "season finale"),
        "reel-2.mp4": ("WinterHumor", "HindiQuotes", "winter-hater dost"),
        "reel-3.mp4": ("NewYearPlan", "HindiQuotes", "fake planners"),
        "reel-4.mp4": ("SaturdayMood", "HindiQuotes", "relatable emoji"),
    }
    for fname, (first_tag, last_tag, body_phrase) in expected.items():
        parsed = parse_captions_and_tags(REAL_2026_12_26_CAPTIONS, fname)
        assert parsed is not None, f"Failed to parse {fname}"
        assert parsed.reel_name.lower() == fname
        assert body_phrase in parsed.caption_body
        assert "#" not in parsed.caption_body
        assert len(parsed.hashtags) == 5
        assert parsed.hashtags[0] == first_tag
        assert parsed.hashtags[-1] == last_tag
        assert parsed.quote != ""


def test_choose_next_daily_drive_reel_idempotent_slots(tmp_path: Path) -> None:
    db = Database(tmp_path / "test_hi.db")
    settings = get_settings().for_account("hi")
    folder = DriveItem(id="df_1", name="2026-12-26", is_folder=True)
    items = [
        DailyDriveReelItem("2026-12-26", "df_1", 1, 4, "fid_1", "reel-1.mp4"),
        DailyDriveReelItem("2026-12-26", "df_1", 2, 4, "fid_2", "reel-2.mp4"),
        DailyDriveReelItem("2026-12-26", "df_1", 3, 4, "fid_3", "reel-3.mp4"),
        DailyDriveReelItem("2026-12-26", "df_1", 4, 4, "fid_4", "reel-4.mp4"),
    ]

    with patch("insta_agent.drive_queue.list_daily_drive_reels", return_value=(folder, items)):
        d, exists, pick = choose_next_daily_drive_reel(settings, db, date_str="2026-12-26", slot_index=2)
        assert d == "2026-12-26" and exists and pick is not None and pick.file_id == "fid_2"

        db.record_drive_edit(
            folder_id="fid_2",
            folder_name="2026-12-26/reel-2.mp4",
            category_name="hindiquotes",
            edit_style="realsarcastic_drive",
        )
        # Re-running slot 2 must be a no-op (prevents Cloudflare + GitHub cron double-post)
        _d, exists2, pick2 = choose_next_daily_drive_reel(settings, db, date_str="2026-12-26", slot_index=2)
        assert exists2 and pick2 is None

        # Force allows re-running slot 2
        _d, exists3, pick3 = choose_next_daily_drive_reel(settings, db, date_str="2026-12-26", slot_index=2, force=True)
        assert exists3 and pick3 is not None and pick3.file_id == "fid_2"

        # Sequential fallback skips already-posted fid_2
        db.record_drive_edit(
            folder_id="fid_1",
            folder_name="2026-12-26/reel-1.mp4",
            category_name="hindiquotes",
            edit_style="realsarcastic_drive",
        )
        _d, exists4, pick4 = choose_next_daily_drive_reel(settings, db, date_str="2026-12-26", slot_index=None)
        assert exists4 and pick4 is not None and pick4.file_id == "fid_3"

    with patch("insta_agent.drive_queue.list_daily_drive_reels", return_value=(None, [])):
        _d, exists_miss, pick_miss = choose_next_daily_drive_reel(settings, db, date_str="2099-01-01")
        assert not exists_miss and pick_miss is None


def _make_synth_video_and_audio(tmp_path: Path, ffmpeg_exe: str) -> tuple[Path, Path, Path]:
    src_mp4 = tmp_path / "src.mp4"
    music_wav = tmp_path / "music.wav"
    vo_wav = tmp_path / "vo.wav"
    subprocess.run(
        [
            ffmpeg_exe, "-y", "-loglevel", "error",
            "-f", "lavfi", "-i", "color=c=black:s=1080x1920:d=5:r=30",
            "-f", "lavfi", "-i", "sine=frequency=220:duration=5",
            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-shortest", str(src_mp4),
        ],
        check=True,
    )
    subprocess.run(
        [
            ffmpeg_exe, "-y", "-loglevel", "error",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=8",
            str(music_wav),
        ],
        check=True,
    )
    subprocess.run(
        [
            ffmpeg_exe, "-y", "-loglevel", "error",
            "-f", "lavfi", "-i", "sine=frequency=660:duration=4",
            str(vo_wav),
        ],
        check=True,
    )
    return src_mp4, music_wav, vo_wav


def test_apply_background_music_to_reel_and_voiceover_ducking(tmp_path: Path) -> None:
    ffmpeg_exe = resolve_ffmpeg_exe(get_settings())
    src_mp4, music_wav, vo_wav = _make_synth_video_and_audio(tmp_path, ffmpeg_exe)

    out_music = tmp_path / "out_music.mp4"
    apply_background_music_to_reel(
        ffmpeg_exe,
        src_video=src_mp4,
        audio_path=music_wav,
        output_mp4=out_music,
        start_sec=0.5,
    )
    info = _probe_video_streams(ffmpeg_exe, out_music)
    assert info["has_audio"] is True
    assert info["width"] == 1080 and info["height"] == 1920
    assert abs(float(info["duration_sec"]) - 5.0) < 0.35

    out_vo = tmp_path / "out_vo.mp4"
    apply_background_music_to_reel(
        ffmpeg_exe,
        src_video=src_mp4,
        audio_path=music_wav,
        output_mp4=out_vo,
        start_sec=0.0,
        voiceover_path=vo_wav,
    )
    info_vo = _probe_video_streams(ffmpeg_exe, out_vo)
    assert info_vo["has_audio"] is True
    assert abs(float(info_vo["duration_sec"]) - 5.0) < 0.35


def test_run_realsarcastic_drive_publish_dry_run_no_telegram_prompts(tmp_path: Path) -> None:
    settings = get_settings().for_account("hi").model_copy(update={"output_dir": tmp_path / "out"})
    ffmpeg_exe = resolve_ffmpeg_exe(settings)
    src_mp4, _, _ = _make_synth_video_and_audio(tmp_path, ffmpeg_exe)
    db = Database(tmp_path / "run.db")

    item = DailyDriveReelItem(
        date_str="2026-12-26",
        date_folder_id="df_1",
        slot_index=2,
        total_in_folder=4,
        file_id="fid_2",
        file_name="reel-2.mp4",
        captions_doc_id="doc_1",
        captions_doc_mime="application/vnd.google-apps.document",
    )

    with (
        patch("insta_agent.realsarcastic_drive.choose_next_daily_drive_reel", return_value=("2026-12-26", True, item)),
        patch("insta_agent.realsarcastic_drive.download_daily_drive_reel", return_value=(src_mp4, REAL_2026_12_26_CAPTIONS, None)),
    ):
        res = run_realsarcastic_drive_publish(
            settings,
            db,
            date_str="2026-12-26",
            slot_index=2,
            dry_run=True,
            mock=True,
            notify_telegram=False,
        )

    assert res["status"] == "DRY_RUN"
    assert res["file_name"] == "reel-2.mp4"
    assert res["pillar"] == "sarcasm"
    assert "winter-hater dost" in str(res["caption"])
    assert len(res["hashtags"]) == 5  # type: ignore[arg-type]
    assert Path(str(res["video_path"])).exists()
    assert res["music_title"]

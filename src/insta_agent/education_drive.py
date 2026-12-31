"""Autonomous 5x/day Education Reels publisher (round-robin across all Drive categories).

Reads ready-to-post Reels from `AI Reel Agent Content / education reels / <category> / <reel_folder>/`:
- Strictly rotates through EVERY category folder before repeating any category.
- Preserves original voiceover/SFX/BGM audio untouched (`-c copy -movflags +faststart`).
- Uses `parse_2d_reel_info()` so captions & hashtags stay clean (no beats or metadata leaked).
- Tracks every upload in persistent SQLite `drive_edit_history` (synced to Cloudflare R2 `machines` DB)
  AND exports a readable `data/education_upload_tracker.csv` sheet locally.
"""

from __future__ import annotations

import csv
import logging
import re
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from insta_agent.config import Settings, resolve_ffmpeg_exe
from insta_agent.db import Database
from insta_agent.drive_queue import (
    choose_next_education_reel,
    download_education_reel,
    ensure_seeded_education_uploads,
)
from insta_agent.ideation import sanitize_hashtags
from insta_agent.models import AudioTrack, QuoteCandidate
from insta_agent.notifier import send_telegram_message
from insta_agent.pipeline import _upload_and_publish_reel
from insta_agent.realsarcastic_drive import parse_2d_reel_info, strip_editorial_metadata
from insta_agent.renderer import _extract_video_cover_frame, verify_mp4
from insta_agent.upload_reel import _probe_video_streams

logger = logging.getLogger(__name__)


def write_education_tracker_csv(db: Database, csv_path: Path) -> Path:
    """Export a clean human-readable CSV tracking every uploaded Education Reel."""
    rows: list[tuple[str, str, str, str, str]] = []
    with db._connect() as conn:  # noqa: SLF001 - intentional internal export
        cur = conn.execute(
            """
            SELECT created_at, category_name, folder_name, folder_id
            FROM drive_edit_history
            WHERE category_name LIKE 'edu_reel:%'
            ORDER BY created_at ASC, id ASC
            """
        )
        for created_at, category_name, folder_name, folder_id in cur.fetchall():
            cat_clean = str(category_name or "").removeprefix("edu_reel:")
            rows.append((str(created_at or ""), cat_clean, str(folder_name or ""), str(folder_id or ""), "UPLOADED"))

    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["uploaded_at", "category", "reel_folder", "folder_id", "status"])
        writer.writerows(rows)
    return csv_path


def run_education_drive_publish(
    settings: Settings,
    db: Database,
    *,
    category_override: str = "",
    folder_override: str = "",
    dry_run: bool = False,
    is_trial: bool = False,
    mock: bool = False,
    notify_telegram: bool = True,
    force: bool = False,
) -> dict[str, Any]:
    """Pick the next round-robin Education Reel from Drive, preserve audio, and publish to IG."""
    target_cfg = settings.for_edit_destination("machines")
    ensure_seeded_education_uploads(db)

    edu_exists, item, cycle_stats = choose_next_education_reel(
        settings,
        db,
        category_override=category_override,
        folder_override=folder_override,
        force=force,
    )
    tracker_csv = settings.data_dir / "education_upload_tracker.csv"
    write_education_tracker_csv(db, tracker_csv)

    if not edu_exists or item is None:
        reason = "education reels folder not found" if not edu_exists else "all reels uploaded"
        logger.info("No pending Education Reel in Drive (%s). stats=%s", reason, cycle_stats)
        if notify_telegram and target_cfg.has_telegram and not dry_run and not mock:
            send_telegram_message(
                target_cfg,
                f"ℹ️ [Education Reels] No pending Reels in Drive ({reason}). Add new folders under `education reels/`!",
            )
        return {
            "status": "ALL_UPLOADED" if edu_exists else "NO_EDU_FOLDER",
            "cycle_stats": cycle_stats,
            "tracker_csv": str(tracker_csv),
        }

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    stem = re.sub(r"[^a-zA-Z0-9_-]", "_", item.folder_name) or "edu_reel"
    job_dir = settings.output_dir / f"edu_{item.category_folder_name}_{stem}_{stamp}"
    work_dir = job_dir / "_work"
    dl_dir = work_dir / "dl"
    work_dir.mkdir(parents=True, exist_ok=True)

    src_video, info_text = download_education_reel(settings, item, dl_dir)
    ffmpeg_exe = resolve_ffmpeg_exe(settings)
    src_probe = _probe_video_streams(ffmpeg_exe, src_video)
    dur_sec = max(2.0, float(src_probe["duration_sec"] or 30.0))

    parsed = parse_2d_reel_info(info_text, fallback_title=item.folder_name)
    hashtags = sanitize_hashtags(parsed.hashtags, "motivational", language="en")
    caption_body = strip_editorial_metadata(parsed.caption_body)
    tag_str = " ".join(f"#{t.lstrip('#')}" for t in hashtags)
    full_caption = f"{caption_body}\n\n{tag_str}".strip()

    # Preserve original narration/SFX/BGM untouched; remux faststart for Instagram streaming
    final_mp4 = job_dir / f"{stem}_ready.mp4"
    can_copy = str(src_probe.get("video_codec") or "") == "h264" and str(src_probe.get("audio_codec") or "") == "aac"
    if can_copy:
        proc = subprocess.run(
            [ffmpeg_exe, "-y", "-loglevel", "error", "-i", str(src_video), "-c", "copy", "-movflags", "+faststart", str(final_mp4)],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode != 0 or not final_mp4.exists():
            shutil.copy2(src_video, final_mp4)
    else:
        proc = subprocess.run(
            [
                ffmpeg_exe, "-y", "-loglevel", "error", "-i", str(src_video),
                "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2",
                "-movflags", "+faststart", str(final_mp4),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode != 0 or not final_mp4.exists():
            raise RuntimeError(f"FFmpeg Education Reel remux failed: {(proc.stderr or '')[-400:]}")

    cover_png = job_dir / "cover.png"
    _extract_video_cover_frame(ffmpeg_exe, final_mp4, cover_png)
    mp4_info = verify_mp4(final_mp4, settings)
    shutil.rmtree(work_dir, ignore_errors=True)

    cand = QuoteCandidate(
        pillar="motivational",
        hook=parsed.quote[:100],
        payoff="",
        visual_prompt=f"Drive education_reels/{item.category_folder_name}/{item.folder_name}",
        audio_mood="original_edu_audio",
        mood="motivational",
        caption=caption_body,
        hashtags=hashtags,
    )
    audio_meta = AudioTrack(
        audio_id=f"edureel:{item.folder_id}",
        source="synthetic",
        title="Original Education Reel Audio",
        duration_ms=int(round(dur_sec * 1000)),
    )
    reel_id = db.create_reel(
        candidate=cand,
        audio=audio_meta,
        critic_score=9.5,
        is_trial=is_trial,
        status=("DRY_RUN" if dry_run else "RENDERED"),
    )
    db.update_reel(reel_id, video_path=str(final_mp4), cover_path=str(cover_png))

    if dry_run:
        return {
            "status": "DRY_RUN",
            "reel_id": reel_id,
            "category": item.category_folder_name,
            "folder_name": item.folder_name,
            "video_file_name": item.video_file_name,
            "title": parsed.quote,
            "caption": caption_body,
            "hashtags": hashtags,
            "cycle_number": item.cycle_number,
            "categories_covered_in_cycle": item.categories_covered_in_cycle,
            "total_categories": item.total_categories,
            "video_path": str(final_mp4),
            "cover_path": str(cover_png),
            "tracker_csv": str(tracker_csv),
            "mp4_info": mp4_info,
        }

    media_id, container_id, published_as_trial, permalink = _upload_and_publish_reel(
        target_cfg,
        db,
        reel_id=reel_id,
        video_path=final_mp4,
        cover_path=cover_png,
        full_caption=full_caption,
        use_trial=is_trial,
        audio_id=None,
        audio_source="synthetic",
        use_native_ig_audio=False,
    )
    db.record_drive_edit(
        folder_id=item.folder_id,
        folder_name=f"{item.category_folder_name}/{item.folder_name}",
        category_name=f"edu_reel:{item.category_folder_name}",
        edit_style="education_drive_reel",
        destination="machines",
        music_title="original_edu_audio",
        video_path=str(final_mp4),
    )
    write_education_tracker_csv(db, tracker_csv)

    new_covered = min(item.total_categories, item.categories_covered_in_cycle + 1)
    if notify_telegram and target_cfg.has_telegram and not mock:
        send_telegram_message(
            target_cfg,
            f"✅ [PUBLISHED Education Reel #{reel_id}]\n"
            f"Category: {item.category_folder_name} (Cycle #{item.cycle_number} · {new_covered}/{item.total_categories} categories covered)\n"
            f"Folder: education reels/{item.category_folder_name}/{item.folder_name}\n"
            f"Link: {permalink or f'Media ID {media_id}'}\n\n"
            f"{full_caption}",
        )

    return {
        "status": "PUBLISHED",
        "reel_id": reel_id,
        "category": item.category_folder_name,
        "folder_id": item.folder_id,
        "folder_name": item.folder_name,
        "video_file_name": item.video_file_name,
        "title": parsed.quote,
        "ig_media_id": media_id,
        "ig_container_id": container_id,
        "is_trial": published_as_trial,
        "permalink": permalink,
        "caption": caption_body,
        "hashtags": hashtags,
        "cycle_number": item.cycle_number,
        "categories_covered_in_cycle": new_covered,
        "total_categories": item.total_categories,
        "video_path": str(final_mp4),
        "cover_path": str(cover_png),
        "tracker_csv": str(tracker_csv),
        "mp4_info": mp4_info,
    }

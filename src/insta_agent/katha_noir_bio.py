"""Autonomous 4x/day Real Stories publisher for Katha Noir (`@katha.noir79`).

Publishes 3 Biographies + 1 Documentary per day from:
- `AI Reel Agent Content / Real Stories / Biography / <Person>/`
- `AI Reel Agent Content / Real Stories / Real Documentaries / <Topic>/`

- Seeds all 21 already-published/TEST biography folders so no item is ever re-uploaded.
- Preserves original narration & BGM audio untouched (`-c copy -movflags +faststart` with H.264/AAC fallback).
- Uses `parse_2d_reel_info()` for clean captions/hashtags, falling back to Gemini-generated
  Roman Hindi Katha Noir copy when a folder has only the video MP4.
- Tracks every upload in persistent SQLite `drive_edit_history` (synced to Cloudflare R2 `stories` DB)
  AND exports `data/katha_noir_biography_tracker.csv` locally.
"""

from __future__ import annotations

import csv
import json
import logging
import re
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from google import genai
from google.genai import types

from insta_agent.config import Settings, resolve_ffmpeg_exe
from insta_agent.db import Database
from insta_agent.drive_queue import (
    choose_next_katha_biography,
    download_katha_biography,
    ensure_seeded_katha_biographies,
)
from insta_agent.ideation import sanitize_hashtags
from insta_agent.models import AudioTrack, QuoteCandidate
from insta_agent.notifier import send_telegram_message
from insta_agent.pipeline import _upload_and_publish_reel
from insta_agent.realsarcastic_drive import parse_2d_reel_info, strip_editorial_metadata
from insta_agent.renderer import _extract_video_cover_frame, verify_mp4
from insta_agent.upload_reel import _probe_video_streams

logger = logging.getLogger(__name__)


def write_katha_biography_tracker_csv(db: Database, csv_path: Path) -> Path:
    """Export a readable CSV tracking every uploaded/seeded Katha Noir biography & documentary."""
    rows: list[tuple[str, str, str, str, str]] = []
    with db._connect() as conn:  # noqa: SLF001 - intentional internal export
        cur = conn.execute(
            """
            SELECT created_at, category_name, folder_name, folder_id
            FROM drive_edit_history
            WHERE category_name IN ('katha_bio', 'katha_doc')
            ORDER BY created_at ASC, id ASC
            """
        )
        for created_at, category_name, folder_name, folder_id in cur.fetchall():
            ctype = "documentary" if str(category_name or "") == "katha_doc" else "biography"
            rows.append((str(created_at or ""), ctype, str(folder_name or ""), str(folder_id or ""), "UPLOADED"))

    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["uploaded_at", "content_type", "folder_name", "folder_id", "status"])
        writer.writerows(rows)
    return csv_path


def _generate_biography_caption(
    settings: Settings,
    person_name: str,
    *,
    content_type: str = "biography",
    mock: bool = False,
) -> tuple[str, list[str]]:
    """Generate a concise 2-3 line Roman Hindi Katha Noir caption + 5 hashtags."""
    is_doc = str(content_type or "").strip().lower().startswith("doc")
    display_name = re.sub(r"[-_]+", " ", (person_name or "").strip()).strip() or ("Real Event" if is_doc else "Legend")
    slug_tag = re.sub(r"[^A-Za-z0-9]", "", display_name)
    if is_doc:
        fallback_tags = [t for t in (slug_tag, "Documentary", "RealStory", "KathaNoir", "TrueEvents") if len(t) >= 2][:5]
        fallback_caption = (
            f"{display_name} — ek aisi asli ghatna jisne itihaas badal diya.\n\n"
            f"Is kahani ka sabse bada turning point aapko kaunsa laga? Comment mein batao! 👇"
        )
    else:
        fallback_tags = [t for t in (slug_tag, "Biography", "RealStory", "Inspiration", "KathaNoir") if len(t) >= 2][:5]
        fallback_caption = (
            f"{display_name} ki asli kahani — sangharsh se safalta tak ka ek aisa safar jo dil chhoo jaata hai.\n\n"
            f"Aapko {display_name} ki sabse pasandeeda baat kya lagti hai? Comment mein batao! 👇"
        )
    if mock or not settings.has_gemini:
        return fallback_caption, fallback_tags

    if is_doc:
        prompt = (
            f"Write a short, gripping Instagram Reel caption in Roman Hindi (Hinglish) for a mini-documentary Reel about '{display_name}' "
            f"posted on @katha.noir79 (Katha Noir — Real Stories, Biographies & Documentaries).\n"
            "Requirements:\n"
            "- 2 to 3 crisp, respectful, factually accurate lines capturing what happened and why it mattered.\n"
            "- Do NOT invent unverified anecdotes or sensationalize.\n"
            "- End with a short comment-provoking question.\n"
            "- No hashtags inside the caption text.\n"
            "- Return STRICT JSON ONLY: {\"caption\": \"...\", \"hashtags\": [\"tag1\", \"tag2\", \"tag3\", \"tag4\", \"tag5\"]}\n"
            "- Each hashtag must be alphanumeric without '#', and include the topic + Documentary + RealStory + KathaNoir."
        )
    else:
        prompt = (
            f"Write a short, emotional Instagram Reel caption in Roman Hindi (Hinglish) for a biography video about '{display_name}' "
            f"posted on the channel @katha.noir79 (Katha Noir — Real Stories & Biographies).\n"
            "Requirements:\n"
            "- 2 to 3 crisp lines highlighting their real struggle and iconic legacy. Stick strictly to verified facts; do NOT invent unverified jobs or anecdotes.\n"
            "- End with a short comment-provoking question.\n"
            "- No hashtags inside the caption text.\n"
            "- Return STRICT JSON ONLY: {\"caption\": \"...\", \"hashtags\": [\"tag1\", \"tag2\", \"tag3\", \"tag4\", \"tag5\"]}\n"
            "- Each hashtag must be alphanumeric without '#', and include the person's name + Biography + RealStory."
        )
    try:
        client = genai.Client(api_key=settings.gemini_api_key)
        model_name = settings.gemini_utility_model or "gemini-3.5-flash-lite"
        resp = client.models.generate_content(
            model=model_name,
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=0.7,
                response_mime_type="application/json",
            ),
        )
        raw = (resp.text or "").strip()
        data = json.loads(raw)
        cap = strip_editorial_metadata(str(data.get("caption") or "").strip())
        raw_tags = data.get("hashtags") or []
        cleaned_tags: list[str] = []
        seen: set[str] = set()
        for t in raw_tags:
            tok = re.sub(r"[^A-Za-z0-9_]", "", str(t).lstrip("#")).strip()
            low = tok.lower()
            if len(tok) >= 2 and low not in seen:
                seen.add(low)
                cleaned_tags.append(tok)
            if len(cleaned_tags) >= 5:
                break
        if cap:
            return cap, (cleaned_tags or fallback_tags)
    except Exception as exc:
        logger.warning("Gemini biography caption generation failed for '%s' (%s); using fallback.", display_name, exc)

    return fallback_caption, fallback_tags


def _prepare_cover_png(ffmpeg_exe: str, cover_src: Path | None, video_path: Path, cover_png: Path) -> Path:
    """Convert Drive cover image to PNG when available, otherwise extract a frame from the video."""
    if cover_src is not None and cover_src.exists() and cover_src.stat().st_size > 1000:
        if cover_src.suffix.lower() == ".png":
            shutil.copy2(cover_src, cover_png)
            return cover_png
        try:
            from PIL import Image

            with Image.open(cover_src) as im:
                im.convert("RGB").save(cover_png, format="PNG")
            if cover_png.exists() and cover_png.stat().st_size > 1000:
                return cover_png
        except Exception as exc:
            logger.warning("Pillow cover conversion failed (%s); trying ffmpeg.", exc)
            proc = subprocess.run(
                [ffmpeg_exe, "-y", "-loglevel", "error", "-i", str(cover_src), str(cover_png)],
                capture_output=True,
                text=True,
                check=False,
            )
            if proc.returncode == 0 and cover_png.exists() and cover_png.stat().st_size > 1000:
                return cover_png
    _extract_video_cover_frame(ffmpeg_exe, video_path, cover_png)
    return cover_png


def run_katha_noir_biography_publish(
    settings: Settings,
    db: Database,
    *,
    content_type: str = "biography",
    folder_override: str = "",
    dry_run: bool = False,
    is_trial: bool = False,
    mock: bool = False,
    notify_telegram: bool = True,
    force: bool = False,
) -> dict[str, Any]:
    """Pick the next unuploaded Katha Noir biography or documentary from Drive `Real Stories/` and publish."""
    eff_type = "documentary" if str(content_type or "").strip().lower().startswith("doc") else "biography"
    is_doc = eff_type == "documentary"
    label_title = "Documentary" if is_doc else "Biography"
    db_category = "katha_doc" if is_doc else "katha_bio"
    db_style = "katha_noir_documentary" if is_doc else "katha_noir_biography"
    db_music = "original_doc_audio" if is_doc else "original_bio_audio"
    dir_prefix = "katha_doc" if is_doc else "katha_bio"

    target_cfg = settings.for_edit_destination("stories")
    ensure_seeded_katha_biographies(db)

    stories_exists, item = choose_next_katha_biography(
        settings,
        db,
        content_type=eff_type,  # type: ignore[arg-type]
        folder_override=folder_override,
        force=force,
    )
    tracker_csv = settings.data_dir / "katha_noir_biography_tracker.csv"
    write_katha_biography_tracker_csv(db, tracker_csv)

    if not stories_exists or item is None:
        subfolder_hint = "Real Stories/Real Documentaries/" if is_doc else "Real Stories/Biography/"
        reason = f"{subfolder_hint} folder not found" if not stories_exists else f"all {eff_type} reels uploaded"
        logger.info("No pending Katha Noir %s in Drive (%s).", eff_type, reason)
        if notify_telegram and target_cfg.has_telegram and not dry_run and not mock:
            send_telegram_message(
                target_cfg,
                f"ℹ️ [Katha Noir] No pending {eff_type} reels in Drive ({reason}). Add new folders under `{subfolder_hint}`!",
            )
        return {
            "status": "ALL_UPLOADED" if stories_exists else "NO_STORIES_FOLDER",
            "content_type": eff_type,
            "tracker_csv": str(tracker_csv),
        }

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    stem = re.sub(r"[^a-zA-Z0-9_-]", "_", item.folder_name) or eff_type
    job_dir = settings.output_dir / f"{dir_prefix}_{stem}_{stamp}"
    work_dir = job_dir / "_work"
    dl_dir = work_dir / "dl"
    work_dir.mkdir(parents=True, exist_ok=True)

    src_video, caption_text, drive_cover = download_katha_biography(settings, item, dl_dir)
    ffmpeg_exe = resolve_ffmpeg_exe(settings)
    src_probe = _probe_video_streams(ffmpeg_exe, src_video)
    dur_sec = max(2.0, float(src_probe.get("duration_sec") or 30.0))

    parsed_title = re.sub(r"[-_]+", " ", item.folder_name).strip()
    caption_body = ""
    raw_hashtags: list[str] = []
    if caption_text.strip():
        parsed = parse_2d_reel_info(caption_text, fallback_title=item.folder_name)
        candidate_body = strip_editorial_metadata(parsed.caption_body)
        bare_folder = re.sub(r"[-_\s]+", "", item.folder_name).lower()
        bare_body = re.sub(r"[-_\s]+", "", candidate_body).lower()
        if candidate_body and bare_body != bare_folder:
            caption_body = candidate_body
            raw_hashtags = list(parsed.hashtags or [])
            parsed_title = parsed.quote or parsed_title

    if not caption_body:
        caption_body, raw_hashtags = _generate_biography_caption(
            target_cfg,
            item.folder_name,
            content_type=eff_type,
            mock=mock,
        )

    hashtags = sanitize_hashtags(raw_hashtags, "motivational", language="hi")[:5]
    tag_str = " ".join(f"#{t.lstrip('#')}" for t in hashtags)
    full_caption = f"{caption_body}\n\n{tag_str}".strip()

    # Preserve original narration + BGM untouched; remux faststart for Instagram streaming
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
            raise RuntimeError(f"FFmpeg Katha Noir {eff_type} remux failed: {(proc.stderr or '')[-400:]}")

    cover_png = job_dir / "cover.png"
    _prepare_cover_png(ffmpeg_exe, drive_cover, final_mp4, cover_png)
    mp4_info = verify_mp4(final_mp4, settings)
    shutil.rmtree(work_dir, ignore_errors=True)

    cand = QuoteCandidate(
        pillar="motivational",
        hook=parsed_title[:100],
        payoff="",
        visual_prompt=f"Drive Real Stories/{item.bucket_folder_name or label_title}/{item.folder_name}",
        audio_mood=db_music,
        mood="motivational",
        caption=caption_body,
        hashtags=hashtags,
    )
    audio_meta = AudioTrack(
        audio_id=f"{db_category}:{item.folder_id}",
        source="synthetic",
        title=f"{parsed_title} {label_title} Audio"[:80],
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
            "content_type": eff_type,
            "reel_id": reel_id,
            "folder_id": item.folder_id,
            "folder_name": item.folder_name,
            "bucket_folder_name": item.bucket_folder_name,
            "video_file_name": item.video_file_name,
            "used_drive_cover": drive_cover is not None,
            "used_drive_caption": bool(caption_text.strip()),
            "title": parsed_title,
            "caption": caption_body,
            "hashtags": hashtags,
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
        folder_name=item.folder_name,
        category_name=db_category,
        edit_style=db_style,
        destination="stories",
        music_title=db_music,
        video_path=str(final_mp4),
    )
    write_katha_biography_tracker_csv(db, tracker_csv)

    if notify_telegram and target_cfg.has_telegram and not mock:
        send_telegram_message(
            target_cfg,
            f"✅ [PUBLISHED Katha Noir {label_title} #{reel_id}]\n"
            f"Folder: Real Stories/{item.bucket_folder_name or label_title}/{item.folder_name}\n"
            f"Link: {permalink or f'Media ID {media_id}'}\n\n"
            f"{full_caption}",
        )

    return {
        "status": "PUBLISHED",
        "content_type": eff_type,
        "reel_id": reel_id,
        "folder_id": item.folder_id,
        "folder_name": item.folder_name,
        "bucket_folder_name": item.bucket_folder_name,
        "video_file_name": item.video_file_name,
        "title": parsed_title,
        "ig_media_id": media_id,
        "ig_container_id": container_id,
        "is_trial": published_as_trial,
        "permalink": permalink,
        "caption": caption_body,
        "hashtags": hashtags,
        "video_path": str(final_mp4),
        "cover_path": str(cover_png),
        "tracker_csv": str(tracker_csv),
        "mp4_info": mp4_info,
    }

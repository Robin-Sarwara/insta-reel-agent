"""Autonomous daily Google Drive Reel publisher for Katha Noir (`@katha.noir79`).

Workflow (100% autonomous — zero Telegram interactive questions):
1. Locate today's `YYYY-MM-DD` (IST) folder inside `AI Reel Agent Content / Comic Stories`.
2. Download the ready narrated horror Reel MP4 (keeping its original Hindi narration + BGM
   100% intact) and the `script_and_caption` Google Doc.
3. Parse the story title, exact Instagram caption body, and 5 hashtags verbatim.
4. Remux/prepare cleanly for Instagram (`ensure_ig_compatible_mp4`, lossless copy when H.264/AAC),
   publish directly to `@katha.noir79`, record the Drive `file_id` for idempotency, and send ONE
   clean Telegram upload notification.
"""

from __future__ import annotations

import logging
import re
import shutil
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from insta_agent.config import Settings, resolve_ffmpeg_exe
from insta_agent.db import Database
from insta_agent.drive_queue import choose_next_daily_comic_story_reel, download_daily_drive_reel
from insta_agent.models import AudioTrack, QuoteCandidate
from insta_agent.notifier import send_telegram_message
from insta_agent.pipeline import _upload_and_publish_reel
from insta_agent.renderer import _extract_video_cover_frame, verify_mp4
from insta_agent.upload_reel import (
    ReelCaptionAnalyzerAgent,
    _clean_niche_hashtags,
    ensure_ig_compatible_mp4,
)

logger = logging.getLogger(__name__)

_CAPTION_HEADER_RE = re.compile(
    r"(?im)^(?:instagram\s+)?caption(?:\s*(?:&|and)\s*tags)?(?:\s*\([^)]*\))?\s*:?\s*$"
)
_INLINE_CAPTION_RE = re.compile(
    r"(?im)^(?:instagram\s+)?caption(?:\s*(?:&|and)\s*tags)?(?:\s*\([^)]*\))?\s*:\s*(.+)$"
)
_SECTION_STOP_RE = re.compile(
    r"(?im)^(?:"
    r"#{1,6}\s+\S|"
    r"[-*]\s*\[[ xX]\]|"
    r"(?:(?:#{1,6}\s*|\*{1,2})*)(?:"
    r"full\s+(?:hindi|hinglish|english)?\s*script\b|"
    r"script\b|"
    r"narration\b|"
    r"voiceover\b|"
    r"visual\s+beats?\b|"
    r"(?:\d+\.\s*)?panel\s+\d+\b|"
    r"(?:pinned|first|pin)\s+comment\b|"
    r"upload\s+(?:info|details?|notes?)\b|"
    r"posting\s+(?:time|suggestion|notes?)\b|"
    r"(?:best|post)\s+time\b|"
    r"(?:qc|quality\s+check)\s*(?:\([^)]*\))?\s*:|"
    r"(?:music|video|audio|notes?|note)\s*(?:\([^)]*\))?\s*:|"
    r"(?:hash)?tags?\s*:|"
    r"---+$"
    r"))"
)


@dataclass(frozen=True)
class ParsedComicStoryCopy:
    title: str
    caption_body: str
    hashtags: list[str]


def _extract_caption_and_hashtags(raw_caption: str) -> tuple[str, list[str]]:
    tags: list[str] = []
    seen: set[str] = set()
    for m in re.finditer(r"#([A-Za-z0-9_]+)", raw_caption or ""):
        tok = m.group(1).strip()
        low = tok.lower()
        if len(tok) >= 2 and low not in seen:
            seen.add(low)
            tags.append(tok)
        if len(tags) >= 5:
            break

    cleaned_lines: list[str] = []
    for ln in (raw_caption or "").splitlines():
        stripped = ln.strip()
        if not stripped:
            cleaned_lines.append("")
            continue
        no_tail = re.sub(r"(?:\s+#[A-Za-z0-9_]+)+\s*$", "", stripped).strip()
        if no_tail and not re.fullmatch(r"(?:#[A-Za-z0-9_]+\s*)+", no_tail):
            cleaned_lines.append(no_tail)
    body = re.sub(r"\n{3,}", "\n\n", "\n".join(cleaned_lines)).strip()
    if not body:
        body = re.sub(r"#[A-Za-z0-9_]+", "", raw_caption or "").strip()
    return body, tags


def parse_comic_story_script_and_caption(raw_text: str) -> ParsedComicStoryCopy | None:
    """Parse story title, Instagram caption body, and hashtags from `script_and_caption`."""
    text = (raw_text or "").lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not text:
        return None

    lines = text.splitlines()
    title = next((ln.strip() for ln in lines if ln.strip()), "Katha Noir Story")

    caption_chunk = ""
    hdr_match = _CAPTION_HEADER_RE.search(text)
    if hdr_match:
        tail = text[hdr_match.end() :].lstrip("\n")
        collected: list[str] = []
        for ln in tail.splitlines():
            st = ln.strip()
            if collected and _SECTION_STOP_RE.match(st):
                break
            if not collected and not st:
                continue
            if not collected and _SECTION_STOP_RE.match(st):
                break
            collected.append(ln)
        caption_chunk = "\n".join(collected).strip()
    else:
        inl_match = _INLINE_CAPTION_RE.search(text)
        if inl_match:
            caption_chunk = inl_match.group(1).strip()

    if not caption_chunk:
        return None

    caption_body, hashtags = _extract_caption_and_hashtags(caption_chunk)
    if not caption_body:
        return None
    return ParsedComicStoryCopy(
        title=title,
        caption_body=caption_body,
        hashtags=hashtags,
    )


def run_katha_noir_drive_publish(
    settings: Settings,
    db: Database,
    *,
    date_str: str = "",
    file_name_override: str = "",
    dry_run: bool = False,
    is_trial: bool = False,
    mock: bool = False,
    notify_telegram: bool = True,
    force: bool = False,
) -> dict[str, object]:
    """Autonomously publish today's ready `Comic Stories/<YYYY-MM-DD>` Reel to `@katha.noir79`."""
    target_cfg = settings.for_edit_destination("stories")
    resolved_date, folder_exists, item = choose_next_daily_comic_story_reel(
        settings,
        db,
        date_str=date_str,
        file_name_override=file_name_override,
        force=force,
    )
    if not folder_exists:
        logger.warning("No Google Drive folder found for Comic Stories/%s", resolved_date)
        if notify_telegram and settings.has_telegram and not dry_run and not mock:
            send_telegram_message(
                settings,
                f"⚠️ [Katha Noir] No Drive folder found for {resolved_date} under Comic Stories/.",
            )
        return {"status": "NO_DATE_FOLDER", "date": resolved_date}

    if item is None:
        logger.info("No pending Reel left for Comic Stories/%s.", resolved_date)
        return {"status": "ALREADY_PUBLISHED", "date": resolved_date}

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    stem = re.sub(r"[^a-zA-Z0-9_-]", "_", Path(item.file_name).stem) or "story_reel"
    job_dir = settings.output_dir / f"katha_noir_{resolved_date}_{stem}_{stamp}"
    work_dir = job_dir / "_work"
    dl_dir = work_dir / "dl"
    work_dir.mkdir(parents=True, exist_ok=True)

    src_video, doc_text, _vo = download_daily_drive_reel(settings, item, dl_dir)
    ffmpeg_exe = resolve_ffmpeg_exe(settings)
    ready_mp4 = job_dir / f"{stem}_ready.mp4"
    cover_png = job_dir / "cover.png"

    # Keep original Hindi narration + dark horror BGM 100% untouched (lossless copy when H.264/AAC)
    ensure_ig_compatible_mp4(ffmpeg_exe, src_video, ready_mp4)
    _extract_video_cover_frame(ffmpeg_exe, ready_mp4, cover_png)
    mp4_info = verify_mp4(ready_mp4, settings)
    dur_sec = float(mp4_info["duration_sec"] or 60.0)

    parsed = parse_comic_story_script_and_caption(doc_text)
    if parsed is not None:
        story_title = parsed.title
        caption_body = parsed.caption_body
        hashtags = parsed.hashtags or _clean_niche_hashtags([], "katha noir comic story")
    else:
        logger.info("script_and_caption missing/unparseable for %s; using video analyzer fallback.", item.file_name)
        meta = ReelCaptionAnalyzerAgent.analyze(
            target_cfg,
            video_path=ready_mp4,
            user_note=f"Katha Noir | Hindi horror comic story {resolved_date} | {item.file_name}",
            ffmpeg_exe=ffmpeg_exe,
            work_dir=work_dir / "_caption_ai",
            mock=mock,
        )
        story_title = meta.hook_summary or f"Katha Noir {resolved_date}"
        caption_body = meta.caption.strip()
        hashtags = _clean_niche_hashtags(meta.hashtags, "katha noir hindi story")

    shutil.rmtree(work_dir, ignore_errors=True)

    tag_str = " ".join(f"#{t.lstrip('#')}" for t in hashtags[:5])
    full_caption = f"{caption_body}\n\n{tag_str}".strip()

    candidate = QuoteCandidate(
        pillar="emotional",
        hook=story_title[:100],
        payoff="",
        visual_prompt=f"Drive Comic Stories/{resolved_date}/{item.file_name}",
        audio_mood="horror_narration",
        mood="horror",
        caption=caption_body,
        hashtags=hashtags[:5],
    )
    audio = AudioTrack(
        audio_id="original_story_audio",
        source="local",
        title=story_title[:80],
        duration_ms=int(round(dur_sec * 1000)),
    )
    reel_id = db.create_reel(
        candidate=candidate,
        audio=audio,
        critic_score=9.0,
        is_trial=is_trial,
        status=("DRY_RUN" if dry_run else "RENDERED"),
    )
    db.update_reel(reel_id, video_path=str(ready_mp4), cover_path=str(cover_png))

    if dry_run:
        return {
            "status": "DRY_RUN",
            "reel_id": reel_id,
            "date": resolved_date,
            "file_name": item.file_name,
            "story_title": story_title,
            "video_path": str(ready_mp4),
            "cover_path": str(cover_png),
            "caption": caption_body,
            "hashtags": hashtags[:5],
            "mp4_info": mp4_info,
        }

    media_id, container_id, published_as_trial, permalink = _upload_and_publish_reel(
        target_cfg,
        db,
        reel_id=reel_id,
        video_path=ready_mp4,
        cover_path=cover_png,
        full_caption=full_caption,
        use_trial=is_trial,
        audio_id=None,
        audio_source="local",
        use_native_ig_audio=False,
    )
    db.record_drive_edit(
        folder_id=item.file_id,
        folder_name=f"{resolved_date}/{item.file_name}",
        category_name="Comic Stories",
        edit_style="comic_story_drive",
        destination="stories",
        music_title=story_title[:80],
        video_path=str(ready_mp4),
    )

    if notify_telegram and settings.has_telegram and not mock:
        send_telegram_message(
            settings,
            f"✅ [PUBLISHED Reel #{reel_id} | Katha Noir]\n"
            f"Story: {story_title}\n"
            f"Folder: Comic Stories/{resolved_date}/{item.file_name}\n"
            f"Link: {permalink or f'Media ID {media_id}'}\n\n"
            f"{full_caption}",
        )

    return {
        "status": "PUBLISHED",
        "reel_id": reel_id,
        "date": resolved_date,
        "file_name": item.file_name,
        "story_title": story_title,
        "ig_media_id": media_id,
        "ig_container_id": container_id,
        "is_trial": published_as_trial,
        "permalink": permalink,
        "caption": caption_body,
        "hashtags": hashtags[:5],
        "video_path": str(ready_mp4),
        "cover_path": str(cover_png),
        "mp4_info": mp4_info,
    }

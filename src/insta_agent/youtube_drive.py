"""Autonomous Google Drive -> YouTube publisher with rich metadata parsing (JSON / Doc / TXT)."""

from __future__ import annotations

import json
import logging
import re
import shutil
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from insta_agent.config import Settings
from insta_agent.db import Database
from insta_agent.drive_queue import (
    choose_next_daily_youtube_video,
    download_youtube_job_assets,
    is_drive_available,
)
from insta_agent.notifier import send_telegram_message
from insta_agent.youtube import detect_is_youtube_short, sanitize_youtube_tags, upload_youtube_video
from insta_agent.youtube_seo import optimize_youtube_seo_metadata

logger = logging.getLogger(__name__)

CATEGORY_NAME_TO_ID: dict[str, str] = {
    "film": "1",
    "animation": "1",
    "autos": "2",
    "vehicles": "2",
    "cars": "2",
    "bikes": "2",
    "music": "10",
    "pets": "15",
    "animals": "15",
    "sports": "17",
    "travel": "19",
    "events": "19",
    "gaming": "20",
    "people": "22",
    "blogs": "22",
    "comedy": "23",
    "entertainment": "24",
    "news": "25",
    "howto": "26",
    "style": "26",
    "education": "27",
    "science": "28",
    "tech": "28",
    "technology": "28",
}


@dataclass(frozen=True)
class ParsedYouTubeMetadata:
    title: str
    description: str = ""
    tags: list[str] = field(default_factory=list)
    privacy_status: str = "public"
    category_id: str = "22"
    made_for_kids: bool = False


def _resolve_category_id(raw: object, default_id: str = "22") -> str:
    txt = str(raw or "").strip().lower()
    if not txt:
        return default_id
    if txt.isdigit():
        return txt
    for key, cid in CATEGORY_NAME_TO_ID.items():
        if key in txt:
            return cid
    return default_id


def _parse_bool(raw: object, default: bool = False) -> bool:
    if isinstance(raw, bool):
        return raw
    txt = str(raw or "").strip().lower()
    if txt in {"true", "yes", "1", "y"}:
        return True
    if txt in {"false", "no", "0", "n"}:
        return False
    return default


def _human_title_from_filename(filename: str) -> str:
    stem = Path(filename).stem
    stem = re.sub(r"[_-]+", " ", stem).strip()
    return stem[:95].title() if stem else "Untitled Video"


def _split_tags_string(raw: str) -> list[str]:
    if not raw:
        return []
    # Support comma-separated keywords, space-separated #hashtags, or semicolon lists
    if "," in raw or ";" in raw:
        parts = re.split(r"[,;]+", raw)
        return sanitize_youtube_tags([p.strip() for p in parts if p.strip()])
    hashtags = re.findall(r"#([A-Za-z0-9_]+)", raw)
    if hashtags:
        return sanitize_youtube_tags(hashtags)
    return sanitize_youtube_tags([p.strip() for p in raw.split() if p.strip()])


def _parse_json_entry(
    data: dict,
    *,
    video_filename: str,
    default_privacy: str,
    default_category_id: str,
    default_made_for_kids: bool,
) -> ParsedYouTubeMetadata:
    title = str(data.get("title") or "").strip() or _human_title_from_filename(video_filename)
    desc = str(data.get("description") or data.get("caption") or "").strip()
    raw_tags = data.get("tags") or data.get("keywords") or data.get("hashtags") or []
    tags = sanitize_youtube_tags(raw_tags) if isinstance(raw_tags, list) else _split_tags_string(str(raw_tags))
    privacy = str(data.get("privacy") or data.get("privacy_status") or data.get("visibility") or default_privacy).strip().lower()
    if privacy not in {"public", "unlisted", "private"}:
        privacy = default_privacy
    cat_id = _resolve_category_id(data.get("category_id") or data.get("category"), default_category_id)
    kids = _parse_bool(data.get("made_for_kids"), default_made_for_kids)
    return ParsedYouTubeMetadata(
        title=title[:100],
        description=desc[:5000],
        tags=tags,
        privacy_status=privacy,
        category_id=cat_id,
        made_for_kids=kids,
    )


def _select_multi_video_section(text: str, *, video_filename: str, slot_index: int) -> str:
    """Extract the matching section from a multi-video Google Doc (`Video 1`, `Short 2`, filename header)."""
    pattern = re.compile(r"(?im)^(?:===+\s*)?(?:video|short|reel)\s+(\d+)\b[^\n]*$|^---+\s*$")
    matches = list(re.finditer(r"(?im)^(?:#+\s*)?(?:video|short|reel)\s+(\d+)\b[^\n]*$", text))
    if len(matches) <= 1:
        # Also check exact filename section match
        fn_stem = Path(video_filename).stem.lower()
        if fn_stem and fn_stem in text.lower() and not matches:
            return text
        return text

    sections: dict[int, str] = {}
    for i, m in enumerate(matches):
        num = int(m.group(1))
        end_pos = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        sections[num] = text[m.start() : end_pos].strip()

    if slot_index in sections:
        return sections[slot_index]
    fn_stem = Path(video_filename).stem.lower()
    for sec in sections.values():
        if fn_stem and fn_stem in sec.lower():
            return sec
    return sections[sorted(sections.keys())[0]]


def _extract_markdown_sections(text: str) -> dict[str, str]:
    """Parse `## Heading` sections from Markdown metadata files like `youtube_info.md`."""
    matches = list(re.finditer(r"(?m)^##\s+(.+?)\s*$", text))
    if not matches:
        return {}
    sections: dict[str, str] = {}
    for i, m in enumerate(matches):
        heading = m.group(1).strip().lower()
        end_pos = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        body = text[m.end() : end_pos].strip()
        if heading and heading not in sections:
            sections[heading] = body
    return sections


def _find_md_section(sections: dict[str, str], prefixes: tuple[str, ...]) -> str:
    for key, val in sections.items():
        for pref in prefixes:
            if key == pref or key.startswith(pref + " ") or key.startswith(pref + "("):
                return val
    return ""


def parse_youtube_metadata(
    raw_text: str,
    *,
    video_filename: str,
    slot_index: int = 1,
    default_privacy: str = "public",
    default_category_id: str = "22",
    default_made_for_kids: bool = False,
) -> ParsedYouTubeMetadata:
    """Parse YouTube title, description, tags, visibility, category, and made_for_kids from JSON/MD/Doc/TXT."""
    text = (raw_text or "").lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not text:
        return ParsedYouTubeMetadata(
            title=_human_title_from_filename(video_filename),
            privacy_status=default_privacy,
            category_id=default_category_id,
            made_for_kids=default_made_for_kids,
        )

    # 1) Try JSON object or array
    if text.startswith("{") or text.startswith("["):
        try:
            obj = json.loads(text)
            if isinstance(obj, dict):
                return _parse_json_entry(
                    obj,
                    video_filename=video_filename,
                    default_privacy=default_privacy,
                    default_category_id=default_category_id,
                    default_made_for_kids=default_made_for_kids,
                )
            if isinstance(obj, list) and obj:
                chosen = None
                fn_low = video_filename.strip().lower()
                for entry in obj:
                    if isinstance(entry, dict) and str(entry.get("file") or entry.get("filename") or "").strip().lower() == fn_low:
                        chosen = entry
                        break
                if chosen is None:
                    idx = max(0, min(len(obj) - 1, slot_index - 1))
                    chosen = obj[idx] if isinstance(obj[idx], dict) else {}
                return _parse_json_entry(
                    chosen,
                    video_filename=video_filename,
                    default_privacy=default_privacy,
                    default_category_id=default_category_id,
                    default_made_for_kids=default_made_for_kids,
                )
        except Exception:
            pass

    # 2) Markdown heading format (`## Title`, `## Description`, `## Tags (comma list)`, `## Category`, `## Audience`)
    md_sections = _extract_markdown_sections(text)
    if md_sections and any(
        _find_md_section(md_sections, (k,)) for k in ("title", "youtube title", "description", "tags")
    ):
        raw_title = _find_md_section(md_sections, ("title", "youtube title"))
        title_line = next((ln.strip().strip('"').strip("'") for ln in raw_title.splitlines() if ln.strip()), "")
        desc = _find_md_section(md_sections, ("description", "youtube description", "caption"))
        hashtags_sec = _find_md_section(md_sections, ("hashtags",))
        if hashtags_sec:
            missing_ht = [
                ht for ht in re.findall(r"#[A-Za-z0-9_]+", hashtags_sec) if ht.lower() not in desc.lower()
            ]
            if missing_ht:
                desc = f"{desc}\n\n{' '.join(missing_ht)}".strip() if desc else " ".join(missing_ht)
        tags_raw = _find_md_section(md_sections, ("tags", "keywords"))
        tags_first = " ".join(ln.strip() for ln in tags_raw.splitlines() if ln.strip())
        tags = _split_tags_string(tags_first)
        if not tags and hashtags_sec:
            tags = _split_tags_string(hashtags_sec)
        if not tags and desc:
            tags = sanitize_youtube_tags(re.findall(r"#([A-Za-z0-9_]+)", desc))

        cat_raw = _find_md_section(md_sections, ("category", "youtube category"))
        cat_primary = cat_raw.split("(")[0].strip() if cat_raw else ""
        cat_id = _resolve_category_id(cat_primary or cat_raw, default_category_id)

        aud_raw = _find_md_section(md_sections, ("audience", "made for kids")).lower()
        kids = default_made_for_kids
        if "not made for kids" in aud_raw or "not for kids" in aud_raw:
            kids = False
        elif "made for kids" in aud_raw:
            kids = True

        priv_raw = _find_md_section(md_sections, ("privacy", "visibility")).strip().lower()
        privacy = priv_raw.split()[0] if priv_raw and priv_raw.split()[0] in {"public", "unlisted", "private"} else default_privacy

        return ParsedYouTubeMetadata(
            title=(title_line or _human_title_from_filename(video_filename))[:100],
            description=desc[:5000],
            tags=tags,
            privacy_status=privacy,
            category_id=cat_id,
            made_for_kids=kids,
        )

    # 3) Labeled text / Google Doc (supports multi-video sections!)
    section = _select_multi_video_section(text, video_filename=video_filename, slot_index=slot_index)

    def _get_single(labels: str) -> str:
        m = re.search(rf"(?im)^(?:{labels})\s*:\s*(.+)$", section)
        return m.group(1).strip() if m else ""

    title = _get_single(r"title|youtube\s+title")
    privacy_raw = _get_single(r"privacy|visibility|status").lower()
    privacy = privacy_raw if privacy_raw in {"public", "unlisted", "private"} else default_privacy
    cat_id = _resolve_category_id(_get_single(r"category|youtube\s+category"), default_category_id)
    kids = _parse_bool(_get_single(r"made\s+for\s+kids|for\s+kids|kids"), default_made_for_kids)

    # Multi-line Description extraction
    desc = ""
    desc_m = re.search(r"(?im)^(?:description|youtube\s+description|caption)\s*:\s*(.*)$", section)
    if desc_m:
        first_line = desc_m.group(1).strip()
        tail = section[desc_m.end() :]
        stop_re = re.compile(r"(?im)^(?:tags|keywords|hashtags|privacy|visibility|status|category|made\s+for\s+kids|for\s+kids|title|---+)\s*:?")
        collected = [first_line] if first_line else []
        for ln in tail.splitlines():
            if stop_re.match(ln.strip()):
                break
            collected.append(ln.rstrip())
        desc = "\n".join(collected).strip()

    # Tags / Keywords / Hashtags
    tags_raw = _get_single(r"tags|keywords|hashtags")
    tags = _split_tags_string(tags_raw)
    if not tags and desc:
        tags = sanitize_youtube_tags(re.findall(r"#([A-Za-z0-9_]+)", desc))

    if not title:
        # First non-empty line that doesn't look like a section marker
        for ln in section.splitlines():
            st = ln.strip()
            if st and not re.match(r"(?i)^(?:#+\s*)?(?:video|short|reel)\s+\d+", st) and ":" not in st[:18]:
                title = st
                break
    if not title:
        title = _human_title_from_filename(video_filename)

    return ParsedYouTubeMetadata(
        title=title[:100],
        description=desc[:5000],
        tags=tags,
        privacy_status=privacy,
        category_id=cat_id,
        made_for_kids=kids,
    )


def run_youtube_drive_publish(
    settings: Settings,
    db: Database,
    *,
    date_str: str = "",
    slot_index: int | None = None,
    file_name_override: str = "",
    privacy_override: str = "",
    dry_run: bool = False,
    force: bool = False,
    notify_telegram: bool = True,
    enable_seo_optimization: bool = True,
) -> dict[str, object]:
    """Autonomously pick today's next video from `YouTube/YYYY-MM-DD/` in Drive and publish to YouTube."""
    ok_drive, drive_err = is_drive_available(settings)
    if not ok_drive:
        return {"status": "DRIVE_UNAVAILABLE", "error": drive_err}

    resolved_date, folder_exists, job = choose_next_daily_youtube_video(
        settings,
        db,
        date_str=date_str,
        slot_index=slot_index,
        file_name_override=file_name_override,
        force=force,
    )
    if not folder_exists:
        return {
            "status": "NO_DATE_FOLDER",
            "date": resolved_date,
            "folder": f"{settings.youtube_drive_folder_name}/{resolved_date}",
        }
    if job is None:
        return {
            "status": "ALREADY_PUBLISHED",
            "date": resolved_date,
            "slot": slot_index,
            "file": file_name_override,
        }

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    work_dir = settings.output_dir / f"yt_{resolved_date}_{stamp}"
    work_dir.mkdir(parents=True, exist_ok=True)
    try:
        video_path, meta_text, thumb_path = download_youtube_job_assets(settings, job, work_dir)
        is_short, w, h, dur = detect_is_youtube_short(video_path)
        meta = parse_youtube_metadata(
            meta_text,
            video_filename=job.video_file_name,
            slot_index=job.slot_index,
            default_privacy=(privacy_override or settings.youtube_default_privacy).strip().lower(),
            default_category_id=settings.youtube_default_category_id,
            default_made_for_kids=settings.youtube_made_for_kids,
        )
        final_privacy = (privacy_override or meta.privacy_status or settings.youtube_default_privacy).strip().lower()
        final_title = meta.title
        final_desc = meta.description
        final_tags = meta.tags
        seo_info: dict[str, object] = {}
        if enable_seo_optimization:
            seo_info = optimize_youtube_seo_metadata(
                settings,
                title=meta.title,
                description=meta.description,
                tags=meta.tags,
                folder_name=job.date_folder_name,
                is_short=is_short,
            )
            final_title = str(seo_info.get("title") or meta.title)
            final_desc = str(seo_info.get("description") or meta.description)
            final_tags = list(seo_info.get("tags") or meta.tags)  # type: ignore[arg-type]

        if dry_run:
            return {
                "status": "DRY_RUN",
                "date": resolved_date,
                "folder": job.date_folder_name,
                "video_file_id": job.video_file_id,
                "video_file_name": job.video_file_name,
                "is_short": is_short,
                "dimensions": f"{w}x{h}",
                "duration_sec": dur,
                "title": final_title,
                "title_hashtags": seo_info.get("title_hashtags", []),
                "seo_search_query": seo_info.get("search_query", ""),
                "related_videos_analyzed": seo_info.get("related_videos_analyzed", 0),
                "description": final_desc,
                "tags": final_tags,
                "privacy_status": final_privacy,
                "category_id": meta.category_id,
                "has_thumbnail": thumb_path is not None,
            }

        res = upload_youtube_video(
            settings,
            video_path=video_path,
            title=final_title,
            description=final_desc,
            tags=final_tags,
            privacy_status=final_privacy,
            category_id=meta.category_id,
            made_for_kids=meta.made_for_kids,
            thumbnail_path=thumb_path,
            is_short=is_short,
            work_dir=work_dir,
        )

        # Record Drive video_file_id AND story_folder_id (when present) for strict idempotency
        db.record_drive_edit(
            folder_id=job.video_file_id,
            folder_name=f"{job.date_folder_name}/{job.video_file_name}",
            category_name="youtube_short" if res.is_short else "youtube_long",
            edit_style=f"youtube:{res.privacy_status}",
            destination="youtube",
            music_title=res.video_id,
            video_path=res.url,
        )
        if job.story_folder_id and job.story_folder_id != job.video_file_id:
            db.record_drive_edit(
                folder_id=job.story_folder_id,
                folder_name=job.date_folder_name,
                category_name="youtube_short" if res.is_short else "youtube_long",
                edit_style=f"youtube:{res.privacy_status}",
                destination="youtube",
                music_title=res.video_id,
                video_path=res.url,
            )

        if notify_telegram and settings.has_telegram:
            kind_badge = "YouTube Short" if res.is_short else "YouTube Video"
            msg = (
                f"✅ Published {kind_badge}!\n"
                f"• Title: {res.title}\n"
                f"• Visibility: {res.privacy_status}\n"
                f"• Tags: {len(final_tags)} · Thumbnail: {'yes' if res.thumbnail_uploaded else 'default'}\n"
                f"• Link: {res.url}"
            )
            send_telegram_message(settings, msg)

        return {
            "status": "PUBLISHED",
            "date": resolved_date,
            "video_file_id": job.video_file_id,
            "video_file_name": job.video_file_name,
            "youtube_video_id": res.video_id,
            "url": res.url,
            "is_short": res.is_short,
            "title": res.title,
            "title_hashtags": seo_info.get("title_hashtags", []),
            "seo_search_query": seo_info.get("search_query", ""),
            "related_videos_analyzed": seo_info.get("related_videos_analyzed", 0),
            "privacy_status": res.privacy_status,
            "category_id": res.category_id,
            "tags_count": len(final_tags),
            "thumbnail_uploaded": res.thumbnail_uploaded,
        }
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)

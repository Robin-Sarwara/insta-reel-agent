"""Long-Form YouTube Biopic Documentary Assembler & Publisher ($0.00 local/CI FFmpeg pipeline).

Reads a complete biopic kit from Google Drive (`youtube content/biopics/<Person>/`):
- Integration & Sync Guide (Google Doc / Markdown / TXT with chapters + beat table)
- YouTube Upload Details (Primary Title, Description + Timestamps, Tags, Category, Pinned Comment)
- Pre-mixed Master Audio MP3 + Hindi SRT Subtitles
- High-resolution scene images (`images/*.jpg|png|webp`)
- Custom 16:9 thumbnail

Assembles a broadcast-clean 1920x1080 @ 24fps H.264 High Profile MP4 with:
- Smooth sub-pixel Ken Burns motion (`Zoom In`, `Zoom Out`, `Pan Left`, `Pan Right`)
- Centered `0.4s` cross-dissolves between every storyline beat
- HarfBuzz-shaped Hindi Devanagari overlays via FFmpeg `libass` (Opening Title Card,
  Top-Left Chapter Pills, Top-Right Key Stat Badges, lower-third burned-in SRT subtitles)
- Untouched 48 kHz AAC stereo audio muxed directly from the master narration mix
"""

from __future__ import annotations

import logging
import re
import shutil
import subprocess
from collections import OrderedDict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image

from insta_agent.config import Settings, resolve_ffmpeg_exe
from insta_agent.db import Database
from insta_agent.drive_queue import (
    download_biopic_project_assets,
    is_drive_available,
    list_youtube_biopic_projects,
)
from insta_agent.notifier import send_telegram_message
from insta_agent.studio.media_analysts import probe_media_ffmpeg
from insta_agent.youtube import sanitize_youtube_tags, upload_youtube_video
from insta_agent.youtube_drive import _resolve_category_id
from insta_agent.youtube_seo import optimize_youtube_seo_metadata

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class BiopicChapter:
    number: int
    title: str
    start_sec: float
    end_sec: float
    top_left_overlay: str = ""
    key_stat_badge: str = ""


@dataclass(frozen=True)
class BiopicBeat:
    number: int
    start_sec: float
    end_sec: float
    duration_sec: float
    filename: str
    motion: str  # zoom_in | zoom_out | pan_left | pan_right | static
    cue: str = ""
    title_card: str = ""


@dataclass(frozen=True)
class BiopicTimelineSpec:
    width: int = 1920
    height: int = 1080
    fps: float = 24.0
    transition_sec: float = 0.4
    zoom_max: float = 1.06
    chapters: list[BiopicChapter] = field(default_factory=list)
    beats: list[BiopicBeat] = field(default_factory=list)

    @property
    def total_duration_sec(self) -> float:
        return max((b.end_sec for b in self.beats), default=0.0)


@dataclass(frozen=True)
class BiopicUploadMeta:
    title: str
    description: str
    tags: list[str]
    pinned_comment: str
    category_id: str
    made_for_kids: bool = False


def parse_timecode_sec(raw: str) -> float:
    """Convert `MM:SS.d`, `HH:MM:SS.d`, or `HH:MM:SS,mmm` into floating-point seconds."""
    txt = (raw or "").strip().replace(",", ".")
    parts = txt.split(":")
    if len(parts) == 2:
        return int(parts[0]) * 60.0 + float(parts[1])
    if len(parts) == 3:
        return int(parts[0]) * 3600.0 + int(parts[1]) * 60.0 + float(parts[2])
    return float(txt)


_IMG_FILE_RE = re.compile(r"([A-Za-z0-9_.\-]+\.(?:jpg|jpeg|png|webp))", re.IGNORECASE)
_PURE_TYPE_TAG_RE = re.compile(
    r"^(?:(?:real|ai)(?:\s*\([A-Za-z0-9_-]+\)|\s+(?:photo|web\s+photo|archival|scene|generated|reconstruction))?"
    r"|photo|scene|web|stock|archival|mixed|cue\s+\d+[a-z]?)$",
    re.IGNORECASE,
)
_MOTION_CYCLE: tuple[str, ...] = ("zoom_in", "zoom_out", "pan_right", "pan_left")


def _detect_motion_from_line(raw: str) -> str | None:
    """Return normalized Ken Burns motion if `raw` contains an explicit camera-motion cue, else None."""
    low = re.sub(r"[_\-]+", " ", (raw or "").strip().lower())
    low = re.sub(r"\s+", " ", low)
    if not low:
        return None
    if re.search(r"\b(?:zoom out|pull out|pull back|dolly out)\b", low):
        return "zoom_out"
    if re.search(r"\b(?:pan left|drift left|slide left)\b", low):
        return "pan_left"
    if re.search(r"\b(?:pan right|drift right|slide right|pan across|slow pan)\b", low):
        return "pan_right"
    if re.search(r"\b(?:static|hold|still frame|freeze)\b", low):
        return "static"
    if re.search(r"\b(?:zoom in|push in|dolly in|cut in|slow zoom)\b", low):
        return "zoom_in"
    return None


def _normalize_motion(raw: str) -> str:
    return _detect_motion_from_line(raw) or "zoom_in"


def parse_integration_guide(text: str) -> BiopicTimelineSpec:
    """Parse a Google Doc / Markdown Biopic or Documentary Integration & Sync Guide into a typed timeline spec."""
    norm = (text or "").lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")

    # Timeline settings with sensible cinematic defaults
    w, h = 1920, 1080
    dim_m = re.search(r"(\d{3,4})\s*[×xX]\s*(\d{3,4})", norm)
    if dim_m:
        w, h = int(dim_m.group(1)), int(dim_m.group(2))
    fps = 24.0
    fps_m = re.search(r"(\d{2}(?:\.\d+)?)\s*fps", norm, re.IGNORECASE)
    if fps_m:
        fps = float(fps_m.group(1))
    trans_sec = 0.4
    tr_m = re.search(
        r"(\d+(?:\.\d+)?)\s*s(?:\s*[–\-—]\s*\d+(?:\.\d+)?\s*s)?[^.\n]{0,24}cross[\s\-]*dissolve",
        norm,
        re.IGNORECASE,
    )
    if tr_m:
        trans_sec = float(tr_m.group(1))

    # Chapters (supports multi-line `Timecode Range:`/`Window:` AND inline bullet `* Chapter 01 (00:00.0 – 01:31.4): Title`)
    chapters: list[BiopicChapter] = []
    seen_ch: set[int] = set()
    ch_matches = list(re.finditer(r"(?m)^[ \t]*Chapter\s+(\d+)\s*:\s*(.+?)\s*$", norm))
    for idx, cm in enumerate(ch_matches):
        end_pos = ch_matches[idx + 1].start() if idx + 1 < len(ch_matches) else len(norm)
        block = norm[cm.end() : end_pos]
        tc_m = re.search(
            r"(?:Timecode\s*Range|Window)\s*:\s*(\d{1,2}:\d{2}(?:\.\d+)?)\s*[–\-—]\s*(\d{1,2}:\d{2}(?:\.\d+)?)",
            block,
            re.IGNORECASE,
        )
        if not tc_m:
            continue
        ov_m = re.search(r"Top-Left\s*Overlay\s*:\s*(.+?)\s*$", block, re.IGNORECASE | re.MULTILINE)
        badge_m = re.search(r"Key\s*Stat\s*Badge\s*:\s*(.+?)\s*$", block, re.IGNORECASE | re.MULTILINE)
        ch_num = int(cm.group(1))
        seen_ch.add(ch_num)
        chapters.append(
            BiopicChapter(
                number=ch_num,
                title=cm.group(2).strip(),
                start_sec=parse_timecode_sec(tc_m.group(1)),
                end_sec=parse_timecode_sec(tc_m.group(2)),
                top_left_overlay=ov_m.group(1).strip() if ov_m else cm.group(2).strip(),
                key_stat_badge=badge_m.group(1).strip() if badge_m else "",
            )
        )
    inline_ch_re = re.compile(
        r"(?m)^[ \t]*(?:[*•\-][ \t]+)?Chapter[ \t]+(\d+)[ \t]*\([ \t]*"
        r"(\d{1,2}:\d{2}(?:\.\d+)?)[ \t]*[–\-—][ \t]*(\d{1,2}:\d{2}(?:\.\d+)?)[ \t]*\)"
        r"[ \t]*:[ \t]*(.+?)[ \t]*$"
    )
    for cm in inline_ch_re.finditer(norm):
        ch_num = int(cm.group(1))
        if ch_num in seen_ch:
            continue
        seen_ch.add(ch_num)
        title_txt = cm.group(4).strip()
        chapters.append(
            BiopicChapter(
                number=ch_num,
                title=title_txt,
                start_sec=parse_timecode_sec(cm.group(2)),
                end_sec=parse_timecode_sec(cm.group(3)),
                top_left_overlay=title_txt,
                key_stat_badge="",
            )
        )
    short_ch_re = re.compile(
        r"(?m)^[ \t]*(?:[*•\-][ \t]+)?(?:CH|Chapter)[ \t]+(\d+)[ \t]*:[ \t]*"
        r"(\d{1,2}:\d{2}(?:\.\d+)?)[ \t]*[–\-—][ \t]*(\d{1,2}:\d{2}(?:\.\d+)?)"
        r"(?:[ \t]+(.+?))?[ \t]*$",
        re.IGNORECASE,
    )
    for cm in short_ch_re.finditer(norm):
        ch_num = int(cm.group(1))
        if ch_num in seen_ch:
            continue
        seen_ch.add(ch_num)
        trailing = (cm.group(4) or "").strip()
        if not trailing or re.fullmatch(r"\(?\s*beats?\s+\d+\s*[–\-—]\s*\d+\s*\)?", trailing, re.IGNORECASE):
            title_txt = f"Chapter {ch_num:02d}"
            overlay_txt = ""
        else:
            title_txt = trailing
            overlay_txt = trailing
        chapters.append(
            BiopicChapter(
                number=ch_num,
                title=title_txt,
                start_sec=parse_timecode_sec(cm.group(2)),
                end_sec=parse_timecode_sec(cm.group(3)),
                top_left_overlay=overlay_txt,
                key_stat_badge="",
            )
        )
    # Tabular 4-column Chapter Overview (e.g. `CH 01 \n 00:00.0–00:51.4 \n 001–008 \n Title`)
    table_ch_re = re.compile(
        r"(?m)^[ \t]*CH[ \t]+(\d+)[ \t]*\n"
        r"[ \t]*(\d{1,2}:\d{2}(?:\.\d+)?)\s*[–\-—]\s*(\d{1,2}:\d{2}(?:\.\d+)?)[ \t]*\n"
        r"[ \t]*\d{2,3}\s*[–\-—]\s*\d{2,3}[ \t]*\n"
        r"[ \t]*([^\n]+)",
        re.IGNORECASE,
    )
    for cm in table_ch_re.finditer(norm):
        ch_num = int(cm.group(1))
        if ch_num in seen_ch:
            continue
        seen_ch.add(ch_num)
        title_txt = cm.group(4).strip()
        chapters.append(
            BiopicChapter(
                number=ch_num,
                title=title_txt,
                start_sec=parse_timecode_sec(cm.group(2)),
                end_sec=parse_timecode_sec(cm.group(3)),
                top_left_overlay=title_txt,
                key_stat_badge="",
            )
        )
    # Start-only bullet chapters (e.g. `* 00:00 — Chapter 1: Title`; end_sec backfilled after beats)
    start_only_ch_re = re.compile(
        r"(?m)^[ \t]*(?:[*•\-][ \t]+)?(\d{1,2}:\d{2}(?:\.\d+)?)\s*[–\-—]\s*Chapter[ \t]+(\d+)\s*:\s*(.+?)[ \t]*$",
        re.IGNORECASE,
    )
    for cm in start_only_ch_re.finditer(norm):
        ch_num = int(cm.group(2))
        if ch_num in seen_ch:
            continue
        seen_ch.add(ch_num)
        title_txt = cm.group(3).strip()
        s_sec = parse_timecode_sec(cm.group(1))
        chapters.append(
            BiopicChapter(
                number=ch_num,
                title=title_txt,
                start_sec=s_sec,
                end_sec=s_sec,  # backfilled below once beats are parsed
                top_left_overlay=title_txt,
                key_stat_badge="",
            )
        )
    chapters.sort(key=lambda c: (c.start_sec, c.number))

    # Universal column-order-agnostic beat-block scanner (supports 6–10 columns, optional Motion/Type columns,
    # type-before-filename or filename-before-type, and natural prose motion cues).
    beat_anchor_re = re.compile(
        r"(?m)^[ \t]*(\d{2,3})[ \t]*\n(?:[ \t]*CH[ \t]*\d+[ \t]*\n)?"
        r"[ \t]*(\d{1,2}:\d{2}(?:\.\d+)?)[ \t]*(?:[–\-—][ \t]*|\n[ \t]*)(\d{1,2}:\d{2}(?:\.\d+)?)[ \t]*$",
        re.IGNORECASE,
    )
    anchors = list(beat_anchor_re.finditer(norm))
    beats: list[BiopicBeat] = []
    seen_nums: set[int] = set()
    section_stop_re = re.compile(r"(?m)^[ \t]*(?:Section[ \t]+\d+|#{1,4}[ \t]+|\d+\.[ \t]+[A-Z][A-Za-z ]{3,}:?)")

    for idx, am in enumerate(anchors):
        num = int(am.group(1))
        if num in seen_nums:
            continue
        block_end = anchors[idx + 1].start() if idx + 1 < len(anchors) else len(norm)
        block_raw = norm[am.end() : block_end]
        sec_cut = section_stop_re.search(block_raw)
        if sec_cut:
            block_raw = block_raw[: sec_cut.start()]
        lines = [ln.strip() for ln in block_raw.splitlines() if ln.strip()][:10]
        if not lines:
            continue

        # Locate the image filename anywhere in the beat block (skips non-beat tables like chapters)
        img_name = ""
        img_idx = -1
        for li, ln in enumerate(lines):
            fm = _IMG_FILE_RE.search(ln)
            if fm:
                img_name = fm.group(1).strip()
                img_idx = li
                break
        if not img_name:
            continue

        start_s = parse_timecode_sec(am.group(2))
        end_s = parse_timecode_sec(am.group(3))
        dur_s = max(0.5, end_s - start_s)
        motion_detected: str | None = None
        tc_card = ""
        cue_parts: list[str] = []

        for li, ln in enumerate(lines):
            if li == img_idx:
                continue
            dm = re.fullmatch(r"(\d+(?:\.\d+)?)\s*s?", ln, re.IGNORECASE)
            if dm:
                dur_s = max(0.5, float(dm.group(1)))
                continue
            if _PURE_TYPE_TAG_RE.fullmatch(ln):
                continue
            card_m = re.search(r"Title\s*Card\s*:\s*([^)\]]+)", ln, re.IGNORECASE)
            if card_m and not tc_card:
                tc_card = card_m.group(1).strip()
            det_m = _detect_motion_from_line(ln)
            if det_m is not None:
                # Only treat short/English-leading camera notes as the motion cue rather than Devanagari narration
                if motion_detected is None:
                    motion_detected = det_m
                continue
            cue_parts.append(ln)

        cue = cue_parts[-1] if cue_parts else (lines[img_idx + 1] if img_idx + 1 < len(lines) else "")
        final_motion = motion_detected if motion_detected is not None else _MOTION_CYCLE[len(beats) % len(_MOTION_CYCLE)]
        seen_nums.add(num)
        beats.append(
            BiopicBeat(
                number=num,
                start_sec=start_s,
                end_sec=end_s,
                duration_sec=dur_s,
                filename=img_name,
                motion=final_motion,
                cue=cue,
                title_card=tc_card,
            )
        )

    beats.sort(key=lambda b: (b.start_sec, b.number))
    # Backfill end_sec for start-only chapter bullets (e.g. Ratan Tata)
    max_beat_end = max((b.end_sec for b in beats), default=0.0)
    fixed_chapters: list[BiopicChapter] = []
    for idx, ch in enumerate(chapters):
        if ch.end_sec <= ch.start_sec:
            nxt_end = chapters[idx + 1].start_sec if idx + 1 < len(chapters) else max(ch.start_sec + 10.0, max_beat_end)
            fixed_chapters.append(
                BiopicChapter(
                    number=ch.number,
                    title=ch.title,
                    start_sec=ch.start_sec,
                    end_sec=max(ch.start_sec + 1.0, nxt_end),
                    top_left_overlay=ch.top_left_overlay,
                    key_stat_badge=ch.key_stat_badge,
                )
            )
        else:
            fixed_chapters.append(ch)
    return BiopicTimelineSpec(
        width=w,
        height=h,
        fps=fps,
        transition_sec=trans_sec,
        chapters=fixed_chapters,
        beats=beats,
    )


def parse_biopic_upload_details(text: str, *, person_name: str = "") -> BiopicUploadMeta:
    """Parse a Google Doc `YouTube Upload Details` file (biopics & documentaries)."""
    clean = (text or "").lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    # Strip Google Docs smart-code-block marker glyphs
    clean = clean.replace("\uec03", "").replace("\uec02", "")

    title = ""
    t_m = re.search(r"(?im)^\*\s*(?:Primary[^:]*|Option\s*1[^:]*):\s*(.+)$", clean)
    if not t_m:
        t_m = re.search(r"(?im)^(?:title|primary\s+title)\s*:[ \t]*(.+)$", clean)
    if not t_m:
        t_m = re.search(r"(?im)^(?:title|primary\s+title)\s*:[ \t]*\n+[ \t]*([^\n]+)", clean)
    if t_m:
        title = t_m.group(1).strip()
    if not title:
        title = f"{person_name} Complete Documentary in Hindi".strip() if person_name else "Complete Documentary in Hindi"

    desc = ""
    d_m = re.search(
        r"(?ms)^[ \t]*(?:\d+\.\s*[^\n]*Description|(?:Ready-to-Paste\s+|Full\s+|SEO-Optimized\s+)?(?:YouTube\s+|Video\s+|SEO\s+)?Description)[^\n]*\n(.*?)"
        r"(?=^[ \t]*(?:\d+\.\s*[^\n]*Tags|(?:YouTube\s+|Video\s+|Comma-Separated\s+)?(?:SEO\s+)?Tags\b)|\Z)",
        clean,
        re.IGNORECASE,
    )
    if d_m:
        desc = d_m.group(1).strip()

    tags: list[str] = []
    tg_m = re.search(
        r"(?ms)^[ \t]*(?:\d+\.\s*[^\n]*Tags|(?:YouTube\s+|Video\s+|Comma-Separated\s+)?(?:SEO\s+)?Tags(?:\s*\([^)]*\))?)[^\n]*\n(.*?)"
        r"(?=^[ \t]*(?:\d+\.\s*|(?:Focused\s+)?Hashtags\b|(?:High-Engagement\s+)?Pinned\s+Comment\b|Upload\s+Settings\b)|\Z)",
        clean,
        re.IGNORECASE,
    )
    if tg_m:
        raw_tags = re.sub(r"\s+", " ", tg_m.group(1)).strip()
        tags = sanitize_youtube_tags([p.strip() for p in raw_tags.split(",") if p.strip()])

    pinned = ""
    pc_m = re.search(
        r"(?ms)^[ \t]*(?:\d+\.\s*[^\n]*Pinned\s+Comment|(?:High-Engagement\s+)?Pinned\s+Comment)[^\n]*\n(.*?)"
        r"(?=^[ \t]*(?:\d+\.\s*|Upload\s+Settings\b|Recommended\s+YouTube\s+Studio\b)|\Z)",
        clean,
        re.IGNORECASE,
    )
    if pc_m:
        pinned = pc_m.group(1).strip().strip('"').strip()

    cat_id = "27"  # Education default for documentaries & biopics
    c_m = re.search(r"(?im)^[ \t]*(?:[*•\-][ \t]+)?Category\s*:\s*([^|\n]+)", clean)
    if not c_m:
        c_m = re.search(r"(?im)^[ \t]*(?:[*•\-][ \t]+)?Category\s*\n[ \t]*([^\n]+)", clean)
    if c_m:
        cat_raw = c_m.group(1).split("(")[0].split("/")[0].strip()
        cat_id = _resolve_category_id(cat_raw, "27")

    made_for_kids = False
    k_m = re.search(r"(?im)Made\s+for\s+Kids\s*:\s*([^|\n]+)", clean)
    if not k_m:
        k_m = re.search(
            r"(?im)^[ \t]*(?:[*•\-][ \t]+)?(?:Made\s+for\s+Kids|Audience(?:\s+Designation)?)\s*(?::|\n)[ \t]*([^\n]+)",
            clean,
        )
    if k_m and k_m.group(1).strip().lower().startswith("yes"):
        made_for_kids = True

    return BiopicUploadMeta(
        title=title[:100].strip(),
        description=desc[:5000].strip(),
        tags=tags,
        pinned_comment=pinned,
        category_id=cat_id,
        made_for_kids=made_for_kids,
    )


def _format_ass_time(sec: float) -> str:
    s = max(0.0, float(sec))
    hrs = int(s // 3600)
    mins = int((s % 3600) // 60)
    rem = s - hrs * 3600 - mins * 60
    return f"{hrs}:{mins:02d}:{rem:05.2f}"


def _escape_ass_text(txt: str) -> str:
    clean = re.sub(r"<[^>]+>", "", txt or "")
    clean = clean.replace("{", "(").replace("}", ")")
    clean = clean.replace("\r\n", "\n").replace("\r", "\n")
    clean = re.sub(r"\n+", r"\\N", clean.strip())
    return clean


def _parse_srt_entries(srt_text: str) -> list[tuple[float, float, str]]:
    norm = (srt_text or "").lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not norm:
        return []
    blocks = re.split(r"\n\s*\n", norm)
    entries: list[tuple[float, float, str]] = []
    tc_re = re.compile(r"(\d{1,2}:\d{2}:\d{2}[,.]\d{1,3})\s*-->\s*(\d{1,2}:\d{2}:\d{2}[,.]\d{1,3})")
    for blk in blocks:
        lines = [ln.strip() for ln in blk.splitlines() if ln.strip()]
        if len(lines) < 2:
            continue
        tc_idx = next((i for i, ln in enumerate(lines) if "-->" in ln), -1)
        if tc_idx < 0:
            continue
        m = tc_re.search(lines[tc_idx])
        if not m:
            continue
        s0 = parse_timecode_sec(m.group(1))
        s1 = parse_timecode_sec(m.group(2))
        body = " ".join(lines[tc_idx + 1 :])
        body = _escape_ass_text(body)
        if body and s1 > s0:
            entries.append((s0, s1, body))
    return entries


def build_biopic_ass_file(
    spec: BiopicTimelineSpec,
    srt_text: str,
    out_ass_path: Path,
    *,
    font_name: str = "Noto Sans Devanagari",
) -> Path:
    """Create a 1920x1080 ASS v4+ script for crisp HarfBuzz Hindi subtitles, chapter pills, stat badges & title card."""
    w, h = spec.width, spec.height
    header = (
        "[Script Info]\n"
        "ScriptType: v4.00+\n"
        f"PlayResX: {w}\n"
        f"PlayResY: {h}\n"
        "WrapStyle: 0\n"
        "ScaledBorderAndShadow: yes\n\n"
        "[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
        "Alignment, MarginL, MarginR, MarginV, Encoding\n"
        # Subtitles: crisp white Devanagari with high-contrast dark pill box (BorderStyle=3, Spacing=0 preserves shirorekha)
        f"Style: Subtitle,{font_name},56,&H00FFFFFF,&H0000FFFF,&H40000000,&H40000000,1,0,0,0,100,100,0,0,3,16,0,2,90,90,56,1\n"
        # Top-Left Chapter Pill: dark pill with crisp white text
        f"Style: Chapter,{font_name},36,&H00FFFFFF,&H00FFFFFF,&H2C0B0F19,&H2C0B0F19,1,0,0,0,100,100,0,0,3,14,0,7,40,40,34,1\n"
        # Top-Right Key Stat Badge: warm gold text on dark pill
        f"Style: StatBadge,{font_name},34,&H0054C8FF,&H0054C8FF,&H28080B12,&H28080B12,1,0,0,0,100,100,0,0,3,14,0,9,40,40,34,1\n"
        # Opening Title Card: bold white cinema title on dark pill banner (Spacing=0 keeps Devanagari bar unbroken)
        f"Style: TitleCard,{font_name},72,&H00FFFFFF,&H00FFFFFF,&H30080B12,&H30080B12,1,0,0,0,100,100,0,0,3,22,0,5,80,80,0,1\n\n"
        "[Events]\n"
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    )
    events: list[str] = []

    # Opening Title Card (Beat 01) — lower-third cinematic banner above subtitles so faces stay clear
    title_card = next((b.title_card for b in spec.beats if b.title_card), "")
    if title_card:
        t_clean = _escape_ass_text(title_card)
        events.append(
            f"Dialogue: 3,{_format_ass_time(0.8)},{_format_ass_time(6.8)},TitleCard,,0,0,0,,"
            r"{\fad(500,500)\pos(" + f"{w // 2},{int(h * 0.72)}" + r")}" + t_clean
        )

    # Chapter Overlays + Key Stat Badges
    for ch in spec.chapters:
        if ch.top_left_overlay:
            ov = _escape_ass_text(ch.top_left_overlay)
            events.append(
                f"Dialogue: 2,{_format_ass_time(ch.start_sec + 0.15)},{_format_ass_time(max(ch.start_sec + 2.0, ch.end_sec - 0.15))},Chapter,,0,0,0,,"
                r"{\fad(400,400)}" + ov
            )
        if ch.key_stat_badge:
            bd = _escape_ass_text(ch.key_stat_badge)
            badge_end = min(ch.end_sec - 0.25, ch.start_sec + 9.0)
            if badge_end > ch.start_sec + 1.5:
                events.append(
                    f"Dialogue: 2,{_format_ass_time(ch.start_sec + 0.4)},{_format_ass_time(badge_end)},StatBadge,,0,0,0,,"
                    r"{\fad(450,450)}" + bd
                )

    # Burned-in SRT subtitles
    for s0, s1, body in _parse_srt_entries(srt_text):
        events.append(f"Dialogue: 1,{_format_ass_time(s0)},{_format_ass_time(s1)},Subtitle,,0,0,0,,{body}")

    out_ass_path.parent.mkdir(parents=True, exist_ok=True)
    out_ass_path.write_text(header + "\n".join(events) + "\n", encoding="utf-8")
    return out_ass_path


def _load_cover_image_bgr(path: Path, width: int, height: int) -> np.ndarray:
    """Load an image safely (Unicode paths too), aspect-fill cover crop to `width x height` BGR."""
    with Image.open(path) as im:
        rgb = im.convert("RGB")
        sw, sh = rgb.size
        target_ratio = width / height
        src_ratio = sw / max(1, sh)
        if src_ratio > target_ratio:
            new_w = int(round(sh * target_ratio))
            x0 = max(0, (sw - new_w) // 2)
            rgb = rgb.crop((x0, 0, x0 + new_w, sh))
        elif src_ratio < target_ratio:
            new_h = int(round(sw / target_ratio))
            y0 = max(0, (sh - new_h) // 2)
            rgb = rgb.crop((0, y0, sw, y0 + new_h))
        # Slightly oversample (1.08x) so Ken Burns zoom/pan stays razor-sharp without upscaling blur
        pad_w = int(round(width * 1.08))
        pad_h = int(round(height * 1.08))
        resized = rgb.resize((pad_w, pad_h), Image.Resampling.LANCZOS)
        return cv2.cvtColor(np.array(resized), cv2.COLOR_RGB2BGR)


def _ken_burns_frame(src_bgr: np.ndarray, width: int, height: int, motion: str, progress: float) -> np.ndarray:
    """Sub-pixel smooth Ken Burns crop/scale matching the Integration Guide motion profile."""
    p = max(0.0, min(1.0, float(progress)))
    # Smooth ease-in-out cubic blend with linear for natural documentary drift
    p_smooth = 0.7 * p + 0.3 * (p * p * (3.0 - 2.0 * p))
    sh, sw = src_bgr.shape[:2]

    if motion == "zoom_in":
        scale = 1.00 + 0.06 * p_smooth
        tx_ratio = 0.0
    elif motion == "zoom_out":
        scale = 1.06 - 0.06 * p_smooth
        tx_ratio = 0.0
    elif motion == "pan_right":
        scale = 1.06
        tx_ratio = -0.02 + 0.04 * p_smooth
    elif motion == "pan_left":
        scale = 1.06
        tx_ratio = 0.02 - 0.04 * p_smooth
    else:
        scale = 1.02
        tx_ratio = 0.0

    # Because source is pre-sized to 1.08x target, crop width = sw / scale -> scale=1.06 fits inside src bounds
    base_scale = width / float(sw)
    final_scale = base_scale * scale
    cx = sw * (0.5 + tx_ratio)
    cy = sh * 0.5
    M = np.array(
        [
            [final_scale, 0.0, (width * 0.5) - final_scale * cx],
            [0.0, final_scale, (height * 0.5) - final_scale * cy],
        ],
        dtype=np.float32,
    )
    return cv2.warpAffine(
        src_bgr,
        M,
        (width, height),
        flags=cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_REPLICATE,
    )


def _build_scrim_slices(width: int, height: int) -> tuple[int, np.ndarray, int, np.ndarray]:
    """Return integer uint16 fixed-point multipliers (scale 256) for fast zero-float scrim bands."""
    t_end = max(1, int(height * 0.11))
    top_q = np.round((1.0 - np.linspace(0.26, 0.0, t_end, dtype=np.float32)) * 256.0).astype(np.uint16)[:, None, None]
    b_start = min(height - 1, int(height * 0.76))
    bot_q = np.round((1.0 - np.linspace(0.0, 0.38, height - b_start, dtype=np.float32)) * 256.0).astype(np.uint16)[:, None, None]
    return t_end, top_q, b_start, bot_q


def render_biopic_video(
    settings: Settings,
    spec: BiopicTimelineSpec,
    *,
    images_dir: Path,
    audio_path: Path,
    srt_path: Path | None,
    out_mp4_path: Path,
    fonts_dir: Path | None = None,
) -> dict[str, Any]:
    """Deterministically render the full 1080p biopic MP4 streaming raw frames straight into FFmpeg."""
    import imageio_ffmpeg

    if not spec.beats:
        raise ValueError("BiopicTimelineSpec contains zero beats.")
    if not audio_path.exists():
        raise FileNotFoundError(f"Master audio not found: {audio_path}")

    # Resolve all beat image files upfront (exact -> case-insensitive -> unique beat-number prefix)
    by_lower: dict[str, Path] = {}
    by_num: dict[int, list[Path]] = {}
    prefix_re = re.compile(r"^(\d{2,3})[_\-\s]")
    if images_dir.exists():
        for fp in sorted(images_dir.iterdir()):
            if not fp.is_file() or fp.suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp"}:
                continue
            by_lower[fp.name.lower()] = fp
            pm = prefix_re.match(fp.name)
            if pm:
                by_num.setdefault(int(pm.group(1)), []).append(fp)

    missing: list[str] = []
    beat_paths: list[Path] = []
    for b in spec.beats:
        p = images_dir / b.filename
        if p.exists():
            beat_paths.append(p)
            continue
        ci_hit = by_lower.get(b.filename.lower())
        if ci_hit is not None:
            beat_paths.append(ci_hit)
            continue
        bm = prefix_re.match(b.filename)
        num_key = int(bm.group(1)) if bm else b.number
        cands = by_num.get(num_key) or []
        if len(cands) == 1:
            logger.info("Resolved replaced beat #%03d image: %s -> %s", b.number, b.filename, cands[0].name)
            beat_paths.append(cands[0])
            continue
        missing.append(b.filename)
        beat_paths.append(p)
    if missing:
        raise FileNotFoundError(f"Missing {len(missing)} scene images in {images_dir}: {missing[:8]}")

    audio_probe = probe_media_ffmpeg(audio_path)
    total_dur = max(float(audio_probe.get("duration_sec") or 0.0), spec.total_duration_sec)
    w, h, fps = spec.width, spec.height, spec.fps
    total_frames = max(1, int(round(total_dur * fps)))
    half_trans = max(0.0, spec.transition_sec * 0.5)

    out_mp4_path.parent.mkdir(parents=True, exist_ok=True)
    # Prepare local ASS overlay + fonts copy inside output dir (avoids Windows drive-colon filter escaping!)
    local_fonts_dir = out_mp4_path.parent / "_fonts"
    local_fonts_dir.mkdir(parents=True, exist_ok=True)
    src_fonts = fonts_dir or (settings.assets_dir / "fonts")
    if src_fonts.exists():
        for f in src_fonts.iterdir():
            if f.suffix.lower() in {".ttf", ".otf", ".ttc"}:
                dst = local_fonts_dir / f.name
                if not dst.exists() or dst.stat().st_size != f.stat().st_size:
                    shutil.copy2(f, dst)

    srt_text = srt_path.read_text(encoding="utf-8-sig", errors="replace") if (srt_path and srt_path.exists()) else ""
    ass_path = out_mp4_path.parent / "_biopic_overlays.ass"
    build_biopic_ass_file(spec, srt_text, ass_path, font_name="Noto Sans Devanagari")

    ffmpeg_exe = settings.ffmpeg_path.strip() or imageio_ffmpeg.get_ffmpeg_exe()
    cmd = [
        ffmpeg_exe,
        "-y",
        "-hide_banner",
        "-loglevel", "warning",
        "-f", "rawvideo",
        "-pix_fmt", "bgr24",
        "-s", f"{w}x{h}",
        "-r", f"{fps:.3f}",
        "-i", "-",
        "-i", str(audio_path.resolve()),
        "-vf", "ass=_biopic_overlays.ass:fontsdir=_fonts",
        "-c:v", "libx264",
        "-profile:v", "high",
        "-level", "4.2",
        "-preset", "superfast",
        "-crf", "19",
        "-maxrate", "16M",
        "-bufsize", "32M",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-ar", "48000",
        "-ac", "2",
        "-b:a", "256k",
        "-shortest",
        "-movflags", "+faststart",
        out_mp4_path.name,
    ]

    logger.info(
        "Rendering biopic %dx%d @ %.2ffps | %d beats | %d chapters | %.1fs (%d frames)",
        w, h, fps, len(spec.beats), len(spec.chapters), total_dur, total_frames,
    )

    cache: OrderedDict[str, np.ndarray] = OrderedDict()

    def _get_img(p: Path) -> np.ndarray:
        key = str(p)
        if key in cache:
            cache.move_to_end(key)
            return cache[key]
        arr = _load_cover_image_bgr(p, w, h)
        cache[key] = arr
        while len(cache) > 4:
            cache.popitem(last=False)
        return arr

    t_end, top_mul, b_start, bot_mul = _build_scrim_slices(w, h)
    ffmpeg_log = out_mp4_path.parent / "_ffmpeg_render.log"
    n_beats = len(spec.beats)
    beat_idx = 0
    next_pct = 25

    with ffmpeg_log.open("wb") as log_fh:
        proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=log_fh,
            cwd=str(out_mp4_path.parent),
        )
        assert proc.stdin is not None
        try:
            for f_idx in range(total_frames):
                t = f_idx / fps
                while beat_idx + 1 < n_beats and t >= spec.beats[beat_idx].end_sec:
                    beat_idx += 1
                b = spec.beats[beat_idx]
                dur_b = max(0.25, b.end_sec - b.start_sec)
                prog = (t - b.start_sec) / dur_b
                frame = _ken_burns_frame(_get_img(beat_paths[beat_idx]), w, h, b.motion, prog)

                # Centered 0.4s cross-dissolve across beat boundaries
                if half_trans > 0.0:
                    if beat_idx + 1 < n_beats and t >= (b.end_sec - half_trans):
                        nb = spec.beats[beat_idx + 1]
                        alpha = max(0.0, min(1.0, (t - (b.end_sec - half_trans)) / (2.0 * half_trans)))
                        n_prog = (t - nb.start_sec) / max(0.25, nb.end_sec - nb.start_sec)
                        n_frame = _ken_burns_frame(_get_img(beat_paths[beat_idx + 1]), w, h, nb.motion, n_prog)
                        frame = cv2.addWeighted(frame, 1.0 - alpha, n_frame, alpha, 0.0)
                    elif beat_idx > 0 and t < (b.start_sec + half_trans):
                        pb = spec.beats[beat_idx - 1]
                        alpha = max(0.0, min(1.0, (t - (b.start_sec - half_trans)) / (2.0 * half_trans)))
                        p_prog = (t - pb.start_sec) / max(0.25, pb.end_sec - pb.start_sec)
                        p_frame = _ken_burns_frame(_get_img(beat_paths[beat_idx - 1]), w, h, pb.motion, p_prog)
                        frame = cv2.addWeighted(p_frame, 1.0 - alpha, frame, alpha, 0.0)

                # Fast integer fixed-point band scrim (zero float32 allocation!)
                frame[:t_end] = ((frame[:t_end].astype(np.uint16) * top_mul) >> 8).astype(np.uint8)
                frame[b_start:] = ((frame[b_start:].astype(np.uint16) * bot_mul) >> 8).astype(np.uint8)
                # Subtle cinema fade-in (0.8s) and fade-out (1.2s)
                if t < 0.8:
                    fade_q = int(max(0.0, min(1.0, t / 0.8)) * 256.0)
                    frame = ((frame.astype(np.uint16) * fade_q) >> 8).astype(np.uint8)
                elif total_dur - t < 1.2:
                    fade_q = int(max(0.0, min(1.0, (total_dur - t) / 1.2)) * 256.0)
                    frame = ((frame.astype(np.uint16) * fade_q) >> 8).astype(np.uint8)
                proc.stdin.write(frame.tobytes())

                pct = int(((f_idx + 1) * 100) / total_frames)
                if pct >= next_pct:
                    logger.info("Biopic render progress: %d%% (%d/%d frames)", pct, f_idx + 1, total_frames)
                    next_pct += 25
            proc.stdin.close()
        except BrokenPipeError:
            pass
        rc = proc.wait()

    if rc != 0:
        err_tail = ffmpeg_log.read_text(encoding="utf-8", errors="replace")[-1200:] if ffmpeg_log.exists() else ""
        raise RuntimeError(f"FFmpeg biopic render failed ({rc}): {err_tail}")

    # Verify final rendered MP4
    v_probe = probe_media_ffmpeg(out_mp4_path)
    qc_sheet = _build_qc_contact_sheet(out_mp4_path, out_mp4_path.parent / "qc_preview.jpg", total_dur)
    return {
        "video_path": str(out_mp4_path),
        "qc_sheet_path": str(qc_sheet) if qc_sheet else "",
        "duration_sec": float(v_probe.get("duration_sec") or 0.0),
        "width": int(v_probe.get("width") or 0),
        "height": int(v_probe.get("height") or 0),
        "fps": float(v_probe.get("fps") or 0.0),
        "has_audio": bool(v_probe.get("has_audio")),
        "file_size_mb": round(out_mp4_path.stat().st_size / (1024 * 1024), 2),
        "beats_rendered": len(spec.beats),
        "chapters_rendered": len(spec.chapters),
    }


def _build_qc_contact_sheet(mp4_path: Path, out_jpg: Path, duration_sec: float) -> Path | None:
    """Save a 2x2 QC contact sheet from representative timestamps to inspect Devanagari & framing."""
    sample_secs = [
        min(duration_sec * 0.02, 3.5),
        duration_sec * 0.12,
        duration_sec * 0.35,
        duration_sec * 0.80,
    ]
    cap = cv2.VideoCapture(str(mp4_path))
    if not cap.isOpened():
        return None
    fps = cap.get(cv2.CAP_PROP_FPS) or 24.0
    tiles: list[Image.Image] = []
    for s in sample_secs:
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(max(0.0, s) * fps))
        ok, fr = cap.read()
        if ok:
            im = Image.fromarray(cv2.cvtColor(fr, cv2.COLOR_BGR2RGB))
            im.thumbnail((960, 540), Image.Resampling.LANCZOS)
            tiles.append(im)
    cap.release()
    if not tiles:
        return None
    tw, th = tiles[0].size
    sheet = Image.new("RGB", (tw * 2, th * 2), (10, 10, 14))
    coords = [(0, 0), (tw, 0), (0, th), (tw, th)]
    for im, (x, y) in zip(tiles, coords):
        sheet.paste(im, (x, y))
    sheet.save(out_jpg, format="JPEG", quality=88)
    return out_jpg


def stitch_video_parts(
    settings: Settings,
    part_paths: list[Path],
    out_mp4_path: Path,
) -> dict[str, Any]:
    """Concatenate ordered `parts/*.mp4` files losslessly via FFmpeg concat demuxer (re-encodes only if needed)."""
    if not part_paths:
        raise ValueError("No video parts provided to stitch.")
    ordered = [Path(p) for p in part_paths]
    for p in ordered:
        if not p.exists() or p.stat().st_size < 10_000:
            raise FileNotFoundError(f"Video part missing or too small: {p}")

    out_mp4_path.parent.mkdir(parents=True, exist_ok=True)
    filelist_path = out_mp4_path.parent / "filelist.txt"
    lines: list[str] = []
    for p in ordered:
        escaped = p.resolve().as_posix().replace("'", "'\\''")
        lines.append(f"file '{escaped}'")
    filelist_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    ffmpeg_exe = resolve_ffmpeg_exe(settings)
    stitch_mode = "lossless_copy"
    copy_cmd = [
        ffmpeg_exe,
        "-y",
        "-hide_banner",
        "-loglevel", "warning",
        "-f", "concat",
        "-safe", "0",
        "-i", str(filelist_path),
        "-c", "copy",
        "-movflags", "+faststart",
        str(out_mp4_path),
    ]
    logger.info("Stitching %d video parts via lossless FFmpeg concat copy...", len(ordered))
    proc = subprocess.run(copy_cmd, capture_output=True, text=True, check=False)
    v_probe = probe_media_ffmpeg(out_mp4_path) if proc.returncode == 0 and out_mp4_path.exists() else {}
    ok_copy = (
        proc.returncode == 0
        and bool(v_probe.get("has_video"))
        and bool(v_probe.get("has_audio"))
        and int(v_probe.get("width") or 0) > 0
        and int(v_probe.get("height") or 0) > 0
        and float(v_probe.get("duration_sec") or 0.0) > 0.0
    )

    if not ok_copy:
        stitch_mode = "reencode_fallback"
        logger.warning(
            "Lossless concat copy failed/invalid (rc=%s, err=%s); falling back to H.264/AAC re-encode.",
            proc.returncode,
            (proc.stderr or "")[-400:],
        )
        reenc_cmd = [
            ffmpeg_exe,
            "-y",
            "-hide_banner",
            "-loglevel", "warning",
            "-f", "concat",
            "-safe", "0",
            "-i", str(filelist_path),
            "-c:v", "libx264",
            "-preset", "fast",
            "-crf", "19",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-b:a", "192k",
            "-ar", "48000",
            "-ac", "2",
            "-movflags", "+faststart",
            str(out_mp4_path),
        ]
        proc2 = subprocess.run(reenc_cmd, capture_output=True, text=True, check=False)
        if proc2.returncode != 0 or not out_mp4_path.exists():
            raise RuntimeError(f"FFmpeg parts stitch failed ({proc2.returncode}): {(proc2.stderr or '')[-800:]}")
        v_probe = probe_media_ffmpeg(out_mp4_path)

    dur_sec = float(v_probe.get("duration_sec") or 0.0)
    qc_sheet = _build_qc_contact_sheet(out_mp4_path, out_mp4_path.parent / "qc_preview.jpg", max(dur_sec, 1.0))
    return {
        "video_path": str(out_mp4_path),
        "qc_sheet_path": str(qc_sheet) if qc_sheet else "",
        "duration_sec": dur_sec,
        "width": int(v_probe.get("width") or 0),
        "height": int(v_probe.get("height") or 0),
        "fps": float(v_probe.get("fps") or 0.0),
        "has_audio": bool(v_probe.get("has_audio")),
        "file_size_mb": round(out_mp4_path.stat().st_size / (1024 * 1024), 2),
        "parts_stitched": len(ordered),
        "stitch_mode": stitch_mode,
    }


def _slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", (name or "biopic").strip().lower()).strip("_") or "biopic"


def run_biopic_pipeline(
    settings: Settings,
    db: Database,
    *,
    person_name: str = "",
    category: str = "",
    publish: bool = False,
    privacy_override: str = "",
    force: bool = False,
    notify_telegram: bool = True,
) -> dict[str, Any]:
    """Fetch a biopic or documentary kit from Drive, assemble 1080p video, and optionally publish to YouTube."""
    ok_drive, drive_err = is_drive_available(settings)
    if not ok_drive:
        return {"status": "DRIVE_UNAVAILABLE", "error": drive_err}

    projects = list_youtube_biopic_projects(settings)
    cat_filter = (category or "").strip().lower()
    if cat_filter in {"biopic", "biopics"}:
        projects = [p for p in projects if "doc" not in (p.category_folder or "").lower()]
    elif cat_filter in {"doc", "docs", "documentry", "documentary", "documentaries"}:
        projects = [p for p in projects if "doc" in (p.category_folder or "").lower()]
    if not projects:
        return {"status": "NO_BIOPICS_FOUND", "category": cat_filter}

    done_ids = set(db.get_edited_drive_folder_ids())
    target_name = (person_name or "").strip().lower()
    if target_name:
        job = next((p for p in projects if target_name in p.person_name.lower()), None)
        if job is None:
            return {"status": "BIOPIC_NOT_FOUND", "requested": person_name, "available": [p.person_name for p in projects]}
    else:
        ready_projects = []
        for p in projects:
            if p.parts or (p.guide_file_id and p.audio_file_id and p.images):
                ready_projects.append(p)
            else:
                logger.warning(
                    "Skipping incomplete %s kit '%s' (parts=%d guide=%s audio=%s images=%d)",
                    p.category_folder,
                    p.person_name,
                    len(p.parts),
                    bool(p.guide_file_id),
                    bool(p.audio_file_id),
                    len(p.images),
                )
        job = next((p for p in ready_projects if force or p.folder_id not in done_ids), None)
        if job is None:
            return {"status": "ALREADY_PUBLISHED"}

    slug = _slugify(job.person_name)
    is_doc = "doc" in (job.category_folder or "").lower()
    work_dir = settings.output_dir / ("documentaries" if is_doc else "biopics") / slug
    assets = download_biopic_project_assets(settings, job, work_dir / "assets")
    meta = parse_biopic_upload_details(str(assets["upload_text"]), person_name=job.person_name)
    suffix = "Documentary_Hindi_Final.mp4" if is_doc else "Biopic_Hindi_Final.mp4"
    safe_stem = re.sub(r"[^A-Za-z0-9]+", "_", job.person_name).strip("_") or "video"
    out_mp4 = work_dir / f"{safe_stem}_{suffix}"

    part_paths = list(assets.get("part_paths") or [])
    if part_paths:
        render_info = stitch_video_parts(settings, part_paths, out_mp4)
    else:
        spec = parse_integration_guide(str(assets["guide_text"]))
        if not spec.beats:
            return {"status": "PARSE_FAILED", "error": f"No beats parsed from {job.guide_file_name}"}
        render_info = render_biopic_video(
            settings,
            spec,
            images_dir=assets["images_dir"],  # type: ignore[arg-type]
            audio_path=assets["audio_path"],  # type: ignore[arg-type]
            srt_path=assets["srt_path"],  # type: ignore[arg-type]
            out_mp4_path=out_mp4,
        )

    if not publish:
        return {
            "status": "RENDERED_PREVIEW",
            "person": job.person_name,
            "folder_id": job.folder_id,
            "title": meta.title,
            "tags_count": len(meta.tags),
            "category_id": meta.category_id,
            "pinned_comment": meta.pinned_comment,
            "thumbnail_path": str(assets["thumbnail_path"] or ""),
            **render_info,
        }

    # Optional live publish to YouTube (with Related-Video SEO Tag Engine!)
    seo = optimize_youtube_seo_metadata(
        settings,
        title=meta.title,
        description=meta.description,
        tags=meta.tags,
        folder_name=job.person_name,
        is_short=False,
    )
    privacy = (privacy_override or settings.youtube_default_privacy).strip().lower()
    up = upload_youtube_video(
        settings,
        video_path=out_mp4,
        title=seo["title"],
        description=seo["description"],
        tags=seo["tags"],
        privacy_status=privacy,
        category_id=meta.category_id,
        made_for_kids=meta.made_for_kids,
        thumbnail_path=assets["thumbnail_path"],  # type: ignore[arg-type]
        is_short=False,
        work_dir=work_dir,
    )
    db.record_drive_edit(
        folder_id=job.folder_id,
        folder_name=f"{job.category_folder}/{job.person_name}",
        category_name="youtube_documentary" if is_doc else "youtube_biopic",
        edit_style=f"youtube_long:{up.privacy_status}",
        destination="youtube",
        music_title=up.video_id,
        video_path=up.url,
    )
    if notify_telegram and settings.has_telegram:
        kind_label = "Documentary" if is_doc else "Biopic"
        stitch_line = (
            f"\n• Stitched: {render_info['parts_stitched']} parts ({render_info.get('stitch_mode', 'lossless_copy')})"
            if render_info.get("parts_stitched")
            else ""
        )
        send_telegram_message(
            settings,
            f"✅ Published {kind_label} Video!\n• Title: {up.title}\n• Visibility: {up.privacy_status}{stitch_line}\n• Link: {up.url}",
        )
    return {
        "status": "PUBLISHED",
        "person": job.person_name,
        "youtube_video_id": up.video_id,
        "url": up.url,
        "title": up.title,
        "privacy_status": up.privacy_status,
        "thumbnail_uploaded": up.thumbnail_uploaded,
        "tags_count": len(seo["tags"]),
        **render_info,
    }

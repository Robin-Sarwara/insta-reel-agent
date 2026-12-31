"""Autonomous daily Google Drive Reel publisher for RealSarcastic (`hindiquotes`).

Workflow (100% autonomous — zero Telegram interactive questions):
1. Locate today's `YYYY-MM-DD` (IST) folder inside `AI Reel Agent Content / hindiquotes`.
2. Download the scheduled Reel MP4 (`reel-1.mp4` .. `reel-4.mp4`) + `captions_and_tags` doc.
3. Parse the exact quote, caption body, and hashtags for that Reel.
4. Classify the quote's mood & vibe (sarcasm / relatable / winter / nostalgia / emotional / etc.)
   and fetch a fresh, mood-matched Hindi/Desi song (avoiding repeats across the 4 daily Reels).
5. Replace the generic background audio cleanly with the matched song (normalised to -14 LUFS
   with smooth fade-in/out; ducks music under voiceover if an optional voiceover exists).
6. Publish directly to Instagram (`@realsarcastic` / `@hindiquotes3151`) and send ONE clean
   upload notification to Telegram (no buttons, no questions).
"""

from __future__ import annotations

import json
import logging
import re
import shutil
import subprocess
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from google import genai
from google.genai import types
from pydantic import BaseModel, Field

from insta_agent.audio import extract_song_family_key, select_audio_track
from insta_agent.config import Settings, resolve_ffmpeg_exe
from insta_agent.db import Database
from insta_agent.drive_queue import (
    choose_next_2d_animation_reel,
    choose_next_daily_drive_reel,
    download_2d_animation_reel,
    download_daily_drive_reel,
)
from insta_agent.ideation import sanitize_hashtags
from insta_agent.models import AudioTrack, Pillar, QuoteCandidate
from insta_agent.music_feedback import format_music_learning_prompt_block
from insta_agent.notifier import send_telegram_message, send_telegram_music_rating_prompt
from insta_agent.pipeline import _upload_and_publish_reel
from insta_agent.renderer import _extract_video_cover_frame, verify_mp4
from insta_agent.upload_reel import ReelCaptionAnalyzerAgent, _probe_video_streams

logger = logging.getLogger(__name__)

_ALLOWED_MOOD_PILLARS: tuple[Pillar, ...] = (
    "sarcasm",
    "relatable",
    "nostalgia",
    "emotional",
    "heartbreak",
    "love",
    "motivational",
    "peace",
    "travel",
    "betrayal",
)


@dataclass(frozen=True)
class ParsedReelCopy:
    reel_name: str
    quote: str
    caption_body: str
    hashtags: list[str]


class _MusicMoodDecision(BaseModel):
    pillar: str = Field(
        description="One of: sarcasm, relatable, nostalgia, emotional, heartbreak, love, motivational, peace, travel, betrayal"
    )
    mood_hint: str = Field(description="Short 3-6 word music vibe description matching this Reel.")
    search_query: str = Field(
        description="Specific popular Hindi/Desi/Punjabi song name + artist that fits this Reel's exact vibe."
    )


def _clean_doc_text(raw_text: str) -> str:
    return (raw_text or "").lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")


_MD_CHECKLIST_RE = re.compile(r"^\s*[-*]\s*\[[ xX]\]")
_MD_DIVIDER_RE = re.compile(r"^\s*[-*_]{3,}\s*$")
_MD_HEADING_RE = re.compile(r"^\s*#{1,6}\s+\S")
_LINE_PREFIX_STRIP_RE = re.compile(r"^(?:\s*#{1,6}\s*|\s*>\s*|\s*[-*•]\s*|\s*[*_]{1,2})+")
_NON_CAPTION_LINE_RE = re.compile(
    r"(?i)^(?:"
    r"(?:pinned|first|pin)\s+comment\b|"
    r"upload\s+(?:info|details?|notes?)\b|"
    r"posting\s+(?:time|suggestion|notes?)\b|"
    r"(?:best|post)\s+time\b|"
    r"schedule\s*(?:\([^)]*\))?\s*:|"
    r"(?:qc|quality\s+check)\s*(?:\([^)]*\))?\s*:|"
    r"re-?render\s+required\b|"
    r"why\s+updated\b|"
    r"(?:music|audio|song|sound|bgm|video|file|format|duration|background|"
    r"motion(?:\s+background)?|quote|setup|punchline|hook|lines|script|"
    r"narration|voiceover|channel|date|language|notes?|note)\s*(?:\([^)]*\))?\s*:|"
    r"(?:scene|story|video)\s+beats\b|"
    r"(?:beat|scene)\s+breakdown\b|"
    r"storyboard\b|"
    r"featured\s+characters\b|"
    r"beat\s+\d+\b|"
    r"spoken\s+outro\b|"
    r"tags\s*(?:&|and)\s*discovery\b|"
    r"hashtags?\s*(?:\([^)]*\))?\s*$|"
    r"reel\s+\d+\b(?:\s*[\(\-–—:|]|$)"
    r")"
)
_HASHTAG_LABEL_RE = re.compile(
    r"(?i)^(?:#{1,6}\s*)?(?:\*{1,2})?(?:hash)?tags?\s*(?:\([^)]*\))?(?:\*{1,2})?\s*:\s*(.*)$"
)
_CAPTION_HEADER_RE = re.compile(
    r"(?im)^(?P<hash>#{1,6}\s*)?(?:\*{1,2})?(?:instagram\s+)?caption"
    r"(?:\s*(?:&|and)\s*(?:hash)?tags?)?(?:\s*\([^)]*\))?(?:\*{1,2})?"
    r"(?:\s*:\s*(?P<inline>.*)|\s*$)"
)
_REEL_HEADER_RE = re.compile(
    r"(?im)^(?:#{1,6}\s*)?(?:\*{1,2})?reel\s+(\d+)\b(?:\s*[\(\-–—:|](.*))?$"
)
_VIDEO_FILE_RE = re.compile(r"([\w.-]+\.(?:mp4|mov|m4v))", flags=re.IGNORECASE)
_FILE_FIELD_RE = re.compile(r"(?i)\bfile\s*:\s*([\w.-]+\.(?:mp4|mov|m4v))")
_HOOK_HEADING_RE = re.compile(r"(?im)^#{1,6}\s*hook\b[^\n]*$")


def _is_non_caption_boundary(line: str) -> bool:
    """Return True when `line` starts an editorial/upload metadata section."""
    raw = line or ""
    if _MD_CHECKLIST_RE.match(raw) or _MD_DIVIDER_RE.match(raw) or _MD_HEADING_RE.match(raw):
        return True
    normalized = _LINE_PREFIX_STRIP_RE.sub("", raw).strip()
    if not normalized:
        return False
    return bool(_NON_CAPTION_LINE_RE.match(normalized))


def _collect_caption_lines(raw_text: str) -> tuple[str, list[str]]:
    """Collect clean caption prose and any trailing labeled `Hashtags:` tags, stopping at metadata."""
    lines = _clean_doc_text(raw_text).splitlines()
    kept: list[str] = []
    extra_tags: list[str] = []
    seen_tags: set[str] = set()

    for idx, ln in enumerate(lines):
        stripped = ln.strip()
        if not stripped:
            if kept:
                kept.append("")
            continue
        # Strip a leading `Caption:` / `Caption & Tags (...):` header if present on line 0
        if idx == 0 and not kept:
            m_cap_lead = _CAPTION_HEADER_RE.match(stripped)
            if m_cap_lead:
                inline = (m_cap_lead.group("inline") or "").strip()
                if inline and not _is_non_caption_boundary(inline):
                    kept.append(inline)
                continue
        m_ht = _HASHTAG_LABEL_RE.match(stripped)
        if m_ht:
            for tm in re.finditer(r"#([A-Za-z0-9_]+)", m_ht.group(1)):
                tok = tm.group(1).strip()
                low = tok.lower()
                if len(tok) >= 2 and low not in seen_tags:
                    seen_tags.add(low)
                    extra_tags.append(tok)
            continue
        if _is_non_caption_boundary(ln):
            break
        kept.append(ln.rstrip())

    while kept and not kept[-1].strip():
        kept.pop()
    return "\n".join(kept).strip(), extra_tags


def strip_editorial_metadata(raw_caption: str) -> str:
    """Truncate `raw_caption` before any Pinned comment, QC, Upload info, or section metadata."""
    body, _ = _collect_caption_lines(raw_caption)
    return body


def _extract_hashtags_and_clean_caption(raw_caption: str) -> tuple[str, list[str]]:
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

    # Remove trailing hashtag cluster lines/suffixes while keeping the caption prose clean
    lines = [ln.rstrip() for ln in (raw_caption or "").splitlines()]
    cleaned_lines: list[str] = []
    for ln in lines:
        stripped = ln.strip()
        if not stripped:
            cleaned_lines.append("")
            continue
        # Strip trailing hashtags from line end
        no_tail = re.sub(r"(?:\s+#[A-Za-z0-9_]+)+\s*$", "", stripped).strip()
        if no_tail and not re.fullmatch(r"(?:#[A-Za-z0-9_]+\s*)+", no_tail):
            cleaned_lines.append(no_tail)
    body = re.sub(r"\n{3,}", "\n\n", "\n".join(cleaned_lines)).strip()
    if not body:
        body = re.sub(r"#[A-Za-z0-9_]+", "", raw_caption or "").strip()
    return body, tags


def _extract_quote_from_section(before_cap: str) -> str:
    """Extract only the Reel quote/setup/punchline/hook from text preceding the caption header."""
    lines = before_cap.splitlines()
    for idx, ln in enumerate(lines):
        stripped = ln.strip()
        m_q = re.match(r"(?i)^(?:\*{1,2})?quote\s*:\s*(.*)$", stripped)
        if m_q:
            parts = [m_q.group(1).strip()] if m_q.group(1).strip() else []
            for cont in lines[idx + 1 :]:
                c_strip = cont.strip()
                if not c_strip:
                    break
                if _is_non_caption_boundary(cont):
                    break
                parts.append(c_strip)
            return " ".join(parts).strip()

    setup_txt = ""
    punch_txt = ""
    for ln in lines:
        stripped = ln.strip()
        m_setup = re.match(r"(?i)^(?:\*{1,2})?setup\s*:\s*(.+)$", stripped)
        if m_setup and not setup_txt:
            setup_txt = m_setup.group(1).strip()
        m_punch = re.match(r"(?i)^(?:\*{1,2})?punchline\s*:\s*(.+)$", stripped)
        if m_punch and not punch_txt:
            punch_txt = m_punch.group(1).strip()
    if setup_txt or punch_txt:
        return " / ".join(p for p in (setup_txt, punch_txt) if p)

    m_hook = _HOOK_HEADING_RE.search(before_cap)
    if m_hook:
        for ln in before_cap[m_hook.end() :].splitlines():
            st = ln.strip()
            if not st:
                continue
            if _MD_HEADING_RE.match(ln):
                break
            return re.sub(r"^>\s*", "", st).strip()
    return ""


def parse_captions_and_tags(raw_text: str, reel_filename: str) -> ParsedReelCopy | None:
    """Parse `Quote`, `Caption`, and `#hashtags` for `reel_filename` from `captions_and_tags` or `.md`."""
    text = _clean_doc_text(raw_text)
    if not text.strip():
        return None

    target_name = Path(reel_filename or "").name.strip().lower()
    m_num = re.search(r"reel[-_\s]*(\d+)", target_name, flags=re.IGNORECASE)
    target_num = int(m_num.group(1)) if m_num else None

    matches = list(_REEL_HEADER_RE.finditer(text))
    chosen_section = ""
    chosen_label = reel_filename

    if matches:
        for idx, m in enumerate(matches):
            sec_num = int(m.group(1))
            suffix = (m.group(2) or "").strip()
            start = m.end()
            end = matches[idx + 1].start() if idx + 1 < len(matches) else len(text)
            body = text[start:end].strip()

            m_hdr_file = _VIDEO_FILE_RE.search(suffix)
            m_body_file = _FILE_FIELD_RE.search(body)
            sec_file = (
                m_hdr_file.group(1)
                if m_hdr_file
                else (m_body_file.group(1) if m_body_file else "")
            )

            if target_name and sec_file and Path(sec_file).name.strip().lower() == target_name:
                chosen_section = body
                chosen_label = sec_file
                break
            if target_num is not None and sec_num == target_num and not chosen_section:
                chosen_section = body
                chosen_label = sec_file or f"reel-{sec_num}.mp4"
    elif _CAPTION_HEADER_RE.search(text):
        # Single-reel Markdown spec fallback (e.g., `reel-2.md` with `## Caption (short, Roman Hindi)`)
        chosen_section = text
        chosen_label = Path(reel_filename).name or reel_filename

    if not chosen_section:
        return None

    quote = ""
    caption_raw = ""
    extra_tags: list[str] = []
    m_cap = _CAPTION_HEADER_RE.search(chosen_section)
    if m_cap:
        before_cap = chosen_section[: m_cap.start()].strip()
        inline_part = (m_cap.group("inline") or "").strip()
        after_lines = chosen_section[m_cap.end() :].lstrip("\n")
        candidate_block = f"{inline_part}\n{after_lines}".strip() if inline_part else after_lines
        caption_raw, extra_tags = _collect_caption_lines(candidate_block)
    else:
        before_cap = chosen_section

    quote = _extract_quote_from_section(before_cap)

    if not caption_raw:
        caption_raw = strip_editorial_metadata(quote)

    caption_body, hashtags = _extract_hashtags_and_clean_caption(caption_raw)
    caption_body = strip_editorial_metadata(caption_body)
    seen_low = {t.lower() for t in hashtags}
    for tok in extra_tags:
        if len(hashtags) >= 5:
            break
        if tok.lower() not in seen_low:
            seen_low.add(tok.lower())
            hashtags.append(tok)

    if not caption_body and not quote:
        return None
    return ParsedReelCopy(
        reel_name=chosen_label,
        quote=quote,
        caption_body=caption_body or strip_editorial_metadata(quote),
        hashtags=hashtags,
    )


def _fallback_mood_for_reel(quote: str, caption: str) -> tuple[Pillar, str, str]:
    blob = f"{quote} {caption}".lower()
    if any(k in blob for k in ("2026", "2027", "december", "31st", "new year", "saal", "yaad", "bachpan", "puran")):
        if any(k in blob for k in ("drama", "so jaa", "sona", "plan", "fake", "bed", "lazy", "khatron", "nahane")):
            return ("sarcasm", "cheeky desi relatable chill vibe", "Matargashti slowed")
        return ("nostalgia", "warm year-end nostalgic hindi vibe", "Woh Din")
    if any(k in blob for k in ("sardi", "winter", "bed", "lazy", "saturday", "sleep", "neend", "office", "boss", "drama", "khatron", "nahane", "plan")):
        return ("sarcasm", "deadpan desi humor chill groovy", "Softly Karan Aujla")
    if any(k in blob for k in ("dhokha", "fake friend", "matlabi", "betray", "bharosa")):
        return ("betrayal", "cold dark hindi lo-fi vibe", "No Love Shubh")
    if any(k in blob for k in ("dil", "breakup", "alvida", "chhod", "khoya", "akela", "rona")):
        return ("heartbreak", "soft sad hindi lo-fi vibe", "Choo Lo slowed")
    if any(k in blob for k in ("pyar", "ishq", "mohabbat", "crush", "couple")):
        return ("love", "warm romantic hindi indie vibe", "Jo Tum Mere Ho")
    if any(k in blob for k in ("mehnat", "dream", "goal", "jeet", "discipline", "hustle")):
        return ("motivational", "confident rising hindi track", "Elevated Shubh")
    if any(k in blob for k in ("sukoon", "peace", "shanti", "chai", "shaam")):
        return ("peace", "calm soothing hindi acoustic vibe", "Alag Aasmaan")
    return ("relatable", "chill relatable hindi indie vibe", "Kasoor Prateek")


def infer_music_mood_for_reel(
    settings: Settings,
    *,
    quote: str,
    caption: str,
    db: Database | None = None,
    mock: bool = False,
) -> tuple[Pillar, str, str]:
    """Choose the best matching `(pillar, mood_hint, search_query)` for a RealSarcastic Reel."""
    fb_pillar, fb_hint, fb_query = _fallback_mood_for_reel(quote, caption)
    learning_ctx = db.get_music_learning_context() if db is not None else None
    last_song = str((learning_ctx or {}).get("last_reel_song") or "").strip()
    last_key = extract_song_family_key(last_song) if last_song else ""
    if last_key and extract_song_family_key(fb_query) == last_key:
        alt_map: dict[Pillar, str] = {
            "sarcasm": "With You AP Dhillon",
            "nostalgia": "Tera Yaar Hoon Main",
            "betrayal": "Cheques Shubh",
            "heartbreak": "Afsos Anuv Jain",
            "love": "Baarishein Anuv Jain",
            "motivational": "Winning Speech Karan Aujla",
            "peace": "Safarnama",
            "relatable": "Ilahi Mohit Chauhan",
        }
        fb_query = alt_map.get(fb_pillar, "Khaabon Ke Parinday")

    if mock or not settings.has_gemini:
        return fb_pillar, fb_hint, fb_query

    learned_block = format_music_learning_prompt_block(learning_ctx)
    prompt = f"""
You pick background music for an Indian Instagram Reels page called RealSarcastic (@realsarcastic).
Read this Roman Hindi Reel quote & caption carefully and choose the BEST matching Hindi/Desi/Punjabi song vibe.

Quote: {quote.strip() or "(none)"}
Caption: {caption.strip() or "(none)"}
{learned_block}
Guidelines:
- Match the EXACT humor/emotion of the quote (do NOT put sad breakup songs on funny winter/lazy-weekend/sarcastic friend memes!).
- Reusing loved songs from earlier Reels is totally fine — just pick a DIFFERENT song than the immediately previous Reel!
- NEVER pick any globally blocked (`block_all`) song, and NEVER pick any song blocked for its mood (`worst`).
- Funny / sarcastic / lazy / winter / fake-plan Reels -> cheeky upbeat/chill tracks (e.g., "Softly Karan Aujla", "Matargashti slowed", "With You AP Dhillon", "No Love Shubh", "Badtameez Dil", "Sooraj Dooba Hai", "Illahi Mohit Chauhan").
- Year-end / nostalgic / friendship Reels -> warm feel-good Hindi tracks (e.g., "Woh Din", "Tera Yaar Hoon Main", "Safarnama", "Dil Chahta Hai", "Khaabon Ke Parinday").
- Emotional / silent pain / late-night Reels -> soft soulful tracks (e.g., "Choo Lo", "Alag Aasmaan", "Faasle Aditya Rikhari", "Kasoor Prateek Kuhad").
- Pick ONLY real, widely known songs found on Apple Music / iTunes India or Deezer.
- `pillar` MUST be one of: {", ".join(_ALLOWED_MOOD_PILLARS)}.
"""
    client = genai.Client(api_key=settings.gemini_api_key)
    for model_name in dict.fromkeys([settings.gemini_utility_model, "gemini-2.5-flash", settings.gemini_text_model]):
        if not model_name:
            continue
        try:
            res = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=_MusicMoodDecision,
                    temperature=0.35,
                ),
            )
            parsed = _MusicMoodDecision.model_validate_json(res.text)
            raw_p = parsed.pillar.strip().lower()
            pillar: Pillar = raw_p if raw_p in _ALLOWED_MOOD_PILLARS else fb_pillar  # type: ignore[assignment]
            hint = parsed.mood_hint.strip() or fb_hint
            q = parsed.search_query.strip() or fb_query
            return pillar, hint, q
        except Exception as exc:
            logger.warning("Music mood classification failed on %s: %s", model_name, exc)
    return fb_pillar, fb_hint, fb_query


def apply_background_music_to_reel(
    ffmpeg_exe: str,
    *,
    src_video: Path,
    audio_path: Path,
    output_mp4: Path,
    start_sec: float = 0.0,
    voiceover_path: Path | None = None,
) -> Path:
    """Replace the Reel's audio track with the matched song (normalized -14 LUFS, smooth fades)."""
    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    probe = _probe_video_streams(ffmpeg_exe, src_video)
    dur_sec = max(2.0, float(probe["duration_sec"] or 10.0))
    v_codec = str(probe["video_codec"])
    width = int(probe["width"])
    height = int(probe["height"])

    can_copy_video = (
        src_video.suffix.lower() == ".mp4"
        and v_codec == "h264"
        and 0 < width <= 1920
        and 0 < height <= 1920
    )
    video_args = (
        ["-c:v", "copy"]
        if can_copy_video
        else [
            "-c:v", "libx264",
            "-preset", "medium",
            "-crf", "18",
            "-profile:v", "high",
            "-level:v", "4.0",
            "-pix_fmt", "yuv420p",
        ]
    )

    fade_out_d = min(0.9, max(0.35, dur_sec * 0.12))
    fade_out_st = max(0.3, dur_sec - fade_out_d)
    safe_start = max(0.0, float(start_sec))
    has_vo = voiceover_path is not None and voiceover_path.exists() and voiceover_path.stat().st_size > 1000

    cmd: list[str] = [ffmpeg_exe, "-y", "-i", str(src_video)]
    if has_vo:
        assert voiceover_path is not None
        cmd.extend(["-i", str(voiceover_path)])
        cmd.extend(["-stream_loop", "-1", "-ss", f"{safe_start:.2f}", "-i", str(audio_path)])
        filter_complex = (
            f"[1:a]aresample=44100,aformat=channel_layouts=stereo,volume=1.0,apad=whole_dur={dur_sec:.3f}[vo];"
            f"[2:a]atrim=0:{dur_sec:.3f},asetpts=PTS-STARTPTS,aresample=44100,"
            f"aformat=channel_layouts=stereo,volume=0.14,"
            f"afade=t=in:st=0:d=0.35,afade=t=out:st={fade_out_st:.2f}:d={fade_out_d:.2f}[bg];"
            f"[vo][bg]amix=inputs=2:duration=first:dropout_transition=2,"
            f"loudnorm=I=-14:TP=-1.5:LRA=11[aout]"
        )
        cmd.extend(["-filter_complex", filter_complex, "-map", "0:v:0", "-map", "[aout]"])
    else:
        cmd.extend(["-stream_loop", "-1", "-ss", f"{safe_start:.2f}", "-i", str(audio_path)])
        af = (
            f"atrim=0:{dur_sec:.3f},asetpts=PTS-STARTPTS,aresample=44100,"
            f"aformat=channel_layouts=stereo,"
            f"afade=t=in:st=0:d=0.35,afade=t=out:st={fade_out_st:.2f}:d={fade_out_d:.2f},"
            f"loudnorm=I=-14:TP=-1.5:LRA=11"
        )
        cmd.extend(["-map", "0:v:0", "-map", "1:a:0", "-af", af])

    cmd.extend(
        [
            "-t", f"{dur_sec:.3f}",
            *video_args,
            "-c:a", "aac",
            "-b:a", "192k",
            "-ar", "44100",
            "-ac", "2",
            "-movflags", "+faststart",
            str(output_mp4),
        ]
    )
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0 or not output_mp4.exists() or output_mp4.stat().st_size < 1000:
        raise RuntimeError(
            f"FFmpeg music mix failed ({proc.returncode}): {(proc.stderr or '')[-600:]}"
        )
    return output_mp4


def run_realsarcastic_drive_publish(
    settings: Settings,
    db: Database,
    *,
    date_str: str = "",
    slot_index: int | None = None,
    file_name_override: str = "",
    dry_run: bool = False,
    is_trial: bool = False,
    mock: bool = False,
    notify_telegram: bool = True,
    force: bool = False,
) -> dict[str, object]:
    """Autonomously fetch today's Drive Reel, match Hindi BG music, publish to IG, and notify only."""
    resolved_date, folder_exists, item = choose_next_daily_drive_reel(
        settings,
        db,
        date_str=date_str,
        slot_index=slot_index,
        file_name_override=file_name_override,
        force=force,
    )
    if not folder_exists:
        logger.warning("No Google Drive folder found for hindiquotes/%s", resolved_date)
        if notify_telegram and settings.has_telegram and not dry_run and not mock:
            send_telegram_message(
                settings,
                f"⚠️ [RealSarcastic] No Drive folder found for {resolved_date} under hindiquotes/. Skipping slot {slot_index or 'next'}.",
            )
        return {"status": "NO_DATE_FOLDER", "date": resolved_date, "slot": slot_index}

    if item is None:
        logger.info("No pending Reel left for hindiquotes/%s (slot=%s).", resolved_date, slot_index)
        return {"status": "ALREADY_PUBLISHED", "date": resolved_date, "slot": slot_index}

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    stem = re.sub(r"[^a-zA-Z0-9_-]", "_", Path(item.file_name).stem) or f"reel_{item.slot_index}"
    job_dir = settings.output_dir / f"realsarcastic_{resolved_date}_{stem}_{stamp}"
    work_dir = job_dir / "_work"
    dl_dir = work_dir / "dl"
    work_dir.mkdir(parents=True, exist_ok=True)

    src_video, captions_text, vo_path = download_daily_drive_reel(settings, item, dl_dir)
    ffmpeg_exe = resolve_ffmpeg_exe(settings)
    src_probe = _probe_video_streams(ffmpeg_exe, src_video)
    dur_sec = max(4.0, float(src_probe["duration_sec"] or 10.0))

    parsed_copy = parse_captions_and_tags(captions_text, item.file_name)
    if parsed_copy is not None:
        quote_txt = parsed_copy.quote
        caption_body = parsed_copy.caption_body
        hashtags = sanitize_hashtags(parsed_copy.hashtags, "sarcasm", language="hi")
    else:
        logger.info("captions_and_tags entry missing for %s; falling back to video caption analyzer.", item.file_name)
        meta = ReelCaptionAnalyzerAgent.analyze(
            settings,
            video_path=src_video,
            user_note=f"RealSarcastic daily Reel {resolved_date} {item.file_name}",
            ffmpeg_exe=ffmpeg_exe,
            work_dir=work_dir / "_caption_ai",
            mock=mock,
        )
        quote_txt = meta.hook_summary
        caption_body = meta.caption.strip()
        hashtags = sanitize_hashtags(meta.hashtags, meta.detected_pillar, language="hi")

    pillar, mood_hint, search_query = infer_music_mood_for_reel(
        settings,
        quote=quote_txt,
        caption=caption_body,
        db=db,
        mock=mock,
    )
    logger.info(
        "RealSarcastic music match [%s/%s]: pillar=%s hint=%r query=%r",
        resolved_date,
        item.file_name,
        pillar,
        mood_hint,
        search_query,
    )

    audio_track: AudioTrack = select_audio_track(
        settings,
        db,
        pillar,
        quote_text=f"{quote_txt} {caption_body}".strip(),
        mood_hint=mood_hint,
        music_search_query=search_query,
        language="hi",
        temp_dir=work_dir / "_audio",
        mock=mock,
        target_duration_sec=dur_sec,
        recent_repeat_window=1,
    )
    audio_path = Path(audio_track.local_path) if audio_track.local_path else None
    if audio_path is None or not audio_path.exists():
        # Guaranteed offline fallback so autonomous slot never crashes on a missing preview file
        from insta_agent.audio import generate_ambient_wav

        fallback_wav = work_dir / "_audio" / f"fallback_{pillar}.wav"
        fallback_wav.parent.mkdir(parents=True, exist_ok=True)
        generate_ambient_wav(fallback_wav, pillar=pillar, duration_sec=max(12.0, dur_sec + 2.0))
        audio_path = fallback_wav
        audio_track = audio_track.model_copy(
            update={"source": "synthetic", "local_path": str(fallback_wav), "start_sec": 0.0}
        )

    final_mp4 = job_dir / f"{stem}_music.mp4"
    cover_png = job_dir / "cover.png"
    apply_background_music_to_reel(
        ffmpeg_exe,
        src_video=src_video,
        audio_path=audio_path,
        output_mp4=final_mp4,
        start_sec=float(audio_track.start_sec or 0.0),
        voiceover_path=vo_path,
    )
    _extract_video_cover_frame(ffmpeg_exe, final_mp4, cover_png)
    mp4_info = verify_mp4(final_mp4, settings)
    shutil.rmtree(work_dir, ignore_errors=True)

    caption_body = strip_editorial_metadata(caption_body)
    tag_str = " ".join(f"#{t.lstrip('#')}" for t in hashtags)
    full_caption = f"{caption_body}\n\n{tag_str}".strip()

    candidate = QuoteCandidate(
        pillar=pillar,
        hook=(quote_txt or caption_body)[:100],
        payoff="",
        visual_prompt=f"Drive hindiquotes/{resolved_date}/{item.file_name}",
        audio_mood=mood_hint,
        mood=pillar,
        caption=caption_body,
        hashtags=hashtags,
    )
    reel_id = db.create_reel(
        candidate=candidate,
        audio=audio_track,
        critic_score=9.0,
        is_trial=is_trial,
        status=("DRY_RUN" if dry_run else "RENDERED"),
    )
    db.update_reel(reel_id, video_path=str(final_mp4), cover_path=str(cover_png))

    if dry_run:
        return {
            "status": "DRY_RUN",
            "reel_id": reel_id,
            "date": resolved_date,
            "file_name": item.file_name,
            "slot": item.slot_index,
            "total_in_folder": item.total_in_folder,
            "video_path": str(final_mp4),
            "cover_path": str(cover_png),
            "music_title": audio_track.title,
            "music_artist": audio_track.artist,
            "music_source": audio_track.source,
            "music_start_sec": audio_track.start_sec,
            "pillar": pillar,
            "quote": quote_txt,
            "caption": caption_body,
            "hashtags": hashtags,
            "mp4_info": mp4_info,
        }

    media_id, container_id, published_as_trial, permalink = _upload_and_publish_reel(
        settings,
        db,
        reel_id=reel_id,
        video_path=final_mp4,
        cover_path=cover_png,
        full_caption=full_caption,
        use_trial=is_trial,
        audio_id=audio_track.audio_id,
        audio_source=audio_track.source,
        use_native_ig_audio=False,
    )
    db.record_drive_edit(
        folder_id=item.file_id,
        folder_name=f"{resolved_date}/{item.file_name}",
        category_name="hindiquotes",
        edit_style="realsarcastic_drive",
        destination=settings.account_key,
        music_title=audio_track.title,
        video_path=str(final_mp4),
    )
    music_feedback_id = db.record_music_selection(
        reel_id=reel_id,
        date_str=resolved_date,
        file_name=item.file_name,
        pillar=pillar,
        quote=quote_txt,
        caption=caption_body,
        mood_hint=mood_hint,
        search_query=search_query,
        audio_id=audio_track.audio_id,
        audio_title=audio_track.title,
        audio_artist=audio_track.artist,
        audio_source=audio_track.source,
        permalink=permalink,
    )

    if notify_telegram and settings.has_telegram and not mock:
        artist_part = f" — {audio_track.artist}" if audio_track.artist else ""
        send_telegram_message(
            settings,
            f"✅ [PUBLISHED Reel #{reel_id} | RealSarcastic]\n"
            f"Folder: hindiquotes/{resolved_date}/{item.file_name} (slot {item.slot_index}/{item.total_in_folder})\n"
            f"Song: {audio_track.title}{artist_part}\n"
            f"Link: {permalink or f'Media ID {media_id}'}\n\n"
            f"{full_caption}",
        )
        send_telegram_music_rating_prompt(
            settings,
            account=settings.account_key,
            feedback_id=music_feedback_id,
            file_name=item.file_name,
            pillar=pillar,
            mood_hint=mood_hint,
            quote=quote_txt or caption_body,
            song_title=audio_track.title,
            song_artist=audio_track.artist,
            permalink=permalink,
        )

    return {
        "status": "PUBLISHED",
        "reel_id": reel_id,
        "music_feedback_id": music_feedback_id,
        "date": resolved_date,
        "file_name": item.file_name,
        "slot": item.slot_index,
        "total_in_folder": item.total_in_folder,
        "ig_media_id": media_id,
        "ig_container_id": container_id,
        "is_trial": published_as_trial,
        "permalink": permalink,
        "music_title": audio_track.title,
        "music_artist": audio_track.artist,
        "music_source": audio_track.source,
        "music_start_sec": audio_track.start_sec,
        "pillar": pillar,
        "caption": caption_body,
        "hashtags": hashtags,
        "video_path": str(final_mp4),
        "cover_path": str(cover_png),
        "mp4_info": mp4_info,
    }


_S2D_INFO_STOP_RE = re.compile(
    r"(?i)^(?:#{1,6}\s*)?(?:\*{1,2})?(?:"
    r"_{3,}|-{3,}|\*{3,}|"
    r"runtime\b|duration\b|video\s+file\b|video\s+asset\b|video\s+title\b|"
    r"resolution\b|file\s+size\b|size\s*:|format\s*:|watermark\b|handle\s*:|"
    r"best\s+(?:ist\s+)?posting\s+time\b|posting\s+(?:time|notes?)\b|"
    r"publishing\s+(?:notes?|package)\b|distribution\s+notes?\b|"
    r"production\s+metadata\b|technical\s+specs\b|asset\s*(?:&|and)\s*production\s+specs\b|"
    r"version\s+notes?\b|featured\s+characters\b|"
    r"scene\s+beats\b|story\s+beats\b|video\s+beats\b|"
    r"(?:beat|scene|visual)\s+breakdown\b|storyboard\b|timeline\b|"
    r"[-*•]\s*beat\s+\d+\b|beat\s+\d+\b|"
    r"spoken\s+outro\b|outro\b|call\s+to\s+action\b|cta\s*(?:$|:)|"
    r"cover\s+text\b|pinned\s+comment\b|"
    r"voiceover\s+script\b|script\b\s*[\(:]|notes?\s*:"
    r")"
)
_S2D_HASHTAG_HEADER_RE = re.compile(
    r"(?i)^(?:#{1,6}\s*)?(?:\*{1,2})?(?:recommended\s+|seo\s+|discovery\s+)?(?:hash)?tags?"
    r"(?:\s*(?:&|and)\s*(?:discovery|hash)?tags?)?(?:\s*\([^)]*\))?(?:\*{1,2})?(?:\s*:\s*(.*)|\s*$)"
)
_S2D_CAP_HEADER_RE = re.compile(
    r"(?i)^(?:#{1,6}\s*)?(?:\*{1,2})?(?:copy[- ]paste\s+|suggested\s+|recommended\s+|final\s+)?"
    r"(?:instagram\s+|reel\s+|post\s+|social\s+)?caption"
    r"(?:\s+copy)?(?:\s*(?:&|and)\s*(?:hash)?tags?)?(?:\s*\([^)]*\))?(?:\*{1,2})?(?:\s*:\s*(.*)|\s*$)"
)


def parse_2d_reel_info(raw_text: str, fallback_title: str = "") -> ParsedReelCopy:
    """Parse title, clean caption body, and hashtags from a 2D story `reel_info` doc."""
    lines = _clean_doc_text(raw_text).splitlines()
    title = (fallback_title or "2D Story Reel").replace("_", " ").strip()
    for ln in lines:
        st = ln.strip()
        if not st or _MD_DIVIDER_RE.match(st) or re.fullmatch(r"_+", st):
            continue
        cleaned_t = re.sub(r"(?i)^reel\s+info\s*[—–\-:]\s*", "", st).strip()
        cleaned_t = re.sub(r"(?i)\s*[—–\-:]\s*reel\s+info\s*$", "", cleaned_t).strip()
        title = cleaned_t or title
        break

    cap_lines: list[str] = []
    tags: list[str] = []
    seen_tags: set[str] = set()
    cap_start_idx = -1

    def _add_tags_from(text_line: str) -> None:
        for tm in re.finditer(r"#([A-Za-z0-9_]+)", text_line):
            tok = tm.group(1).strip()
            low = tok.lower()
            if len(tok) >= 2 and low not in seen_tags and len(tags) < 5:
                seen_tags.add(low)
                tags.append(tok)

    # Phase 1: Capture clean caption prose only (stop immediately at any metadata/tags/beats heading)
    for idx, ln in enumerate(lines):
        st = ln.strip()
        if cap_start_idx < 0:
            m_hdr = _S2D_CAP_HEADER_RE.match(st)
            if m_hdr:
                cap_start_idx = idx
                inline = (m_hdr.group(1) or "").strip()
                if inline:
                    _add_tags_from(inline)
                    no_tags = re.sub(r"(?:\s*#[A-Za-z0-9_]+)+", "", inline).strip()
                    if no_tags:
                        cap_lines.append(no_tags)
            continue

        if not st:
            if cap_lines and tags:
                break
            continue
        if (
            _S2D_HASHTAG_HEADER_RE.match(st)
            or _S2D_INFO_STOP_RE.match(st)
            or _MD_DIVIDER_RE.match(st)
            or re.fullmatch(r"_+", st)
        ):
            break
        if re.fullmatch(r"(?:#[A-Za-z0-9_]+\s*)+", st):
            _add_tags_from(st)
            break
        _add_tags_from(st)
        no_tail = re.sub(r"(?:\s+#[A-Za-z0-9_]+)+\s*$", "", st).strip()
        if no_tail:
            cap_lines.append(no_tail)

    # Phase 2: Collect hashtags from any labeled/standalone hashtag section or pure-tag line
    scan_from = max(0, cap_start_idx + 1) if cap_start_idx >= 0 else 0
    in_tag_section = False
    for ln in lines[scan_from:]:
        if len(tags) >= 5:
            break
        st = ln.strip()
        if not st:
            if in_tag_section and tags:
                in_tag_section = False
            continue
        m_ht_hdr = _S2D_HASHTAG_HEADER_RE.match(st)
        if m_ht_hdr:
            in_tag_section = True
            inline_tags = (m_ht_hdr.group(1) or "").strip()
            if inline_tags:
                _add_tags_from(inline_tags)
            continue
        if re.fullmatch(r"(?:#[A-Za-z0-9_]+\s*)+", st):
            _add_tags_from(st)
            continue
        if in_tag_section:
            if "#" in st:
                _add_tags_from(st)
            elif _S2D_INFO_STOP_RE.match(st) or _MD_DIVIDER_RE.match(st):
                in_tag_section = False

    caption_body = strip_editorial_metadata("\n".join(cap_lines).strip())
    if not caption_body:
        caption_body = title
    return ParsedReelCopy(
        reel_name=title,
        quote=title,
        caption_body=caption_body,
        hashtags=tags,
    )


def run_realsarcastic_2d_drive_publish(
    settings: Settings,
    db: Database,
    *,
    bucket: str = "sarcastic",
    folder_name_override: str = "",
    dry_run: bool = False,
    is_trial: bool = False,
    mock: bool = False,
    notify_telegram: bool = True,
    force: bool = False,
    fallback_to_quote: bool = False,
) -> dict[str, object]:
    """Publish the next unuploaded 2D animated Reel from `2d story content/<bucket>/`, keeping original audio."""
    eff_bucket = "emotional" if str(bucket).strip().lower() in ("emotional", "moral") else "sarcastic"
    bucket_label = "💔 Emotional / Moral" if eff_bucket == "emotional" else "😏 Sarcastic / Funny"
    pillar: Pillar = "emotional" if eff_bucket == "emotional" else "sarcasm"

    bucket_exists, item = choose_next_2d_animation_reel(
        settings,
        db,
        bucket=eff_bucket,  # type: ignore[arg-type]
        folder_name_override=folder_name_override,
        force=force,
    )
    if (not bucket_exists or item is None) and (folder_name_override or "").strip():
        alt_bucket = "emotional" if eff_bucket == "sarcastic" else "sarcastic"
        logger.info(
            "Pinned 2D folder '%s' not found in %s; checking %s bucket.",
            folder_name_override,
            eff_bucket,
            alt_bucket,
        )
        alt_exists, alt_item = choose_next_2d_animation_reel(
            settings,
            db,
            bucket=alt_bucket,  # type: ignore[arg-type]
            folder_name_override=folder_name_override,
            force=force,
        )
        if alt_exists and alt_item is not None:
            bucket_exists, item = alt_exists, alt_item
            eff_bucket = alt_bucket
            bucket_label = "💔 Emotional / Moral" if eff_bucket == "emotional" else "😏 Sarcastic / Funny"
            pillar = "emotional" if eff_bucket == "emotional" else "sarcasm"
    if not bucket_exists or item is None:
        reason = "folder not found" if not bucket_exists else "all uploaded"
        logger.info("No pending 2D %s animated Reel in Drive (%s).", eff_bucket, reason)
        if notify_telegram and settings.has_telegram and not dry_run and not mock:
            send_telegram_message(
                settings,
                f"ℹ️ [RealSarcastic] No pending 2D {eff_bucket} animated Reels in Drive ({reason}). Add new folders under 2d story content/!",
            )
        if fallback_to_quote:
            logger.info("Falling back to daily hindiquotes Quote Reel.")
            return run_realsarcastic_drive_publish(
                settings,
                db,
                slot_index=None,
                dry_run=dry_run,
                is_trial=is_trial,
                mock=mock,
                notify_telegram=notify_telegram,
                force=False,
            )
        return {"status": "ALL_UPLOADED" if bucket_exists else "NO_DATE_FOLDER", "bucket": eff_bucket}

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    stem = re.sub(r"[^a-zA-Z0-9_-]", "_", item.folder_name) or eff_bucket
    job_dir = settings.output_dir / f"rs_2d_{eff_bucket}_{stem}_{stamp}"
    work_dir = job_dir / "_work"
    dl_dir = work_dir / "dl"
    work_dir.mkdir(parents=True, exist_ok=True)

    src_video, info_text = download_2d_animation_reel(settings, item, dl_dir)
    ffmpeg_exe = resolve_ffmpeg_exe(settings)
    src_probe = _probe_video_streams(ffmpeg_exe, src_video)
    dur_sec = max(2.0, float(src_probe["duration_sec"] or 30.0))

    parsed = parse_2d_reel_info(info_text, fallback_title=item.folder_name)
    hashtags = sanitize_hashtags(parsed.hashtags, pillar, language="hi")
    caption_body = strip_editorial_metadata(parsed.caption_body)
    tag_str = " ".join(f"#{t.lstrip('#')}" for t in hashtags)
    full_caption = f"{caption_body}\n\n{tag_str}".strip()

    # Preserve original 2D voiceover/SFX/BGM untouched; remux cleanly for IG faststart streaming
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
            raise RuntimeError(f"FFmpeg 2D Reel remux failed: {(proc.stderr or '')[-400:]}")

    cover_png = job_dir / "cover.png"
    _extract_video_cover_frame(ffmpeg_exe, final_mp4, cover_png)
    mp4_info = verify_mp4(final_mp4, settings)
    shutil.rmtree(work_dir, ignore_errors=True)

    cand = QuoteCandidate(
        pillar=pillar,
        hook=parsed.quote[:100],
        payoff="",
        visual_prompt=f"Drive 2d_story/{item.bucket_folder_name}/{item.folder_name}",
        audio_mood="original_2d_story",
        mood=pillar,
        caption=caption_body,
        hashtags=hashtags,
    )
    audio_meta = AudioTrack(
        audio_id=f"drive2d:{item.folder_id}",
        source="synthetic",
        title="Original 2D Story Voiceover",
        duration_ms=int(round(dur_sec * 1000)),
    )
    reel_id = db.create_reel(
        candidate=cand,
        audio=audio_meta,
        critic_score=9.4,
        is_trial=is_trial,
        status=("DRY_RUN" if dry_run else "RENDERED"),
    )
    db.update_reel(reel_id, video_path=str(final_mp4), cover_path=str(cover_png))

    if dry_run:
        return {
            "status": "DRY_RUN",
            "reel_id": reel_id,
            "bucket": eff_bucket,
            "folder_name": item.folder_name,
            "video_file_name": item.video_file_name,
            "title": parsed.quote,
            "caption": caption_body,
            "hashtags": hashtags,
            "video_path": str(final_mp4),
            "cover_path": str(cover_png),
            "mp4_info": mp4_info,
        }

    media_id, container_id, published_as_trial, permalink = _upload_and_publish_reel(
        settings,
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
        folder_name=f"{item.bucket_folder_name}/{item.folder_name}",
        category_name=f"2d_story:{eff_bucket}",
        edit_style="realsarcastic_2d_drive",
        destination=settings.account_key,
        music_title="original_2d_audio",
        video_path=str(final_mp4),
    )

    if notify_telegram and settings.has_telegram and not mock:
        send_telegram_message(
            settings,
            f"✅ [PUBLISHED 2D Reel #{reel_id} | RealSarcastic · {bucket_label}]\n"
            f"Folder: 2d story content/{item.bucket_folder_name}/{item.folder_name}\n"
            f"Link: {permalink or f'Media ID {media_id}'}\n\n"
            f"{full_caption}",
        )

    return {
        "status": "PUBLISHED",
        "reel_id": reel_id,
        "bucket": eff_bucket,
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
        "video_path": str(final_mp4),
        "cover_path": str(cover_png),
        "mp4_info": mp4_info,
    }

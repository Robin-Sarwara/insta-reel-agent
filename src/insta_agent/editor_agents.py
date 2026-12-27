"""Multi-Agent AI Video & Reel Editor powered by Gemini + FFmpeg."""

from __future__ import annotations

import json
import logging
import re
import shutil
import subprocess
from contextlib import ExitStack
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal, Sequence

from google import genai
from google.genai import types
from PIL import Image, ImageDraw
from pydantic import BaseModel, Field

from insta_agent.audio import (
    extract_ig_audio_id_from_text,
    extract_song_family_key,
    extract_synced_lyrics_from_audio,
    prepare_custom_local_audio,
    resolve_audio_track_by_id,
    safe_audio_file_stem,
    select_audio_candidates,
    select_audio_track,
    slice_audio_preview_clip,
)
from insta_agent.config import STYLE_PRESETS, Settings, resolve_ffmpeg_exe
from insta_agent.db import ALL_PILLARS, Database
from insta_agent.ideation import generate_ranked_candidates
from insta_agent.lyrics_agents import LyricSyncAgent, LyricTranscriberAgent
from insta_agent.models import (
    AudioLyricAnalysis,
    AudioMixSpec,
    AudioTrack,
    ColorGrade,
    CreativeChoiceQuestion,
    CriticScore,
    CropMode,
    EditMediaAsset,
    EditTaskPlan,
    InkMode,
    Language,
    OverlayPosition,
    Pillar,
    QuoteCandidate,
    StylePreset,
    TextOverlaySpec,
    TextZone,
    TimelineSegmentSpec,
    TransitionType,
    TrendBrief,
    VideoHighlightClip,
    VideoUnderstandingReport,
    VisualCompositionAnalysis,
    VoiceEditBrief,
)
from insta_agent.pro_effects import (
    analyze_image_negative_space,
    analyze_video_highlights_local,
    build_video_analysis_proxy,
    detect_audio_beats,
    enhance_cinema_photo,
    escape_ffmpeg_filter_path,
    extract_subject_depth_layers,
    generate_cinema_lut_cube,
    measure_timeline_overlay_contrast,
    render_zero_box_editorial_layers,
)
from insta_agent.notifier import (
    request_telegram_creative_choice,
    request_telegram_duration_selection,
    request_telegram_editor_intake,
    request_telegram_quote_selection,
    request_telegram_song_selection,
    send_telegram_message,
    send_telegram_video,
    telegram_polling_session,
)
from insta_agent.renderer import (
    REEL_FPS,
    REEL_HEIGHT,
    REEL_WIDTH,
    _extract_video_cover_frame,
    _load_font,
    _prepare_styled_background,
    _wrap_text,
    verify_mp4,
)
from insta_agent.trends import build_daily_trend_brief
from insta_agent.drive_queue import (
    download_drive_folder_media,
    is_drive_available,
    is_ground_vehicle_category,
    list_drive_categories,
    list_drive_subfolders,
    pick_next_unedited_folder,
)
from insta_agent.viral_vfx import (
    VIRAL_LYRICAL_CAR_MUSIC_POOL,
    VIRAL_SOFT_SLOWMO_MUSIC_POOL,
    VIRAL_STYLE_CHOICES,
    ViralEditStyle,
    _hex_to_rgb,
    allowed_viral_styles_for_category,
    analyze_music_drop_and_beats,
    fetch_fresh_viral_music,
    plan_viral_vfx_creative_options,
    render_viral_car_edit,
    select_best_viral_style_ai,
)
from insta_agent.visuals import acquire_visual_asset

logger = logging.getLogger(__name__)

_AUDIO_EXT_MIME: dict[str, str] = {
    ".ogg": "audio/ogg",
    ".oga": "audio/ogg",
    ".mp3": "audio/mpeg",
    ".wav": "audio/wav",
    ".m4a": "audio/mp4",
    ".aac": "audio/aac",
}

COLOR_GRADE_FILTERS: dict[ColorGrade, str] = {
    "natural": "eq=contrast=1.02:saturation=1.02",
    "cinematic": "eq=brightness=-0.03:contrast=1.10:saturation=1.05,vignette=PI/6.0",
    "warm": "eq=contrast=1.06:saturation=1.12,colorbalance=rs=0.06:gs=0.02:bs=-0.05,vignette=PI/7.0",
    "moody": "eq=brightness=-0.06:contrast=1.14:saturation=0.82,colorbalance=bs=0.04,vignette=PI/5.0",
    "bw": "hue=s=0,eq=contrast=1.18:brightness=-0.02,vignette=PI/5.5",
    "vibrant": "eq=contrast=1.10:saturation=1.28:brightness=0.01",
    "vintage": "eq=contrast=0.96:saturation=0.85,colorbalance=rs=0.07:gs=0.04:bs=-0.06,vignette=PI/5.0",
}


@dataclass(frozen=True)
class PreparedSegment:
    """Visual timeline slice resolved and sized by VisualTimelineAgent."""

    kind: Literal["video", "image"]
    source_path: Path
    styled_2x_path: Path | None
    trim_start_sec: float
    raw_duration_sec: float
    effective_duration_sec: float
    speed: float
    crop_mode: CropMode
    color_grade: ColorGrade
    motion: Literal["none", "zoom_in", "zoom_out"]
    transition_in: TransitionType
    has_audio: bool
    mute_clip_audio: bool
    label: str
    bg_parallax_path: Path | None = None
    fg_subject_path: Path | None = None
    subject_bbox: tuple[float, float, float, float] | None = None


@dataclass(frozen=True)
class PreparedOverlay:
    """Pre-rendered transparent 1080x1920 text/subtitle PNG with exact timeline bounds."""

    png_path: Path
    start_sec: float
    end_sec: float
    fade_sec: float = 0.55
    kinetic: bool = True
    slide_px: int = 22
    behind_subject: bool = False


@dataclass(frozen=True)
class PreparedAudioMix:
    """Resolved music track + gain levels produced by AudioMixAgent."""

    mode: Literal["original_only", "music_only", "original_plus_music", "silent"]
    original_volume: float = 1.0
    music_volume: float = 0.35
    music_path: Path | None = None
    music_start_sec: float = 0.0
    music_title: str = ""


def probe_media_asset(
    ffmpeg_exe: str,
    path: Path,
    *,
    kind: Literal["video", "image"],
    media_id: str,
) -> EditMediaAsset:
    """Inspect uploaded image or video dimensions, duration, and audio presence."""
    if kind == "image":
        w, h = 1080, 1920
        try:
            with Image.open(path) as im:
                w, h = im.size
        except Exception as exc:
            logger.debug("Image probe fallback (%s): %s", path.name, exc)
        return EditMediaAsset(
            media_id=media_id,
            kind="image",
            local_path=str(path),
            duration_sec=0.0,
            width=int(w),
            height=int(h),
            has_audio=False,
            filename=path.name,
        )

    proc = subprocess.run(
        [ffmpeg_exe, "-i", str(path)],
        capture_output=True,
        text=True,
        check=False,
    )
    stderr = proc.stderr or ""
    dur = 0.0
    dur_m = re.search(r"Duration:\s+(\d+):(\d+):(\d+\.\d+)", stderr)
    if dur_m:
        hh, mm, ss = dur_m.groups()
        dur = round(int(hh) * 3600 + int(mm) * 60 + float(ss), 2)

    width, height = 1080, 1920
    vid_m = re.search(r"Stream\s+#\d+:\d+.*?Video:.*?\b(\d{2,5})x(\d{2,5})\b", stderr)
    if vid_m:
        width, height = int(vid_m.group(1)), int(vid_m.group(2))

    has_audio = bool(re.search(r"Stream\s+#\d+:\d+.*?Audio:", stderr))
    return EditMediaAsset(
        media_id=media_id,
        kind="video",
        local_path=str(path),
        duration_sec=dur,
        width=width,
        height=height,
        has_audio=has_audio,
        filename=path.name,
    )


def _heuristic_voice_brief(text_notes: Sequence[str], has_voice: bool) -> VoiceEditBrief:
    """Offline / fallback instruction parser across Hindi, Hinglish, and English hints."""
    merged = " ".join(t.strip() for t in text_notes if t.strip()).strip()
    lowered = merged.lower()

    grade: ColorGrade = "natural"
    explicit_grade = False
    if any(k in lowered for k in ("black and white", "b&w", "bw", "monochrome", "black & white")):
        grade = "bw"
        explicit_grade = True
    elif "vintage" in lowered or "retro" in lowered:
        grade = "vintage"
        explicit_grade = True
    elif "warm" in lowered or "golden" in lowered:
        grade = "warm"
        explicit_grade = True
    elif any(k in lowered for k in ("moody", "dark grade", "dark filter", "dark look", "moody dark")):
        grade = "moody"
        explicit_grade = True
    elif any(k in lowered for k in ("vibrant", "colorful", "color pop")):
        grade = "vibrant"
        explicit_grade = True
    elif any(k in lowered for k in ("cinematic", "cinema grade", "film look", "color grade", "apply filter", "enhance color")):
        grade = "cinematic"
        explicit_grade = True
    elif any(k in lowered for k in ("natural", "original color", "no filter", "without filter", "don't change color", "dont change color")):
        grade = "natural"
        explicit_grade = True

    mute_orig = any(k in lowered for k in ("mute", "no original", "remove original audio", "silent video", "hata do aawaz"))
    auto_subs = any(k in lowered for k in ("subtitle", "subtitles", "captions", "caption on screen"))
    wants_lyrics = any(k in lowered for k in ("lyrics", "lyric", "lyrical", "gaane ke bol", "song words", "singing text"))
    add_music = (
        wants_lyrics
        or any(k in lowered for k in ("music", "song", "gaana", "bgm", "track", "audio"))
    ) and not any(k in lowered for k in ("no music", "without music", "no song"))

    song_query = ""
    song_m = re.search(r"(?:song|music|gaana|track)\s*(?:like|called|named|:)?\s*['\"]?([a-zA-Z0-9\s\-]{2,40})['\"]?", merged, re.I)
    if song_m:
        cand = song_m.group(1).strip()
        if cand.lower() not in {"to", "on", "in", "it", "the", "background", "bg", "lagao", "add", "with", "choices", "options", "lyrics"}:
            song_query = cand

    target_dur: float | None = None
    dur_m = re.search(r"\b(\d+(?:\.\d+)?)\s*(?:s|sec|secs|second|seconds)\b", lowered)
    if dur_m:
        target_dur = round(min(60.0, max(3.0, float(dur_m.group(1)))), 1)

    quoted_texts = re.findall(r"['\"]([^'\"]{2,90})['\"]", merged)
    overlays: list[str] = list(dict.fromkeys(q.strip() for q in quoted_texts if q.strip()))
    overlay_m = re.search(r"(?:write|text overlay|add text|likho)\s+([a-zA-Z0-9\s,!?.]{3,60})", merged, re.I)
    if overlay_m and not overlays:
        cand_ov = overlay_m.group(1).strip()
        if not any(w in cand_ov.lower() for w in ("quote", "quotes", "shayari", "lyrics", "lyric", "something")):
            overlays.append(cand_ov)

    wants_quote_options = (not overlays) and (
        any(
            k in lowered
            for k in (
                "quote",
                "quotes",
                "quite",
                "qoute",
                "qoutes",
                "quots",
                "quot",
                "shayari",
                "suvichar",
                "caption on image",
                "caption on video",
                "write line",
                "write something",
                "suggest quote",
                "add line",
            )
        )
        or not merged
    )
    wants_song_choices = add_music or wants_lyrics

    quote_pillar = ""
    pillar_keywords = (
        ("peace", ("peace", "sukoon", "calm", "relax")),
        ("love", ("love", "romantic", "pyar", "ishq")),
        ("heartbreak", ("sad", "heartbreak", "broken", "dard")),
        ("travel", ("travel", "mountain", "trip", "safar")),
        ("sarcasm", ("sarcasm", "sarcastic", "funny", "roast")),
        ("motivational", ("motivat", "hustle", "grind", "success")),
        ("nostalgia", ("nostalgia", "memories", "yaad", "childhood")),
        ("betrayal", ("betrayal", "fake friend", "dhokha")),
        ("relatable", ("relatable", "life", "real")),
        ("emotional", ("emotional", "deep", "feeling")),
    )
    for pname, kws in pillar_keywords:
        if any(k in lowered for k in kws):
            quote_pillar = pname
            break

    extra_broll: list[str] = []
    broll_m = re.search(r"(?:add|insert)\s+(?:extra\s+)?(?:b-?roll|video clip)\s+(?:of\s+)?([a-zA-Z\s]{3,35})", merged, re.I)
    if broll_m:
        extra_broll.append(broll_m.group(1).strip())

    extra_imgs: list[str] = []
    img_m = re.search(r"(?:add|generate)\s+(?:an?\s+)?(?:ai\s+)?image\s+(?:of\s+)?([a-zA-Z\s]{3,45})", merged, re.I)
    if img_m:
        extra_imgs.append(img_m.group(1).strip())

    lang: Literal["hi", "en", "hinglish"] = (
        "hi"
        if re.search(r"[\u0900-\u097F]", merged)
        else (
            "hinglish"
            if any(w in lowered for w in ("karo", "lagao", "chahiye", "hai", "aur", "gaana", "bhai", "banao"))
            else "en"
        )
    )
    norm = merged or (
        "Create a polished vertical 9:16 Instagram Reel from the uploaded media."
        if not has_voice
        else "Edit the uploaded media as explained in the voice message."
    )
    return VoiceEditBrief(
        raw_transcript=merged,
        detected_language=lang,
        normalized_instructions=norm,
        requested_mood=grade,
        requested_color_grade=grade,
        explicit_color_grade=explicit_grade,
        requested_song_query=song_query,
        add_music=add_music or wants_lyrics,
        keep_original_audio=not mute_orig,
        auto_subtitles=auto_subs,
        wants_quote_options=wants_quote_options,
        wants_lyrics_overlay=wants_lyrics,
        wants_song_choices=wants_song_choices,
        requested_quote_pillar=quote_pillar,
        target_duration_sec=target_dur,
        requested_overlays=overlays,
        extra_broll_requests=extra_broll,
        extra_image_requests=extra_imgs,
    )


def _normalize_voice_brief_intent(brief: VoiceEditBrief, raw_notes: Sequence[str]) -> VoiceEditBrief:
    """Catch mobile typos (e.g. 'quite' -> quote) or quote pillar hints missed by LLM JSON fields."""
    if brief.requested_overlays or brief.wants_lyrics_overlay:
        return brief
    combined = f"{brief.raw_transcript} {' '.join(raw_notes)}".lower()
    has_quote_word = bool(re.search(r"\b(quote|quotes|quite|qoute|qoutes|quots|quot|shayari|suvichar)\b", combined))
    if brief.requested_quote_pillar.strip() or has_quote_word:
        if not brief.wants_quote_options:
            return brief.model_copy(update={"wants_quote_options": True})
    return brief


class VoiceInstructionAgent:
    """Subagent 1: understands Hindi/Hinglish/English voice notes & text edit instructions."""

    @staticmethod
    def _prepare_audio_part(ffmpeg_exe: str, path: Path, work_dir: Path, idx: int) -> tuple[bytes, str] | None:
        ext = path.suffix.lower()
        if ext in _AUDIO_EXT_MIME and path.exists():
            return path.read_bytes(), _AUDIO_EXT_MIME[ext]
        converted = work_dir / f"_voice_conv_{idx}.mp3"
        proc = subprocess.run(
            [ffmpeg_exe, "-y", "-i", str(path), "-acodec", "libmp3lame", "-q:a", "4", str(converted)],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode == 0 and converted.exists():
            return converted.read_bytes(), "audio/mpeg"
        return None

    @classmethod
    def analyze(
        cls,
        settings: Settings,
        *,
        voice_files: Sequence[Path],
        text_notes: Sequence[str],
        work_dir: Path,
        mock: bool = False,
    ) -> VoiceEditBrief:
        """Transcribe Hindi/Hinglish/English voice notes and synthesize structured edit intent."""
        cleaned_notes = [t.strip() for t in text_notes if t and t.strip()]
        if mock or not settings.has_gemini or (not voice_files and not cleaned_notes):
            return _normalize_voice_brief_intent(
                _heuristic_voice_brief(cleaned_notes, has_voice=bool(voice_files)),
                cleaned_notes,
            )

        ffmpeg_exe = resolve_ffmpeg_exe(settings)
        parts: list[object] = []
        for idx, vf in enumerate(voice_files):
            prepared = cls._prepare_audio_part(ffmpeg_exe, vf, work_dir, idx)
            if prepared:
                raw_bytes, mime = prepared
                parts.append(types.Part.from_bytes(data=raw_bytes, mime_type=mime))

        notes_block = "\n".join(f"- {n}" for n in cleaned_notes) if cleaned_notes else "None"
        prompt = f"""
You are Subagent 1 (Voice & Instruction Understanding Specialist) in an AI Instagram Reel Editor.
Listen carefully to every attached voice recording (if any — the speaker may speak Hindi, Hinglish, or pure English) AND read the user's text notes below.

Additional Text Notes from User:
{notes_block}

Produce a precise `VoiceEditBrief` JSON:
- `raw_transcript`: Complete accurate transcription of the spoken voice instructions (convert Devanagari/Hindi meaning cleanly or preserve clear Hindi/Hinglish/English phrasing) + summary if multiple voice notes exist.
- `detected_language`: `"hi"`, `"hinglish"`, or `"en"`.
- `normalized_instructions`: Clear step-by-step English specification of EVERY edit requested by the user (trim timings, ordering, speed changes, color tone, crop/blur background, text overlays with wording/timing/position, subtitles, music song name or mood, volume balance, original audio keep/mute, extra B-roll or AI images).
- `requested_mood`: short 1–3 word mood phrase.
- `requested_color_grade`: MUST be `"natural"` (keep original image/video colors completely untouched with zero filter) UNLESS the user explicitly asked to add a filter, color grade, or visual look (`cinematic`, `warm`, `moody`, `bw`, `vibrant`, `vintage`).
- `explicit_color_grade`: `true` ONLY if the user explicitly mentioned a color grade/filter/look (or explicitly asked for "no filter" / "natural"); `false` otherwise.
- `requested_song_query`: exact song/artist/vibe requested if the user asked for music (empty string if not).
- `add_music`: true if user asked to add background music/song, false otherwise.
- `keep_original_audio`: false ONLY if user wants original video audio muted/replaced.
- `auto_subtitles`: true if user asked for captions/subtitles synced to spoken audio in the video.
- `wants_quote_options`: true if user asked to write/add a quote, shayari, or relatable line without dictating exact verbatim quote wording (treat common mobile typos like `"quite"` or `"qoute"` as `"quote"`, or true if instructions are open-ended on a photo).
- `wants_lyrics_overlay`: true if user asked to overlay song lyrics / lyrical text synced to music onto their uploaded video or photo.
- `wants_song_choices`: true if user asked to add music/song so we can offer playable song choices (false ONLY if no music requested).
- `requested_quote_pillar`: optional mood/pillar hint (`peace`, `love`, `heartbreak`, `motivational`, `relatable`, `sarcasm`, `travel`, `nostalgia`, `emotional`, `betrayal`, or `""`).
- `target_duration_sec`: requested total Reel length in seconds (null if unspecified).
- `requested_overlays`: list of exact on-screen text strings user asked to display.
- `extra_broll_requests`: list of stock B-roll scene keywords if user asked to insert extra video scenes.
- `extra_image_requests`: list of AI image prompts if user asked to generate extra images.
"""
        parts.append(prompt)
        genai_client = genai.Client(api_key=settings.gemini_api_key)
        model_candidates = [
            m
            for m in dict.fromkeys(("gemini-2.5-flash", settings.gemini_text_model, settings.gemini_utility_model))
            if m
        ]
        for model_name in model_candidates:
            try:
                res = genai_client.models.generate_content(
                    model=model_name,
                    contents=parts,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        response_schema=VoiceEditBrief,
                        temperature=0.1,
                    ),
                )
                return _normalize_voice_brief_intent(
                    VoiceEditBrief.model_validate_json(res.text),
                    cleaned_notes,
                )
            except Exception as exc:
                logger.warning("VoiceInstructionAgent failed on %s: %s", model_name, exc)

        return _normalize_voice_brief_intent(
            _heuristic_voice_brief(cleaned_notes, has_voice=bool(voice_files)),
            cleaned_notes,
        )


@dataclass
class ConsultationResult:
    """Output of CreativeConsultantAgent: enriched brief + interactive user picks."""

    status: Literal["ok", "cancel"]
    brief: VoiceEditBrief
    cancelled_stage: str = ""
    chosen_audio_track: AudioTrack | None = None
    chosen_quote_text: str = ""
    chosen_quote_payoff: str = ""
    extra_notes: list[str] = field(default_factory=list)


class _MediaQuoteBatch(BaseModel):
    """Structured batch of quotes generated specifically for user-uploaded media."""

    candidates: list[QuoteCandidate] = Field(default_factory=list)


class CreativeConsultantAgent:
    """Interactive Creative Consultant Subagent: offers quote, song, and quality choices."""

    @staticmethod
    def _build_quality_question(
        settings: Settings,
        brief: VoiceEditBrief,
        media_assets: Sequence[EditMediaAsset],
        *,
        mock: bool = False,
    ) -> CreativeChoiceQuestion:
        default_q = CreativeChoiceQuestion(
            question="Which visual finish would make your uploaded media look best?",
            options=[
                "✨ Original (No Filter)",
                "🌅 Warm Golden Hour",
                "🎬 Cinematic Film",
                "🌙 Moody Dark",
            ],
            default_index=0,
            apply_field="color_grade",
        )
        if mock or not settings.has_gemini:
            return default_q
        media_summary = ", ".join(f"{m.kind}({m.width}x{m.height}, {m.duration_sec:.1f}s)" for m in media_assets)
        prompt = f"""
You are a Creative Reel Consultant helping a creator make their edited Reel look super polished.
Uploaded media: {media_summary}
Current edit brief: {brief.normalized_instructions}

Generate ONE short high-impact multiple-choice question (3–4 concise clickable options with emojis) to improve the visual aesthetic or vibe of this edit (e.g., color look/grade or pacing feel) WITHOUT repeating quote or song selection.
If asking about color look/grade/filter, ALWAYS put '✨ Original (No Filter)' as the first option (`default_index=0`) so original colors are preserved unless chosen.
"""
        try:
            client = genai.Client(api_key=settings.gemini_api_key)
            res = client.models.generate_content(
                model=settings.gemini_utility_model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=CreativeChoiceQuestion,
                    temperature=0.35,
                ),
            )
            parsed = CreativeChoiceQuestion.model_validate_json(res.text)
            if parsed.question.strip() and len(parsed.options) >= 2:
                opts = [o.strip() for o in parsed.options if o and o.strip()]
                if opts:
                    parsed.options = opts
                    parsed.default_index = max(0, min(parsed.default_index, len(opts) - 1))
                    is_color_q = parsed.apply_field == "color_grade" or any(
                        kw in parsed.question.lower() for kw in ("color", "grade", "filter", "look")
                    )
                    if is_color_q:
                        orig_idx = next(
                            (
                                idx
                                for idx, opt in enumerate(opts)
                                if any(tok in opt.lower() for tok in ("original", "no filter", "natural"))
                            ),
                            None,
                        )
                        if orig_idx is not None:
                            orig_opt = opts.pop(orig_idx)
                            opts.insert(0, orig_opt)
                        else:
                            opts.insert(0, "✨ Original (No Filter)")
                        parsed.options = opts[:4]
                        parsed.default_index = 0
                        parsed.apply_field = "color_grade"
                return parsed
        except Exception as exc:
            logger.debug("CreativeConsultantAgent question generation fallback: %s", exc)
        return default_q

    @classmethod
    def _generate_media_matched_quotes(
        cls,
        settings: Settings,
        db: Database,
        *,
        media_context: str,
        user_instructions: str,
        pillar: Pillar | None,
        language: Language,
        trend_brief: TrendBrief,
        num_candidates: int = 5,
        excluded: Sequence[tuple[str, str]] = (),
        google_ctx: str | None = None,
        mock: bool = False,
    ) -> tuple[str | None, list[tuple[QuoteCandidate, CriticScore]]]:
        """Generate 5 Reel quote candidates grounded directly in the uploaded video/image scene."""
        if mock or not settings.has_gemini or not media_context.strip():
            return generate_ranked_candidates(
                settings,
                db,
                pillar=pillar,
                trend_brief=trend_brief,
                language=language,
                mock=mock,
                num_candidates=num_candidates,
                extra_excluded_quotes=excluded,
                google_quotes_context=google_ctx,
            )

        target_pillar: Pillar = pillar or "relatable"
        lang_desc = (
            "natural conversational Hinglish (Roman Hindi/English mix) or heartfelt simple Hindi"
            if language == "hi"
            else "crisp, relatable modern English"
        )
        excl_block = (
            "\nAvoid repeating these previous quotes:\n" + "\n".join(f"- {h} / {p}" for h, p in excluded)
            if excluded
            else ""
        )
        prompt = f"""
You are writing Instagram Reel text overlays matched DIRECTLY to a user's uploaded photo/video.

What is actually happening / visible in the uploaded media:
{media_context.strip()}

User's edit instructions:
{user_instructions.strip()}

Requirements:
- Language: {lang_desc} (MUST match `{language}`).
- Primary niche vibe: `{target_pillar}`.
- Generate {num_candidates} completely distinct, scroll-stopping, emotionally resonant quotes (`hook` = concise 1–2 line headline, optional short `payoff` reveal line, plus `caption`, `hashtags`, `visual_prompt`, `audio_mood`).
- Every quote MUST feel unmistakably written for the scene/moment described above (NOT random generic heartbreak/motivational filler).{excl_block}
"""
        client = genai.Client(api_key=settings.gemini_api_key)
        for model_name in dict.fromkeys((settings.gemini_text_model, "gemini-2.5-flash", settings.gemini_utility_model)):
            if not model_name:
                continue
            try:
                res = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        response_schema=_MediaQuoteBatch,
                        temperature=0.65,
                    ),
                )
                batch = _MediaQuoteBatch.model_validate_json(res.text)
                ranked_out: list[tuple[QuoteCandidate, CriticScore]] = []
                for idx, cand in enumerate(batch.candidates[:num_candidates]):
                    if not cand.hook.strip():
                        continue
                    score = CriticScore(
                        candidate_index=idx,
                        scroll_stop=9.0,
                        anti_cliche=9.0,
                        shareability=9.0,
                        audio_visual_fit=9.2,
                        overall_score=9.1,
                        reasoning="Matched directly to uploaded video/image scene.",
                        approved=True,
                    )
                    ranked_out.append((cand, score))
                if ranked_out:
                    return google_ctx, ranked_out
            except Exception as exc:
                logger.warning("Media-matched quote generation failed on %s: %s", model_name, exc)

        return generate_ranked_candidates(
            settings,
            db,
            pillar=pillar,
            trend_brief=trend_brief,
            language=language,
            mock=mock,
            num_candidates=num_candidates,
            extra_excluded_quotes=excluded,
            google_quotes_context=google_ctx,
        )

    @classmethod
    def consult(
        cls,
        settings: Settings,
        db: Database,
        *,
        brief: VoiceEditBrief,
        media_assets: Sequence[EditMediaAsset],
        has_custom_music: bool,
        work_dir: Path,
        composition: VisualCompositionAnalysis | None = None,
        video_report: VideoUnderstandingReport | None = None,
        ask_duration: bool = False,
        timeout_sec: int = 120,
        mock: bool = False,
    ) -> ConsultationResult:
        """Present clickable quote, playable song, and visual polish choices matched to the uploaded media."""
        updated = brief.model_copy(deep=True)
        chosen_track: AudioTrack | None = None
        chosen_quote_text = ""
        chosen_quote_payoff = ""
        extra_notes: list[str] = []

        if not settings.has_telegram:
            return ConsultationResult(status="ok", brief=updated)

        lang: Language = "en" if updated.detected_language == "en" else "hi"
        latest = db.get_latest_trend_brief()
        trend_brief = latest[1] if latest else build_daily_trend_brief(settings, db, mock=True)[1]

        ctx_parts = [
            p.strip()
            for p in (
                video_report.overall_story if video_report is not None else "",
                composition.scene_summary if composition is not None else "",
            )
            if p and p.strip()
        ]
        media_context = " | ".join(dict.fromkeys(ctx_parts))

        raw_p = updated.requested_quote_pillar.strip().lower()
        explicit_pillar: Pillar | None = raw_p if raw_p in ALL_PILLARS and raw_p != "lyrics" else None  # type: ignore[assignment]
        inferred_pillar: Pillar | None = None
        if video_report is not None and video_report.detected_pillar in ALL_PILLARS and video_report.detected_pillar != "lyrics":
            inferred_pillar = video_report.detected_pillar
        elif composition is not None and composition.detected_pillar in ALL_PILLARS and composition.detected_pillar != "lyrics":
            inferred_pillar = composition.detected_pillar

        media_mood = (
            (video_report.recommended_music_mood.strip() if video_report is not None else "")
            or (composition.recommended_music_mood.strip() if composition is not None else "")
            or (updated.requested_mood.strip() if updated.requested_mood.strip().lower() not in {"", "natural"} else "")
        )
        raw_queries: list[str] = []
        if video_report is not None:
            raw_queries.extend(video_report.recommended_song_queries)
        if composition is not None:
            raw_queries.extend(composition.recommended_song_queries)
        media_song_queries = list(dict.fromkeys(q.strip() for q in raw_queries if q and q.strip()))

        consecutive_timeouts = 0
        user_inactive = False

        def _track(act: str) -> None:
            nonlocal consecutive_timeouts, user_inactive
            if act == "timeout":
                consecutive_timeouts += 1
                if consecutive_timeouts >= 2 and not user_inactive:
                    user_inactive = True
                    send_telegram_message(settings, "⏱️ Proceeding with best creative defaults!")
            else:
                consecutive_timeouts = 0

        # 1. Interactive Quote / Shayari Choices when requested
        if updated.wants_quote_options and not updated.requested_overlays:
            valid_pillar: Pillar | None = explicit_pillar or inferred_pillar
            google_ctx: str | None = None
            excluded: list[tuple[str, str]] = []
            if media_context and not mock:
                send_telegram_message(settings, f"👀 Matched quotes to your uploaded media: {media_context[:140]}")

            for round_num in range(1, 3):
                google_ctx, ranked = cls._generate_media_matched_quotes(
                    settings,
                    db,
                    media_context=media_context,
                    user_instructions=updated.normalized_instructions,
                    pillar=valid_pillar,
                    language=lang,
                    trend_brief=trend_brief,
                    num_candidates=5,
                    excluded=excluded,
                    google_ctx=google_ctx,
                    mock=mock,
                )
                act, val = request_telegram_quote_selection(
                    settings,
                    valid_pillar or "mixed",
                    ranked,
                    round_num=round_num,
                    max_rounds=2,
                    timeout_sec=timeout_sec,
                )
                if act == "cancel":
                    return ConsultationResult(status="cancel", cancelled_stage="quote_choice", brief=updated)
                if act == "more" and round_num < 2:
                    _track("pick")
                    for c, _s in ranked:
                        excluded.append((c.hook, c.payoff))
                    google_ctx = None
                    continue
                _track(act)
                if act == "custom" and isinstance(val, str) and val.strip():
                    chosen_quote_text = val.strip()
                    updated.requested_overlays.append(chosen_quote_text)
                    extra_notes.append(f"Custom quote chosen: {chosen_quote_text}")
                else:
                    idx = max(0, min(int(val) if isinstance(val, int) else 0, len(ranked) - 1))
                    picked_cand = ranked[idx][0]
                    chosen_quote_text = picked_cand.hook.strip()
                    chosen_quote_payoff = picked_cand.payoff.strip()
                    full_q = f"{chosen_quote_text}\n{chosen_quote_payoff}".strip() if chosen_quote_payoff else chosen_quote_text
                    updated.requested_overlays.append(full_q)
                    extra_notes.append(f"Selected quote [{picked_cand.pillar}]: {full_q}")
                updated.normalized_instructions = (
                    f"{updated.normalized_instructions} | Overlay this exact quote on the media: {updated.requested_overlays[-1]}"
                )
                break

        # 2. Interactive Playable Song Picker when user wants music or song lyrics
        if (updated.wants_song_choices or updated.add_music or updated.wants_lyrics_overlay) and not has_custom_music and not user_inactive:
            target_dur = float(updated.target_duration_sec or sum(max(3.2, m.duration_sec or 3.5) for m in media_assets))
            target_dur = min(30.0, max(6.0, target_dur))
            song_count = 5 if updated.wants_lyrics_overlay else 3
            explicit_song_pillar: Pillar | None = raw_p if raw_p in ALL_PILLARS else None  # type: ignore[assignment]
            song_pillar: Pillar = explicit_song_pillar or inferred_pillar or "peace"
            audio_max_rounds = max(1, settings.telegram_audio_max_rounds)
            seen_ids: set[str] = set()
            seen_song_keys: set[str] = set()
            seen_queries: list[str] = []
            active_query = updated.requested_song_query.strip()
            quote_text_for_song = (
                f"{chosen_quote_text or updated.normalized_instructions} | Visual scene: {media_context}".strip(" |")
                if media_context
                else (chosen_quote_text or updated.normalized_instructions)
            )
            mood_hint_for_song = media_mood or updated.requested_mood

            direct_aid = extract_ig_audio_id_from_text(active_query)
            if direct_aid:
                resolved_direct = resolve_audio_track_by_id(
                    settings,
                    db,
                    direct_aid,
                    song_pillar,
                    quote_text=quote_text_for_song,
                    temp_dir=work_dir,
                    target_duration_sec=target_dur,
                )
                if resolved_direct is not None:
                    chosen_track = resolved_direct
                    send_telegram_message(
                        settings,
                        f"🎬 Using IG Song: {chosen_track.title} (from {chosen_track.start_sec:.1f}s)!",
                    )
                else:
                    active_query = ""

            round_num = 1
            search_hops = 0
            while chosen_track is None and round_num <= audio_max_rounds and search_hops <= 4:
                round_queries: list[str] = []
                suggested_query = (
                    media_song_queries[round_num - 1]
                    if (not active_query and media_song_queries and round_num <= len(media_song_queries))
                    else ""
                )
                round_query = active_query or suggested_query
                cands = select_audio_candidates(
                    settings,
                    db,
                    song_pillar,
                    quote_text=quote_text_for_song,
                    mood_hint=mood_hint_for_song,
                    music_query_override=round_query,
                    language=lang,
                    trend_brief=trend_brief,
                    temp_dir=work_dir,
                    mock=mock,
                    max_results=song_count,
                    exclude_audio_ids=seen_ids if not active_query else None,
                    exclude_queries=seen_queries if not active_query else None,
                    exclude_song_keys=seen_song_keys if not active_query else None,
                    out_queries=round_queries,
                    target_duration_sec=target_dur,
                )
                if not cands and suggested_query and not active_query:
                    cands = select_audio_candidates(
                        settings,
                        db,
                        song_pillar,
                        quote_text=quote_text_for_song,
                        mood_hint=mood_hint_for_song,
                        music_query_override="",
                        language=lang,
                        trend_brief=trend_brief,
                        temp_dir=work_dir,
                        mock=mock,
                        max_results=song_count,
                        exclude_audio_ids=seen_ids,
                        exclude_queries=seen_queries,
                        exclude_song_keys=seen_song_keys,
                        out_queries=round_queries,
                        target_duration_sec=target_dur,
                    )
                if not cands and active_query:
                    send_telegram_message(
                        settings,
                        f"⚠️ No downloadable song found for '{active_query}'. Showing scene-matched picks instead...",
                    )
                    active_query = ""
                    search_hops += 1
                    continue
                if not cands:
                    break

                options: list[tuple[AudioTrack, AudioLyricAnalysis, Path | None]] = []
                for tr, an in cands:
                    prev = None
                    if tr.local_path and not mock:
                        prev = slice_audio_preview_clip(
                            Path(tr.local_path),
                            work_dir / f"ed_prev_{safe_audio_file_stem(tr.audio_id)}_r{round_num}_s{search_hops}.mp3",
                            start_sec=tr.start_sec,
                            duration_sec=target_dur,
                            settings=settings,
                        )
                    options.append((tr, an, prev))

                hdr = "🎵 Pick a song to add & sync lyrics on your upload!" if updated.wants_lyrics_overlay else "🎵 Pick a background song for your edited Reel"
                s_act, s_idx, s_custom = request_telegram_song_selection(
                    settings,
                    chosen_quote_text or updated.normalized_instructions[:120],
                    song_pillar,
                    options,
                    round_num=round_num,
                    max_rounds=audio_max_rounds,
                    timeout_sec=timeout_sec,
                    search_label=active_query,
                    clip_duration_sec=target_dur,
                    download_dir=work_dir,
                    initial_search_query=active_query,
                    header_context=hdr,
                )
                if s_act == "cancel":
                    return ConsultationResult(status="cancel", cancelled_stage="song_choice", brief=updated)
                if s_act == "more" and round_num < audio_max_rounds:
                    _track("pick")
                    for tr, _an, _p in options:
                        skey = extract_song_family_key(tr.title, tr.artist)
                        if skey:
                            seen_song_keys.add(skey)
                    seen_ids.update(tr.audio_id for tr, _an, _p in options)
                    seen_queries.extend(round_queries)
                    active_query = ""
                    round_num += 1
                    continue
                if s_act == "search" and s_custom.strip():
                    _track("pick")
                    active_query = s_custom.strip()
                    updated.requested_song_query = active_query
                    search_hops += 1
                    continue
                if s_act == "audio_id" and s_custom.strip():
                    _track("pick")
                    try:
                        aid_info = json.loads(s_custom)
                    except (ValueError, TypeError):
                        aid_info = {"audio_id": s_custom.strip(), "start_sec": -1}
                    try:
                        raw_start = float(aid_info.get("start_sec", -1))
                    except (ValueError, TypeError):
                        raw_start = -1.0
                    fb_title = str(aid_info.get("title") or "").strip()
                    fb_artist = str(aid_info.get("artist") or "").strip()
                    fb_preview = str(aid_info.get("preview_url") or "").strip()
                    resolved = resolve_audio_track_by_id(
                        settings,
                        db,
                        str(aid_info.get("audio_id") or ""),
                        song_pillar,
                        quote_text=chosen_quote_text or updated.normalized_instructions,
                        temp_dir=work_dir,
                        target_duration_sec=target_dur,
                        custom_start_sec=(raw_start if raw_start >= 0 else None),
                        fallback_download_url=fb_preview,
                        fallback_title=fb_title,
                        fallback_artist=fb_artist,
                    )
                    if resolved is not None:
                        chosen_track = resolved
                        send_telegram_message(
                            settings,
                            f"🎬 Using Song: {chosen_track.title} (from {chosen_track.start_sec:.1f}s)!",
                        )
                        break
                    if fb_title:
                        active_query = fb_title
                        updated.requested_song_query = fb_title
                        send_telegram_message(
                            settings,
                            f"⚠️ Couldn't download that exact audio ID directly — searching playable versions of '{fb_title}'...",
                        )
                    else:
                        send_telegram_message(
                            settings,
                            "⚠️ Couldn't fetch stream for that audio ID (it may be region/copyright locked). Pick another song or search below.",
                        )
                    search_hops += 1
                    continue
                if s_act == "local_audio" and s_custom.strip() and Path(s_custom.strip()).exists():
                    _track("pick")
                    chosen_track = prepare_custom_local_audio(
                        settings,
                        Path(s_custom.strip()),
                        song_pillar,
                        quote_text=updated.normalized_instructions,
                        target_duration_sec=target_dur,
                    )
                    send_telegram_message(
                        settings,
                        f"🎬 Using uploaded audio (from {chosen_track.start_sec:.1f}s)!",
                    )
                    break

                _track(s_act)
                chosen_track = options[max(0, min(s_idx, len(options) - 1))][0]
                if s_act == "pick":
                    send_telegram_message(
                        settings,
                        f"🎬 Selected song: {chosen_track.title}!",
                    )
                break

            if chosen_track is not None:
                updated.add_music = True
                updated.requested_song_query = chosen_track.title
                extra_notes.append(f"Selected song: {chosen_track.title}")
            elif active_query:
                updated.requested_song_query = active_query

        # 2B. Target Reel Duration Picker (when enabled for interactive editor runs)
        if ask_duration and not user_inactive and updated.target_duration_sec is None:
            total_vid_dur = sum(max(0.0, float(m.duration_sec or 0.0)) for m in media_assets if m.kind == "video")
            if total_vid_dur > 0:
                auto_dur = round(
                    max(7.0, min(14.0, total_vid_dur * 0.85 if total_vid_dur >= 7.0 else max(7.0, total_vid_dur))),
                    1,
                )
            else:
                auto_dur = 12.0 if updated.wants_lyrics_overlay else 8.0
            d_act, d_val = request_telegram_duration_selection(
                settings,
                default_sec=auto_dur,
                timeout_sec=timeout_sec,
            )
            if d_act == "cancel":
                return ConsultationResult(status="cancel", cancelled_stage="duration", brief=updated)
            _track(d_act)
            if d_act == "pick" and d_val is not None:
                updated.target_duration_sec = float(d_val)
                extra_notes.append(f"Target duration: {d_val:.0f}s")
                updated.normalized_instructions = f"{updated.normalized_instructions} | Target duration: {d_val:.0f}s"
            else:
                updated.target_duration_sec = auto_dur

        # 3. Quality-Upgrade Creative Question (only if user did NOT explicitly ask for/against a filter)
        if not user_inactive and not updated.explicit_color_grade:
            q = cls._build_quality_question(settings, updated, media_assets, mock=mock)
            c_act, c_val = request_telegram_creative_choice(
                settings,
                q.question,
                q.options,
                default_index=q.default_index,
                timeout_sec=timeout_sec,
            )
            if c_act == "cancel":
                return ConsultationResult(status="cancel", cancelled_stage="creative_choice", brief=updated)
            _track(c_act)
            picked_text = (
                c_val.strip()
                if c_act == "custom" and isinstance(c_val, str)
                else q.options[max(0, min(int(c_val) if isinstance(c_val, int) else q.default_index, len(q.options) - 1))]
            )
            low_p = picked_text.lower()
            if any(k in low_p for k in ("original", "no filter", "natural", "clean")):
                updated.requested_color_grade = "natural"
            elif any(k in low_p for k in ("warm", "golden")):
                updated.requested_color_grade = "warm"
            elif any(k in low_p for k in ("moody", "dark")):
                updated.requested_color_grade = "moody"
            elif any(k in low_p for k in ("bw", "black", "mono")):
                updated.requested_color_grade = "bw"
            elif "vintage" in low_p or "retro" in low_p:
                updated.requested_color_grade = "vintage"
            elif "vibrant" in low_p or "pop" in low_p:
                updated.requested_color_grade = "vibrant"
            elif any(k in low_p for k in ("cinematic", "film")):
                updated.requested_color_grade = "cinematic"
            updated.explicit_color_grade = True
            updated.normalized_instructions = f"{updated.normalized_instructions} | Visual preference: {picked_text}"
            extra_notes.append(f"Visual finish: {picked_text}")

        return ConsultationResult(
            status="ok",
            brief=updated,
            chosen_audio_track=chosen_track,
            chosen_quote_text=chosen_quote_text,
            chosen_quote_payoff=chosen_quote_payoff,
            extra_notes=extra_notes,
        )


def sanitize_edit_plan(
    plan: EditTaskPlan,
    media_assets: Sequence[EditMediaAsset],
    brief: VoiceEditBrief,
    *,
    has_custom_music: bool = False,
) -> EditTaskPlan:
    """Clamp all trim timings, speeds, durations, overlays, and audio modes to valid bounds."""
    by_id = {m.media_id: m for m in media_assets}
    default_id = media_assets[0].media_id if media_assets else ""

    sanitized_segs: list[TimelineSegmentSpec] = []
    src_segs = list(plan.timeline_tasks)
    if not src_segs and media_assets:
        for asset in media_assets:
            dur = min(5.0, max(2.0, asset.duration_sec)) if asset.kind == "video" and asset.duration_sec > 0 else 3.5
            src_segs.append(
                TimelineSegmentSpec(
                    source_type="user_media",
                    media_id=asset.media_id,
                    trim_start_sec=0.0,
                    trim_end_sec=dur if asset.kind == "video" else None,
                    display_duration_sec=dur,
                    color_grade=brief.requested_color_grade,
                )
            )

    for seg in src_segs:
        seg_copy = seg.model_copy(deep=True)
        seg_copy.speed = round(min(2.0, max(0.5, float(seg_copy.speed or 1.0))), 2)
        if brief.requested_color_grade == "natural":
            seg_copy.color_grade = "natural"

        if seg_copy.source_type == "user_media":
            asset = by_id.get(seg_copy.media_id) or (by_id.get(default_id) if default_id else None)
            if asset is None:
                continue
            seg_copy.media_id = asset.media_id
            if asset.kind == "video":
                max_d = asset.duration_sec if asset.duration_sec > 0 else max(3.5, seg_copy.display_duration_sec)
                t_start = max(0.0, min(float(seg_copy.trim_start_sec or 0.0), max(0.0, max_d - 0.8)))
                raw_end = seg_copy.trim_end_sec if seg_copy.trim_end_sec is not None else (t_start + seg_copy.display_duration_sec * seg_copy.speed)
                t_end = min(max_d, max(t_start + 0.8, float(raw_end)))
                seg_copy.trim_start_sec = round(t_start, 2)
                seg_copy.trim_end_sec = round(t_end, 2)
                eff_dur = (t_end - t_start) / seg_copy.speed
                seg_copy.display_duration_sec = round(min(30.0, max(1.0, eff_dur)), 2)
            else:
                seg_copy.trim_start_sec = 0.0
                seg_copy.trim_end_sec = None
                seg_copy.display_duration_sec = round(min(30.0, max(1.0, float(seg_copy.display_duration_sec or 3.5))), 2)
        else:
            seg_copy.trim_start_sec = 0.0
            seg_copy.trim_end_sec = None
            seg_copy.display_duration_sec = round(min(30.0, max(1.0, float(seg_copy.display_duration_sec or 3.5))), 2)

        sanitized_segs.append(seg_copy)

    # Cap total timeline duration <= 90.0s proportionally
    total_dur = sum(s.display_duration_sec for s in sanitized_segs)
    if total_dur > 90.0 and sanitized_segs:
        scale = 90.0 / total_dur
        for s in sanitized_segs:
            s.display_duration_sec = round(max(1.0, s.display_duration_sec * scale), 2)
        total_dur = sum(s.display_duration_sec for s in sanitized_segs)

    total_dur = max(1.5, total_dur)
    sanitized_overlays: list[TextOverlaySpec] = []
    for ov in plan.overlay_tasks:
        txt = ov.text.strip()
        if not txt:
            continue
        ov_copy = ov.model_copy(deep=True)
        ov_copy.text = txt
        if len(txt.split()) > 4:
            ov_copy.behind_subject = False
        ov_copy.start_sec = round(max(0.0, min(float(ov_copy.start_sec), max(0.0, total_dur - 0.8))), 2)
        ov_copy.end_sec = round(min(total_dur, max(ov_copy.start_sec + 0.8, float(ov_copy.end_sec))), 2)
        ov_copy.font_scale = round(min(1.6, max(0.6, float(ov_copy.font_scale or 1.0))), 2)
        sanitized_overlays.append(ov_copy)

    audio = plan.audio_task.model_copy(deep=True)
    audio.original_volume = round(min(2.0, max(0.0, float(audio.original_volume))), 2)
    audio.music_volume = round(min(1.5, max(0.05, float(audio.music_volume))), 2)

    any_unmuted_orig_audio = any(
        s.source_type == "user_media"
        and (by_id.get(s.media_id) is not None and by_id[s.media_id].has_audio)
        and (not s.mute_clip_audio)
        for s in sanitized_segs
    )
    if has_custom_music and audio.mode in {"original_only", "silent"}:
        audio.mode = "original_plus_music" if any_unmuted_orig_audio else "music_only"
    elif brief.add_music and audio.mode in {"original_only", "silent"}:
        audio.mode = "original_plus_music" if (any_unmuted_orig_audio and brief.keep_original_audio) else "music_only"

    if audio.mode == "original_only" and not any_unmuted_orig_audio:
        audio.mode = "silent"
    elif audio.mode == "original_plus_music" and not any_unmuted_orig_audio:
        audio.mode = "music_only"

    out = plan.model_copy(deep=True)
    out.timeline_tasks = sanitized_segs
    out.overlay_tasks = sanitized_overlays
    out.audio_task = audio
    return out


def _compute_timeline_starts_and_total(
    segments: Sequence[PreparedSegment],
) -> tuple[list[float], list[float], float]:
    """Compute segment start times, per-boundary overlap durations, and total output duration."""
    n_segs = len(segments)
    if n_segs == 0:
        return [], [], 0.0
    seg_starts: list[float] = [0.0]
    xf_durs: list[float] = []
    cur_end = float(segments[0].effective_duration_sec)
    for idx in range(n_segs - 1):
        nxt_seg = segments[idx + 1]
        if nxt_seg.transition_in == "cut":
            xf_d = 0.0
        else:
            xf_d = round(
                min(0.45, min(float(segments[idx].effective_duration_sec), float(nxt_seg.effective_duration_sec)) / 3.0),
                3,
            )
        xf_durs.append(xf_d)
        nxt_start = round(max(0.0, cur_end - xf_d), 3)
        seg_starts.append(nxt_start)
        cur_end = round(nxt_start + float(nxt_seg.effective_duration_sec), 3)
    return seg_starts, xf_durs, round(max(1.2, cur_end), 3)


def _zone_to_overlay_pos(zone: TextZone) -> OverlayPosition:
    if zone in ("upper_sky", "upper_third"):
        return "top"
    if zone == "lower_third":
        return "bottom"
    return "center"


class VisualCompositionAgent:
    """Subagent 1B: Gemini Vision + OpenCV negative-space analyzer for studio composition & grading."""

    @classmethod
    def inspect(
        cls,
        settings: Settings,
        *,
        media_assets: Sequence[EditMediaAsset],
        ffmpeg_exe: str,
        work_dir: Path,
        mock: bool = False,
    ) -> VisualCompositionAnalysis:
        """Analyze keyframe negative space, sky/subject brightness, ink polarity, and cinema grade."""
        if not media_assets:
            return VisualCompositionAnalysis()

        first = media_assets[0]
        sample_path = work_dir / "_comp_keyframe.jpg"
        work_dir.mkdir(parents=True, exist_ok=True)
        try:
            if first.kind == "image":
                with Image.open(first.local_path) as im:
                    rgb = im.convert("RGB")
                    rgb.thumbnail((540, 960), Image.Resampling.LANCZOS)
                    rgb.save(sample_path, format="JPEG", quality=88)
            else:
                _extract_video_cover_frame(ffmpeg_exe, Path(first.local_path), sample_path)
        except Exception as exc:
            logger.debug("VisualCompositionAgent keyframe prep failed: %s", exc)
            return VisualCompositionAnalysis()

        cv_fallback = analyze_image_negative_space(sample_path)
        if mock or not settings.has_gemini or not sample_path.exists():
            return cv_fallback

        prompt = (
            "You are a cinematographer & editorial Reel designer inspecting a 9:16 vertical frame.\n"
            "Locate the main subject (`subject_box` normalized [xmin, ymin, xmax, ymax] in 0..1) and find "
            "the cleanest open negative space (`safe_zone`: upper_sky | upper_third | center | lower_third) "
            "where editorial typography can sit cleanly WITHOUT covering faces, heads, hands, focal subjects, "
            "or busy side foliage/tree branches, and avoiding the bottom 20% where Instagram Reels UI sits.\n"
            "Recommend `y_ratio` (vertical center 0.10..0.76), `x_ratio` (horizontal center 0.36..0.64 to steer clear of side clutter), "
            "`zone_luma` (0.0 dark .. 1.0 bright of that safe zone), "
            "`recommended_ink` ('dark_ink' ONLY when the safe zone is a uniformly bright, clean overcast sky or white wall with zone_luma >= 0.72 and zero dark trees/rocks/foliage/shadows; otherwise ALWAYS 'light_ink' for clear readability), "
            "`recommended_grade` ('natural', 'cinematic', 'warm', 'moody', 'bw', 'vibrant', or 'vintage'), "
            "`eyebrow_hint` (optional 1-2 word atmospheric micro-label e.g. 'STILLNESS' or ''), "
            "plus `scene_summary` (concise 1 sentence describing what's visible), "
            "`detected_pillar` (best matching category from motivational, emotional, heartbreak, nostalgia, travel, love, betrayal, relatable, sarcasm, peace), "
            "`recommended_music_mood` (short 2-4 word song vibe matching the scene), and "
            f"`recommended_song_queries` (2-3 real song/artist or mood queries matching this scene in `{settings.account_key}` / Hindi-English fit)."
        )
        genai_client = genai.Client(api_key=settings.gemini_api_key)
        raw_bytes = sample_path.read_bytes()
        for model_name in dict.fromkeys(("gemini-2.5-flash", settings.gemini_text_model, settings.gemini_utility_model)):
            if not model_name:
                continue
            try:
                res = genai_client.models.generate_content(
                    model=model_name,
                    contents=[
                        types.Part.from_bytes(data=raw_bytes, mime_type="image/jpeg"),
                        prompt,
                    ],
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        response_schema=VisualCompositionAnalysis,
                        temperature=0.2,
                    ),
                )
                parsed = VisualCompositionAnalysis.model_validate_json(res.text)
                parsed.y_ratio = round(max(0.10, min(0.76, float(parsed.y_ratio))), 3)
                parsed.x_ratio = round(max(0.36, min(0.64, float(parsed.x_ratio))), 3)
                if abs(parsed.x_ratio - 0.5) < 0.02 and abs(cv_fallback.x_ratio - 0.5) >= 0.06:
                    parsed.x_ratio = cv_fallback.x_ratio
                parsed.zone_luma = round(max(0.0, min(1.0, float(parsed.zone_luma))), 3)
                if len(parsed.eyebrow_hint.split()) > 3:
                    parsed.eyebrow_hint = " ".join(parsed.eyebrow_hint.split()[:2])
                return parsed
            except Exception as exc:
                logger.warning("VisualCompositionAgent vision failed on %s: %s", model_name, exc)

        return cv_fallback


class VideoUnderstandingAgent:
    """Subagent 1C: watches uploaded videos (frames + audio) to cut dead scenes & pick highlight cuts."""

    @staticmethod
    def _sanitize_report(
        report: VideoUnderstandingReport,
        *,
        video_assets: Sequence[EditMediaAsset],
        fallback: VideoUnderstandingReport,
    ) -> VideoUnderstandingReport:
        by_id = {m.media_id: m for m in video_assets}
        cleaned: list[VideoHighlightClip] = []
        for clip in report.highlights:
            m = by_id.get(clip.media_id)
            if m is None:
                continue
            max_d = max(1.5, float(m.duration_sec or 4.0))
            st = round(max(0.0, min(float(clip.start_sec), max(0.0, max_d - 1.2))), 2)
            en = round(min(max_d, max(st + 1.2, float(clip.end_sec))), 2)
            spd = round(min(2.0, max(0.5, float(clip.recommended_speed or 1.0))), 2)
            tr: TransitionType = "cut" if not cleaned else clip.transition_in
            cleaned.append(
                VideoHighlightClip(
                    media_id=m.media_id,
                    start_sec=st,
                    end_sec=en,
                    energy_score=round(min(10.0, max(1.0, float(clip.energy_score or 7.5))), 1),
                    shot_role=clip.shot_role,
                    recommended_speed=spd,
                    motion=clip.motion,
                    transition_in=tr,
                    reason=(clip.reason or "").strip()[:140],
                    suggested_overlay=(clip.suggested_overlay or "").strip()[:80],
                )
            )
        if not cleaned:
            return fallback
        return VideoUnderstandingReport(
            overall_story=(report.overall_story or fallback.overall_story).strip()[:240],
            recommended_music_mood=(report.recommended_music_mood or fallback.recommended_music_mood).strip()[:40],
            recommended_hook_overlay=(report.recommended_hook_overlay or "").strip()[:80],
            detected_pillar=report.detected_pillar if report.detected_pillar in ALL_PILLARS else fallback.detected_pillar,
            recommended_song_queries=[q.strip()[:60] for q in report.recommended_song_queries if q and q.strip()][:4],
            cut_out_notes=[n.strip()[:120] for n in report.cut_out_notes if n and n.strip()][:6],
            highlights=cleaned[:6],
        )

    @classmethod
    def inspect_videos(
        cls,
        settings: Settings,
        *,
        media_assets: Sequence[EditMediaAsset],
        brief: VoiceEditBrief,
        ffmpeg_exe: str,
        work_dir: Path,
        mock: bool = False,
    ) -> VideoUnderstandingReport | None:
        """Analyze full video timelines with Gemini 2.5 Flash (or OpenCV fallback) for smart cuts & transitions."""
        video_assets = [m for m in media_assets if m.kind == "video"]
        if not video_assets:
            return None

        local_highlights: list[VideoHighlightClip] = []
        per_vid_budget = (
            max(2.0, brief.target_duration_sec / len(video_assets))
            if brief.target_duration_sec
            else None
        )
        for v in video_assets:
            local_highlights.extend(
                analyze_video_highlights_local(
                    Path(v.local_path),
                    media_id=v.media_id,
                    duration_sec=v.duration_sec,
                    target_total_sec=per_vid_budget,
                    max_clips=4 if len(video_assets) == 1 else 2,
                )
            )
        for idx, h in enumerate(local_highlights):
            if idx == 0:
                h.transition_in = "cut"
            elif h.transition_in == "cut":
                h.transition_in = "dissolve"

        fallback_report = VideoUnderstandingReport(
            overall_story="Key active highlights selected with dead/static sections trimmed.",
            recommended_music_mood=brief.requested_mood or "cinematic",
            cut_out_notes=["Removed blurry, static, or dark dead frames automatically."],
            highlights=local_highlights,
        )

        if mock or not settings.has_gemini:
            return fallback_report

        work_dir.mkdir(parents=True, exist_ok=True)
        proxy_font = settings.assets_dir / "fonts" / "DMSans-Medium.ttf"
        proxy_parts: list[object] = []
        video_desc_lines: list[str] = []
        total_bytes = 0
        for idx, v in enumerate(video_assets[:4]):
            proxy_path = work_dir / f"_video_proxy_{idx}_{v.media_id}.mp4"
            built = build_video_analysis_proxy(
                ffmpeg_exe,
                Path(v.local_path),
                proxy_path,
                font_path=proxy_font if proxy_font.exists() else None,
            )
            if built is None or not built.exists():
                continue
            raw_b = built.read_bytes()
            if total_bytes + len(raw_b) > 17_000_000:
                continue
            total_bytes += len(raw_b)
            proxy_parts.append(types.Part.from_bytes(data=raw_b, mime_type="video/mp4"))
            video_desc_lines.append(
                f"- media_id={v.media_id!r} | duration_sec={v.duration_sec:.2f}s | has_audio={v.has_audio} | file={v.filename!r}"
            )

        if not proxy_parts:
            return fallback_report

        speech_note = (
            "IMPORTANT: `keep_original_audio` and `auto_subtitles` are enabled, so preserve continuous spoken sentences cleanly without cutting mid-word."
            if (brief.keep_original_audio and brief.auto_subtitles)
            else ""
        )
        dur_goal = (
            f"target **{brief.target_duration_sec:.1f}s** total output"
            if brief.target_duration_sec
            else "target **7.0s–14.0s** total output whenever raw video footage is >= 7s (do NOT over-cut a 10–20s video down to < 5s!)"
        )
        prompt = f"""
You are Subagent 1C (Senior Premiere Pro / CapCut Pro Instagram Reel Film Editor).
Watch EVERY frame and second of every attached MP4 video carefully.

IMPORTANT TIMECODE RULE:
Every attached analysis video has a **white timestamp badge (e.g., `1.75s`) burned into the top-left corner** at 4fps (0.25s precision).
Read those exact top-left timestamp numbers to choose razor-sharp `start_sec` and `end_sec` edit points!

User Brief:
{brief.model_dump_json(indent=2)}

Attached Videos (in order):
{chr(10).join(video_desc_lines)}

{speech_note}

Pro Editing & Story-Pacing Architecture:
1. **Ruthless Shot Curation (CUT OUT BAD FOOTAGE):** Strip out shaky camera starts/stops, blurry whip pans, bare ground/feet shots, roadside clutter/trash/plastic bags/rubble, and dead static holds. Log exact removed timestamp ranges in `cut_out_notes`.
2. **Multi-Beat Reel Rhythm (`2` to `6` cuts whenever usable footage is `>= 4.0s`) & Target Length:** Aim to {dur_goal}. Never return one lazy uncut clip or a tiny 3–4s stub if usable scenic footage exists! Build a dynamic cinema arc using `shot_role`:
   - **`hook` (1.0s–1.8s, `1.0x–1.25x`, `transition_in="cut"`):** Immediate visually arresting opening shot.
   - **`speed_ramp` (`1.5x–2.0x`, `transition_in="hblur"` / `"smoothleft"` / `"smoothright"`):** Fast-forward walking, approach motion, or sweeping pans to build high energy right into the hero drop.
   - **`hero_slowmo` (`0.5x–0.65x`, `motion="zoom_in"`, `transition_in="zoomin"` / `"cut"`):** Dreamy slow-motion + push-in zoom on the emotional/scenic peak (steaming chai, mountain vista reveal, river/clouds, golden light, reaction).
   - **`story_beat` / `outro` (`0.75x–1.0x`, `transition_in="dissolve"` / `"fadeblack"`):** Clean aesthetic closing frame ending cleanly before any shake.
3. **Motion (`motion`):** Set `"zoom_in"` on slow-mo hero scenic reveals, `"zoom_out"` on pull-back reveals, or `"none"` when the camera already pans strongly.
4. Suggest `overall_story`, `detected_pillar` (`motivational`, `emotional`, `heartbreak`, `nostalgia`, `travel`, `love`, `betrayal`, `relatable`, `sarcasm`, `peace`), `recommended_music_mood` (short 2–4 word mood vibe), and `recommended_song_queries` (2–3 specific real song/artist or vibe queries matching what happens in this video for `{settings.account_key}` preference). Do NOT change color grading unless the user requested it.
"""
        genai_client = genai.Client(api_key=settings.gemini_api_key)
        model_candidates = [
            m
            for m in dict.fromkeys(
                (
                    settings.gemini_video_editor_model,
                    "gemini-3.8-flash",
                    "gemini-3.7-flash",
                    "gemini-2.5-pro",
                    "gemini-2.5-flash",
                    settings.gemini_text_model,
                    settings.gemini_utility_model,
                )
            )
            if m
        ]
        for model_name in model_candidates:
            use_thinking = True
            for _attempt in range(2):
                try:
                    cfg_kwargs: dict[str, object] = {
                        "response_mime_type": "application/json",
                        "response_schema": VideoUnderstandingReport,
                        "temperature": 0.2,
                    }
                    if use_thinking:
                        cfg_kwargs["thinking_config"] = types.ThinkingConfig(thinking_budget=2048)
                    res = genai_client.models.generate_content(
                        model=model_name,
                        contents=[*proxy_parts, prompt],
                        config=types.GenerateContentConfig(**cfg_kwargs),  # type: ignore[arg-type]
                    )
                    parsed = VideoUnderstandingReport.model_validate_json(res.text)
                    return cls._sanitize_report(parsed, video_assets=video_assets, fallback=fallback_report)
                except Exception as exc:
                    if use_thinking and "thinking" in str(exc).lower():
                        use_thinking = False
                        continue
                    logger.warning("VideoUnderstandingAgent failed on %s: %s", model_name, exc)
                    break

        return fallback_report


def _fit_segments_to_target_duration(
    segs: list[TimelineSegmentSpec],
    media_assets: Sequence[EditMediaAsset],
    target_duration_sec: float | None,
) -> list[TimelineSegmentSpec]:
    """Expand or trim segment windows so rendered Reel duration matches target_duration_sec closely."""
    if target_duration_sec is None or not segs:
        return segs
    target = round(min(60.0, max(2.0, float(target_duration_sec))), 2)
    out = [s.model_copy(deep=True) for s in segs]
    by_id = {m.media_id: m for m in media_assets}

    vid_indices_by_id: dict[str, list[int]] = {}
    for idx, s in enumerate(out):
        asset = by_id.get(s.media_id)
        if s.source_type == "user_media" and asset is not None and asset.kind == "video":
            vid_indices_by_id.setdefault(s.media_id, []).append(idx)

    cur_total = sum(float(s.display_duration_sec) for s in out)
    if cur_total < target * 0.85:
        need = target - cur_total
        # Pass 1: expand video trim windows into unused clean source footage
        for idx, s in enumerate(out):
            if need <= 0.15:
                break
            asset = by_id.get(s.media_id)
            if s.source_type == "user_media" and asset is not None and asset.kind == "video" and asset.duration_sec > 0:
                same_id_idxs = vid_indices_by_id.get(s.media_id, [])
                pos_in_id = same_id_idxs.index(idx)
                next_start = (
                    float(out[same_id_idxs[pos_in_id + 1]].trim_start_sec or asset.duration_sec)
                    if pos_in_id + 1 < len(same_id_idxs)
                    else float(asset.duration_sec)
                )
                prev_end = (
                    float(out[same_id_idxs[pos_in_id - 1]].trim_end_sec or 0.0)
                    if pos_in_id - 1 >= 0
                    else 0.0
                )
                t_st = float(s.trim_start_sec or 0.0)
                t_en = float(s.trim_end_sec if s.trim_end_sec is not None else t_st + s.display_duration_sec * s.speed)
                spd = max(0.5, float(s.speed or 1.0))

                right_room = max(0.0, min(float(asset.duration_sec), next_start) - t_en)
                add_right = min(right_room, need * spd)
                t_en += add_right
                need -= add_right / spd

                if need > 0.15 and t_st > prev_end:
                    left_room = max(0.0, t_st - prev_end)
                    add_left = min(left_room, need * spd)
                    t_st -= add_left
                    need -= add_left / spd

                s.trim_start_sec = round(t_st, 2)
                s.trim_end_sec = round(t_en, 2)
                s.display_duration_sec = round(max(1.0, (t_en - t_st) / spd), 2)
            elif s.source_type in {"stock_broll", "ai_image"} or (asset is not None and asset.kind == "image"):
                add_img = min(need, 8.0)
                s.display_duration_sec = round(s.display_duration_sec + add_img, 2)
                need -= add_img

        # Pass 2: if source clip is shorter than target, gently stretch slow-mo (floor 0.55x)
        cur_total = sum(float(s.display_duration_sec) for s in out)
        if cur_total < target * 0.85:
            scale = cur_total / max(1.0, target)
            for s in out:
                asset = by_id.get(s.media_id)
                if s.source_type == "user_media" and asset is not None and asset.kind == "video":
                    raw_span = max(0.8, float(s.trim_end_sec or s.display_duration_sec) - float(s.trim_start_sec or 0.0))
                    new_spd = round(max(0.55, float(s.speed or 1.0) * scale), 2)
                    s.speed = new_spd
                    s.display_duration_sec = round(raw_span / new_spd, 2)
                else:
                    s.display_duration_sec = round(min(15.0, s.display_duration_sec / max(0.4, scale)), 2)

    elif cur_total > target * 1.18 and len(out) >= 1:
        scale = target / cur_total
        for s in out:
            new_d = round(max(1.2, float(s.display_duration_sec) * scale), 2)
            s.display_duration_sec = new_d
            asset = by_id.get(s.media_id)
            if s.source_type == "user_media" and asset is not None and asset.kind == "video":
                max_d = float(asset.duration_sec or (s.trim_start_sec + new_d * s.speed))
                s.trim_end_sec = round(min(max_d, float(s.trim_start_sec or 0.0) + new_d * float(s.speed or 1.0)), 2)

    return out


class EditDirectorAgent:
    """Subagent 2: decomposes VoiceEditBrief + probed media into coordinated subagent tasks."""

    @staticmethod
    def _wants_behind_subject(instructions: str) -> bool:
        low = (instructions or "").lower()
        return any(k in low for k in ("behind me", "behind subject", "text behind", "3d text"))

    @classmethod
    def _apply_composition_to_overlays(
        cls,
        plan: EditTaskPlan,
        composition: VisualCompositionAnalysis | None,
        *,
        instructions: str = "",
    ) -> EditTaskPlan:
        if composition is None and not cls._wants_behind_subject(instructions):
            return plan
        if not plan.overlay_tasks:
            return plan
        total_dur = max(2.0, sum(s.display_duration_sec for s in plan.timeline_tasks))
        wants_behind = cls._wants_behind_subject(instructions)
        pos = _zone_to_overlay_pos(composition.safe_zone) if composition else "center"
        for idx, ov in enumerate(plan.overlay_tasks):
            if composition is not None:
                if ov.y_ratio is None:
                    ov.y_ratio = composition.y_ratio
                    ov.position = pos
                if abs(ov.x_ratio - 0.5) < 0.01 and abs(composition.x_ratio - 0.5) >= 0.02:
                    ov.x_ratio = composition.x_ratio
                if ov.ink_mode == "auto":
                    ov.ink_mode = composition.recommended_ink
                if idx == 0 and not ov.eyebrow and composition.eyebrow_hint:
                    ov.eyebrow = composition.eyebrow_hint
            if len(ov.text.split()) > 4:
                ov.behind_subject = False
            elif wants_behind:
                ov.behind_subject = True
            if len(plan.overlay_tasks) == 1 and ov.end_sec - ov.start_sec < total_dur * 0.65:
                ov.start_sec = 0.75
                ov.end_sec = round(max(3.5, total_dur - 0.35), 2)
        return plan

    @classmethod
    def _fallback_plan(
        cls,
        brief: VoiceEditBrief,
        media_assets: Sequence[EditMediaAsset],
        *,
        has_custom_music: bool,
        composition: VisualCompositionAnalysis | None = None,
        video_report: VideoUnderstandingReport | None = None,
    ) -> EditTaskPlan:
        n = max(1, len(media_assets) + len(brief.extra_broll_requests) + len(brief.extra_image_requests))
        all_images = all(m.kind == "image" for m in media_assets) if media_assets else False
        if brief.target_duration_sec:
            per_dur = round(max(1.5, min(14.0, brief.target_duration_sec / n)), 2)
        elif n == 1 and all_images:
            per_dur = 12.0 if brief.wants_lyrics_overlay else 9.5
        elif n == 1:
            per_dur = 6.5
        else:
            per_dur = 3.5

        lower_inst = brief.normalized_instructions.lower()
        crop_mode: CropMode = "fit_blur" if ("fit" in lower_inst or "blur" in lower_inst or "no crop" in lower_inst) else "fill"
        speed = 0.75 if ("slow" in lower_inst or "slomo" in lower_inst or "slow-mo" in lower_inst) else (1.4 if "fast" in lower_inst else 1.0)
        grade: ColorGrade = brief.requested_color_grade

        by_id = {m.media_id: m for m in media_assets}
        segs: list[TimelineSegmentSpec] = []
        covered_video_ids: set[str] = set()

        if video_report is not None and video_report.highlights:
            for h in video_report.highlights:
                m = by_id.get(h.media_id)
                if m is None or m.kind != "video":
                    continue
                covered_video_ids.add(m.media_id)
                h_speed = h.recommended_speed if speed == 1.0 else speed
                seg_dur = round(max(1.0, (h.end_sec - h.start_sec) / max(0.5, h_speed)), 2)
                segs.append(
                    TimelineSegmentSpec(
                        source_type="user_media",
                        media_id=m.media_id,
                        trim_start_sec=h.start_sec,
                        trim_end_sec=h.end_sec,
                        display_duration_sec=seg_dur,
                        speed=h_speed,
                        crop_mode=crop_mode,
                        color_grade=grade,
                        motion=h.motion,
                        transition_in="cut" if not segs else h.transition_in,
                        mute_clip_audio=(not brief.keep_original_audio),
                    )
                )

        for idx, m in enumerate(media_assets):
            if m.media_id in covered_video_ids:
                continue
            clip_dur = (
                min(m.duration_sec, per_dur * speed)
                if m.kind == "video" and m.duration_sec > 0
                else per_dur
            )
            segs.append(
                TimelineSegmentSpec(
                    source_type="user_media",
                    media_id=m.media_id,
                    trim_start_sec=0.0,
                    trim_end_sec=clip_dur if m.kind == "video" else None,
                    display_duration_sec=round(clip_dur / speed, 2) if m.kind == "video" else per_dur,
                    speed=speed,
                    crop_mode=crop_mode,
                    color_grade=grade,
                    motion="zoom_in" if m.kind == "image" else "none",
                    transition_in="cut" if (not segs and idx == 0) else "dissolve",
                    mute_clip_audio=(not brief.keep_original_audio),
                )
            )
        for q in brief.extra_broll_requests:
            segs.append(
                TimelineSegmentSpec(
                    source_type="stock_broll",
                    broll_query=q,
                    display_duration_sec=per_dur,
                    color_grade=grade,
                    transition_in="fade",
                )
            )
        for p in brief.extra_image_requests:
            segs.append(
                TimelineSegmentSpec(
                    source_type="ai_image",
                    ai_image_prompt=p,
                    display_duration_sec=per_dur,
                    color_grade=grade,
                    motion="zoom_in",
                    transition_in="fade",
                )
            )

        if brief.target_duration_sec is not None:
            segs = _fit_segments_to_target_duration(segs, media_assets, brief.target_duration_sec)

        total_dur = max(2.0, sum(s.display_duration_sec for s in segs))
        ov_pos: OverlayPosition = _zone_to_overlay_pos(composition.safe_zone) if composition else "center"
        ov_y = composition.y_ratio if composition else None
        ov_x = composition.x_ratio if composition else 0.5
        ov_ink: InkMode = composition.recommended_ink if composition else "auto"
        ov_eyebrow = composition.eyebrow_hint if composition else ""
        wants_behind = cls._wants_behind_subject(brief.normalized_instructions)

        overlays: list[TextOverlaySpec] = []
        if brief.requested_overlays:
            if len(brief.requested_overlays) == 1:
                txt = brief.requested_overlays[0]
                overlays.append(
                    TextOverlaySpec(
                        text=txt,
                        eyebrow=ov_eyebrow,
                        start_sec=0.75,
                        end_sec=round(max(2.5, total_dur - 0.35), 2),
                        position=ov_pos,
                        y_ratio=ov_y,
                        x_ratio=ov_x,
                        ink_mode=ov_ink,
                        behind_subject=bool(wants_behind and len(txt.split()) <= 4),
                        kinetic=True,
                        style_preset="poetic_serif",
                    )
                )
            else:
                usable = max(1.6, total_dur - 0.95)
                slot = usable / len(brief.requested_overlays)
                for idx, txt in enumerate(brief.requested_overlays):
                    overlays.append(
                        TextOverlaySpec(
                            text=txt,
                            eyebrow=ov_eyebrow if idx == 0 else "",
                            start_sec=round(0.60 + idx * slot, 2),
                            end_sec=round(min(total_dur - 0.30, 0.60 + (idx + 1) * slot), 2),
                            position=ov_pos,
                            y_ratio=ov_y,
                            x_ratio=ov_x,
                            ink_mode=ov_ink,
                            behind_subject=bool(wants_behind and len(txt.split()) <= 4),
                            kinetic=True,
                            style_preset="poetic_serif",
                        )
                    )

        has_audio = any(m.has_audio for m in media_assets)
        if has_custom_music or brief.add_music:
            mode: Literal["original_only", "music_only", "original_plus_music", "silent"] = (
                "original_plus_music" if (has_audio and brief.keep_original_audio) else "music_only"
            )
        else:
            mode = "original_only" if (has_audio and brief.keep_original_audio) else "silent"

        lang: Language = "en" if brief.detected_language == "en" else "hi"
        return EditTaskPlan(
            summary=f"Edited {len(segs)} segment(s) · grade={brief.requested_color_grade} · audio={mode}",
            timeline_tasks=segs,
            overlay_tasks=overlays,
            audio_task=AudioMixSpec(
                mode=mode,
                original_volume=1.0,
                music_volume=0.35 if mode == "original_plus_music" else 0.92,
                music_query=brief.requested_song_query,
                music_language=lang,
                music_mood=brief.requested_mood or "cinematic",
            ),
            auto_subtitles=brief.auto_subtitles,
            subtitle_language=lang,
            caption=f"Edited Reel ✨ ({brief.requested_mood})",
            hashtags=["reels", "editedreel", "aesthetic", "trending"],
        )

    @classmethod
    def _enforce_video_highlights_plan(
        cls,
        plan: EditTaskPlan,
        video_report: VideoUnderstandingReport | None,
        media_assets: Sequence[EditMediaAsset],
        brief: VoiceEditBrief,
        *,
        has_custom_music: bool,
    ) -> EditTaskPlan:
        """Preserve Pro multi-cut highlights, speed-ramps, and transitions if an LLM flattened them."""
        if video_report is None or not video_report.highlights:
            return plan
        by_id = {m.media_id: m for m in media_assets}
        valid_highlights = [
            h for h in video_report.highlights
            if by_id.get(h.media_id) is not None and by_id[h.media_id].kind == "video"
        ]
        if not valid_highlights:
            return plan

        video_segs_in_plan = [
            s for s in plan.timeline_tasks
            if s.source_type == "user_media"
            and by_id.get(s.media_id) is not None
            and by_id[s.media_id].kind == "video"
        ]
        needs_multi_cut = len(valid_highlights) >= 2 and len(video_segs_in_plan) < len(valid_highlights)
        report_has_ramp = any(abs(float(h.recommended_speed or 1.0) - 1.0) >= 0.12 for h in valid_highlights)
        plan_has_ramp = any(abs(float(s.speed or 1.0) - 1.0) >= 0.12 for s in video_segs_in_plan)
        if not (needs_multi_cut or (report_has_ramp and not plan_has_ramp)):
            return plan

        lower_inst = brief.normalized_instructions.lower()
        default_crop: CropMode = (
            video_segs_in_plan[0].crop_mode
            if video_segs_in_plan
            else ("fit_blur" if ("fit" in lower_inst or "blur" in lower_inst or "no crop" in lower_inst) else "fill")
        )
        default_mute = (
            video_segs_in_plan[0].mute_clip_audio
            if video_segs_in_plan
            else (not brief.keep_original_audio)
        )

        rebuilt_videos: list[TimelineSegmentSpec] = []
        covered_ids: set[str] = set()
        for h in valid_highlights:
            covered_ids.add(h.media_id)
            spd = round(min(2.0, max(0.5, float(h.recommended_speed or 1.0))), 2)
            seg_dur = round(max(1.0, (h.end_sec - h.start_sec) / max(0.5, spd)), 2)
            rebuilt_videos.append(
                TimelineSegmentSpec(
                    source_type="user_media",
                    media_id=h.media_id,
                    trim_start_sec=h.start_sec,
                    trim_end_sec=h.end_sec,
                    display_duration_sec=seg_dur,
                    speed=spd,
                    crop_mode=default_crop,
                    color_grade=brief.requested_color_grade,
                    motion=h.motion,
                    transition_in="cut" if not rebuilt_videos else h.transition_in,
                    mute_clip_audio=default_mute,
                )
            )

        preserved_other = [
            s for s in plan.timeline_tasks
            if not (s.source_type == "user_media" and s.media_id in covered_ids)
        ]
        updated_plan = plan.model_copy(deep=True)
        updated_plan.timeline_tasks = _fit_segments_to_target_duration(
            [*rebuilt_videos, *preserved_other],
            media_assets,
            brief.target_duration_sec,
        )
        return sanitize_edit_plan(updated_plan, media_assets, brief, has_custom_music=has_custom_music)

    @classmethod
    def plan_tasks(
        cls,
        settings: Settings,
        *,
        brief: VoiceEditBrief,
        media_assets: Sequence[EditMediaAsset],
        has_custom_music: bool = False,
        composition: VisualCompositionAnalysis | None = None,
        video_report: VideoUnderstandingReport | None = None,
        mock: bool = False,
    ) -> EditTaskPlan:
        """Create and sanitize a structured EditTaskPlan for downstream specialist subagents."""
        if mock or not settings.has_gemini:
            raw = cls._fallback_plan(
                brief,
                media_assets,
                has_custom_music=has_custom_music,
                composition=composition,
                video_report=video_report,
            )
            return sanitize_edit_plan(raw, media_assets, brief, has_custom_music=has_custom_music)

        media_lines = [
            (
                f"- media_id={m.media_id!r} | kind={m.kind} | dur={m.duration_sec:.2f}s | "
                f"size={m.width}x{m.height} | has_audio={m.has_audio} | name={m.filename!r}"
            )
            for m in media_assets
        ]
        comp_block = (
            f"\nVisual Composition Analysis (from Vision Subagent):\n{composition.model_dump_json(indent=2)}\n"
            if composition is not None
            else ""
        )
        video_block = (
            f"\nVideo Understanding Report (watched full videos & selected highlight cuts):\n{video_report.model_dump_json(indent=2)}\n"
            if video_report is not None
            else ""
        )
        prompt = f"""
You are Subagent 2 (Lead Edit Director) orchestrating specialist subagents:
- Subagent 3 (`VisualTimelineAgent`) handles trimming, speed, fill/fit_blur framing, cinema LUT grading, image Ken Burns motion, and optional stock B-roll / AI images.
- Subagent 4 (`TextOverlayAgent`) handles box-free editorial titles/quotes in open negative space and auto-subtitles.
- Subagent 5 (`AudioMixAgent`) handles original audio + background music mixing.

User Brief (from Subagent 1):
{brief.model_dump_json(indent=2)}
{comp_block}{video_block}
User Uploaded Media Assets:
{chr(10).join(media_lines)}
User Uploaded Custom Music Track: {has_custom_music}

Rules:
1. When `VideoUnderstandingReport` has `highlights`, USE those exact highlight `media_id`, `trim_start_sec`, `trim_end_sec`, `recommended_speed` (`speed` — preserve slow-mo `0.5–0.75` and fast speed-ramps `1.4–2.0` verbatim!), and `transition_in` values to cut boring/cluttered scenes and build a dynamically edited multi-cut Reel with smooth cinema transitions. Otherwise assign every uploaded `media_id` cleanly in `timeline_tasks` (for a single still photo with no target duration, set `display_duration_sec` to 9.5 or 12.0 if `wants_lyrics_overlay`).
2. Respect `trim_start_sec`, `trim_end_sec`, `speed` (0.5–2.0), `crop_mode` (`fill` or `fit_blur`), `color_grade`, and `transition_in` (`cut`, `fade`, `dissolve`, `smoothleft`, `smoothright`, `smoothup`, `hblur`, `zoomin`, `fadeblack`). NEVER change `color_grade` away from `natural` unless the user explicitly requested a filter/grade.
3. Include `stock_broll` (`broll_query`) or `ai_image` (`ai_image_prompt`) segments ONLY if the user asked to add extra clips/images.
4. Put requested text quotes/titles in `overlay_tasks` placed inside the Visual Composition's `safe_zone` (`y_ratio`, `ink_mode`), spanning `[0.75, total_dur - 0.35]` for single quotes or clean non-overlapping slices within total timeline duration.
5. Choose `audio_task.mode`: `original_only`, `music_only`, `original_plus_music`, or `silent`. Keep `music_language` matching Hindi/Hinglish (`hi`) vs English (`en`).
"""
        genai_client = genai.Client(api_key=settings.gemini_api_key)
        model_candidates = [
            m
            for m in dict.fromkeys(
                (
                    (
                        settings.gemini_video_editor_model,
                        "gemini-3.8-flash",
                        "gemini-3.7-flash",
                        "gemini-2.5-pro",
                        "gemini-2.5-flash",
                    )
                    if video_report is not None
                    else ()
                )
                + (settings.gemini_text_model, "gemini-2.5-flash", settings.gemini_utility_model)
            )
            if m
        ]
        for model_name in model_candidates:
            try:
                res = genai_client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        response_schema=EditTaskPlan,
                        temperature=0.2,
                    ),
                )
                parsed = EditTaskPlan.model_validate_json(res.text)
                if brief.target_duration_sec is not None:
                    parsed.timeline_tasks = _fit_segments_to_target_duration(
                        parsed.timeline_tasks,
                        media_assets,
                        brief.target_duration_sec,
                    )
                sanitized = sanitize_edit_plan(parsed, media_assets, brief, has_custom_music=has_custom_music)
                enforced = cls._enforce_video_highlights_plan(
                    sanitized,
                    video_report,
                    media_assets,
                    brief,
                    has_custom_music=has_custom_music,
                )
                return cls._apply_composition_to_overlays(
                    enforced,
                    composition,
                    instructions=brief.normalized_instructions,
                )
            except Exception as exc:
                logger.warning("EditDirectorAgent failed on %s: %s", model_name, exc)

        raw = cls._fallback_plan(
            brief,
            media_assets,
            has_custom_music=has_custom_music,
            composition=composition,
            video_report=video_report,
        )
        return sanitize_edit_plan(raw, media_assets, brief, has_custom_music=has_custom_music)


class VisualTimelineAgent:
    """Subagent 3: resolves every user media, stock B-roll, and AI image segment & 2x image canvas."""

    @staticmethod
    def prepare(
        settings: Settings,
        db: Database,
        *,
        plan: EditTaskPlan,
        media_assets: Sequence[EditMediaAsset],
        work_dir: Path,
        mock: bool = False,
    ) -> list[PreparedSegment]:
        by_id = {m.media_id: m for m in media_assets}
        style_map: dict[ColorGrade, StylePreset] = {
            "natural": "whisper_minimal",
            "cinematic": "cinematic_film",
            "warm": "golden_editorial",
            "moody": "midnight_glow",
            "bw": "dark_minimal",
            "vibrant": "golden_editorial",
            "vintage": "poetic_serif",
        }
        prepared: list[PreparedSegment] = []

        for idx, spec in enumerate(plan.timeline_tasks):
            seg_dir = work_dir / f"seg_{idx}"
            seg_dir.mkdir(parents=True, exist_ok=True)
            preset = style_map.get(spec.color_grade, "cinematic_film")

            if spec.source_type == "stock_broll":
                asset = acquire_visual_asset(
                    settings,
                    prompt=spec.broll_query or "cinematic mood landscape",
                    pillar="travel",
                    style_preset=preset,
                    out_dir=seg_dir,
                    db=db,
                    mock=mock,
                    video_search_query=spec.broll_query or "cinematic landscape",
                    clip_count=1,
                    bg_mode="video",
                )
                is_img = asset.kind == "image"
                styled_2x = None
                depth: dict[str, Any] = {"has_subject": False}
                if is_img:
                    styled_2x = seg_dir / f"seg_{idx}_2x.png"
                    enhance_cinema_photo(
                        asset.path,
                        styled_2x,
                        grade=spec.color_grade,
                        target_width=1620,
                        target_height=2880,
                    )
                    if spec.depth_parallax:
                        depth = extract_subject_depth_layers(styled_2x, seg_dir, seg_idx=idx, mock=mock)
                prepared.append(
                    PreparedSegment(
                        kind="image" if is_img else "video",
                        source_path=asset.path,
                        styled_2x_path=styled_2x,
                        trim_start_sec=0.0,
                        raw_duration_sec=spec.display_duration_sec,
                        effective_duration_sec=spec.display_duration_sec,
                        speed=1.0 if is_img else spec.speed,
                        crop_mode=spec.crop_mode,
                        color_grade=spec.color_grade,
                        motion=spec.motion,
                        transition_in=spec.transition_in,
                        has_audio=False,
                        mute_clip_audio=True,
                        label=f"broll:{spec.broll_query[:25]}",
                        bg_parallax_path=depth.get("bg_path") if depth.get("has_subject") else None,
                        fg_subject_path=depth.get("fg_path") if depth.get("has_subject") else None,
                        subject_bbox=depth.get("subject_bbox") if depth.get("has_subject") else None,
                    )
                )
                continue

            if spec.source_type == "ai_image":
                asset = acquire_visual_asset(
                    settings,
                    prompt=spec.ai_image_prompt or "9:16 atmospheric scene, zero text",
                    pillar="peace",
                    style_preset=preset,
                    out_dir=seg_dir,
                    db=db,
                    mock=mock,
                    clip_count=1,
                    bg_mode="image",
                )
                styled_2x = seg_dir / f"seg_{idx}_2x.png"
                enhance_cinema_photo(
                    asset.path,
                    styled_2x,
                    grade=spec.color_grade,
                    target_width=1620,
                    target_height=2880,
                )
                depth = (
                    extract_subject_depth_layers(styled_2x, seg_dir, seg_idx=idx, mock=mock)
                    if spec.depth_parallax
                    else {"has_subject": False}
                )
                prepared.append(
                    PreparedSegment(
                        kind="image",
                        source_path=asset.path,
                        styled_2x_path=styled_2x,
                        trim_start_sec=0.0,
                        raw_duration_sec=spec.display_duration_sec,
                        effective_duration_sec=spec.display_duration_sec,
                        speed=1.0,
                        crop_mode=spec.crop_mode,
                        color_grade=spec.color_grade,
                        motion=spec.motion,
                        transition_in=spec.transition_in,
                        has_audio=False,
                        mute_clip_audio=True,
                        label=f"ai_img:{spec.ai_image_prompt[:25]}",
                        bg_parallax_path=depth.get("bg_path") if depth.get("has_subject") else None,
                        fg_subject_path=depth.get("fg_path") if depth.get("has_subject") else None,
                        subject_bbox=depth.get("subject_bbox") if depth.get("has_subject") else None,
                    )
                )
                continue

            asset_meta = by_id.get(spec.media_id)
            if asset_meta is None:
                continue
            src_path = Path(asset_meta.local_path)
            if asset_meta.kind == "image":
                styled_2x = seg_dir / f"seg_{idx}_2x.png"
                enhance_cinema_photo(
                    src_path,
                    styled_2x,
                    grade=spec.color_grade,
                    target_width=1620,
                    target_height=2880,
                )
                depth = (
                    extract_subject_depth_layers(styled_2x, seg_dir, seg_idx=idx, mock=mock)
                    if spec.depth_parallax
                    else {"has_subject": False}
                )
                prepared.append(
                    PreparedSegment(
                        kind="image",
                        source_path=src_path,
                        styled_2x_path=styled_2x,
                        trim_start_sec=0.0,
                        raw_duration_sec=spec.display_duration_sec,
                        effective_duration_sec=spec.display_duration_sec,
                        speed=1.0,
                        crop_mode=spec.crop_mode,
                        color_grade=spec.color_grade,
                        motion=spec.motion,
                        transition_in=spec.transition_in,
                        has_audio=False,
                        mute_clip_audio=True,
                        label=asset_meta.filename,
                        bg_parallax_path=depth.get("bg_path") if depth.get("has_subject") else None,
                        fg_subject_path=depth.get("fg_path") if depth.get("has_subject") else None,
                        subject_bbox=depth.get("subject_bbox") if depth.get("has_subject") else None,
                    )
                )
            else:
                raw_dur = round(
                    max(0.8, (spec.trim_end_sec or (spec.trim_start_sec + spec.display_duration_sec * spec.speed)) - spec.trim_start_sec),
                    3,
                )
                eff_dur = round(max(0.8, raw_dur / spec.speed), 3)
                prepared.append(
                    PreparedSegment(
                        kind="video",
                        source_path=src_path,
                        styled_2x_path=None,
                        trim_start_sec=spec.trim_start_sec,
                        raw_duration_sec=raw_dur,
                        effective_duration_sec=eff_dur,
                        speed=spec.speed,
                        crop_mode=spec.crop_mode,
                        color_grade=spec.color_grade,
                        motion=spec.motion,
                        transition_in=spec.transition_in,
                        has_audio=asset_meta.has_audio,
                        mute_clip_audio=spec.mute_clip_audio,
                        label=asset_meta.filename,
                    )
                )
        return prepared


class TextOverlayAgent:
    """Subagent 4: builds optional auto-subtitles & renders transparent 1080x1920 text PNG overlays."""

    @staticmethod
    def _render_overlay_png(
        settings: Settings,
        spec: TextOverlaySpec,
        out_path: Path,
    ) -> Path:
        preset_cfg = STYLE_PRESETS.get(spec.style_preset, STYLE_PRESETS["poetic_serif"])
        role = str(preset_cfg.get("hook_font", "playfair"))
        font_size = max(36, min(88, int(round(56 * spec.font_scale))))
        font = _load_font(settings, role, font_size)

        img = Image.new("RGBA", (REEL_WIDTH, REEL_HEIGHT), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        max_w = 820
        lines = _wrap_text(draw, spec.text, font, max_w)
        line_h = int(round(font_size * 1.28))
        text_h = max(line_h, len(lines) * line_h)

        widths = []
        for ln in lines:
            bbox = draw.textbbox((0, 0), ln, font=font)
            widths.append(bbox[2] - bbox[0])
        box_w = min(REEL_WIDTH - 80, max(widths or [200]) + 72)
        box_h = text_h + 44

        y_map: dict[OverlayPosition, int] = {
            "top": 270,
            "center": (REEL_HEIGHT - box_h) // 2,
            "bottom": REEL_HEIGHT - box_h - 330,
        }
        top_y = y_map.get(spec.position, (REEL_HEIGHT - box_h) // 2)
        left_x = (REEL_WIDTH - box_w) // 2

        draw.rounded_rectangle(
            (left_x, top_y, left_x + box_w, top_y + box_h),
            radius=28,
            fill=(10, 12, 18, 155),
            outline=(255, 255, 255, 55),
            width=2,
        )
        cur_y = top_y + 22
        for ln in lines:
            bbox = draw.textbbox((0, 0), ln, font=font)
            lw = bbox[2] - bbox[0]
            tx = (REEL_WIDTH - lw) // 2
            draw.text((tx + 2, cur_y + 2), ln, font=font, fill=(0, 0, 0, 190))
            draw.text((tx, cur_y), ln, font=font, fill=(252, 250, 246, 255))
            cur_y += line_h

        out_path.parent.mkdir(parents=True, exist_ok=True)
        img.save(out_path, format="PNG")
        return out_path

    @classmethod
    def _snap_overlays_to_beats(
        cls,
        specs: list[TextOverlaySpec],
        beats: Sequence[float],
        total_dur: float,
    ) -> list[TextOverlaySpec]:
        """Snap kinetic text entrance timestamps softly to nearby musical beats."""
        if not beats or not specs:
            return specs
        out: list[TextOverlaySpec] = []
        for idx, spec in enumerate(specs):
            copy_spec = spec.model_copy(deep=True)
            # Snap quote entrances within +-0.42s to the strongest nearby beat
            nearest = min(beats, key=lambda b: abs(b - copy_spec.start_sec))
            if abs(nearest - copy_spec.start_sec) <= 0.42 and nearest + 1.1 <= copy_spec.end_sec:
                copy_spec.start_sec = round(max(0.35 if idx == 0 else copy_spec.start_sec - 0.35, min(total_dur - 1.2, nearest)), 2)
            out.append(copy_spec)
        return out

    @classmethod
    def prepare(
        cls,
        settings: Settings,
        *,
        plan: EditTaskPlan,
        segments: Sequence[PreparedSegment],
        work_dir: Path,
        audio_mix: PreparedAudioMix | None = None,
        preselected_track: AudioTrack | None = None,
        wants_lyrics_overlay: bool = False,
        composition: VisualCompositionAnalysis | None = None,
        beats: Sequence[float] | None = None,
        mock: bool = False,
    ) -> list[PreparedOverlay]:
        specs = list(plan.overlay_tasks)
        _, _, total_dur = _compute_timeline_starts_and_total(segments)
        total_dur = max(1.5, total_dur)

        if wants_lyrics_overlay and audio_mix is not None and audio_mix.music_path is not None and audio_mix.music_path.exists():
            track_for_lyrics = preselected_track or AudioTrack(
                audio_id="editor_song",
                source="local",
                title=audio_mix.music_title or "Selected Song",
                duration_ms=int(round(total_dur * 1000)),
                start_sec=audio_mix.music_start_sec,
                local_path=str(audio_mix.music_path),
            )
            try:
                lyrics_plan = extract_synced_lyrics_from_audio(
                    settings,
                    track_for_lyrics,
                    start_sec=audio_mix.music_start_sec,
                    duration_sec=total_dur,
                    language=plan.subtitle_language,
                    temp_dir=work_dir,
                    mock=mock,
                )
                for cue in lyrics_plan.cues:
                    specs.append(
                        TextOverlaySpec(
                            text=cue.text,
                            start_sec=round(max(0.0, cue.start_sec), 2),
                            end_sec=round(min(total_dur, max(cue.start_sec + 0.6, cue.end_sec)), 2),
                            position="center",
                            style_preset="poetic_serif",
                        )
                    )
            except Exception as exc:
                logger.warning("Song lyrics overlay extraction skipped: %s", exc)

        if plan.auto_subtitles and not mock and settings.has_gemini:
            offset_sec = 0.0
            ffmpeg_exe = resolve_ffmpeg_exe(settings)
            for idx, seg in enumerate(segments):
                if seg.kind == "video" and seg.has_audio:
                    wav_out = work_dir / f"_sub_clip_{idx}.wav"
                    proc = subprocess.run(
                        [
                            ffmpeg_exe,
                            "-y",
                            "-ss",
                            f"{seg.trim_start_sec:.2f}",
                            "-t",
                            f"{seg.raw_duration_sec:.2f}",
                            "-i",
                            str(seg.source_path),
                            "-vn",
                            "-ar",
                            "16000",
                            "-ac",
                            "1",
                            str(wav_out),
                        ],
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                    if proc.returncode == 0 and wav_out.exists() and wav_out.stat().st_size > 2000:
                        try:
                            dummy_track = AudioTrack(
                                audio_id=f"clip_{idx}",
                                source="synthetic",
                                title="Spoken Audio",
                                duration_ms=int(round(seg.effective_duration_sec * 1000)),
                            )
                            draft = LyricTranscriberAgent.extract_verified_lyrics(
                                settings,
                                wav_out.read_bytes(),
                                "audio/wav",
                                dummy_track,
                                duration_sec=seg.effective_duration_sec,
                                language=plan.subtitle_language,
                            )
                            if draft and draft.lines:
                                synced = LyricSyncAgent.align_lines_to_audio(
                                    settings,
                                    wav_out,
                                    draft,
                                    duration_sec=seg.effective_duration_sec,
                                    language=plan.subtitle_language,
                                )
                                for cue in synced.cues:
                                    specs.append(
                                        TextOverlaySpec(
                                            text=cue.text,
                                            start_sec=round(offset_sec + cue.start_sec, 2),
                                            end_sec=round(offset_sec + cue.end_sec, 2),
                                            position="bottom",
                                            style_preset="whisper_minimal",
                                            font_scale=0.88,
                                        )
                                    )
                        except Exception as exc:
                            logger.warning("Auto-subtitle extraction skipped for seg %d: %s", idx, exc)
                offset_sec += seg.effective_duration_sec

        if beats and not wants_lyrics_overlay:
            specs = cls._snap_overlays_to_beats(specs, beats, total_dur)

        seg_starts, _, total_dur = _compute_timeline_starts_and_total(segments)
        zone_luma = composition.zone_luma if composition is not None else None
        primary_subject_bbox = next(
            (s.subject_bbox for s in segments if s.fg_subject_path is not None and s.subject_bbox is not None),
            None,
        )
        default_y_map = {"top": 0.145, "center": 0.455, "bottom": 0.71}
        overlays: list[PreparedOverlay] = []
        for idx, spec in enumerate(specs):
            eff_y = float(spec.y_ratio) if spec.y_ratio is not None else default_y_map.get(spec.position, 0.455)
            eff_x = float(getattr(spec, "x_ratio", 0.5) or 0.5)
            contrast = measure_timeline_overlay_contrast(
                segments,
                seg_starts,
                start_sec=spec.start_sec,
                end_sec=spec.end_sec,
                x_ratio=eff_x,
                y_ratio=eff_y,
            )
            spec_for_render = spec.model_copy(deep=True)
            if contrast.get("has_samples"):
                if contrast.get("recommended_ink") == "light_ink":
                    # Never allow unreadable dark ink on dark, mixed, or textured video frames
                    spec_for_render.ink_mode = "light_ink"
                elif spec_for_render.ink_mode == "auto":
                    spec_for_render.ink_mode = "dark_ink"
            layers = render_zero_box_editorial_layers(
                spec_for_render,
                settings,
                work_dir,
                idx,
                zone_luma=zone_luma,
                subject_bbox=primary_subject_bbox,
                enable_eyebrow_behind=bool(composition and composition.text_behind_subject),
                scrim_alpha=contrast.get("scrim_alpha"),
                contrast_boost=bool(contrast.get("busy_bg")),
            )
            for layer in layers:
                overlays.append(
                    PreparedOverlay(
                        png_path=Path(layer["path"]),
                        start_sec=float(layer["start_sec"]),
                        end_sec=min(total_dur, float(layer["end_sec"])),
                        fade_sec=float(layer.get("fade_sec", 0.55)),
                        kinetic=bool(layer.get("kinetic", True)),
                        slide_px=int(layer.get("slide_px", 22)),
                        behind_subject=bool(layer.get("behind_subject", False)),
                    )
                )
        return overlays


class AudioMixAgent:
    """Subagent 5: acquires background music (user upload or AI catalog/IG match) & sets levels."""

    @staticmethod
    def prepare(
        settings: Settings,
        db: Database,
        *,
        plan: EditTaskPlan,
        brief: VoiceEditBrief,
        custom_music_files: Sequence[Path],
        total_duration_sec: float,
        work_dir: Path,
        preselected_track: AudioTrack | None = None,
        composition: VisualCompositionAnalysis | None = None,
        video_report: VideoUnderstandingReport | None = None,
        mock: bool = False,
    ) -> PreparedAudioMix:
        spec = plan.audio_task
        if spec.mode in {"original_only", "silent"}:
            return PreparedAudioMix(
                mode=spec.mode,
                original_volume=spec.original_volume,
                music_volume=0.0,
            )

        if custom_music_files and custom_music_files[0].exists():
            m_path = custom_music_files[0]
            m_start = 0.0
            if not mock:
                try:
                    drop = analyze_music_drop_and_beats(
                        m_path,
                        ffmpeg_exe=resolve_ffmpeg_exe(settings),
                        work_dir=work_dir / "_drop_align",
                        target_duration_sec=max(8.0, total_duration_sec),
                        buildup_sec=min(3.0, total_duration_sec * 0.25),
                    )
                    m_path = drop.sliced_audio_path
                    m_start = 0.0
                except Exception as exc:
                    logger.debug("Drop alignment skipped for custom audio (%s): %s", m_path.name, exc)
            return PreparedAudioMix(
                mode=spec.mode,
                original_volume=spec.original_volume,
                music_volume=spec.music_volume,
                music_path=m_path,
                music_start_sec=m_start,
                music_title=custom_music_files[0].name,
            )

        if preselected_track is not None and preselected_track.local_path and Path(preselected_track.local_path).exists():
            m_path = Path(preselected_track.local_path)
            m_start = float(preselected_track.start_sec or 0.0)
            if not mock and m_start <= 0.1:
                try:
                    drop = analyze_music_drop_and_beats(
                        m_path,
                        ffmpeg_exe=resolve_ffmpeg_exe(settings),
                        work_dir=work_dir / "_drop_align",
                        target_duration_sec=max(8.0, total_duration_sec),
                        buildup_sec=min(3.0, total_duration_sec * 0.25),
                    )
                    m_path = drop.sliced_audio_path
                    m_start = 0.0
                except Exception as exc:
                    logger.debug("Drop alignment skipped for preselected audio (%s): %s", m_path.name, exc)
            return PreparedAudioMix(
                mode=spec.mode,
                original_volume=spec.original_volume,
                music_volume=spec.music_volume,
                music_path=m_path,
                music_start_sec=m_start,
                music_title=preselected_track.title,
            )

        latest = db.get_latest_trend_brief()
        if latest:
            _, trend_brief = latest
        else:
            _, trend_brief = build_daily_trend_brief(settings, db, mock=True)

        inferred_pillar: Pillar = "peace"
        if video_report is not None and video_report.detected_pillar in ALL_PILLARS:
            inferred_pillar = video_report.detected_pillar
        elif composition is not None and composition.detected_pillar in ALL_PILLARS:
            inferred_pillar = composition.detected_pillar

        scene_desc = (
            (video_report.overall_story if video_report is not None else "")
            or (composition.scene_summary if composition is not None else "")
        ).strip()
        inferred_query = (
            (video_report.recommended_song_queries[0] if (video_report is not None and video_report.recommended_song_queries) else "")
            or (composition.recommended_song_queries[0] if (composition is not None and composition.recommended_song_queries) else "")
        )
        inferred_mood = (
            (video_report.recommended_music_mood if video_report is not None else "")
            or (composition.recommended_music_mood if composition is not None else "")
        )
        resolved_query = (spec.music_query or brief.requested_song_query or inferred_query).strip()
        resolved_mood = (
            (spec.music_mood if spec.music_mood and spec.music_mood.lower() != "natural" else "")
            or inferred_mood
            or (brief.requested_mood if brief.requested_mood.lower() != "natural" else "")
            or "cinematic"
        )
        quote_ctx = f"{brief.normalized_instructions} | Scene: {scene_desc}".strip(" |") if scene_desc else brief.normalized_instructions

        track = select_audio_track(
            settings,
            db,
            inferred_pillar,
            quote_text=quote_ctx,
            mood_hint=resolved_mood,
            music_search_query=resolved_query,
            music_query_override=resolved_query,
            language=spec.music_language,
            trend_brief=trend_brief,
            temp_dir=work_dir,
            mock=mock,
            target_duration_sec=total_duration_sec,
        )
        if track.local_path and Path(track.local_path).exists():
            return PreparedAudioMix(
                mode=spec.mode,
                original_volume=spec.original_volume,
                music_volume=spec.music_volume,
                music_path=Path(track.local_path),
                music_start_sec=float(track.start_sec or 0.0),
                music_title=track.title,
            )

        fallback_mode: Literal["original_only", "silent"] = (
            "original_only" if spec.mode == "original_plus_music" else "silent"
        )
        return PreparedAudioMix(mode=fallback_mode, original_volume=spec.original_volume, music_volume=0.0)


class FinalIntegratorAgent:
    """Subagent 6: integrates timeline segments, overlays, subtitles, and mixed audio into final MP4."""

    @staticmethod
    def _build_atempo_chain(speed: float) -> str:
        s = min(2.0, max(0.5, float(speed)))
        if abs(s - 1.0) < 0.02:
            return "anull"
        return f"atempo={s:.3f}"

    @classmethod
    def integrate(
        cls,
        settings: Settings,
        *,
        segments: Sequence[PreparedSegment],
        overlays: Sequence[PreparedOverlay],
        audio_mix: PreparedAudioMix,
        output_video_path: Path,
        output_cover_path: Path,
        work_dir: Path,
    ) -> float:
        if not segments:
            raise ValueError("FinalIntegratorAgent requires at least one prepared segment.")
        ffmpeg_exe = resolve_ffmpeg_exe(settings)
        output_video_path.parent.mkdir(parents=True, exist_ok=True)
        work_dir.mkdir(parents=True, exist_ok=True)

        n_segs = len(segments)
        seg_starts, xf_durs, total_dur = _compute_timeline_starts_and_total(segments)

        behind_overlays_by_seg: dict[int, list[PreparedOverlay]] = {i: [] for i in range(n_segs)}
        front_overlays: list[PreparedOverlay] = []
        for ov in overlays:
            if ov.behind_subject:
                matched_any = False
                for idx, seg in enumerate(segments):
                    if seg.kind == "image" and seg.bg_parallax_path is not None and seg.fg_subject_path is not None:
                        seg_st = seg_starts[idx]
                        seg_en = seg_st + seg.effective_duration_sec
                        if min(seg_en, ov.end_sec) > max(seg_st, ov.start_sec) + 0.1:
                            behind_overlays_by_seg[idx].append(ov)
                            matched_any = True
                if not matched_any:
                    front_overlays.append(ov)
            else:
                front_overlays.append(ov)

        cmd_inputs: list[str] = []
        filter_parts: list[str] = []
        v_labels: list[str] = []
        a_labels: list[str] = []
        lut_cache: dict[ColorGrade, str] = {}
        slide_dur = 0.55
        in_idx = 0

        def _get_lut_filter(grade: ColorGrade) -> str:
            if grade not in lut_cache:
                lut_path = work_dir / f"lut_{grade}.cube"
                generate_cinema_lut_cube(grade, lut_path, size=17)
                escaped = escape_ffmpeg_filter_path(lut_path)
                lut_cache[grade] = f"lut3d=file='{escaped}',noise=alls=3:allf=t+u"
            return lut_cache[grade]

        for idx, seg in enumerate(segments):
            if seg.kind == "image" and seg.bg_parallax_path is not None and seg.fg_subject_path is not None:
                frames_cnt = max(2, int(round(seg.effective_duration_sec * REEL_FPS)))
                bg_idx = in_idx
                fg_idx = in_idx + 1
                cmd_inputs.extend(["-i", str(seg.bg_parallax_path), "-i", str(seg.fg_subject_path)])
                in_idx += 2

                if seg.motion == "zoom_in":
                    bg_zoom_f = f"1.0+0.045*sin(on/{frames_cnt}*PI/2)"
                    fg_zoom_f = f"1.0+0.085*sin(on/{frames_cnt}*PI/2)"
                elif seg.motion == "zoom_out":
                    bg_zoom_f = f"1.045-0.045*sin(on/{frames_cnt}*PI/2)"
                    fg_zoom_f = f"1.085-0.085*sin(on/{frames_cnt}*PI/2)"
                else:
                    bg_zoom_f = "1.0"
                    fg_zoom_f = "1.0"

                bg_zoom = (
                    f"zoompan=z='{bg_zoom_f}':x='iw/2-(iw/zoom/2)':y='ih*0.62-(ih*0.62/zoom)':"
                    f"d={frames_cnt}:s={REEL_WIDTH}x{REEL_HEIGHT}:fps={REEL_FPS}"
                )
                fg_zoom = (
                    f"zoompan=z='{fg_zoom_f}':x='iw/2-(iw/zoom/2)':y='ih*0.62-(ih*0.62/zoom)':"
                    f"d={frames_cnt}:s={REEL_WIDTH}x{REEL_HEIGHT}:fps={REEL_FPS}"
                )
                filter_parts.append(
                    f"[{bg_idx}:v]{bg_zoom},setsar=1,settb=AVTB,fps={REEL_FPS},format=rgba[seg_bg_{idx}];"
                    f"[{fg_idx}:v]format=rgba,split[fgr_{idx}][fga_{idx}];"
                    f"[fgr_{idx}]{fg_zoom},format=rgba[fg_rgb_{idx}];"
                    f"[fga_{idx}]alphaextract,{fg_zoom},format=gray[fg_alp_{idx}];"
                    f"[fg_rgb_{idx}][fg_alp_{idx}]alphamerge[seg_fg_{idx}];"
                )

                cur_mid = f"seg_bg_{idx}"
                for b_idx, ov in enumerate(behind_overlays_by_seg.get(idx, [])):
                    loc_st = max(0.0, ov.start_sec - seg_starts[idx])
                    loc_en = min(seg.effective_duration_sec, ov.end_sec - seg_starts[idx])
                    if loc_en <= loc_st + 0.1:
                        continue
                    fd = min(ov.fade_sec, max(0.08, (loc_en - loc_st) / 3.0))
                    out_st = max(loc_st, loc_en - fd)
                    ov_in = in_idx
                    cmd_inputs.extend(["-loop", "1", "-t", f"{seg.effective_duration_sec:.3f}", "-i", str(ov.png_path)])
                    in_idx += 1
                    next_mid = f"seg_mid_{idx}_{b_idx}"
                    y_expr = (
                        f"'if(lt(t-{loc_st:.2f},{slide_dur:.2f}),{ov.slide_px}*pow(1-(t-{loc_st:.2f})/{slide_dur:.2f},3),0)'"
                        if (ov.kinetic and ov.slide_px > 0)
                        else "0"
                    )
                    filter_parts.append(
                        f"[{ov_in}:v]format=rgba,fade=t=in:st={loc_st:.2f}:d={fd:.2f}:alpha=1,"
                        f"fade=t=out:st={out_st:.2f}:d={fd:.2f}:alpha=1[bov_a_{idx}_{b_idx}];"
                        f"[{cur_mid}][bov_a_{idx}_{b_idx}]overlay=x=0:y={y_expr}:shortest=1:enable='between(t,{loc_st:.2f},{loc_en:.2f})'[{next_mid}];"
                    )
                    cur_mid = next_mid

                img_grain = ",noise=alls=2:allf=t" if seg.color_grade != "natural" else ""
                img_fade = ",fade=t=in:st=0:d=0.35" if (n_segs == 1 and idx == 0) else ""
                filter_parts.append(
                    f"[{cur_mid}][seg_fg_{idx}]overlay=0:0:shortest=1,setsar=1,settb=AVTB,fps={REEL_FPS}"
                    f"{img_grain}{img_fade},trim=duration={seg.effective_duration_sec:.3f},setpts=PTS-STARTPTS,format=yuv420p[segv_{idx}];"
                )
            elif seg.kind == "image":
                src = seg.styled_2x_path or seg.source_path
                frames_cnt = max(2, int(round(seg.effective_duration_sec * REEL_FPS)))
                cmd_inputs.extend(["-i", str(src)])
                if seg.motion == "zoom_in":
                    # Smooth sinusoidal ease-in-out zoom without abrupt linear stops
                    zoom_expr = (
                        f"zoompan=z='1.0+0.11*sin(on/{frames_cnt}*PI/2)':"
                        f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames_cnt}:s={REEL_WIDTH}x{REEL_HEIGHT}:fps={REEL_FPS}"
                    )
                elif seg.motion == "zoom_out":
                    zoom_expr = (
                        f"zoompan=z='1.11-0.11*sin(on/{frames_cnt}*PI/2)':"
                        f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames_cnt}:s={REEL_WIDTH}x{REEL_HEIGHT}:fps={REEL_FPS}"
                    )
                else:
                    zoom_expr = f"zoompan=z='1.0':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames_cnt}:s={REEL_WIDTH}x{REEL_HEIGHT}:fps={REEL_FPS}"

                # Images keep exact untouched colors for 'natural' (zero grain/LUT); non-natural adds micro 35mm grain
                img_grain = ",noise=alls=2:allf=t" if seg.color_grade != "natural" else ""
                img_fade = ",fade=t=in:st=0:d=0.35" if (n_segs == 1 and idx == 0) else ""
                filter_parts.append(
                    f"[{in_idx}:v]{zoom_expr},setsar=1,settb=AVTB,fps={REEL_FPS}{img_grain}{img_fade},"
                    f"trim=duration={seg.effective_duration_sec:.3f},setpts=PTS-STARTPTS,format=yuv420p[segv_{idx}];"
                )
                in_idx += 1
            else:
                grade_filter_part = f",{_get_lut_filter(seg.color_grade)}" if seg.color_grade != "natural" else ""
                cmd_inputs.extend([
                    "-stream_loop", "-1",
                    "-ss", f"{seg.trim_start_sec:.2f}",
                    "-t", f"{seg.raw_duration_sec:.3f}",
                    "-i", str(seg.source_path),
                ])
                smooth_slowmo = f",minterpolate=fps={REEL_FPS}:mi_mode=blend" if seg.speed < 0.85 else f",fps={REEL_FPS}"
                eff_dur_z = max(0.8, float(seg.effective_duration_sec))
                vid_zoom = ""
                if seg.crop_mode == "fill":
                    if seg.motion == "zoom_in":
                        vid_zoom = (
                            f",scale=w='trunc({REEL_WIDTH}*(1+0.06*t/{eff_dur_z:.3f})/2)*2'"
                            f":h='trunc({REEL_HEIGHT}*(1+0.06*t/{eff_dur_z:.3f})/2)*2':eval=frame,crop={REEL_WIDTH}:{REEL_HEIGHT}"
                        )
                    elif seg.motion == "zoom_out":
                        vid_zoom = (
                            f",scale=w='trunc({REEL_WIDTH}*(1.06-0.06*t/{eff_dur_z:.3f})/2)*2'"
                            f":h='trunc({REEL_HEIGHT}*(1.06-0.06*t/{eff_dur_z:.3f})/2)*2':eval=frame,crop={REEL_WIDTH}:{REEL_HEIGHT}"
                        )
                pts_filter = f"setpts=(PTS-STARTPTS)/{seg.speed:.3f}"
                if seg.crop_mode == "fit_blur":
                    frame_chain = (
                        f"[{in_idx}:v]{pts_filter},split[fb_{idx}][ff_{idx}];"
                        f"[fb_{idx}]scale={REEL_WIDTH}:{REEL_HEIGHT}:force_original_aspect_ratio=increase,"
                        f"crop={REEL_WIDTH}:{REEL_HEIGHT},boxblur=24:4[bg_{idx}];"
                        f"[ff_{idx}]scale={REEL_WIDTH}:{REEL_HEIGHT}:force_original_aspect_ratio=decrease[fg_{idx}];"
                        f"[bg_{idx}][fg_{idx}]overlay=(W-w)/2:(H-h)/2,setsar=1,settb=AVTB{smooth_slowmo}"
                        f"{grade_filter_part},trim=duration={seg.effective_duration_sec:.3f},"
                        f"setpts=PTS-STARTPTS,format=yuv420p[segv_{idx}];"
                    )
                else:
                    frame_chain = (
                        f"[{in_idx}:v]{pts_filter},scale={REEL_WIDTH}:{REEL_HEIGHT}:force_original_aspect_ratio=increase,"
                        f"crop={REEL_WIDTH}:{REEL_HEIGHT},setsar=1,settb=AVTB{smooth_slowmo}"
                        f"{grade_filter_part},trim=duration={seg.effective_duration_sec:.3f},"
                        f"setpts=PTS-STARTPTS{vid_zoom},format=yuv420p[segv_{idx}];"
                    )
                filter_parts.append(frame_chain)

                if audio_mix.mode in {"original_only", "original_plus_music"} and seg.has_audio and not seg.mute_clip_audio:
                    atempo = cls._build_atempo_chain(seg.speed)
                    filter_parts.append(
                        f"[{in_idx}:a]aresample=44100,aformat=channel_layouts=stereo,"
                        f"{atempo},atrim=0:{seg.effective_duration_sec:.3f},asetpts=PTS-STARTPTS[sega_{idx}];"
                    )
                    a_labels.append(f"[sega_{idx}]")
                in_idx += 1

                if audio_mix.mode in {"original_only", "original_plus_music"} and (not seg.has_audio or seg.mute_clip_audio):
                    cmd_inputs.extend([
                        "-f", "lavfi",
                        "-t", f"{seg.effective_duration_sec:.3f}",
                        "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
                    ])
                    filter_parts.append(
                        f"[{in_idx}:a]atrim=0:{seg.effective_duration_sec:.3f},asetpts=PTS-STARTPTS[sega_{idx}];"
                    )
                    a_labels.append(f"[sega_{idx}]")
                    in_idx += 1

            if seg.kind == "image" and audio_mix.mode in {"original_only", "original_plus_music"}:
                cmd_inputs.extend([
                    "-f", "lavfi",
                    "-t", f"{seg.effective_duration_sec:.3f}",
                    "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
                ])
                filter_parts.append(
                    f"[{in_idx}:a]atrim=0:{seg.effective_duration_sec:.3f},asetpts=PTS-STARTPTS[sega_{idx}];"
                )
                a_labels.append(f"[sega_{idx}]")
                in_idx += 1

            v_labels.append(f"[segv_{idx}]")

        if n_segs > 1:
            # Chain per-boundary transitions: hard cuts use concat, smooth transitions use xfade
            cur_xf = "segv_0"
            cur_end_t = float(segments[0].effective_duration_sec)
            for i in range(1, n_segs):
                tr = segments[i].transition_in
                xf_d = xf_durs[i - 1]
                nxt = f"segxf_{i}" if i < n_segs - 1 else "vbase_raw"
                if tr == "cut" or xf_d <= 0.01:
                    filter_parts.append(
                        f"[{cur_xf}][segv_{i}]concat=n=2:v=1:a=0,settb=AVTB,fps={REEL_FPS},format=yuv420p[{nxt}];"
                    )
                    cur_end_t = round(cur_end_t + float(segments[i].effective_duration_sec), 3)
                else:
                    offset = round(max(0.05, cur_end_t - xf_d), 3)
                    filter_parts.append(
                        f"[{cur_xf}][segv_{i}]xfade=transition={tr}:duration={xf_d:.3f}:offset={offset:.3f},"
                        f"settb=AVTB,fps={REEL_FPS},format=yuv420p[{nxt}];"
                    )
                    cur_end_t = round(offset + float(segments[i].effective_duration_sec), 3)
                cur_xf = nxt
            filter_parts.append(f"[vbase_raw]trim=duration={total_dur:.3f},setpts=PTS-STARTPTS,format=rgba[vbase];")
        else:
            filter_parts.append(f"{v_labels[0]}trim=duration={total_dur:.3f},setpts=PTS-STARTPTS,format=rgba[vbase];")

        cur_v = "vbase"
        for oidx, ov in enumerate(front_overlays):
            cmd_inputs.extend(["-loop", "1", "-t", f"{total_dur:.3f}", "-i", str(ov.png_path)])
            st = max(0.0, ov.start_sec)
            en = min(total_dur, max(st + 0.5, ov.end_sec))
            fd = min(ov.fade_sec, max(0.08, (en - st) / 3.0))
            out_st = max(st, en - fd)
            next_v = f"vov_{oidx}"
            if ov.kinetic and ov.slide_px > 0:
                y_expr = f"'if(lt(t-{st:.2f},{slide_dur:.2f}),{ov.slide_px}*pow(1-(t-{st:.2f})/{slide_dur:.2f},3),0)'"
            else:
                y_expr = "0"
            filter_parts.append(
                f"[{in_idx}:v]format=rgba,fade=t=in:st={st:.2f}:d={fd:.2f}:alpha=1,"
                f"fade=t=out:st={out_st:.2f}:d={fd:.2f}:alpha=1[ov_a_{oidx}];"
                f"[{cur_v}][ov_a_{oidx}]overlay=x=0:y={y_expr}:shortest=1:enable='between(t,{st:.2f},{en:.2f})'[{next_v}];"
            )
            cur_v = next_v
            in_idx += 1

        filter_parts.append(f"[{cur_v}]format=yuv420p[vout];")

        fade_out_st = round(max(total_dur - 0.85, 0.25), 2)
        if audio_mix.mode == "silent" or (audio_mix.mode in {"music_only", "original_plus_music"} and audio_mix.music_path is None) or (audio_mix.mode == "original_only" and not a_labels):
            cmd_inputs.extend([
                "-f", "lavfi",
                "-t", f"{total_dur:.3f}",
                "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
            ])
            audio_filter = f"[{in_idx}:a]atrim=0:{total_dur:.3f},asetpts=PTS-STARTPTS[aout]"
        elif audio_mix.mode == "original_only":
            if len(a_labels) > 1:
                cur_a = "sega_0"
                for i in range(1, len(a_labels)):
                    xf_d = xf_durs[i - 1] if i - 1 < len(xf_durs) else 0.0
                    nxt_a = f"axf_{i}" if i < len(a_labels) - 1 else "orig_all"
                    if xf_d <= 0.01:
                        filter_parts.append(f"[{cur_a}][sega_{i}]concat=n=2:v=0:a=1[{nxt_a}];")
                    else:
                        filter_parts.append(f"[{cur_a}][sega_{i}]acrossfade=d={xf_d:.3f}[{nxt_a}];")
                    cur_a = nxt_a
                orig_concat = "[orig_all]"
            else:
                orig_concat = f"{a_labels[0]}acopy,"
            audio_filter = (
                f"{orig_concat}volume={audio_mix.original_volume:.2f},"
                f"loudnorm=I=-14:TP=-1.5:LRA=11,"
                f"atrim=0:{total_dur:.3f},asetpts=PTS-STARTPTS[aout]"
            )
        elif audio_mix.mode == "music_only":
            assert audio_mix.music_path is not None
            ss_args = ["-ss", f"{audio_mix.music_start_sec:.2f}"] if audio_mix.music_start_sec > 0.1 else []
            cmd_inputs.extend([*ss_args, "-stream_loop", "-1", "-i", str(audio_mix.music_path)])
            vol_part = f"volume={audio_mix.music_volume:.2f}," if abs(audio_mix.music_volume - 1.0) > 0.02 else ""
            # Apply -14 LUFS loudnorm BEFORE afade so fades stay smooth and track never blasts too soft
            audio_filter = (
                f"[{in_idx}:a]aresample=44100,aformat=channel_layouts=stereo,"
                f"atrim=0:{total_dur:.3f},asetpts=PTS-STARTPTS,"
                f"loudnorm=I=-14:TP=-1.5:LRA=11,{vol_part}"
                f"afade=t=in:st=0:d=0.45,afade=t=out:st={fade_out_st:.2f}:d=0.85[aout]"
            )
        else:
            assert audio_mix.music_path is not None
            ss_args = ["-ss", f"{audio_mix.music_start_sec:.2f}"] if audio_mix.music_start_sec > 0.1 else []
            cmd_inputs.extend([*ss_args, "-stream_loop", "-1", "-i", str(audio_mix.music_path)])
            mus_idx = in_idx
            if len(a_labels) > 1:
                cur_a = "sega_0"
                for i in range(1, len(a_labels)):
                    xf_d = xf_durs[i - 1] if i - 1 < len(xf_durs) else 0.0
                    nxt_a = f"axf_{i}" if i < len(a_labels) - 1 else "orig_all"
                    if xf_d <= 0.01:
                        filter_parts.append(f"[{cur_a}][sega_{i}]concat=n=2:v=0:a=1[{nxt_a}];")
                    else:
                        filter_parts.append(f"[{cur_a}][sega_{i}]acrossfade=d={xf_d:.3f}[{nxt_a}];")
                    cur_a = nxt_a
                orig_concat = "[orig_all]"
            else:
                orig_concat = f"{a_labels[0]}acopy,"
            audio_filter = (
                f"{orig_concat}volume={audio_mix.original_volume:.2f},"
                f"atrim=0:{total_dur:.3f},asetpts=PTS-STARTPTS[orig_mix];"
                f"[{mus_idx}:a]aresample=44100,aformat=channel_layouts=stereo,"
                f"atrim=0:{total_dur:.3f},asetpts=PTS-STARTPTS,"
                f"loudnorm=I=-14:TP=-1.5:LRA=11,volume={audio_mix.music_volume:.2f},"
                f"afade=t=in:st=0:d=0.45,afade=t=out:st={fade_out_st:.2f}:d=0.85[mus_mix];"
                f"[orig_mix][mus_mix]amix=inputs=2:duration=first:dropout_transition=2:normalize=0,"
                f"loudnorm=I=-14:TP=-1.5:LRA=11,"
                f"atrim=0:{total_dur:.3f},asetpts=PTS-STARTPTS[aout]"
            )

        filter_complex = "".join(filter_parts) + audio_filter
        cmd = [
            ffmpeg_exe,
            "-y",
            *cmd_inputs,
            "-filter_complex",
            filter_complex,
            "-map",
            "[vout]",
            "-map",
            "[aout]",
            "-t",
            f"{total_dur:.3f}",
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "18",
            "-maxrate",
            "10M",
            "-bufsize",
            "20M",
            "-profile:v",
            "high",
            "-level:v",
            "4.0",
            "-pix_fmt",
            "yuv420p",
            "-r",
            str(REEL_FPS),
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-ar",
            "44100",
            "-movflags",
            "+faststart",
            str(output_video_path),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if proc.returncode != 0 or not output_video_path.exists():
            raise RuntimeError(f"FFmpeg final integration failed ({proc.returncode}): {(proc.stderr or '')[-800:]}")

        _extract_video_cover_frame(ffmpeg_exe, output_video_path, output_cover_path)
        return total_dur


def _align_segments_to_beats(
    segments: list[PreparedSegment],
    beats: Sequence[float],
    media_assets: Sequence[EditMediaAsset],
) -> list[PreparedSegment]:
    """Nudge cut boundaries onto nearby musical beats (+-0.35s) without exceeding source durations."""
    if len(segments) < 2 or not beats:
        return segments

    dur_by_path = {str(Path(m.local_path)): float(m.duration_sec or 0.0) for m in media_assets}
    seg_starts, xf_durs, _ = _compute_timeline_starts_and_total(segments)
    for i in range(len(segments) - 1):
        seg = segments[i]
        xf_d = xf_durs[i] if i < len(xf_durs) else 0.0
        boundary_t = round(seg_starts[i] + seg.effective_duration_sec - xf_d, 3)
        nearest = min(beats, key=lambda b: abs(b - boundary_t))
        delta = nearest - boundary_t
        if abs(delta) > 0.35 or abs(delta) < 0.04:
            continue
        new_eff = round(seg.effective_duration_sec + delta, 3)
        if new_eff < 1.1:
            continue
        if seg.kind == "video":
            src_dur = dur_by_path.get(str(seg.source_path), 0.0)
            needed_raw = seg.trim_start_sec + new_eff * float(seg.speed or 1.0)
            if src_dur > 0.0 and needed_raw > src_dur - 0.05:
                continue
        segments[i] = replace(
            seg,
            effective_duration_sec=new_eff,
            raw_duration_sec=round(new_eff * float(seg.speed or 1.0), 3),
        )
        seg_starts, xf_durs, _ = _compute_timeline_starts_and_total(segments)
    return segments


def _infer_viral_title_and_accent(
    brief: VoiceEditBrief,
    composition: VisualCompositionAnalysis,
) -> tuple[str, str, tuple[int, int, int]]:
    """Infer crisp uppercase viral title + subtitle + theme accent color from scene & prompt."""
    hay = f"{brief.raw_transcript} {brief.normalized_instructions} {composition.scene_summary}".lower()
    accent: tuple[int, int, int] = (235, 32, 42)
    if any(w in hay for w in ("green", "lime", "verde", "emerald", "neon green")):
        accent = (132, 235, 38)
    elif any(w in hay for w in ("blue", "cyan", "ice", "electric blue")):
        accent = (45, 175, 255)
    elif any(w in hay for w in ("yellow", "gold", "giallo", "orange", "amber")):
        accent = (250, 195, 25)
    elif any(w in hay for w in ("purple", "violet", "magenta")):
        accent = (185, 75, 255)

    for kw, main_t, sub_t in (
        ("aventador", "AVENTADOR", "SVJ"),
        ("huracan", "HURACAN", "EVO"),
        ("lamborghini", "LAMBORGHINI", "UNLEASHED"),
        ("lambo", "LAMBORGHINI", "UNLEASHED"),
        ("bmw m4", "BMW M4", "COMPETITION"),
        ("bmw", "BMW M", "POWER"),
        ("porsche", "PORSCHE", "GT3 RS"),
        ("ferrari", "FERRARI", "PURE SPEED"),
        ("supra", "SUPRA", "MK5"),
        ("gt 650", "GT 650", "CAFE RACER"),
        ("hunter", "HUNTER", "350"),
        ("royal enfield", "ROYAL ENFIELD", "PURE RIDE"),
        ("bike", "RIDE HARD", "PURE POWER"),
        ("car", "SUPERCAR", "UNLEASHED"),
    ):
        if kw in hay:
            return main_t, sub_t, accent

    # Fallback to user's explicit overlay text if short
    if brief.requested_overlays:
        words = brief.requested_overlays[0].strip().upper().split()
        if 1 <= len(words) <= 3:
            return " ".join(words[:2]), (words[2] if len(words) > 2 else "VELOCITY"), accent
    return "UNLEASHED", "PURE ENERGY", accent


def run_editor_pipeline(
    settings: Settings,
    db: Database,
    *,
    media_paths: Sequence[Path] | None = None,
    voice_paths: Sequence[Path] | None = None,
    custom_music_paths: Sequence[Path] | None = None,
    text_instructions: Sequence[str] | None = None,
    viral_style: ViralEditStyle | None = None,
    source_mode: Literal["auto", "drive", "manual"] = "auto",
    drive_category: str = "",
    drive_folder_id: str = "",
    drive_folder_name: str = "",
    destination: Literal["auto", "telegram", "machines", "quotes"] = "auto",
    interactive_telegram: bool | None = None,
    intake_timeout_sec: int = 600,
    mock: bool = False,
) -> dict[str, object]:
    """Run the 6-subagent AI Video/Reel Editor workflow (Google Drive or Manual upload) end-to-end."""
    is_interactive = (settings.has_telegram if interactive_telegram is None else interactive_telegram) and not mock
    use_intake = is_interactive and not media_paths
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    edit_dir = settings.output_dir / f"edit_{settings.account_key}_{stamp}"
    edit_dir.mkdir(parents=True, exist_ok=True)
    intake_dir = edit_dir / "_intake"
    tmp_dir = edit_dir / "_tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    media_files: list[tuple[Literal["video", "image"], Path]] = []
    voice_files: list[Path] = [Path(p) for p in (voice_paths or []) if Path(p).exists()]
    music_files: list[Path] = [Path(p) for p in (custom_music_paths or []) if Path(p).exists()]
    notes: list[str] = [t.strip() for t in (text_instructions or []) if t and t.strip()]

    active_drive_category = (drive_category or "").strip()
    active_drive_folder_id = (drive_folder_id or "").strip()
    active_drive_folder_name = (drive_folder_name or "").strip()
    active_is_ground_vehicle: bool | None = (
        is_ground_vehicle_category(active_drive_category) if active_drive_category else None
    )

    for p in media_paths or []:
        path_obj = Path(p)
        if not path_obj.exists():
            continue
        kind: Literal["video", "image"] = (
            "image" if path_obj.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"} else "video"
        )
        media_files.append((kind, path_obj))

    with ExitStack() as poll_stack:
        if is_interactive:
            poll_stack.enter_context(telegram_polling_session(settings))

        # Step 0: Source Picker (Google Drive Queue vs Manual Upload) when no local media was passed
        chosen_source: Literal["drive", "manual"] = "manual"
        if not media_files:
            drive_ok, _drive_mode = is_drive_available(settings)
            if source_mode == "drive" or active_drive_folder_id or (active_drive_category and not is_interactive):
                chosen_source = "drive"
            elif source_mode == "manual":
                chosen_source = "manual"
            elif is_interactive and drive_ok:
                src_act, src_val = request_telegram_creative_choice(
                    settings,
                    question="Where should I get the photos/videos for this Edit?",
                    options=[
                        "☁️ From Google Drive (AI Reel Agent Content)",
                        "📤 Upload Manually (Photos / Videos + Voice)",
                    ],
                    default_index=0,
                    timeout_sec=min(intake_timeout_sec, 120),
                )
                if src_act == "cancel":
                    shutil.rmtree(edit_dir, ignore_errors=True)
                    return {"status": "CANCELLED", "cancelled": True, "stage": "source_picker"}
                if src_act in {"pick", "timeout"} and src_val == 0:
                    chosen_source = "drive"
                elif src_act == "custom" and isinstance(src_val, str) and "drive" in src_val.lower():
                    chosen_source = "drive"
                else:
                    chosen_source = "manual"

        if not media_files and chosen_source == "drive":
            drive_ok, drive_err = is_drive_available(settings)
            if not drive_ok:
                if settings.has_telegram and not mock:
                    send_telegram_message(settings, f"⚠️ Google Drive is unavailable ({drive_err}). Please upload manually instead.")
                chosen_source = "manual"
            else:
                edited_ids = db.get_edited_drive_folder_ids()
                selected_cat_id = ""

                # Pick Category folder if not explicitly passed
                cats = list_drive_categories(settings)
                if active_drive_category:
                    match_c = next((c for c in cats if c.name.lower() == active_drive_category.lower()), None)
                    if match_c is not None:
                        selected_cat_id = match_c.id
                        active_drive_category = match_c.name
                        active_is_ground_vehicle = is_ground_vehicle_category(match_c.name)
                elif is_interactive and cats:
                    cat_opts = [f"📁 {c.name}" for c in cats]
                    c_act, c_val = request_telegram_creative_choice(
                        settings,
                        question="Pick a Google Drive Category folder:",
                        options=cat_opts,
                        default_index=0,
                        timeout_sec=min(intake_timeout_sec, 120),
                    )
                    if c_act == "cancel":
                        shutil.rmtree(edit_dir, ignore_errors=True)
                        return {"status": "CANCELLED", "cancelled": True, "stage": "drive_category"}
                    if c_act in {"pick", "timeout"} and isinstance(c_val, int) and 0 <= c_val < len(cats):
                        pick_c = cats[c_val]
                    elif c_act == "custom" and isinstance(c_val, str):
                        pick_c = next((c for c in cats if c.name.lower() in c_val.lower() or c_val.lower() in c.name.lower()), cats[0])
                    else:
                        pick_c = cats[0]
                    selected_cat_id = pick_c.id
                    active_drive_category = pick_c.name
                    active_is_ground_vehicle = is_ground_vehicle_category(pick_c.name)
                elif cats:
                    pick_c = cats[0]
                    selected_cat_id = pick_c.id
                    active_drive_category = pick_c.name
                    active_is_ground_vehicle = is_ground_vehicle_category(pick_c.name)

                # Pick Subject subfolder inside Category if not explicitly passed
                if not active_drive_folder_id and selected_cat_id:
                    subfolders = list_drive_subfolders(settings, selected_cat_id)
                    if not subfolders:
                        msg_empty = f"📂 No subject folders found inside '{active_drive_category}' yet."
                        if settings.has_telegram and not mock:
                            send_telegram_message(settings, msg_empty)
                        shutil.rmtree(edit_dir, ignore_errors=True)
                        return {"status": "NO_MEDIA", "cancelled": False, "error": msg_empty}

                    next_auto = pick_next_unedited_folder(subfolders, edited_ids) or subfolders[0]
                    if is_interactive:
                        shown_subs = subfolders[:14]
                        sub_opts = [f"🎲 Next Unedited: {next_auto.name}"] + [
                            (f"✅ {sf.name}" if sf.id in edited_ids else f"📁 {sf.name}")
                            for sf in shown_subs
                        ]
                        sf_act, sf_val = request_telegram_creative_choice(
                            settings,
                            question=f"Pick a subject inside '{active_drive_category}' (✅ = already edited):",
                            options=sub_opts,
                            default_index=0,
                            timeout_sec=min(intake_timeout_sec, 120),
                        )
                        if sf_act == "cancel":
                            shutil.rmtree(edit_dir, ignore_errors=True)
                            return {"status": "CANCELLED", "cancelled": True, "stage": "drive_subfolder"}
                        if sf_act in {"pick", "timeout"} and isinstance(sf_val, int):
                            if sf_val == 0:
                                chosen_sf = next_auto
                            elif 1 <= sf_val <= len(shown_subs):
                                chosen_sf = shown_subs[sf_val - 1]
                            else:
                                chosen_sf = next_auto
                        elif sf_act == "custom" and isinstance(sf_val, str):
                            chosen_sf = next(
                                (sf for sf in subfolders if sf_val.strip().lower() in sf.name.lower()),
                                next_auto,
                            )
                        else:
                            chosen_sf = next_auto
                    else:
                        chosen_sf = next_auto
                    active_drive_folder_id = chosen_sf.id
                    active_drive_folder_name = chosen_sf.name

                if active_drive_folder_id:
                    if settings.has_telegram and not mock:
                        send_telegram_message(
                            settings,
                            f"☁️ Downloading media from Drive: {active_drive_category} / {active_drive_folder_name}...",
                        )
                    dl_paths = download_drive_folder_media(
                        settings,
                        active_drive_folder_id,
                        intake_dir / "drive_media",
                        max_files=15,
                    )
                    for dp in dl_paths:
                        k_dp: Literal["video", "image"] = (
                            "image" if dp.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"} else "video"
                        )
                        media_files.append((k_dp, dp))
                    if active_drive_folder_name and not notes:
                        notes.append(f"{active_drive_category}: {active_drive_folder_name}".strip(": "))

        if not media_files and use_intake and chosen_source == "manual":
            act, bundle = request_telegram_editor_intake(
                settings,
                work_dir=intake_dir,
                timeout_sec=intake_timeout_sec,
            )
            if act == "cancel":
                shutil.rmtree(edit_dir, ignore_errors=True)
                return {"status": "CANCELLED", "cancelled": True, "stage": "intake"}
            media_files = list(bundle.get("media_files") or [])  # type: ignore[arg-type]
            voice_files = list(bundle.get("voice_files") or [])  # type: ignore[arg-type]
            music_files = list(bundle.get("custom_music_files") or [])  # type: ignore[arg-type]
            notes = [*notes, *(bundle.get("text_notes") or [])]  # type: ignore[list-item]

        if not media_files:
            return {"status": "NO_MEDIA", "cancelled": False, "error": "No media files provided to edit."}

        ffmpeg_exe = resolve_ffmpeg_exe(settings)
        probed_assets = [
            probe_media_asset(ffmpeg_exe, path, kind=kind, media_id=f"m{i + 1}")
            for i, (kind, path) in enumerate(media_files)
        ]

        # Subagent 1: Voice & Text Instruction Understanding
        brief = VoiceInstructionAgent.analyze(
            settings,
            voice_files=voice_files,
            text_notes=notes,
            work_dir=tmp_dir,
            mock=mock,
        )
        if settings.has_telegram and not mock:
            spoken_preview = (brief.raw_transcript or brief.normalized_instructions)[:240]
            send_telegram_message(
                settings,
                f"🧠 Subagent 1 (Voice & Brief [{brief.detected_language}]): \"{spoken_preview}\"\n"
                f"• Grade: {brief.requested_color_grade} | Music: {brief.add_music} | Quotes: {brief.wants_quote_options} | Lyrics: {brief.wants_lyrics_overlay}",
            )

        # Subagent 1B: Visual Composition Analysis (run BEFORE Consultant so quotes & music match your scene!)
        composition = VisualCompositionAgent.inspect(
            settings,
            media_assets=probed_assets,
            ffmpeg_exe=ffmpeg_exe,
            work_dir=tmp_dir,
            mock=mock,
        )

        # Multi-Agent AI Studio + Viral Edit Style Category Picker
        STUDIO_OPTION_LABEL = "🎬 Multi-Agent AI Studio (Pro Pacing + Beat Drop + QA)"
        use_multi_agent_studio = False
        selected_viral_style: ViralEditStyle | None = viral_style
        compatible_styles = allowed_viral_styles_for_category(
            active_drive_category,
            is_ground_vehicle=active_is_ground_vehicle,
            include_auto=True,
        )
        if selected_viral_style is None and is_interactive:
            style_options = [STUDIO_OPTION_LABEL] + [label for _, label in compatible_styles] + [
                "✨ Standard Cinematic Edit (Timeline + Slow-Mo + Quotes)"
            ]
            st_act, st_val = request_telegram_creative_choice(
                settings,
                question="Choose your Edit Style Category (🎬 Multi-Agent Studio is our newest pro editor with QA + Rating feedback!):",
                options=style_options,
                default_index=0,
                timeout_sec=min(intake_timeout_sec, 120),
            )
            if st_act == "cancel":
                shutil.rmtree(edit_dir, ignore_errors=True)
                return {"status": "CANCELLED", "cancelled": True, "stage": "style_category"}
            if st_act in {"pick", "timeout"} and isinstance(st_val, int):
                if st_val == 0:
                    use_multi_agent_studio = True
                elif 1 <= st_val <= len(compatible_styles):
                    selected_viral_style = compatible_styles[st_val - 1][0]
            elif st_act == "custom" and isinstance(st_val, str):
                custom_low = st_val.lower()
                if any(k in custom_low for k in ("studio", "multi agent", "multi-agent", "pro pacing")):
                    use_multi_agent_studio = True
                elif any(k in custom_low for k in ("auto", "best", "mix", "smart")):
                    selected_viral_style = "auto_best"
                else:
                    for s_key, _ in compatible_styles:
                        if s_key.replace("_", " ") in custom_low or s_key in custom_low:
                            selected_viral_style = s_key
                            break
                if not use_multi_agent_studio and selected_viral_style is None and any(k in custom_low for k in ("viral", "crazy", "bass", "phonk", "cutout", "split")):
                    selected_viral_style = "viral_mashup"

        # Execute upgraded Multi-Agent AI Studio when chosen via Telegram (+ full Rate-Edit learning loop!)
        if use_multi_agent_studio:
            from insta_agent.notifier import send_studio_progress, send_studio_result, send_telegram_edit_rating_prompt
            from insta_agent.studio.orchestrator import MasterOrchestrator
            from insta_agent.studio.project_store import ProjectStore
            from insta_agent.studio.schemas import OutputSettings, ProjectStage, UserInstructions

            studio_store = ProjectStore(
                workspace_root=settings.output_dir / "studio_projects",
                db_path=db.db_path,
            )

            def _tg_prog(stage: ProjectStage, label: str, detail: str) -> None:
                if settings.has_telegram and not mock and stage in {
                    ProjectStage.MEDIA_ANALYSIS,
                    ProjectStage.EDITING_STRATEGY,
                    ProjectStage.RENDERING,
                    ProjectStage.QUALITY_REVIEW,
                    ProjectStage.REFINEMENT,
                }:
                    send_studio_progress(settings, project_id="studio", stage_label=label, detail=detail)

            prompt_txt = f"{brief.raw_transcript} {brief.normalized_instructions}".strip() or (
                "Create a dynamic cinematic reel with beat-drop pacing, smooth speed ramps, and cohesive grading."
            )
            title_txt = brief.requested_overlays[0].strip()[:48] if brief.requested_overlays else ""
            orch = MasterOrchestrator(offline=mock, store=studio_store, on_progress=_tg_prog)
            st = orch.run_project(
                media_paths=[Path(p) for _, p in media_files],
                music_paths=[Path(p) for p in music_files] if music_files else None,
                user_instructions=UserInstructions(
                    prompt=prompt_txt,
                    title_text=title_txt,
                    preserve_original_audio=True,
                    enable_captions=bool(brief.auto_subtitles or brief.wants_lyrics_overlay),
                    enable_taught_skills=True,
                    auto_fetch_music=(not music_files and not mock),
                    music_search_hint=str(brief.requested_song_query or "").strip(),
                ),
                output_settings=OutputSettings(
                    target_duration_sec=22.0,
                    aspect_ratio="9:16",
                    width=1080,
                    height=1920,
                    fps=30.0,
                    max_refinements=2,
                ),
            )
            if st.stage != ProjectStage.COMPLETED or not st.render_status or not st.render_status.success:
                err = st.error_message or "Studio pipeline did not complete."
                if settings.has_telegram and not mock:
                    send_studio_result(settings, project_id=st.project_id, stage=st.stage.value, error_message=err)
                shutil.rmtree(edit_dir, ignore_errors=True)
                return {"status": "FAILED", "engine": "multi_agent_studio", "project_id": st.project_id, "error": err}

            ed_style = st.creative_strategy.direction.editing_style if st.creative_strategy else "fast_social_reel"
            sel_skills = [s.skill_id for s in st.editing_recipe.selected_skills] if st.editing_recipe else []
            taught_applied = list(st.render_status.taught_skills_applied or [])
            hero_sk = taught_applied[0] if taught_applied else (sel_skills[0] if sel_skills else "")
            polish_sk = taught_applied[1] if len(taught_applied) > 1 else (sel_skills[1] if len(sel_skills) > 1 else "")
            pacing_cv = float((st.qa_report.creative_checks or {}).get("pacing_cv", 0.0)) if st.qa_report else 0.0
            tl_pat = f"4act_cv_{pacing_cv:.2f}"

            pat_id = db.record_edit_pattern(
                category_name=active_drive_category or "telegram_studio",
                subject_name=active_drive_folder_name or (st.creative_brief.subject[:60] if st.creative_brief else "Studio Edit"),
                base_engine="multi_agent_studio",
                base_style=ed_style,
                timeline_pattern=tl_pat,
                hero_skill=hero_sk,
                polish_skill=polish_sk,
                skills=sel_skills,
                video_path=st.render_status.output_path,
            )

            if settings.has_telegram:
                send_studio_result(
                    settings,
                    project_id=st.project_id,
                    stage=st.stage.value,
                    style=ed_style,
                    skills_used=taught_applied or sel_skills[:6],
                    qa_score=st.qa_report.overall_quality_score if st.qa_report else None,
                    approved=bool(st.qa_report and st.qa_report.approved),
                    output_path=st.render_status.output_path,
                )
                send_telegram_edit_rating_prompt(
                    settings,
                    account=settings.account_key,
                    pattern_id=pat_id,
                    subject_label=active_drive_folder_name or active_drive_category or (st.creative_brief.subject[:40] if st.creative_brief else "Studio Edit"),
                    base_style=ed_style,
                    timeline_pattern=tl_pat,
                    hero_skill=hero_sk,
                    polish_skill=polish_sk,
                )

            shutil.rmtree(edit_dir, ignore_errors=True)
            return {
                "status": "EDITED",
                "engine": "multi_agent_studio",
                "project_id": st.project_id,
                "pattern_id": pat_id,
                "style": ed_style,
                "video_path": st.render_status.output_path,
                "qa_score": st.qa_report.overall_quality_score if st.qa_report else None,
                "qa_approved": st.qa_report.approved if st.qa_report else None,
                "skills": sel_skills,
                "taught_skills_applied": taught_applied,
            }

        # Resolve `auto_best` via Smart Vision Auto-Router (Vector Index + 87 Skills + Vision)!
        auto_style_reason = ""
        auto_style_grade: str | None = None
        auto_style_flutter: str | None = None
        requested_style_label: str = str(selected_viral_style or "")
        sv_decision = None
        if selected_viral_style == "auto_best":
            from insta_agent.editing_skills.smart_vision import route_smart_vision_edit

            recent_ed_styles = db.get_recent_edit_styles(limit=6)
            recent_patterns = db.get_recent_edit_patterns(limit=25)
            feedback_profile = db.get_feedback_profile()
            learned_recipes = db.get_learned_edit_recipes()
            img_only = [p for k, p in media_files if k != "video"]
            vid_only = [p for k, p in media_files if k == "video"]
            sv_decision = route_smart_vision_edit(
                settings,
                image_paths=img_only,
                video_paths=vid_only,
                category_name=active_drive_category,
                subject_name=active_drive_folder_name,
                user_instructions=f"{brief.raw_transcript} {brief.normalized_instructions}".strip(),
                recent_styles=recent_ed_styles,
                recent_patterns=recent_patterns,
                feedback_profile=feedback_profile,
                learned_recipes=learned_recipes,
                mock=mock,
            )
            selected_viral_style = sv_decision.base_style  # type: ignore[assignment]
            auto_style_reason = sv_decision.reason
            auto_style_grade = sv_decision.grade_mode
            auto_style_flutter = sv_decision.flutter_intensity
            if settings.has_telegram and not mock:
                chain_txt = " -> ".join(s.skill_slug for s in sv_decision.skill_plan.steps)
                top_rec = sv_decision.matched_recipes[0][0] if sv_decision.matched_recipes else selected_viral_style
                send_telegram_message(
                    settings,
                    f"🧠 **Smart Vision Plan** ({sv_decision.profile.subject_type} · {sv_decision.profile.energy_level})\n"
                    f"• Recipe: `{top_rec}` → **{sv_decision.base_engine} [{selected_viral_style}]**\n"
                    f"• Pattern: `{sv_decision.timeline_pattern}` ({sv_decision.buildup_sec:.1f}s buildup) · Skills: `{chain_txt}`",
                )

        if selected_viral_style is not None:
            recent_audio_titles: list[str] = []
            try:
                for row in db.get_recent_reels(limit=10):
                    aid = row.get("audio_id") if isinstance(row, dict) else getattr(row, "audio_id", None)
                    if aid:
                        recent_audio_titles.append(str(aid))
            except Exception:
                pass
            # Universal AI Creative Planner: inspects ANY photos (cars, trips, portraits, gym, etc.)
            creative_brief = plan_viral_vfx_creative_options(
                settings,
                image_paths=[p for _, p in media_files],
                user_instructions=f"{brief.raw_transcript} {brief.normalized_instructions}".strip(),
                scene_hint=composition.scene_summary,
                exclude_songs=recent_audio_titles,
                mock=mock,
            )

            # Q2: Ask Title & Subtitle (skipped if user already wrote explicit overlay text)
            v_no_title = False
            chosen_opt = creative_brief.title_options[0]
            v_title = chosen_opt.title_main.strip().upper()
            v_sub = chosen_opt.title_sub.strip().upper()
            v_outro_main = (chosen_opt.outro_main or v_title).strip().upper()
            v_outro_sub = (chosen_opt.outro_sub or "PURE VIBES").strip().upper()
            v_accent = _hex_to_rgb(creative_brief.accent_hex)

            if brief.requested_overlays:
                raw_t = brief.requested_overlays[0].strip()
                if "|" in raw_t:
                    p1, p2 = [x.strip().upper() for x in raw_t.split("|", 1)]
                    v_title, v_sub = p1 or v_title, p2 or v_sub
                else:
                    v_title = raw_t.upper()
                    v_sub = ""
                v_outro_main = v_title
            elif is_interactive:
                title_opts = [
                    f"🏷️ {opt.title_main.upper()} · {opt.title_sub.upper()}"
                    for opt in creative_brief.title_options[:3]
                ] + ["🚫 No Title (Pure Visuals)"]
                t_act, t_val = request_telegram_creative_choice(
                    settings,
                    question=(
                        f"Scene detected ({creative_brief.detected_category.upper()}): "
                        f"{creative_brief.scene_description or 'Your uploaded media'}\n"
                        "Pick a Title for your 3D Depth Intro & Drop (or type your own like 'KASOL | VIBES'):"
                    ),
                    options=title_opts,
                    default_index=0,
                    timeout_sec=min(intake_timeout_sec, 120),
                )
                if t_act == "cancel":
                    shutil.rmtree(edit_dir, ignore_errors=True)
                    return {"status": "CANCELLED", "cancelled": True, "stage": "viral_title"}
                if t_act in {"pick", "timeout"} and isinstance(t_val, int):
                    if t_val == len(title_opts) - 1:
                        v_no_title = True
                    elif 0 <= t_val < len(creative_brief.title_options):
                        chosen_opt = creative_brief.title_options[t_val]
                        v_title = chosen_opt.title_main.strip().upper()
                        v_sub = chosen_opt.title_sub.strip().upper()
                        v_outro_main = (chosen_opt.outro_main or v_title).strip().upper()
                        v_outro_sub = (chosen_opt.outro_sub or "PURE VIBES").strip().upper()
                elif t_act == "custom" and isinstance(t_val, str) and t_val.strip():
                    raw_custom = t_val.strip()
                    if raw_custom.lower() in {"none", "no", "no title", "skip"}:
                        v_no_title = True
                    elif "|" in raw_custom:
                        p1, p2 = [x.strip().upper() for x in raw_custom.split("|", 1)]
                        v_title, v_sub = p1 or v_title, p2 or ""
                        v_outro_main = v_title
                    else:
                        v_title = raw_custom.upper()[:20]
                        v_sub = ""
                        v_outro_main = v_title

            # Q3: Ask Music Choice (skipped if user uploaded MP3 or named a song already)
            viral_audio_path: Path | None = music_files[0] if music_files else None
            viral_music_title = viral_audio_path.stem if viral_audio_path else ""
            viral_music_artist = ""
            chosen_song_query = (brief.requested_song_query or "").strip()

            if viral_audio_path is None and not chosen_song_query and is_interactive:
                # Match music suggestions directly to selected category (soft dreamy tracks for smooth slow-mo!)
                pool_recs = (
                    list(VIRAL_SOFT_SLOWMO_MUSIC_POOL[:3])
                    if selected_viral_style == "soft_cinema_slowmo"
                    else (
                        list(VIRAL_LYRICAL_CAR_MUSIC_POOL[:3])
                        if selected_viral_style == "lyrical_car_edit"
                        else list(creative_brief.recommended_songs[:3])
                    )
                )
                song_opts = [f"🎵 {s}" for s in pool_recs] + [
                    "🎲 Auto-Pick Fresh Track"
                ]
                m_act, m_val = request_telegram_creative_choice(
                    settings,
                    question="Pick a Music Vibe (auto-synced to its exact beat/drop, or type ANY song name):",
                    options=song_opts,
                    default_index=0,
                    timeout_sec=min(intake_timeout_sec, 120),
                )
                if m_act == "cancel":
                    shutil.rmtree(edit_dir, ignore_errors=True)
                    return {"status": "CANCELLED", "cancelled": True, "stage": "viral_music"}
                if m_act in {"pick", "timeout"} and isinstance(m_val, int):
                    if 0 <= m_val < len(pool_recs):
                        chosen_song_query = pool_recs[m_val]
                elif m_act == "custom" and isinstance(m_val, str) and m_val.strip():
                    chosen_song_query = m_val.strip()

            # Q4: Ask Reel Length (skipped if user already specified duration)
            v_dur = float(brief.target_duration_sec or 0.0)
            if v_dur <= 0.0 and is_interactive:
                dur_choices = [
                    (14.0, "⚡ 14s (Fast Punch)"),
                    (17.0, "🔥 17s (Sweet Spot)"),
                    (22.0, "🎬 22s (Full Showcase)"),
                ]
                d_act, d_val = request_telegram_creative_choice(
                    settings,
                    question="How long should the Reel be? (or reply with seconds like 15 or 20):",
                    options=[lbl for _, lbl in dur_choices],
                    default_index=1,
                    timeout_sec=min(intake_timeout_sec, 90),
                )
                if d_act == "cancel":
                    shutil.rmtree(edit_dir, ignore_errors=True)
                    return {"status": "CANCELLED", "cancelled": True, "stage": "viral_duration"}
                if d_act in {"pick", "timeout"} and isinstance(d_val, int) and 0 <= d_val < len(dur_choices):
                    v_dur = dur_choices[d_val][0]
                elif d_act == "custom" and isinstance(d_val, str):
                    m_num = re.search(r"\d+(?:\.\d+)?", d_val)
                    v_dur = float(m_num.group(0)) if m_num else 17.0
            v_dur = max(10.0, min(26.0, v_dur if v_dur > 0 else 16.5))

            # Q5: Ask Destination (Telegram Chat Only vs Instagram Account)
            chosen_dest: Literal["telegram", "machines", "quotes"] = (
                "telegram" if destination == "auto" else destination
            )
            if destination == "auto" and is_interactive:
                m_lbl = "🏎️ Upload to Apex Editss IG" + ("" if settings.has_machines_meta else " (not connected)")
                q_lbl = "📤 Upload to Quotes IG" + ("" if settings.has_meta else " (not connected)")
                dest_keys: list[Literal["telegram", "machines", "quotes"]] = [
                    "telegram", "machines", "quotes",
                ]
                dest_opts = [
                    "💬 Send in Telegram Chat Only",
                    m_lbl,
                    q_lbl,
                ]
                dp_act, dp_val = request_telegram_creative_choice(
                    settings,
                    question="Where should I send this finished Edit?",
                    options=dest_opts,
                    default_index=0,
                    timeout_sec=min(intake_timeout_sec, 90),
                )
                if dp_act == "cancel":
                    shutil.rmtree(edit_dir, ignore_errors=True)
                    return {"status": "CANCELLED", "cancelled": True, "stage": "destination"}
                if dp_act in {"pick", "timeout"} and isinstance(dp_val, int) and 0 <= dp_val < len(dest_keys):
                    chosen_dest = dest_keys[dp_val]

            eff_grade = auto_style_grade or creative_brief.recommended_grade
            eff_flutter = auto_style_flutter or creative_brief.recommended_flutter

            if viral_audio_path is None:
                fetched = fetch_fresh_viral_music(
                    tmp_dir / "_viral_music",
                    requested_query=chosen_song_query,
                    exclude_titles=recent_audio_titles,
                )
                if fetched is not None:
                    viral_audio_path, viral_music_title, viral_music_artist = fetched

            if viral_audio_path is not None and viral_audio_path.exists():
                if settings.has_telegram and not mock:
                    title_note = "No Title (Pure Visuals)" if v_no_title else f"{v_title}" + (f" · {v_sub}" if v_sub else "")
                    send_telegram_message(
                        settings,
                        f"🔥 Rendering 60fps Viral Edit [{selected_viral_style} · {creative_brief.detected_category}]...\n"
                        f"• Title: {title_note}\n"
                        f"• Music: {viral_music_title}" + (f" — {viral_music_artist}" if viral_music_artist else "") + "\n"
                        f"• Length: {v_dur:.0f}s · Grade: {eff_grade} · Destination: {chosen_dest}",
                    )
                out_video = edit_dir / "edited_reel.mp4"
                video_media_paths = [p for k, p in media_files if k == "video"]
                if video_media_paths:
                    # Real moving-video path: watch full clips + strip dead/shaky sections + beat-locked cuts/VFX!
                    from insta_agent.video_crazy_edit import render_crazy_video_montage

                    video_report = VideoUnderstandingAgent.inspect_videos(
                        settings,
                        media_assets=probed_assets,
                        brief=brief,
                        ffmpeg_exe=ffmpeg_exe,
                        work_dir=tmp_dir,
                        mock=mock,
                    )
                    if settings.has_telegram and not mock and video_report is not None:
                        send_telegram_message(
                            settings,
                            f"🎬 Watching {len(video_media_paths)} real video(s): {len(video_report.highlights)} highlight cuts selected"
                            + (f"\n• Trimmed: {'; '.join(video_report.cut_out_notes[:2])}" if video_report.cut_out_notes else ""),
                        )
                    eff_buildup = sv_decision.buildup_sec if sv_decision is not None else 3.0
                    v_res = render_crazy_video_montage(
                        settings,
                        video_paths=video_media_paths,
                        audio_path=viral_audio_path,
                        output_mp4=out_video,
                        work_dir=tmp_dir,
                        video_report=video_report,
                        title_main=v_title,
                        title_sub=v_sub,
                        accent_rgb=v_accent,
                        style=selected_viral_style,
                        grade_mode=eff_grade,
                        no_title=v_no_title,
                        target_duration_sec=v_dur,
                        buildup_sec=eff_buildup,
                        song_title=viral_music_title,
                        mock=mock,
                    )
                else:
                    eff_buildup = sv_decision.buildup_sec if sv_decision is not None else 3.0
                    v_res = render_viral_car_edit(
                        settings,
                        image_paths=[p for _, p in media_files],
                        audio_path=viral_audio_path,
                        output_mp4=out_video,
                        work_dir=tmp_dir,
                        title_main=v_title,
                        title_sub=v_sub,
                        outro_main=v_outro_main,
                        outro_sub=v_outro_sub,
                        accent_rgb=v_accent,
                        style=selected_viral_style,
                        grade_mode=eff_grade,  # type: ignore[arg-type]
                        flutter_intensity=eff_flutter,  # type: ignore[arg-type]
                        no_title=v_no_title,
                        target_duration_sec=v_dur,
                        buildup_sec=eff_buildup,
                        fps=60,
                        bass_flutter=(selected_viral_style not in {"soft_cinema_slowmo", "part_flash_glow", "lyrical_car_edit", "portal_slide_reveal"}),
                        song_title=viral_music_title,
                    )
                # Apply Smart Vision 2-3 skill finishing chain + #126 QC pass when `auto_best` ran live
                if sv_decision is not None and not mock and settings.has_gemini and out_video.exists() and out_video.stat().st_size > 10_000:
                    from insta_agent.editing_skills.smart_vision import apply_smart_vision_finishing_chain

                    try:
                        sv_exec = apply_smart_vision_finishing_chain(
                            settings,
                            base_video=out_video,
                            decision=sv_decision,
                            output_dir=edit_dir / "_smart_vision_finish",
                        )
                        if sv_exec.passed and sv_exec.output_mp4.exists():
                            shutil.copy2(sv_exec.output_mp4, out_video)
                        v_res["smart_vision_finishing_passed"] = sv_exec.passed
                        v_res["smart_vision_skills"] = [s.skill_slug for s in sv_decision.skill_plan.steps]
                    except Exception as sv_exc:
                        logger.warning("Smart Vision finishing chain skipped (%s); keeping base render.", sv_exc)
                        v_res["smart_vision_finishing_passed"] = False

                shutil.rmtree(tmp_dir, ignore_errors=True)
                mp4_info = verify_mp4(out_video, settings)
                v_res["mp4_info"] = mp4_info
                v_res["music_title"] = viral_music_title
                v_res["music_artist"] = viral_music_artist
                v_res["detected_category"] = creative_brief.detected_category
                v_res["title_used"] = "" if v_no_title else f"{v_title} {v_sub}".strip()
                v_res["requested_style"] = requested_style_label
                v_res["auto_style_reason"] = auto_style_reason
                v_res["drive_category"] = active_drive_category
                v_res["drive_folder_id"] = active_drive_folder_id
                v_res["drive_folder_name"] = active_drive_folder_name
                v_res["destination"] = chosen_dest
                if active_drive_folder_id:
                    try:
                        hist_style = str(v_res.get("style") or selected_viral_style)
                        if sv_decision is not None and sv_decision.hero_skill and "+" not in hist_style and settings.has_gemini:
                            hist_style = f"{hist_style}+{sv_decision.hero_skill}"
                        db.record_drive_edit(
                            folder_id=active_drive_folder_id,
                            folder_name=active_drive_folder_name,
                            category_name=active_drive_category,
                            edit_style=hist_style,
                            destination=chosen_dest,
                            music_title=viral_music_title,
                            video_path=str(out_video),
                        )
                    except Exception as exc_db:
                        logger.warning("Failed to record Drive edit history: %s", exc_db)
                meta_path = edit_dir / "edit_metadata.json"
                meta_path.write_text(json.dumps(v_res, indent=2), encoding="utf-8")

                # Optionally hand off to Instagram upload pipeline if destination IG account is connected!
                ig_uploaded = False
                if chosen_dest in {"machines", "quotes"} and not mock:
                    target_cfg = (
                        settings.for_edit_destination(chosen_dest)
                        if chosen_dest == "machines"
                        else settings
                    )
                    if target_cfg.has_meta and target_cfg.has_r2:
                        from insta_agent.upload_reel import run_upload_reel_pipeline

                        up_res = run_upload_reel_pipeline(
                            target_cfg,
                            db,
                            video_path=out_video,
                            user_note=f"{active_drive_category} {active_drive_folder_name} {v_title}".strip(),
                            interactive_telegram=is_interactive,
                            is_trial=False,
                            dry_run=False,
                            mock=False,
                        )
                        v_res["ig_upload_result"] = up_res
                        ig_uploaded = up_res.get("status") in {"PUBLISHED", "UPLOADED"}
                    elif settings.has_telegram:
                        send_telegram_message(
                            settings,
                            f"ℹ️ '{chosen_dest.upper()}' Instagram account isn't connected yet (add credentials in .env / GitHub Secrets). Sending your edited Reel here instead!",
                        )

                if sv_decision is not None:
                    try:
                        ig_mid = ""
                        ig_link = ""
                        up_obj = v_res.get("ig_upload_result")
                        if isinstance(up_obj, dict):
                            ig_mid = str(up_obj.get("ig_media_id") or "")
                            ig_link = str(up_obj.get("permalink") or "")
                        pat_id = db.record_edit_pattern(
                            category_name=active_drive_category,
                            subject_name=active_drive_folder_name,
                            base_engine=sv_decision.base_engine,
                            base_style=str(v_res.get("style") or selected_viral_style),
                            timeline_pattern=sv_decision.timeline_pattern,
                            hero_skill=sv_decision.hero_skill,
                            polish_skill=sv_decision.polish_skill,
                            skills=[s.skill_slug for s in sv_decision.skill_plan.steps],
                            ig_media_id=ig_mid,
                            video_path=str(out_video),
                        )
                        v_res["pattern_id"] = pat_id
                        v_res["timeline_pattern"] = sv_decision.timeline_pattern
                        v_res["pattern_signature"] = sv_decision.pattern_signature
                        if settings.has_telegram and not mock:
                            from insta_agent.notifier import send_telegram_edit_rating_prompt

                            rating_acct = "machines" if chosen_dest == "machines" else settings.account_key
                            send_telegram_edit_rating_prompt(
                                settings,
                                account=rating_acct,
                                pattern_id=pat_id,
                                subject_label=active_drive_folder_name or active_drive_category or v_title,
                                base_style=str(v_res.get("style") or selected_viral_style),
                                timeline_pattern=sv_decision.timeline_pattern,
                                hero_skill=sv_decision.hero_skill,
                                polish_skill=sv_decision.polish_skill,
                                permalink=ig_link,
                            )
                    except Exception as pat_exc:
                        logger.warning("Failed to record edit pattern history: %s", pat_exc)

                if settings.has_telegram and not mock and not ig_uploaded:
                    tg_cap = (
                        f"🔥 [60fps Viral VFX · {selected_viral_style}]"
                        + (f" ({active_drive_folder_name})" if active_drive_folder_name else "")
                        + "\n"
                        + f"Music: {viral_music_title}" + (f" — {viral_music_artist}" if viral_music_artist else "")
                        + f" (auto-sliced @{v_res['music_window_start_sec']}s, drop @{v_res['music_drop_in_reel_sec']}s · {v_res['bpm']} BPM)\n"
                        + f"{v_res['scenes_count']} dynamic cuts · {v_res['duration_sec']}s 60fps"
                    )
                    v_res["telegram_delivered"] = send_telegram_video(settings, out_video, caption=tg_cap)
                return v_res

        # Subagent 1C: Full Video Watching & Autonomous Highlight/Transition Cutting
        video_report = VideoUnderstandingAgent.inspect_videos(
            settings,
            media_assets=probed_assets,
            brief=brief,
            ffmpeg_exe=ffmpeg_exe,
            work_dir=tmp_dir,
            mock=mock,
        )
        if settings.has_telegram and not mock and video_report is not None:
            pace_summary = " → ".join(
                (
                    f"{h.recommended_speed:.2g}x slow-mo"
                    if h.recommended_speed < 0.85
                    else (f"{h.recommended_speed:.2g}x fast" if h.recommended_speed > 1.15 else "1x")
                )
                for h in video_report.highlights[:4]
            )
            send_telegram_message(
                settings,
                f"🎥 Watched Video: selected {len(video_report.highlights)} highlight cut(s)"
                + (f" ({pace_summary})" if pace_summary else "")
                + "\n"
                + (f"• Cut out: {'; '.join(video_report.cut_out_notes[:2])}" if video_report.cut_out_notes else ""),
            )

        # Subagent 2: Interactive Creative Consultant (asks quality questions + gives scene-matched quote/song choices)
        consult_res = ConsultationResult(status="ok", brief=brief)
        if is_interactive:
            consult_res = CreativeConsultantAgent.consult(
                settings,
                db,
                brief=brief,
                media_assets=probed_assets,
                has_custom_music=bool(music_files),
                work_dir=tmp_dir,
                composition=composition,
                video_report=video_report,
                ask_duration=True,
                timeout_sec=min(intake_timeout_sec, settings.telegram_audio_timeout_sec),
                mock=mock,
            )
            if consult_res.status == "cancel":
                shutil.rmtree(edit_dir, ignore_errors=True)
                return {
                    "status": "CANCELLED",
                    "cancelled": True,
                    "stage": consult_res.cancelled_stage or "consult",
                }
            brief = consult_res.brief

    # Subagent 3: Lead Edit Director Task Planning
    plan = EditDirectorAgent.plan_tasks(
        settings,
        brief=brief,
        media_assets=probed_assets,
        has_custom_music=bool(music_files) or (consult_res.chosen_audio_track is not None),
        composition=composition,
        video_report=video_report,
        mock=mock,
    )
    if settings.has_telegram and not mock:
        send_telegram_message(
            settings,
            f"🎬 Lead Director Plan: {plan.summary or f'{len(plan.timeline_tasks)} segments planned'}\n"
            f"• Composition: {composition.safe_zone} ({composition.recommended_ink}) | Grade: {brief.requested_color_grade}\n"
            f"Running Visual, Overlay/Lyrics & Audio subagents now...",
        )

    # Subagents 4, 5, 6: Visual Timeline, Audio Mix, Beat-Synced Typography
    segments = VisualTimelineAgent.prepare(
        settings,
        db,
        plan=plan,
        media_assets=probed_assets,
        work_dir=tmp_dir,
        mock=mock,
    )
    _, _, total_dur = _compute_timeline_starts_and_total(segments)
    total_dur = max(1.5, total_dur)
    audio_mix = AudioMixAgent.prepare(
        settings,
        db,
        plan=plan,
        brief=brief,
        custom_music_files=music_files,
        total_duration_sec=total_dur,
        work_dir=tmp_dir,
        preselected_track=consult_res.chosen_audio_track,
        composition=composition,
        video_report=video_report,
        mock=mock,
    )
    beats: list[float] = []
    if audio_mix.music_path is not None and audio_mix.music_path.exists():
        beats = detect_audio_beats(audio_mix.music_path, ffmpeg_exe, duration_sec=total_dur)
        if beats:
            segments = _align_segments_to_beats(segments, beats, probed_assets)
            _, _, total_dur = _compute_timeline_starts_and_total(segments)
            total_dur = max(1.5, total_dur)

    if audio_mix.mode == "original_plus_music" and not plan.auto_subtitles:
        segments = [
            replace(seg, mute_clip_audio=True)
            if (seg.kind == "video" and (seg.speed < 0.88 or seg.speed > 1.15))
            else seg
            for seg in segments
        ]

    overlays = TextOverlayAgent.prepare(
        settings,
        plan=plan,
        segments=segments,
        work_dir=tmp_dir,
        audio_mix=audio_mix,
        preselected_track=consult_res.chosen_audio_track,
        wants_lyrics_overlay=brief.wants_lyrics_overlay,
        composition=composition,
        beats=beats,
        mock=mock,
    )

    # Final Integrator Agent
    out_video = edit_dir / "edited_reel.mp4"
    out_cover = edit_dir / "cover.png"
    FinalIntegratorAgent.integrate(
        settings,
        segments=segments,
        overlays=overlays,
        audio_mix=audio_mix,
        output_video_path=out_video,
        output_cover_path=out_cover,
        work_dir=tmp_dir,
    )
    shutil.rmtree(tmp_dir, ignore_errors=True)
    mp4_info = verify_mp4(out_video, settings)

    meta_path = edit_dir / "edit_metadata.json"
    meta_payload = {
        "account": settings.account_key,
        "media_assets": [m.model_dump() for m in probed_assets],
        "voice_brief": brief.model_dump(),
        "visual_composition": composition.model_dump(),
        "video_understanding": video_report.model_dump() if video_report is not None else None,
        "detected_beats": beats,
        "consultant_choices": consult_res.extra_notes,
        "edit_plan": plan.model_dump(),
        "audio_mix": {
            "mode": audio_mix.mode,
            "original_volume": audio_mix.original_volume,
            "music_volume": audio_mix.music_volume,
            "music_title": audio_mix.music_title,
        },
        "overlays_count": len(overlays),
        "segments_count": len(segments),
        "highlights_count": len(video_report.highlights) if video_report is not None else 0,
        "depth_parallax_segments": sum(1 for s in segments if s.fg_subject_path is not None),
        "behind_subject_overlays": sum(1 for o in overlays if o.behind_subject),
        "mp4_info": mp4_info,
    }
    meta_path.write_text(json.dumps(meta_payload, indent=2), encoding="utf-8")

    telegram_delivered: bool | None = None
    if settings.has_telegram and not mock:
        tags_txt = " ".join(f"#{t.lstrip('#')}" for t in plan.hashtags[:5])
        caption_txt = (
            f"✂️ [AI Edited Reel]\n"
            f"{plan.summary}\n"
            f"Audio: {audio_mix.mode}" + (f" ({audio_mix.music_title})" if audio_mix.music_title else "") + "\n\n"
            f"{plan.caption}\n{tags_txt}"
        ).strip()
        telegram_delivered = send_telegram_video(settings, out_video, caption=caption_txt)
        if not telegram_delivered:
            logger.error("Failed to deliver edited Reel %s to Telegram.", out_video)

    return {
        "status": "EDITED",
        "telegram_delivered": telegram_delivered,
        "account": settings.account_key,
        "video_path": str(out_video),
        "cover_path": str(out_cover),
        "meta_path": str(meta_path),
        "duration_sec": mp4_info["duration_sec"],
        "segments_count": len(segments),
        "overlays_count": len(overlays),
        "highlights_count": len(video_report.highlights) if video_report is not None else 0,
        "depth_parallax_segments": sum(1 for s in segments if s.fg_subject_path is not None),
        "behind_subject_overlays": sum(1 for o in overlays if o.behind_subject),
        "audio_mode": audio_mix.mode,
        "music_title": audio_mix.music_title,
        "consultant_choices": consult_res.extra_notes,
        "voice_brief": brief.model_dump(),
        "edit_plan": plan.model_dump(),
        "mp4_info": mp4_info,
    }

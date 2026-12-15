"""Multi-agent synced-lyrics pipeline: LyricTranscriberAgent + LyricSyncAgent."""

from __future__ import annotations

import logging
import re
from pathlib import Path

from google import genai
from google.genai import types

from insta_agent.config import PILLAR_CONFIG, Settings
from insta_agent.models import (
    AudioTrack,
    Language,
    LyricCue,
    Pillar,
    SyncedLyricsPlan,
    VerbatimLyricsDraft,
    WordTiming,
)

logger = logging.getLogger(__name__)


class LyricTranscriberAgent:
    """Specialist Sub-Agent 1: listens to full audio clip and audits completeness against official lyrics."""

    @staticmethod
    def _clean_romanized(text: str) -> str:
        cleaned = re.sub(r"[\u0900-\u097F]+", "", str(text or "")).strip()
        return re.sub(r"\s+", " ", cleaned)

    @classmethod
    def extract_verified_lyrics(
        cls,
        settings: Settings,
        audio_bytes: bytes,
        mime_type: str,
        audio_track: AudioTrack,
        *,
        duration_sec: float,
        language: Language,
        mood_category: Pillar | None = None,
    ) -> VerbatimLyricsDraft | None:
        """Run Pass 1 verbatim full-clip transcription + Pass 2 audio-grounded completeness audit."""
        from insta_agent.audio import (
            _extract_matching_lyrics_window,
            _fetch_official_lyrics_reference,
        )

        visual_guide = (
            PILLAR_CONFIG[mood_category]["visual_tone"]
            if (mood_category and mood_category in PILLAR_CONFIG)
            else "calm serene lush nature & mountain waterfall aesthetics"
        )
        audio_part = types.Part.from_bytes(data=audio_bytes, mime_type=mime_type)
        genai_client = genai.Client(api_key=settings.gemini_api_key)

        model_candidates: list[str] = []
        for m in ("gemini-2.5-flash", settings.gemini_text_model, settings.gemini_utility_model):
            if m and m not in model_candidates:
                model_candidates.append(m)

        pass1_prompt = f"""
You are a professional Lyric Transcriber Agent. Listen to THIS EXACT {duration_sec:.1f}-second audio clip ("{audio_track.title}") from 0.00s to {duration_sec:.1f}s. Do NOT guess verses from memory!

Strict Instructions:
1. `raw_transcript`: Listen carefully from the VERY FIRST WORD sung at 0.0s all the way to the VERY LAST WORD sung near {duration_sec:.1f}s. Write EVERY SINGLE SUNG WORD continuously in natural Romanized Hinglish / English (ZERO Devanagari script!). Include every opening word, every repeated word, and final vocal word/hook (skip pure wordless "woah/oh/ooh" vocalizations).
2. `lines`: Split EVERY word of `raw_transcript` into ALL chronological subtitle phrases (2 to 5 words per line).
   - Output ALL lines from start to end of the clip (typically 5 to 8 lines for ~14s — NEVER stop early after 3-4 lines!).
3. `visual_mood`: 2-4 word aesthetic visual atmosphere matching BOTH the sung lyrics' emotion and this category tone ({visual_guide}).
4. `video_search_queries`: 4 atmospheric cinematic B-roll queries (2-4 words each, ZERO humans/costumes) matched to the song's lyrics and {visual_guide}.
5. `caption`: 1-2 short poetic {'English' if language == 'en' else 'Hinglish'} lines matching this song + save/tag CTA.
6. `hashtags`: 4-5 clean tags without '#'.
"""
        pass1: VerbatimLyricsDraft | None = None
        for model_name in model_candidates:
            try:
                res = genai_client.models.generate_content(
                    model=model_name,
                    contents=[audio_part, pass1_prompt],
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        response_schema=VerbatimLyricsDraft,
                        temperature=0.0,
                    ),
                )
                parsed = VerbatimLyricsDraft.model_validate_json(res.text)
                if parsed.lines or parsed.raw_transcript.strip():
                    pass1 = parsed
                    break
            except Exception as exc:
                logger.warning("LyricTranscriberAgent Pass 1 failed on %s: %s", model_name, exc)

        if pass1 is None:
            return None

        if not pass1.lines and pass1.raw_transcript.strip():
            words = cls._clean_romanized(pass1.raw_transcript).split()
            pass1.lines = [" ".join(words[i : i + 4]) for i in range(0, len(words), 4)]

        heard_text = cls._clean_romanized(
            f"{pass1.raw_transcript} {' '.join(pass1.lines)}"
        )
        official_lyrics = _fetch_official_lyrics_reference(
            settings,
            audio_track.title,
            audio_track.artist,
        )
        matched_stanza = _extract_matching_lyrics_window(
            heard_text,
            official_lyrics,
            window_lines=12,
            pad_lines=4,
        )
        word_count_p1 = sum(len(cls._clean_romanized(ln).split()) for ln in pass1.lines)

        should_audit = bool(matched_stanza) or (duration_sec >= 10.0 and word_count_p1 < 18)
        if not should_audit:
            return pass1

        draft_lines_txt = "\n".join(f"- {ln}" for ln in pass1.lines if ln.strip())
        stanza_section = (
            f"\nMatched Official Lyrics Stanza (reference ONLY — verify against audio):\n{matched_stanza}\n"
            if matched_stanza
            else ""
        )
        audit_prompt = f"""
You are auditing subtitles for an exact {duration_sec:.1f}s Instagram Reel audio clip ("{audio_track.title}").

Pass 1 rough transcript:
{pass1.raw_transcript}

Pass 1 lines:
{draft_lines_txt}
{stanza_section}
CRITICAL AUDIT RULES — listen carefully to the uploaded audio from 0.00s to {duration_sec:.1f}s:
1. Check the VERY BEGINNING (0.0s–3.0s): did Pass 1 miss or mishear the first sung words? Fix or restore ONLY what you actually hear sung right at the start (e.g. if the audio actually starts with "Mera falsafa / kandhe pe mera basta", use those exact words instead of misheard substitutes).
2. Check the MIDDLE and the VERY END (last 3 seconds): restore ANY actually-sung words or final song hook (such as a final sung word before or after humming) that Pass 1 dropped.
3. NEVER add lines from the official stanza that are NOT actually sung inside THIS {duration_sec:.1f}s clip.
4. Keep wordless humming ("woah", "ooh") OUT of the text lines.
5. Output the COMPLETE, verified word-for-word transcript in `raw_transcript` and split ALL lines cleanly into crisp 2-5 word subtitle lines in `lines` (natural singing phrases, Romanized Hinglish / English only, ZERO Devanagari).
"""
        for model_name in model_candidates[:2]:
            try:
                res2 = genai_client.models.generate_content(
                    model=model_name,
                    contents=[audio_part, audit_prompt],
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        response_schema=VerbatimLyricsDraft,
                        temperature=0.0,
                    ),
                )
                audited = VerbatimLyricsDraft.model_validate_json(res2.text)
                if audited.lines and sum(len(cls._clean_romanized(x).split()) for x in audited.lines) >= 2:
                    if not audited.visual_mood.strip():
                        audited.visual_mood = pass1.visual_mood
                    if not [q for q in audited.video_search_queries if q.strip()]:
                        audited.video_search_queries = list(pass1.video_search_queries)
                    if not audited.caption.strip():
                        audited.caption = pass1.caption
                    if not [h for h in audited.hashtags if h.strip()]:
                        audited.hashtags = list(pass1.hashtags)
                    logger.info(
                        "LyricTranscriberAgent audited %d lines (matched_stanza=%s) for '%s'",
                        len(audited.lines),
                        bool(matched_stanza),
                        audio_track.title,
                    )
                    return audited
            except Exception as exc:
                logger.debug("LyricTranscriberAgent Pass 2 audit skipped on %s: %s", model_name, exc)

        return pass1


class LyricSyncAgent:
    """Specialist Sub-Agent 2: aligns transcribed lyric phrases word-by-word via 20ms MMS-300M CTC Viterbi."""

    @staticmethod
    def _trim_single_word_humming_overhang(cues: list[LyricCue]) -> list[LyricCue]:
        """Trim wordless humming absorbed into a trailing single-word hook (e.g. >2.0s single word)."""
        out: list[LyricCue] = []
        for cue in cues:
            if len(cue.words) == 1:
                w = cue.words[0]
                span = float(w.end_sec) - float(w.start_sec)
                if span > 2.0:
                    trimmed_start = round(max(float(w.start_sec), float(w.end_sec) - 1.25), 2)
                    trimmed_w = WordTiming(start_sec=trimmed_start, end_sec=round(float(w.end_sec), 2), word=w.word)
                    out.append(
                        LyricCue(
                            start_sec=trimmed_w.start_sec,
                            end_sec=trimmed_w.end_sec,
                            text=cue.text,
                            words=[trimmed_w],
                        )
                    )
                    continue
            out.append(cue)
        return out

    @classmethod
    def _align_lines_with_gemini_fallback(
        cls,
        settings: Settings,
        audio_bytes: bytes,
        mime_type: str,
        clean_lines: list[str],
        *,
        duration_sec: float,
    ) -> list[LyricCue]:
        """Audio-grounded Gemini timestamp alignment fallback when MMS-300M ONNX is unavailable."""
        from insta_agent.audio import _sanitize_word_timings

        if not (settings.has_gemini and audio_bytes and clean_lines):
            return []
        audio_part = types.Part.from_bytes(data=audio_bytes, mime_type=mime_type)
        genai_client = genai.Client(api_key=settings.gemini_api_key)
        lines_block = "\n".join(f"{i + 1}. {ln}" for i, ln in enumerate(clean_lines))
        prompt = f"""
Listen closely to this {duration_sec:.2f}-second audio clip and assign EXACT start_sec and end_sec timestamps (within 0.00 to {duration_sec:.2f}) for each lyric line and each word in order.

Lines to align (keep exact text):
{lines_block}

Rules:
- Match when the singer actually sings each line and word in the audio (leave instrumental gaps if the singer starts late or pauses).
- Every cue must be strictly chronological and non-overlapping within [0.00, {duration_sec:.2f}].
- Populate `cues` only (with `start_sec`, `end_sec`, `text`, and per-word `words`).
"""
        for model_name in ("gemini-2.5-flash", settings.gemini_text_model, settings.gemini_utility_model):
            if not model_name:
                continue
            try:
                res = genai_client.models.generate_content(
                    model=model_name,
                    contents=[audio_part, prompt],
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        response_schema=SyncedLyricsPlan,
                        temperature=0.0,
                    ),
                )
                plan = SyncedLyricsPlan.model_validate_json(res.text)
                out: list[LyricCue] = []
                floor_t = 0.0
                for raw_cue in plan.cues:
                    words = _sanitize_word_timings(raw_cue, duration_sec, min_start=floor_t)
                    if not words:
                        continue
                    out.append(
                        LyricCue(
                            start_sec=words[0].start_sec,
                            end_sec=words[-1].end_sec,
                            text=" ".join(w.word for w in words),
                            words=words,
                        )
                    )
                    floor_t = round(words[-1].end_sec + 0.04, 2)
                if out:
                    logger.info("LyricSyncAgent Gemini fallback aligned %d lines across %.2fs", len(out), duration_sec)
                    return out
            except Exception as exc:
                logger.warning("LyricSyncAgent Gemini fallback failed on %s: %s", model_name, exc)
        return []

    @classmethod
    def align_word_by_word(
        cls,
        settings: Settings,
        target_audio: Path,
        clean_lines: list[str],
        *,
        duration_sec: float,
        audio_bytes: bytes | None = None,
        mime_type: str = "audio/mpeg",
    ) -> list[LyricCue]:
        """Run MMS-300M forced alignment (with Gemini audio-timing fallback) for word-popping subtitles."""
        from insta_agent.audio import _force_align_words_mms_onnx

        raw_cues = _force_align_words_mms_onnx(
            target_audio,
            clean_lines,
            settings=settings,
            duration_sec=duration_sec,
        )
        if not raw_cues and audio_bytes and settings.has_gemini:
            raw_cues = cls._align_lines_with_gemini_fallback(
                settings,
                audio_bytes,
                mime_type,
                clean_lines,
                duration_sec=duration_sec,
            )
        if not raw_cues:
            return []
        refined = cls._trim_single_word_humming_overhang(raw_cues)
        for idx, sc in enumerate(refined, start=1):
            w_str = " ".join(f"{w.word}[{w.start_sec:.2f}-{w.end_sec:.2f}]" for w in sc.words)
            logger.info("LyricSyncAgent Line %d (%.2f->%.2f): %s", idx, sc.start_sec, sc.end_sec, w_str)
        return refined


def run_lyrics_subagents(
    settings: Settings,
    audio_track: AudioTrack,
    *,
    start_sec: float = 0.0,
    duration_sec: float = 14.0,
    language: Language = "hi",
    temp_dir: Path | None = None,
    mock: bool = False,
    mood_category: Pillar | None = None,
) -> SyncedLyricsPlan:
    """Coordinate LyricTranscriberAgent -> LyricSyncAgent for exact word-synced song subtitles."""
    from insta_agent.audio import _sanitize_word_timings, safe_audio_file_stem, slice_audio_preview_clip

    dur = max(6.0, float(duration_sec))
    clean_title = re.sub(r"[\(\[\{][^\)\]\}]*[\)\]\}]", "", str(audio_track.title or "")).strip() or "This song"
    snippet_seed = re.sub(r"[\u0900-\u097F]+", "", str(audio_track.lyric_snippet or "")).strip()
    mood_queries_fallback: dict[Pillar, list[str]] = {
        "heartbreak": ["rain night window", "dark ocean waves night", "empty highway twilight", "foggy pine forest"],
        "love": ["golden hour sunset sky", "candlelight rain window", "twilight lake reflection", "warm sunset clouds"],
        "peace": ["misty mountain waterfall", "lush green valley fog", "golden sunset forest lake", "sunlight through forest trees"],
        "motivational": ["misty mountains sunrise", "lonely road dawn", "ocean cliffs sunrise", "golden horizon clouds"],
        "emotional": ["rain night window", "train window evening", "calm ocean twilight", "foggy pine forest road"],
        "travel": ["winding coastal road", "train window valley", "mountain pass clouds", "open road golden hour"],
        "nostalgia": ["train window sunset", "golden hour park trees", "old bridge golden hour", "warm clouds twilight"],
    }
    fallback_queries = mood_queries_fallback.get(
        mood_category or "lyrics",
        [
            "misty mountain waterfall",
            "lush green valley fog",
            "golden sunset forest lake",
            "sunlight through forest trees",
        ],
    )
    fallback_mood = (
        PILLAR_CONFIG[mood_category]["visual_tone"].split(",")[0].strip()
        if mood_category and mood_category in PILLAR_CONFIG
        else "serene lush mountain waterfall"
    )

    def _fallback_plan() -> SyncedLyricsPlan:
        lines = [part.strip() for part in re.split(r"[,/|;\n]+", snippet_seed) if len(part.strip()) >= 3][:4]
        if len(lines) < 2:
            if language == "en":
                lines = [
                    "Some songs feel like",
                    "quiet sunlight through the trees",
                    f"{clean_title[:28]}",
                    "pure peace in every second",
                ]
            else:
                lines = [
                    "Pov: kuch gaane bas",
                    "dil ko sukoon de jaate hain",
                    f"{clean_title[:28]}",
                    "khamoshi mein bhi apnapan hai",
                ]
        usable_start = 0.6
        usable_span = max(4.0, dur - 1.0)
        step = usable_span / len(lines)
        cues: list[LyricCue] = []
        floor_t = 0.0
        for i, txt in enumerate(lines):
            raw_cue = LyricCue(
                start_sec=round(usable_start + i * step, 2),
                end_sec=round(min(dur - 0.12, usable_start + (i + 1) * step - 0.10), 2),
                text=txt,
            )
            w_list = _sanitize_word_timings(raw_cue, dur, min_start=floor_t)
            if w_list:
                cues.append(
                    LyricCue(
                        start_sec=w_list[0].start_sec,
                        end_sec=w_list[-1].end_sec,
                        text=" ".join(w.word for w in w_list),
                        words=w_list,
                    )
                )
                floor_t = round(w_list[-1].end_sec + 0.04, 2)
        return SyncedLyricsPlan(
            intro_pov="",
            cues=cues,
            visual_mood=fallback_mood,
            video_search_queries=list(fallback_queries),
            caption=(
                f"Turn up the volume & let {clean_title} bring you calm ✨\nSave this peaceful vibe."
                if language == "en"
                else f"{clean_title} aur yeh sukoon... 🌿\nKisko yeh gaana pasand hai? Save karke rakho ✨"
            ),
            hashtags=(
                ["songlyrics", "aestheticreels", "mindpeace", "calmvibes"]
                if language == "en"
                else ["songlyrics", "hindisongs", "sukoon", "aestheticreels"]
            ),
        )

    local_path = Path(audio_track.local_path) if audio_track.local_path else None
    if mock or not settings.has_gemini or local_path is None or not local_path.exists():
        return _fallback_plan()

    work_dir = temp_dir or (settings.output_dir / "_tmp_lyrics")
    work_dir.mkdir(parents=True, exist_ok=True)
    slice_path = slice_audio_preview_clip(
        local_path,
        work_dir / f"lyric_slice_{safe_audio_file_stem(audio_track.audio_id)}.mp3",
        start_sec=start_sec,
        duration_sec=dur,
        settings=settings,
    )
    target_audio = slice_path or local_path
    mime_type = "audio/mpeg" if target_audio.suffix.lower() == ".mp3" else ("audio/wav" if target_audio.suffix.lower() == ".wav" else "audio/mp4")
    audio_bytes = target_audio.read_bytes()[:4_000_000]
    if not audio_bytes:
        return _fallback_plan()

    draft = LyricTranscriberAgent.extract_verified_lyrics(
        settings,
        audio_bytes,
        mime_type,
        audio_track,
        duration_sec=dur,
        language=language,
        mood_category=mood_category,
    )
    if draft is None:
        return _fallback_plan()

    clean_lines: list[str] = []
    for raw_ln in draft.lines:
        txt = re.sub(r"[\u0900-\u097F]+", "", str(raw_ln or "")).strip()
        txt = re.sub(r"\s+", " ", txt)
        if txt and "(melodic humming)" not in txt.lower():
            clean_lines.append(txt)

    if not clean_lines:
        return _fallback_plan()

    aligned_cues = LyricSyncAgent.align_word_by_word(
        settings,
        target_audio,
        clean_lines,
        duration_sec=dur,
        audio_bytes=audio_bytes,
        mime_type=mime_type,
    )
    if not aligned_cues or sum(len(c.words) for c in aligned_cues) < 2:
        logger.warning("LyricSyncAgent returned insufficient aligned words (%d lines); falling back.", len(aligned_cues))
        return _fallback_plan()

    clean_queries = [q.strip() for q in draft.video_search_queries if q.strip()][:4]
    if not clean_queries:
        clean_queries = list(fallback_queries)

    fb = _fallback_plan()
    return SyncedLyricsPlan(
        intro_pov="",
        cues=aligned_cues,
        visual_mood=draft.visual_mood.strip() or fb.visual_mood,
        video_search_queries=clean_queries,
        caption=re.sub(r"[\u0900-\u097F]+", "", draft.caption or "").strip() or fb.caption,
        hashtags=[t.strip().lstrip("#") for t in draft.hashtags if t.strip()][:5] or fb.hashtags,
    )

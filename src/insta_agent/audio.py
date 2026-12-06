"""Audio selection: vocal-lyric Meta /ig_audio trending songs with Gemini chorus timestamping."""

from __future__ import annotations

import logging
import math
import random
import re
import struct
import subprocess
import wave
from pathlib import Path

import httpx
from google import genai
from google.genai import types

from insta_agent.config import PILLAR_CONFIG, Settings, resolve_ffmpeg_exe
from insta_agent.db import Database
from insta_agent.instagram import InstagramClient
from insta_agent.models import AudioLyricAnalysis, AudioTrack, Language, Pillar, TrendBrief

logger = logging.getLogger(__name__)

SUPPORTED_LOCAL_EXTS = {".mp3", ".wav", ".m4a", ".aac"}

PILLAR_IG_AUDIO_QUERIES: dict[Pillar, list[str]] = {
    "love": ["Atif Aslam slowed", "Jo Tum Mere Ho", "Arijit Singh slowed", "Karan Aujla slowed", "Cigarettes After Sex"],
    "travel": ["Night We Met", "Atif Aslam slowed", "Arijit Singh slowed", "Diljit slowed", "Karan Aujla slowed"],
    "heartbreak": ["I met her again", "Alfaaz", "Raanjhanaa slowed", "Husn Anuv Jain", "Night We Met", "Cigarettes After Sex"],
    "betrayal": ["Alfaaz", "I met her again", "Tom Odell Another Love", "Shubh slowed", "Karan Aujla slowed"],
    "emotional": ["I met her again", "Alfaaz", "Arijit Singh slowed", "Tom Odell Another Love", "Cigarettes After Sex"],
    "nostalgia": ["Night We Met", "I met her again", "Jo Tum Mere Ho", "Atif Aslam slowed", "Cigarettes After Sex"],
    "motivational": ["Shubh slowed", "Karan Aujla slowed", "Diljit slowed", "Tom Odell Another Love", "Arijit Singh slowed"],
}

_JUNK_IG_AUDIO_RE = re.compile(
    r"\b(remix|dnb|edm|dj|mashup|techno|trap|phonk|bass\s*boosted|8d|ringtone|status|"
    r"dialogue|podcast|vlog|recipe|tutorial|parody|comedy|funny|karaoke|instrumental|"
    r"type\s*beat|my\s*version|acoustic\s*cover|guitar\s*cover|piano\s*cover|violin\s*cover|"
    r"flute\s*cover|unplugged\s*cover|solo\s*cover|cover\s*by)\b",
    re.IGNORECASE,
)


def _is_junk_ig_audio_title(title: str, artist: str = "") -> bool:
    """Return True if track title/artist looks like a remix, amateur cover, or non-song noise."""
    combined = f"{title} {artist}".strip()
    return bool(_JUNK_IG_AUDIO_RE.search(combined))


def slice_audio_preview_clip(
    input_audio: Path,
    output_mp3: Path,
    *,
    start_sec: float = 0.0,
    duration_sec: float = 7.0,
    settings: Settings | None = None,
) -> Path | None:
    """Slice a playable 7-second MP3 preview starting at `start_sec` with smooth fades."""
    if not input_audio.exists():
        return None
    output_mp3.parent.mkdir(parents=True, exist_ok=True)
    dur = max(1.0, float(duration_sec))
    fade_out_st = max(dur - 0.45, 0.5)
    try:
        ffmpeg_exe = resolve_ffmpeg_exe(settings)
        proc = subprocess.run(
            [
                ffmpeg_exe,
                "-y",
                "-ss",
                f"{max(0.0, float(start_sec)):.2f}",
                "-t",
                f"{dur:.2f}",
                "-i",
                str(input_audio),
                "-vn",
                "-af",
                f"afade=t=in:st=0:d=0.25,afade=t=out:st={fade_out_st:.2f}:d=0.45",
                "-c:a",
                "libmp3lame",
                "-b:a",
                "128k",
                "-ar",
                "44100",
                "-ac",
                "2",
                str(output_mp3),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode == 0 and output_mp3.exists() and output_mp3.stat().st_size > 2000:
            return output_mp3
    except Exception as exc:
        logger.debug("FFmpeg preview slice skipped (%s): %s", output_mp3.name, exc)
    return None


def generate_ambient_wav(
    output_path: Path,
    pillar: Pillar = "emotional",
    duration_sec: float = 14.0,
    sample_rate: int = 44100,
) -> Path:
    """Synthesize a distinct, moody 4-bar felt-piano + pad soundtrack per pillar with FFmpeg reverb."""
    output_path.parent.mkdir(parents=True, exist_ok=True)

    progressions: dict[Pillar, tuple[list[tuple[float, list[float]]], float, float]] = {
        "heartbreak": (
            [
                (110.00, [220.00, 261.63, 329.63, 440.00]),
                (87.31, [174.61, 220.00, 261.63, 349.23]),
                (130.81, [261.63, 329.63, 392.00, 523.25]),
                (98.00, [196.00, 246.94, 293.66, 392.00]),
            ],
            0.85,
            0.018,
        ),
        "emotional": (
            [
                (82.41, [164.81, 246.94, 293.66, 392.00]),
                (130.81, [196.00, 246.94, 329.63, 493.88]),
                (98.00, [196.00, 246.94, 293.66, 392.00]),
                (146.83, [220.00, 293.66, 369.99, 440.00]),
            ],
            0.80,
            0.008,
        ),
        "motivational": (
            [
                (73.42, [146.83, 220.00, 261.63, 349.23]),
                (116.54, [174.61, 233.08, 293.66, 349.23]),
                (87.31, [174.61, 220.00, 261.63, 349.23]),
                (130.81, [196.00, 261.63, 329.63, 392.00]),
            ],
            0.70,
            0.0,
        ),
        "nostalgia": (
            [
                (87.31, [174.61, 220.00, 261.63, 329.63]),
                (130.81, [196.00, 261.63, 329.63, 392.00]),
                (98.00, [196.00, 246.94, 293.66, 440.00]),
                (110.00, [220.00, 261.63, 329.63, 523.25]),
            ],
            0.82,
            0.005,
        ),
        "travel": (
            [
                (98.00, [196.00, 246.94, 293.66, 392.00]),
                (82.41, [164.81, 246.94, 293.66, 392.00]),
                (130.81, [196.00, 246.94, 329.63, 493.88]),
                (146.83, [220.00, 293.66, 369.99, 440.00]),
            ],
            0.68,
            0.0,
        ),
        "love": (
            [
                (73.42, [146.83, 220.00, 277.18, 369.99]),
                (123.47, [185.00, 246.94, 293.66, 369.99]),
                (98.00, [196.00, 246.94, 329.63, 392.00]),
                (110.00, [220.00, 277.18, 329.63, 440.00]),
            ],
            0.78,
            0.004,
        ),
        "betrayal": (
            [
                (98.00, [196.00, 233.08, 293.66, 392.00]),
                (77.78, [155.56, 196.00, 233.08, 311.13]),
                (87.31, [174.61, 207.65, 261.63, 349.23]),
                (73.42, [146.83, 196.00, 220.00, 293.66]),
            ],
            0.84,
            0.015,
        ),
    }

    bars, note_step, rain_lvl = progressions.get(pillar, progressions["emotional"])
    bar_dur = note_step * 4.0

    synth_sr = 22050
    total_samples = int(duration_sec * synth_sr)
    fade_samples = int(0.8 * synth_sr)
    rng = random.Random(17)

    raw_wav = output_path.with_name(f"_raw_{output_path.stem}.wav")
    frames = bytearray()
    two_pi = 2.0 * math.pi
    bell_weight = 0.08 if pillar in {"nostalgia", "travel"} else 0.03
    pulse_freq = 1.42 if pillar in {"motivational", "travel"} else 0.30

    for i in range(total_samples):
        t = i / synth_sr
        bar_idx = int(t / bar_dur) % len(bars)
        bar_t = t % bar_dur
        note_idx = int(bar_t / note_step) % 4

        bass_hz, arp = bars[bar_idx]
        bass_env = 0.75 + 0.25 * math.sin(two_pi * pulse_freq * t)
        bass = (
            math.sin(two_pi * bass_hz * t) * 0.26
            + math.sin(two_pi * (bass_hz * 2.0) * t) * 0.10
        ) * bass_env

        arp_val = 0.0
        for prev in range(note_idx + 1):
            dt = bar_t - (prev * note_step)
            if dt >= 0.0:
                freq = arp[prev]
                attack = min(1.0, dt / 0.018)
                decay = math.exp(-1.9 * dt)
                tone = (
                    math.sin(two_pi * freq * t)
                    + 0.22 * math.sin(two_pi * (freq * 2.0) * t) * math.exp(-3.2 * dt)
                    + bell_weight * math.sin(two_pi * (freq * 3.0) * t) * math.exp(-4.5 * dt)
                )
                arp_val += tone * attack * decay * 0.20

        rain = rng.uniform(-rain_lvl, rain_lvl) if rain_lvl > 0 else 0.0
        env = 1.0
        if i < fade_samples:
            env = i / fade_samples
        elif i > total_samples - fade_samples:
            env = max(0.0, (total_samples - i) / fade_samples)

        sample = max(-0.92, min(0.92, (bass + arp_val + rain) * env))
        pcm = int(sample * 32767)
        frames.extend(struct.pack("<hh", pcm, pcm))

    with wave.open(str(raw_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(synth_sr)
        wf.writeframes(bytes(frames))

    try:
        ffmpeg_exe = resolve_ffmpeg_exe()
        proc = subprocess.run(
            [
                ffmpeg_exe,
                "-y",
                "-i",
                str(raw_wav),
                "-af",
                "highpass=f=45,lowpass=f=4500,aecho=0.8:0.85:65|135:0.35|0.20,alimiter=limit=0.92",
                "-ar",
                str(sample_rate),
                "-ac",
                "2",
                str(output_path),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode == 0 and output_path.exists():
            raw_wav.unlink(missing_ok=True)
            return output_path
    except Exception as exc:
        logger.debug("FFmpeg reverb pass skipped (%s); using raw synth WAV.", exc)

    raw_wav.replace(output_path)
    return output_path


def _find_local_tracks(settings: Settings, pillar: Pillar) -> list[Path]:
    music_root = settings.assets_dir / "music"
    pillar_dir = music_root / pillar
    candidates: list[Path] = []
    if pillar_dir.exists():
        candidates.extend(
            p for p in pillar_dir.iterdir() if p.is_file() and p.suffix.lower() in SUPPORTED_LOCAL_EXTS
        )
    if not candidates and music_root.exists():
        candidates.extend(
            p for p in music_root.iterdir() if p.is_file() and p.suffix.lower() in SUPPORTED_LOCAL_EXTS
        )
    return sorted(candidates)


def _download_ig_audio(url: str, out_path: Path) -> Path | None:
    """Download an Instagram /ig_audio preview stream for multimodal verification and rendering."""
    try:
        with httpx.Client(timeout=25.0, follow_redirects=True) as client:
            resp = client.get(url)
            if resp.status_code == 200 and len(resp.content) > 10_000:
                out_path.parent.mkdir(parents=True, exist_ok=True)
                out_path.write_bytes(resp.content)
                return out_path
    except Exception as exc:
        logger.debug("IG audio download failed (%s): %s", out_path.name, exc)
    return None


def _format_song_taste_context(
    song_taste_profile: dict[str, list[str]] | None,
    top_performing_songs: list[dict] | None,
) -> str:
    """Format owner's song taste memory + top-performing Reel songs compactly for Gemini prompts."""
    parts: list[str] = []
    taste = song_taste_profile or {}
    if taste.get("liked"):
        parts.append("OWNER'S LIKED SONGS (prioritize similar voice, vibe & artists):\n" + "\n".join(f"- {x}" for x in taste["liked"]))
    if taste.get("disliked"):
        parts.append("OWNER SKIPPED — AVOID SIMILAR TRACKS:\n" + "\n".join(f"- {x}" for x in taste["disliked"]))
    if top_performing_songs:
        perf_lines = [
            f"- [{s.get('pillar')}] {s.get('audio_title')} (views={s.get('views', 0)}, likes={s.get('likes', 0)}, shares={s.get('shares', 0)}, saved={s.get('saved', 0)})"
            for s in top_performing_songs[:4]
        ]
        parts.append("TOP-PERFORMING SONGS ON THIS PAGE (proven high reach/engagement):\n" + "\n".join(perf_lines))
    return ("\n" + "\n".join(parts) + "\n") if parts else ""


def _discover_trending_vocal_queries(
    settings: Settings,
    *,
    pillar: Pillar,
    language: Language,
    quote_text: str,
    exclude_queries: list[str] | None = None,
    song_taste_profile: dict[str, list[str]] | None = None,
    top_performing_songs: list[dict] | None = None,
) -> list[str]:
    """Ask Gemini + Google Search for 5 viral Instagram Reels songs formatted as 'Song Artist' or 'Song slowed'."""
    if not settings.has_gemini:
        return []
    lang_note = (
        "Hindi, Punjabi, OR English slowed+reverb / soulful viral vocal"
        if language == "hi"
        else "English indie / acoustic / soulful viral vocal"
    )
    avoid_clause = (
        f"\nDO NOT repeat any of these already-tried queries: {', '.join(exclude_queries[:12])}."
        if exclude_queries
        else ""
    )
    taste_block = _format_song_taste_context(song_taste_profile, top_performing_songs)
    prompt = (
        f"Search Google for TOP 5 currently viral/trending Instagram Reels {lang_note} songs whose LYRIC MEANING or deep emotional atmosphere "
        f"fits this '{pillar}' quote: \"{quote_text}\".\n"
        f"{taste_block}"
        f"REFERENCE RECOGNIZABLE VIRAL SOUNDS (pick genuinely fitting songs in this caliber — never obscure covers):\n"
        f"- Emotional/Heartbreak/Betrayal: I Met Her Again, Alfaaz, Jo Tum Mere Ho, Husn Anuv Jain, Raanjhanaa slowed, Arijit Singh slowed, Tom Odell Another Love, Night We Met, Cigarettes After Sex\n"
        f"- Love/Warmth/Nostalgia: Atif Aslam slowed, Jo Tum Mere Ho, Night We Met, Karan Aujla slowed, Cigarettes After Sex\n"
        f"- Motivation/Attitude/Travel: Shubh slowed, Karan Aujla slowed, Diljit slowed, Night We Met\n"
        f"STRICT SUBJECT-MATCHING RULES:\n"
        f"- If quote is about mother/parents/home ('maa', 'papa', 'ghar') -> pick ONLY family/home/warm nostalgia songs. NEVER breakup songs!\n"
        f"- If quote is about betrayal/fake people/two-faced loyalty -> pick betrayal/lonely-strength/regret songs.\n"
        f"- If quote is about old friends/school/memories -> pick friendship/memory songs.\n"
        f"- Format EACH result strictly as 2 to 4 searchable words: 'Song Artist' or 'Artist slowed' or 'Song slowed' "
        f"(never 1 generic word like 'afsos' or 'sad' which returns junk uploads!).{avoid_clause}\n"
        f"Return ONLY the 5 queries, comma-separated."
    )
    try:
        client = genai.Client(api_key=settings.gemini_api_key)
        res = client.models.generate_content(
            model=settings.gemini_utility_model,
            contents=prompt,
            config=types.GenerateContentConfig(
                tools=[types.Tool(google_search=types.GoogleSearch())],
                temperature=0.45,
            ),
        )
        raw = (res.text or "").strip()
        seen_lower = {q.strip().lower() for q in (exclude_queries or []) if q.strip()}
        queries: list[str] = []
        for part in re.split(r"[,\n;|]+", raw):
            clean = re.sub(r"^\d+[\).\s-]+", "", part.strip())
            clean = re.sub(r"[^a-zA-Z0-9\s]", "", clean).strip()
            words = clean.split()
            if 1 <= len(words) <= 5 and 3 <= len(clean) <= 38:
                lower = clean.lower()
                if (
                    lower not in {"music", "instrumental", "hindi song", "trending song", "sad song", "love song"}
                    and lower not in seen_lower
                ):
                    seen_lower.add(lower)
                    queries.append(clean)
            if len(queries) >= 5:
                break
        logger.info("Discovered trending vocal queries (%s/%s): %s", language, pillar, queries)
        return queries
    except Exception as exc:
        logger.debug("Trending vocal query discovery skipped: %s", exc)
        return []


def _gemini_rank_audio_tracks(
    settings: Settings,
    tracks: list[AudioTrack],
    *,
    quote_text: str,
    pillar: Pillar,
    mood_hint: str,
    language: Language,
    music_query_override: str = "",
    song_taste_profile: dict[str, list[str]] | None = None,
    top_performing_songs: list[dict] | None = None,
) -> list[AudioTrack]:
    """Ask Gemini to rank Instagram tracks strictly favoring clean studio / slowed+reverb songs."""
    if not (settings.has_gemini and tracks):
        return tracks
    shortlist = tracks[:25]
    catalog_lines = [
        f"[{idx}] type={t.mood_tags} | title={t.title!r} | artist={t.artist!r} | dur={round(t.duration_ms / 1000.0, 1)}s | has_stream={bool(t.download_url)}"
        for idx, t in enumerate(shortlist)
    ]
    requested_line = (
        f"\nUser specifically requested song/vibe/artist: {music_query_override!r} — PRIORITIZE exact matches for this request!"
        if music_query_override.strip()
        else ""
    )
    taste_block = _format_song_taste_context(song_taste_profile, top_performing_songs)
    prompt = f"""
Pick the TOP 8 Instagram Reels audio tracks that are CLEAN STUDIO SONGS or VIRAL SLOWED+REVERB EDITS fitting this quote Reel.
Pillar: {pillar} ({PILLAR_CONFIG[pillar]['description']})
Language: {language}
Desired mood: {mood_hint or PILLAR_CONFIG[pillar]['audio_mood']}{requested_line}
Quote on screen: "{quote_text}"
{taste_block}
Candidate Instagram /ig_audio tracks:
{chr(10).join(catalog_lines)}

Strict selection rules:
- STRONGLY PREFER recognizable studio / slowed+reverb Hindi, Punjabi, or English edits matching the quote's mood & subject (and owner's liked style / top-performing songs above when fitting).
- PREFER 10s–45s viral slowed Reel cuts (they usually start directly on the best chorus line).
- CRITICAL SUBJECT MATCH: Unless user specifically requested a song title above, do NOT pick romantic/breakup tracks if the quote is about mother/family/maa, betrayal by fake people, friendship, travel, or self-growth.
- REJECT anything marked remix, DNB, EDM, mashup, amateur cover ("My Version", guitar/piano cover), instrumental loop, or spoken monologue, plus any style consistently skipped by the owner.
- Prefer tracks with `has_stream=True` and duration >= 8s.
Return ONLY comma-separated track indices in best-first order (e.g. `4, 1, 7, 2, 0, 5, 3, 6`).
"""
    try:
        genai_client = genai.Client(api_key=settings.gemini_api_key)
        res = genai_client.models.generate_content(
            model=settings.gemini_utility_model,
            contents=prompt,
            config=types.GenerateContentConfig(temperature=0.2),
        )
        nums = [int(m) for m in re.findall(r"\b\d+\b", res.text or "")]
        picked: list[AudioTrack] = []
        seen_idx: set[int] = set()
        for idx in nums:
            if 0 <= idx < len(shortlist) and idx not in seen_idx:
                picked.append(shortlist[idx])
                seen_idx.add(idx)
        for idx, tr in enumerate(tracks):
            if idx >= len(shortlist) or idx not in seen_idx:
                picked.append(tr)
        return picked
    except Exception as exc:
        logger.debug("Gemini audio track ranking skipped: %s", exc)
        return tracks


def _gemini_analyze_song_segment(
    settings: Settings,
    track: AudioTrack,
    pillar: Pillar,
    local_audio_path: Path,
    *,
    quote_text: str = "",
    music_query_override: str = "",
    target_duration_sec: float = 7.0,
) -> AudioLyricAnalysis | None:
    """Listen to the full downloaded track via Gemini, verify studio quality, and locate the best chorus timestamp."""
    if not (settings.has_gemini and local_audio_path.exists()):
        return None
    try:
        clip_bytes = local_audio_path.read_bytes()[:3_500_000]
        if not clip_bytes:
            return None

        dur_sec = max(round(track.duration_ms / 1000.0, 1), target_duration_sec + 1.0)
        max_start = round(max(0.0, dur_sec - (target_duration_sec + 0.5)), 1)
        mime_type = "audio/wav" if local_audio_path.suffix.lower() == ".wav" else "audio/mp4"

        genai_client = genai.Client(api_key=settings.gemini_api_key)
        pillar_desc = PILLAR_CONFIG[pillar]["description"]
        quote_clause = f'Quote on screen: "{quote_text}".' if quote_text else ""
        req_clause = f' User explicitly asked for song/artist: "{music_query_override}".' if music_query_override.strip() else ""

        prompt = f"""
Listen carefully to the ENTIRE uploaded audio file ("{track.title}" by {track.artist}, total duration ~{dur_sec}s).
We are placing a {target_duration_sec:.1f}-second slice of this track behind an Instagram quote Reel ({pillar}: {pillar_desc}).
{quote_clause}{req_clause}

Evaluate strictly:
1. quote_subject: Briefly state who/what the quote on screen is actually about (e.g. 'missing mother/home', 'betrayal by fake loved ones', 'romantic heartbreak', 'deep love', 'childhood friendship').
2. song_lyric_subject: Briefly state what the sung lyrics or vocal melody in this clip are actually about.
3. subject_match: Set True ONLY if `song_lyric_subject` genuinely fits `quote_subject` (or universal atmospheric emotional mood with zero contradiction). Set False if they clash.
4. has_singing_vocals: True ONLY if a singer or melodic vocal/humming is singing (or iconic emotional humming like 'I met her again' when user explicitly requested that track). False if purely empty beat/piano with zero melody.
5. is_spoken_monologue: True if it is spoken shayari recitation, podcast talking, vlog narration, comedy dialogue, or ad speech without singing.
6. is_studio_or_clean_slowed_edit: True ONLY if the audio sounds like a clean commercial release or clean viral slowed+reverb edit (good studio mix, smooth reverb, no heavy phone-mic echo, no clipping distortion).
7. is_amateur_cover_or_remix: True if it sounds like an amateur bathroom/bedroom karaoke cover, off-key singing, or a fast club/EDM/DNB/DJ bass-boosted remix.
8. audio_quality_score (1.0 to 10.0): Rate mix clarity, studio polish, and emotional Instagram Reel suitability. Amateur covers or harsh remixes MUST score <= 4.0.
9. mood_fit_score (1.0 to 10.0): Strictly score BOTH musical vibe AND `subject_match`. If `subject_match` is False and user didn't explicitly request this song, score MUST be <= 4.0.
10. best_start_sec: Pick the exact timestamp in seconds (between 0.0 and {max_start}) where the MOST ICONIC, EMOTIONAL, MEMORABLE LINE / CHORUS / HOOK DROP starts (skip long dead intros/silence!). Prefer clean vocal starts; if the iconic line already starts at 0.0s, pick 0.0.
11. lyric_snippet: Write down the 1-2 lines of sung lyrics heard starting right at best_start_sec (in Romanized Hinglish or English, or brief melodic motif description if wordless vocalizing).
12. approved: Set True ONLY IF `has_singing_vocals` is True, `is_spoken_monologue` is False, `is_amateur_cover_or_remix` is False, `is_studio_or_clean_slowed_edit` is True, `subject_match` is True, `audio_quality_score >= 7.5`, and `mood_fit_score >= 7.5`.
"""
        res = genai_client.models.generate_content(
            model=settings.gemini_utility_model,
            contents=[
                types.Part.from_bytes(data=clip_bytes, mime_type=mime_type),
                prompt,
            ],
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=AudioLyricAnalysis,
                temperature=0.15,
            ),
        )
        analysis = AudioLyricAnalysis.model_validate_json(res.text)
        logger.info(
            "Gemini lyric check '%s' (%.1fs): vocals=%s mono=%s match=%s qual=%.1f remix=%s score=%.1f start=%.1fs approved=%s | lyrics=%r",
            track.title,
            dur_sec,
            analysis.has_singing_vocals,
            analysis.is_spoken_monologue,
            analysis.subject_match,
            analysis.audio_quality_score,
            analysis.is_amateur_cover_or_remix,
            analysis.mood_fit_score,
            analysis.best_start_sec,
            analysis.approved,
            analysis.lyric_snippet[:70],
        )
        return analysis
    except Exception as exc:
        logger.debug("Gemini multimodal lyric check failed for %s: %s", track.audio_id, exc)
        return None


def _collect_ig_candidates(
    settings: Settings,
    db: Database,
    pillar: Pillar,
    *,
    quote_text: str,
    language: Language,
    mood_hint: str,
    music_search_query: str,
    music_query_override: str = "",
    exclude_audio_ids: set[str] | None = None,
    exclude_queries: list[str] | None = None,
    out_queries: list[str] | None = None,
    song_taste_profile: dict[str, list[str]] | None = None,
    top_performing_songs: list[dict] | None = None,
) -> list[AudioTrack]:
    searches: list[tuple[str, str]] = []
    override_clean = music_query_override.strip()
    if override_clean:
        searches.append(("original_sound", override_clean))
        if "slowed" not in override_clean.lower():
            searches.append(("original_sound", f"{override_clean} slowed"))
    else:
        trend_queries = _discover_trending_vocal_queries(
            settings,
            pillar=pillar,
            language=language,
            quote_text=quote_text,
            exclude_queries=exclude_queries,
            song_taste_profile=song_taste_profile,
            top_performing_songs=top_performing_songs,
        )
        fav_queries = list((song_taste_profile or {}).get("favorite_queries", []))[:2]
        seen_q: set[str] = {q.strip().lower() for q in (exclude_queries or []) if q.strip()}
        for raw_q in [
            *trend_queries,
            *fav_queries,
            *PILLAR_IG_AUDIO_QUERIES.get(pillar, ["Arijit Singh slowed", "Atif Aslam slowed"]),
            music_search_query.strip(),
            mood_hint.strip(),
        ]:
            clean = raw_q.strip()
            if clean and clean.lower() not in seen_q:
                seen_q.add(clean.lower())
                searches.append(("original_sound", clean))
            if len(searches) >= 6:
                break

    if out_queries is not None:
        out_queries.extend(q for _atype, q in searches)

    by_id: dict[str, AudioTrack] = {}
    ig_client = InstagramClient(settings, db=db)
    try:
        for audio_type, q in searches:
            try:
                fetched = ig_client.fetch_trending_audio(audio_type=audio_type, search_query=q)
                if fetched:
                    db.upsert_audio_tracks(fetched)
                for tr in fetched:
                    if tr.duration_ms < 8000:
                        continue
                    if exclude_audio_ids and tr.audio_id in exclude_audio_ids:
                        continue
                    existing = by_id.get(tr.audio_id)
                    if existing is None or (tr.download_url and not existing.download_url):
                        by_id[tr.audio_id] = tr
            except Exception as exc:
                logger.warning("IG audio query (%s, %r) failed: %s", audio_type, q, exc)

        dl_count = sum(1 for t in by_id.values() if t.download_url)
        if override_clean and dl_count == 0:
            for q in PILLAR_IG_AUDIO_QUERIES.get(pillar, ["Arijit Singh slowed"])[:2]:
                try:
                    fetched = ig_client.fetch_trending_audio(audio_type="original_sound", search_query=q)
                    if fetched:
                        db.upsert_audio_tracks(fetched)
                    for tr in fetched:
                        if tr.duration_ms >= 8000 and tr.audio_id not in by_id:
                            if not (exclude_audio_ids and tr.audio_id in exclude_audio_ids):
                                by_id[tr.audio_id] = tr
                except Exception as exc:
                    logger.warning("Override fallback IG audio query %r failed: %s", q, exc)

        dl_count = sum(1 for t in by_id.values() if t.download_url)
        if dl_count < 3:
            supp_q = override_clean or PILLAR_IG_AUDIO_QUERIES.get(pillar, ["Atif Aslam slowed"])[0]
            try:
                fetched = ig_client.fetch_trending_audio(audio_type="music", search_query=supp_q)
                if fetched:
                    db.upsert_audio_tracks(fetched)
                for tr in fetched:
                    if tr.duration_ms >= 8000 and tr.audio_id not in by_id:
                        if not (exclude_audio_ids and tr.audio_id in exclude_audio_ids):
                            by_id[tr.audio_id] = tr
            except Exception as exc:
                logger.warning("Supplementary IG music query %r failed: %s", supp_q, exc)
    finally:
        ig_client.close()

    recent_ids = db.get_recent_audio_ids(limit=12)
    tracks = list(by_id.values())
    fresh_downloadable = [t for t in tracks if t.audio_id not in recent_ids and t.download_url]
    if not override_clean and len(fresh_downloadable) >= 3:
        tracks = [t for t in tracks if t.audio_id not in recent_ids]

    clean_tracks = [t for t in tracks if not _is_junk_ig_audio_title(t.title, t.artist)]
    if sum(1 for t in clean_tracks if t.download_url) >= 2:
        tracks = clean_tracks

    tracks.sort(key=lambda t: (1 if t.download_url else 0), reverse=True)
    return tracks


def select_audio_candidates(
    settings: Settings,
    db: Database,
    pillar: Pillar,
    *,
    quote_text: str = "",
    mood_hint: str = "",
    music_search_query: str = "",
    music_query_override: str = "",
    language: Language = "en",
    trend_brief: TrendBrief | None = None,
    temp_dir: Path | None = None,
    mock: bool = False,
    max_results: int = 3,
    exclude_audio_ids: set[str] | None = None,
    exclude_queries: list[str] | None = None,
    out_queries: list[str] | None = None,
    target_duration_sec: float = 7.0,
) -> list[tuple[AudioTrack, AudioLyricAnalysis]]:
    """Return top `max_results` downloaded & Gemini-verified IG audio tracks with start timestamps."""
    del trend_brief
    work_dir = temp_dir or (settings.output_dir / "_tmp_audio")
    work_dir.mkdir(parents=True, exist_ok=True)

    if not (
        not mock
        and settings.enable_native_ig_audio
        and settings.has_meta
        and settings.meta_auth_mode == "facebook_login"
    ):
        return []

    song_taste_profile = db.get_song_taste_profile(pillar=pillar, liked_limit=8, disliked_limit=5)
    top_performing_songs = db.get_top_performing_songs(min_reach=50, limit=5)

    ig_candidates = _collect_ig_candidates(
        settings,
        db,
        pillar,
        quote_text=quote_text,
        language=language,
        mood_hint=mood_hint,
        music_search_query=music_search_query,
        music_query_override=music_query_override,
        exclude_audio_ids=exclude_audio_ids,
        exclude_queries=exclude_queries,
        out_queries=out_queries,
        song_taste_profile=song_taste_profile,
        top_performing_songs=top_performing_songs,
    )
    if not ig_candidates:
        return []

    ranked = _gemini_rank_audio_tracks(
        settings,
        ig_candidates,
        quote_text=quote_text,
        pillar=pillar,
        mood_hint=mood_hint,
        language=language,
        music_query_override=music_query_override,
        song_taste_profile=song_taste_profile,
        top_performing_songs=top_performing_songs,
    )
    ranked.sort(key=lambda t: 1 if t.download_url else 0, reverse=True)

    evaluated: list[tuple[AudioTrack, AudioLyricAnalysis]] = []
    strong_approved = 0
    has_override = bool(music_query_override.strip())

    for track in ranked[:8]:
        if not track.download_url:
            continue
        dl_path = work_dir / f"ig_audio_{track.audio_id}.mp4"
        local_audio = _download_ig_audio(track.download_url, dl_path)
        if not local_audio:
            continue
        analysis = _gemini_analyze_song_segment(
            settings,
            track,
            pillar,
            local_audio,
            quote_text=quote_text,
            music_query_override=music_query_override,
            target_duration_sec=target_duration_sec,
        )
        if analysis is None:
            analysis = AudioLyricAnalysis(
                has_singing_vocals=True,
                is_spoken_monologue=False,
                is_studio_or_clean_slowed_edit=True,
                is_amateur_cover_or_remix=False,
                audio_quality_score=7.0,
                mood_fit_score=7.0,
                best_start_sec=0.0,
                lyric_snippet="",
                approved=False,
            )
        dur_sec = max(track.duration_ms / 1000.0, target_duration_sec)
        clamped_start = round(max(0.0, min(analysis.best_start_sec, max(0.0, dur_sec - target_duration_sec))), 2)
        track.local_path = str(local_audio)
        track.start_sec = clamped_start
        track.lyric_snippet = analysis.lyric_snippet.strip()
        evaluated.append((track, analysis))

        if (
            analysis.approved
            and analysis.subject_match
            and not analysis.is_amateur_cover_or_remix
            and ((analysis.mood_fit_score + analysis.audio_quality_score) / 2.0) >= 8.2
        ):
            strong_approved += 1
            if strong_approved >= max_results:
                break

    if not evaluated:
        fallback_track = ranked[0]
        if fallback_track.download_url and not fallback_track.local_path:
            dl = _download_ig_audio(fallback_track.download_url, work_dir / f"ig_audio_{fallback_track.audio_id}.mp4")
            if dl:
                fallback_track.local_path = str(dl)
        if not fallback_track.local_path:
            synth_preview = work_dir / f"ambient_{pillar}_v2.wav"
            generate_ambient_wav(synth_preview, pillar=pillar, duration_sec=14.0)
            fallback_track.local_path = str(synth_preview)
        evaluated.append(
            (
                fallback_track,
                AudioLyricAnalysis(
                    has_singing_vocals=True,
                    is_spoken_monologue=False,
                    mood_fit_score=6.5,
                    audio_quality_score=6.5,
                    approved=False,
                ),
            )
        )
        return evaluated[:max_results]

    def _sort_key(pair: tuple[AudioTrack, AudioLyricAnalysis]) -> tuple:
        tr, an = pair
        avg_score = (an.mood_fit_score + an.audio_quality_score) / 2.0
        native_bonus = 0.35 if tr.start_sec <= 2.5 else 0.0
        if has_override:
            return (
                1 if (not an.is_spoken_monologue and not an.is_amateur_cover_or_remix) else 0,
                1 if tr.start_sec <= 2.5 else 0,
                round(avg_score, 3),
            )
        return (
            1 if (an.approved and an.subject_match and not an.is_amateur_cover_or_remix) else 0,
            1 if (an.subject_match and an.has_singing_vocals and not an.is_spoken_monologue and not an.is_amateur_cover_or_remix) else 0,
            round(avg_score + native_bonus, 3),
        )

    evaluated.sort(key=_sort_key, reverse=True)
    return evaluated[:max_results]


def select_audio_track(
    settings: Settings,
    db: Database,
    pillar: Pillar,
    *,
    quote_text: str = "",
    mood_hint: str = "",
    music_search_query: str = "",
    music_query_override: str = "",
    language: Language = "en",
    trend_brief: TrendBrief | None = None,
    temp_dir: Path | None = None,
    mock: bool = False,
) -> AudioTrack:
    """Choose a vocal-lyric IG song and locate its best sung chorus start timestamp."""
    work_dir = temp_dir or (settings.output_dir / "_tmp_audio")
    work_dir.mkdir(parents=True, exist_ok=True)

    # 1. Native Meta /ig_audio path prioritizing studio & clean slowed+reverb songs
    candidates = select_audio_candidates(
        settings,
        db,
        pillar,
        quote_text=quote_text,
        mood_hint=mood_hint,
        music_search_query=music_search_query,
        music_query_override=music_query_override,
        language=language,
        trend_brief=trend_brief,
        temp_dir=work_dir,
        mock=mock,
        max_results=1,
    )
    if candidates:
        chosen_track, chosen_analysis = candidates[0]
        logger.info(
            "Selected IG track (score=%.1f, qual=%.1f): %s (id=%s, start=%.1fs, lyrics=%r)",
            chosen_analysis.mood_fit_score,
            chosen_analysis.audio_quality_score,
            chosen_track.title,
            chosen_track.audio_id,
            chosen_track.start_sec,
            chosen_track.lyric_snippet,
        )
        return chosen_track

    # 2. Local curated royalty-free folder fallback (supports custom vocal MP3s with Gemini chorus detection)
    local_files = _find_local_tracks(settings, pillar)
    if local_files:
        chosen = random.choice(local_files)
        local_track = AudioTrack(
            audio_id=f"local:{chosen.stem}",
            source="local",
            title=chosen.stem.replace("_", " ").title(),
            artist="Custom Audio Library",
            duration_ms=30000,
            mood_tags=[pillar],
            local_path=str(chosen),
        )
        if not mock and settings.has_gemini:
            analysis = _gemini_analyze_song_segment(
                settings,
                local_track,
                pillar,
                chosen,
                quote_text=quote_text,
            )
            if analysis and analysis.best_start_sec > 0:
                local_track.start_sec = round(analysis.best_start_sec, 2)
                local_track.lyric_snippet = analysis.lyric_snippet.strip()
        return local_track

    # 3. Built-in mood-matched felt-piano + pad soundtrack (mock/offline fallback)
    synth_path = work_dir / f"ambient_{pillar}_v2.wav"
    generate_ambient_wav(synth_path, pillar=pillar, duration_sec=14.0)
    titles = {
        "heartbreak": "Midnight Piano & Rain (Heartbreak)",
        "emotional": "Soft Felt Piano Progression (Emotional)",
        "motivational": "Deep Cinematic Pulse Piano (Motivational)",
        "nostalgia": "Golden Hour Music-Box Piano (Nostalgia)",
        "travel": "Open Road Horizon Piano (Travel)",
        "love": "Velvet Twilight Acoustic Piano (Love)",
    }
    return AudioTrack(
        audio_id=f"synth:{pillar}:v2",
        source="synthetic",
        title=titles.get(pillar, f"Ambient {pillar.title()} Piano"),
        artist="Built-in Cinematic Synth",
        duration_ms=14000,
        mood_tags=[pillar, "piano", "ambient"],
        local_path=str(synth_path),
    )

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
    "love": ["punjabi slowed", "hindi love song", "billie eilish slowed", "cigarettes after sex"],
    "travel": ["ilahi", "safarnama", "night changes slowed", "slowed reverb"],
    "heartbreak": ["lofi hindi song", "punjabi slowed", "slowed reverb", "cigarettes after sex"],
    "betrayal": ["afsos", "another love slowed", "lofi hindi song", "punjabi slowed"],
    "emotional": ["lofi hindi song", "slowed reverb", "billie eilish slowed", "night changes slowed"],
    "nostalgia": ["safarnama", "night changes slowed", "lofi hindi song", "slowed reverb"],
    "motivational": ["slowed reverb", "punjabi slowed", "ilahi", "hindi love song"],
}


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


def _discover_trending_vocal_queries(
    settings: Settings,
    *,
    pillar: Pillar,
    language: Language,
    quote_text: str,
) -> list[str]:
    """Ask Gemini + Google Search for 3 subject-matched trending vocal Reel songs (Hindi/Punjabi/English)."""
    if not settings.has_gemini:
        return []
    lang_note = (
        "Hindi, Punjabi, OR English slowed+reverb / soulful viral vocal"
        if language == "hi"
        else "English indie / acoustic / soulful vocal"
    )
    prompt = (
        f"Search Google for 3 currently trending Instagram Reels {lang_note} song titles whose ACTUAL LYRIC MEANING "
        f"matches the exact subject of this '{pillar}' quote: \"{quote_text}\".\n"
        f"STRICT SUBJECT-MATCHING RULES:\n"
        f"- If the quote is about mother/parents/home ('maa', 'papa', 'ghar', homesickness) -> pick ONLY family/home songs (e.g. 'luka chuppi, meri maa, aaoge jab tum'). NEVER romantic/breakup songs!\n"
        f"- If the quote is about betrayal/fake people/two-faced loyalty ('apna maana', 'dhokha', 'matlabi', 'badal gaye') -> pick ONLY betrayal/realization/lonely-strength songs (e.g. 'afsos, bewafa, another love, let her go'). NEVER romantic love songs!\n"
        f"- If the quote is about old friends/school/memories ('dost', 'yaar', 'bachpan') -> pick ONLY friendship/memory songs (e.g. 'woh din, tera yaar, night changes, safarnama'). NEVER heartbreak songs!\n"
        f"- If the quote is about self-respect/comeback/peace -> pick calm confidence songs (e.g. 'at peace, unstoppable, ilahi').\n"
        f"- If the quote is about romantic love -> soulful love songs ('gehra hua, apna bana le, softly, birds of a feather').\n"
        f"- If the quote is about romantic heartbreak -> breakup/missing-you songs ('raanjhanaa, lo maan liya, husn, paaro, apocalypse').\n"
        f"Pick whichever language (Hindi, Punjabi, or English) fits the EXACT subject most deeply. "
        f"Return ONLY 3 short searchable song titles (1 to 2 words each), comma-separated."
    )
    try:
        client = genai.Client(api_key=settings.gemini_api_key)
        res = client.models.generate_content(
            model=settings.gemini_utility_model,
            contents=prompt,
            config=types.GenerateContentConfig(
                tools=[types.Tool(google_search=types.GoogleSearch())],
                temperature=0.35,
            ),
        )
        raw = (res.text or "").strip()
        queries: list[str] = []
        for part in re.split(r"[,\n;|]+", raw):
            clean = re.sub(r"[^a-zA-Z0-9\s]", "", part).strip()
            words = clean.split()
            if 1 <= len(words) <= 3 and 3 <= len(clean) <= 24:
                lower = clean.lower()
                if lower not in {"music", "instrumental", "hindi song", "trending song"} and lower not in [q.lower() for q in queries]:
                    queries.append(clean)
            if len(queries) >= 3:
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
) -> list[AudioTrack]:
    """Ask Gemini to rank Instagram tracks strictly favoring real vocal lyric songs."""
    if not (settings.has_gemini and tracks):
        return tracks
    shortlist = tracks[:25]
    catalog_lines = [
        f"[{idx}] type={t.mood_tags} | title={t.title!r} | artist={t.artist!r} | dur={round(t.duration_ms / 1000.0, 1)}s | has_stream={bool(t.download_url)}"
        for idx, t in enumerate(shortlist)
    ]
    requested_line = (
        f"\nUser specifically requested vibe/artist: {music_query_override!r}"
        if music_query_override.strip()
        else ""
    )
    prompt = f"""
Pick the TOP 7 Instagram Reels audio tracks that contain REAL SINGING VOCALS & LYRICS fitting this quote Reel.
Pillar: {pillar} ({PILLAR_CONFIG[pillar]['description']})
Language: {language}
Desired mood: {mood_hint or PILLAR_CONFIG[pillar]['audio_mood']}{requested_line}
Quote on screen: "{quote_text}"

Candidate Instagram /ig_audio tracks:
{chr(10).join(catalog_lines)}

Strict selection rules:
- STRONGLY PREFER recognizable Hindi/Punjabi/English singing-vocal tracks whose SUBJECT matches the exact quote above.
- CRITICAL SUBJECT MATCH: Do NOT pick romantic/breakup tracks (like Channa Mereya, Channa Ve, Ishq, Mohabbat) if the quote is about mother/family/maa, betrayal by fake people, friendship, travel, or self-growth.
- REJECT anything marked "(Instrumental)", beat-only loops, or spoken minivlogs/podcasts/recipes.
- Prefer tracks with `has_stream=True` and duration >= 12s.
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
) -> AudioLyricAnalysis | None:
    """Listen to the full downloaded track via Gemini and locate the best vocal lyric chorus."""
    if not (settings.has_gemini and local_audio_path.exists()):
        return None
    try:
        clip_bytes = local_audio_path.read_bytes()[:3_500_000]
        if not clip_bytes:
            return None

        dur_sec = max(round(track.duration_ms / 1000.0, 1), 12.0)
        max_start = round(max(0.0, dur_sec - 9.0), 1)
        mime_type = "audio/wav" if local_audio_path.suffix.lower() == ".wav" else "audio/mp4"

        genai_client = genai.Client(api_key=settings.gemini_api_key)
        pillar_desc = PILLAR_CONFIG[pillar]["description"]
        quote_clause = f'Quote on screen: "{quote_text}".' if quote_text else ""
        req_clause = f' User asked for vibe/artist: "{music_query_override}".' if music_query_override.strip() else ""

        prompt = f"""
Listen carefully to the ENTIRE uploaded audio file ("{track.title}" by {track.artist}, total duration ~{dur_sec}s).
We are placing a 6.8-second slice of this track behind an Instagram quote Reel ({pillar}: {pillar_desc}).
{quote_clause}{req_clause}

Evaluate strictly:
1. quote_subject: Briefly state who/what the quote on screen is actually about (e.g. 'missing mother/home', 'betrayal by fake loved ones', 'romantic heartbreak', 'deep love', 'childhood friendship').
2. song_lyric_subject: Briefly state what the sung lyrics in this audio clip are actually about (e.g. 'romantic breakup', 'family love', 'friendship memories', 'betrayal pain').
3. subject_match: Set True ONLY if `song_lyric_subject` genuinely fits `quote_subject` (or universal mood with zero contradiction). Set False if they clash (e.g., romantic love/breakup song on a maa/home/motivation/friendship quote, or sweet love song on a betrayal quote).
4. has_singing_vocals: True ONLY if a singer is actively singing melodic song lyrics. False if it is purely instrumental music with no singing.
5. is_spoken_monologue: True if it is spoken shayari recitation, podcast talking, vlog narration, comedy dialogue, or ad speech without singing.
6. mood_fit_score (1.0 to 10.0): Strictly score BOTH musical vibe AND `subject_match`. If `subject_match` is False, score MUST be <= 4.0.
7. best_start_sec: Pick the exact timestamp in seconds (between 0.0 and {max_start}) where the MOST ICONIC, EMOTIONAL, MEMORABLE SUNG LYRIC LINE / CHORUS starts (skip long instrumental intros and silence!). CRITICAL: If total duration > 25s, actively scan past 0.0s to find the exact peak chorus / emotional vocal drop (do NOT lazily return 0.0 unless the iconic chorus literally begins at 0.0s).
8. lyric_snippet: Write down the 1-2 lines of sung lyrics heard starting right at best_start_sec (in Romanized Hinglish or English).
9. approved: Set True ONLY IF `has_singing_vocals` is True, `is_spoken_monologue` is False, `subject_match` is True, there is no jarring comedy/noise, and `mood_fit_score >= 7.5`.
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
            "Gemini lyric check '%s' (%.1fs): vocals=%s mono=%s match=%s (%s vs %s) score=%.1f start=%.1fs approved=%s | lyrics=%r",
            track.title,
            dur_sec,
            analysis.has_singing_vocals,
            analysis.is_spoken_monologue,
            analysis.subject_match,
            analysis.quote_subject[:28],
            analysis.song_lyric_subject[:28],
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
) -> list[AudioTrack]:
    searches: list[tuple[str, str]] = []
    override_clean = music_query_override.strip()
    if override_clean:
        searches.append(("original_sound", override_clean))
        for q in PILLAR_IG_AUDIO_QUERIES.get(pillar, ["punjabi slowed", "hindi love song"])[:2]:
            if q.lower() != override_clean.lower():
                searches.append(("original_sound", q))
    else:
        trend_queries = _discover_trending_vocal_queries(
            settings,
            pillar=pillar,
            language=language,
            quote_text=quote_text,
        )
        seen_q: set[str] = set()
        for raw_q in [
            *trend_queries,
            *PILLAR_IG_AUDIO_QUERIES.get(pillar, ["punjabi slowed", "hindi love song"]),
            music_search_query.strip(),
            mood_hint.strip(),
        ]:
            clean = raw_q.strip()
            if clean and clean.lower() not in seen_q:
                seen_q.add(clean.lower())
                searches.append(("original_sound", clean))
            if len(searches) >= 5:
                break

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
                    existing = by_id.get(tr.audio_id)
                    if existing is None or (tr.download_url and not existing.download_url):
                        by_id[tr.audio_id] = tr
            except Exception as exc:
                logger.warning("IG audio query (%s, %r) failed: %s", audio_type, q, exc)

        dl_count = sum(1 for t in by_id.values() if t.download_url)
        if dl_count < 3:
            supp_q = override_clean or PILLAR_IG_AUDIO_QUERIES.get(pillar, ["punjabi love"])[0]
            try:
                fetched = ig_client.fetch_trending_audio(audio_type="music", search_query=supp_q)
                if fetched:
                    db.upsert_audio_tracks(fetched)
                for tr in fetched:
                    if tr.duration_ms >= 8000 and tr.audio_id not in by_id:
                        by_id[tr.audio_id] = tr
            except Exception as exc:
                logger.warning("Supplementary IG music query %r failed: %s", supp_q, exc)
    finally:
        ig_client.close()

    recent_ids = db.get_recent_audio_ids(limit=12)
    tracks = list(by_id.values())
    fresh_downloadable = [t for t in tracks if t.audio_id not in recent_ids and t.download_url]
    if len(fresh_downloadable) >= 3:
        tracks = [t for t in tracks if t.audio_id not in recent_ids]
    tracks.sort(key=lambda t: (1 if t.download_url else 0), reverse=True)
    return tracks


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
    del trend_brief
    work_dir = temp_dir or (settings.output_dir / "_tmp_audio")
    work_dir.mkdir(parents=True, exist_ok=True)

    # 1. Native Meta /ig_audio path prioritizing vocal original_sound viral clips
    if (
        not mock
        and settings.enable_native_ig_audio
        and settings.has_meta
        and settings.meta_auth_mode == "facebook_login"
    ):
        ig_candidates = _collect_ig_candidates(
            settings,
            db,
            pillar,
            quote_text=quote_text,
            language=language,
            mood_hint=mood_hint,
            music_search_query=music_search_query,
            music_query_override=music_query_override,
        )
        if ig_candidates:
            ranked = _gemini_rank_audio_tracks(
                settings,
                ig_candidates,
                quote_text=quote_text,
                pillar=pillar,
                mood_hint=mood_hint,
                language=language,
                music_query_override=music_query_override,
            )
            ranked.sort(key=lambda t: 1 if t.download_url else 0, reverse=True)

            best_candidate: tuple[AudioTrack, AudioLyricAnalysis] | None = None
            best_vocal_fallback: tuple[AudioTrack, AudioLyricAnalysis] | None = None
            last_resort_vocal: tuple[AudioTrack, AudioLyricAnalysis] | None = None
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
                )
                if analysis is None:
                    continue
                if analysis.has_singing_vocals and not analysis.is_spoken_monologue:
                    dur_sec = max(track.duration_ms / 1000.0, 7.0)
                    clamped_start = round(max(0.0, min(analysis.best_start_sec, max(0.0, dur_sec - 7.0))), 2)
                    track.local_path = str(local_audio)
                    track.start_sec = clamped_start
                    track.lyric_snippet = analysis.lyric_snippet.strip()
                    if last_resort_vocal is None or analysis.mood_fit_score > last_resort_vocal[1].mood_fit_score:
                        last_resort_vocal = (track, analysis)
                    if analysis.subject_match and analysis.mood_fit_score >= 6.0:
                        if best_vocal_fallback is None or analysis.mood_fit_score > best_vocal_fallback[1].mood_fit_score:
                            best_vocal_fallback = (track, analysis)
                    if analysis.approved and analysis.subject_match:
                        if best_candidate is None or analysis.mood_fit_score > best_candidate[1].mood_fit_score:
                            best_candidate = (track, analysis)
                        if analysis.mood_fit_score >= 8.5:
                            logger.info(
                                "Selected vocal IG track: %s (id=%s, start=%.1fs, lyrics=%r)",
                                track.title,
                                track.audio_id,
                                track.start_sec,
                                track.lyric_snippet,
                            )
                            return track

            if best_candidate is not None:
                chosen_track, chosen_analysis = best_candidate
                logger.info(
                    "Selected best vocal IG track (score=%.1f): %s (id=%s, start=%.1fs, lyrics=%r)",
                    chosen_analysis.mood_fit_score,
                    chosen_track.title,
                    chosen_track.audio_id,
                    chosen_track.start_sec,
                    chosen_track.lyric_snippet,
                )
                return chosen_track

            if best_vocal_fallback is not None:
                chosen_track, chosen_analysis = best_vocal_fallback
                logger.info(
                    "Selected subject-matched vocal fallback IG track (score=%.1f): %s (id=%s, start=%.1fs, lyrics=%r)",
                    chosen_analysis.mood_fit_score,
                    chosen_track.title,
                    chosen_track.audio_id,
                    chosen_track.start_sec,
                    chosen_track.lyric_snippet,
                )
                return chosen_track

            if last_resort_vocal is not None:
                chosen_track, chosen_analysis = last_resort_vocal
                logger.info(
                    "Selected last-resort vocal IG track (score=%.1f): %s (id=%s, start=%.1fs, lyrics=%r)",
                    chosen_analysis.mood_fit_score,
                    chosen_track.title,
                    chosen_track.audio_id,
                    chosen_track.start_sec,
                    chosen_track.lyric_snippet,
                )
                return chosen_track

            # Last resort if Gemini couldn't verify vocals (e.g. offline/no stream): return top downloadable IG track
            best_ig = ranked[0]
            if best_ig.download_url and not best_ig.local_path:
                dl_path = work_dir / f"ig_audio_{best_ig.audio_id}.mp4"
                dl = _download_ig_audio(best_ig.download_url, dl_path)
                if dl:
                    best_ig.local_path = str(dl)
            if not best_ig.local_path:
                synth_preview = work_dir / f"ambient_{pillar}_v2.wav"
                generate_ambient_wav(synth_preview, pillar=pillar, duration_sec=14.0)
                best_ig.local_path = str(synth_preview)
            logger.info(
                "Selected IG /ig_audio fallback track: %s (id=%s)",
                best_ig.title,
                best_ig.audio_id,
            )
            return best_ig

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

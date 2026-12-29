"""Audio selection: vocal-lyric Meta /ig_audio trending songs with Gemini chorus timestamping."""

from __future__ import annotations

import functools
import json
import logging
import math
import random
import re
import struct
import subprocess
import wave
from difflib import SequenceMatcher
from pathlib import Path
from typing import Literal, Sequence
from urllib.parse import urlparse

import httpx
from google import genai
from google.genai import types

from insta_agent.config import PILLAR_CONFIG, Settings, resolve_ffmpeg_exe
from insta_agent.db import Database
from insta_agent.instagram import InstagramClient
from insta_agent.models import AudioLyricAnalysis, AudioTrack, Language, LyricCue, Pillar, SungLyricsDraft, SyncedLyricsPlan, TrendBrief, WordTiming

logger = logging.getLogger(__name__)

SUPPORTED_LOCAL_EXTS = {".mp3", ".wav", ".m4a", ".aac"}

PILLAR_IG_AUDIO_QUERIES: dict[Pillar, list[str]] = {
    "love": [
        "Jo Tum Mere Ho",
        "Sahiba Aditya",
        "Finding Her Kushagra",
        "Jhol Maanu",
        "Paro Aditya",
        "Baarishein Anuv",
        "Iraaday slowed",
        "O Maahi slowed",
        "Ve Kamleya slowed",
        "Tera Fitoor slowed",
        "Mera Mann slowed",
        "Tum Se Hi",
    ],
    "travel": [
        "Khaabon Ke Parinday",
        "Ilahi Mohit",
        "Safarnama slowed",
        "Sooraj Dooba slowed",
        "Patakha Guddi slowed",
        "Phir Se Ud",
        "Alag Aasmaan",
        "Matargashti slowed",
        "Nadaan Parinde",
        "Sham Amit",
        "Hawaon Mein",
        "Musafir slowed",
    ],
    "heartbreak": [
        "Choo Lo slowed",
        "Aaoge Tum Kabhi",
        "Afsos Anuv",
        "Tu Hai Kahan",
        "Bikhra Rovalio",
        "Phir Le Aya",
        "Tune Jo Na",
        "Shikayat AUR",
        "Agar Tum Saath",
        "Channa Mereya slowed",
        "Tadap Tadap",
        "Bhula Dena slowed",
    ],
    "betrayal": [
        "Afsos Anuv",
        "Alfaaz slowed",
        "Thukra Ke Mera",
        "No Love Shubh",
        "Cheques Shubh",
        "Wishes Hasan",
        "Khamoshiyan slowed",
        "Bewafa slowed",
        "295 Sidhu",
        "Regret Sidhu",
        "Still Rollin",
        "Dhokha slowed",
    ],
    "emotional": [
        "Faasle Aditya",
        "Alag Aasmaan",
        "Kasoor Prateek",
        "Cold Mess Prateek",
        "Kahin Toh Hogi",
        "Khairiyat slowed",
        "Pehle Bhi Main",
        "Kun Faya Kun",
        "Zara Sa KK",
        "Abhi Mujh Mein",
        "Tujhe Bhula Diya",
        "Roke Na Ruke",
    ],
    "nostalgia": [
        "Kahin Toh Hogi",
        "Woh Din",
        "Yaaron KK",
        "Tera Yaar Hoon",
        "Kasoor Prateek",
        "In Dino slowed",
        "Purani Jeans",
        "Masakali slowed",
        "Atrangi Yaari",
        "Dil Chahta Hai",
        "Safarnama slowed",
        "Khaabon Ke Parinday",
    ],
    "motivational": [
        "Kar Har Maidaan",
        "Zinda Bhaag Milkha",
        "Winning Speech",
        "Elevated Shubh",
        "52 Bars Aujla",
        "King Shit Shubh",
        "Chak Lein De",
        "Lakshya slowed",
        "Aashayein slowed",
        "Ziddi Dil",
        "Brothers Anthem",
        "Sultan slowed",
    ],
    "relatable": [
        "Choo Lo slowed",
        "Alag Aasmaan",
        "Faasle Aditya",
        "Kasoor Prateek",
        "Khaabon Ke Parinday",
        "Aaoge Tum Kabhi",
        "Tu Hai Kahan",
        "Sahiba Aditya",
        "Finding Her Kushagra",
        "Jhol Maanu",
        "Ilahi Mohit",
        "Safarnama slowed",
    ],
    "sarcasm": [
        "No Love Shubh",
        "Cheques Shubh",
        "Softly Karan Aujla",
        "With You Dhillon",
        "Choo Lo slowed",
        "Afsos Anuv",
        "Wishes Hasan",
        "52 Bars Aujla",
        "Still Rollin",
        "Obsessed Riar",
        "9 45 Prabh",
        "King Shit Shubh",
    ],
    "peace": [
        "Alag Aasmaan",
        "Khaabon Ke Parinday",
        "Safarnama slowed",
        "Ilahi Mohit",
        "Kun Faya Kun",
        "Iktara slowed",
        "Maula Mere Maula",
        "Sham Amit",
        "Phir Se Ud",
        "Nadaan Parinde",
        "Kho Gaye Hum",
        "Kahin Toh Hogi",
    ],
    "lyrics": [
        "Zara Sa KK",
        "Tere Bina Rahman",
        "Tu Hi Haqeeqat",
        "Labon Ko KK",
        "Hawayein slowed",
        "Jo Tum Mere Ho",
        "Baarishein Anuv",
        "Choo Lo slowed",
        "Sahiba Aditya",
        "Aaj Din Chadheya",
        "Pehli Nazar Mein",
        "Khairiyat slowed",
    ],
}

PILLAR_IG_AUDIO_QUERIES_EN: dict[Pillar, list[str]] = {
    "love": ["Sunsetz Cigarettes", "Until I Found You", "Dandelions slowed", "Yellow Coldplay", "Sparks Coldplay", "Here With Me"],
    "peace": ["Sparks Coldplay", "Bloom Paper Kites", "Snowfall Oneheart", "Anchor Novo Amor", "Yellow Coldplay", "Sunsetz Cigarettes"],
    "travel": ["Riptide slowed", "Night We Met", "Midnight City", "Sweater Weather", "Anchor Novo Amor", "Safe And Sound"],
    "relatable": ["Sweater Weather", "Night Changes slowed", "Night We Met", "Apocalypse Cigarettes", "Here With Me", "Scott Street"],
    "sarcasm": ["505 Arctic Monkeys", "Dark Red Steve Lacy", "Daddy Issues slowed", "Do I Wanna Know", "Sweater Weather"],
    "nostalgia": ["Night Changes slowed", "Night We Met", "Sparks Coldplay", "Sweater Weather", "Scott Street"],
    "motivational": ["Unstoppable Sia slowed", "Hall of Fame slowed", "Believer slowed", "Daylight David Kushner", "Another Love slowed"],
    "emotional": ["Another Love slowed", "Here With Me", "Scott Street", "Je te laisserai", "Sparks Coldplay"],
    "heartbreak": ["Another Love slowed", "Heather Conan Gray", "Past Lives sapientdream", "Glimpse of Us Joji", "Apocalypse Cigarettes"],
    "betrayal": ["Another Love slowed", "505 Arctic Monkeys", "Daddy Issues slowed", "Do I Wanna Know", "Daylight David Kushner"],
    "lyrics": ["Sparks Coldplay", "Yellow Coldplay", "Night We Met", "Sunsetz Cigarettes", "Here With Me", "Glimpse of Us Joji", "Dandelions slowed", "Another Love slowed"],
}

_JUNK_IG_AUDIO_RE = re.compile(
    r"\b(remix|dnb|edm|dj|mashup|techno|trap|phonk|bass\s*boosted|8d|ringtone|status|"
    r"sped\s*up|nightcore|whatsapp|hip\s*hop|lofi\s*\+?\s*hip|unreleased|beats|vikonthebeat|"
    r"dialogue|podcast|vlog|recipe|tutorial|parody|comedy|funny|karaoke|instrumental|"
    r"type\s*beat|my\s*version|acoustic\s*cover|guitar\s*cover|piano\s*cover|violin\s*cover|"
    r"flute\s*cover|unplugged\s*cover|solo\s*cover|cover\s*by|"
    r"guitar\s*version|piano\s*version|violin\s*version|flute\s*version|acoustic\s*version)\b",
    re.IGNORECASE,
)

_KNOWN_ARTIST_PHRASES: tuple[str, ...] = (
    "arijit singh",
    "arijitsingh",
    "atif aslam",
    "anuv jain",
    "lord huron",
    "prateek kuhad",
    "aditya rikhari",
    "the local train",
    "local train",
    "tom odell",
    "cigarettes after sex",
    "karan aujla",
    "diljit dosanjh",
    "fahad alfaaz",
    "hasan raheem",
    "sidhu moose wala",
    "abdul hannan",
    "ap dhillon",
    "conan gray",
    "imran khan",
    "rekha bhardwaj",
    "shubh",
    "maanu",
    "kushagra",
    "rovalio",
    "oneheart",
    "sapientdream",
    "diljit",
    "aur",
    "kk",
    "bikosmanna",
    "fleabag",
)

_KNOWN_ARTIST_TOKENS: set[str] = {
    tok for phrase in _KNOWN_ARTIST_PHRASES for tok in phrase.split()
}

_SONG_MODIFIER_WORDS: set[str] = {
    "the",
    "a",
    "slowed",
    "reverb",
    "lofi",
    "edit",
    "edits",
    "audio",
    "song",
    "songs",
    "sound",
    "original",
    "official",
    "lyrics",
    "lyric",
    "status",
    "version",
    "mix",
    "remix",
    "encore",
    "unreleased",
    "reprise",
    "acoustic",
    "x",
    "feat",
    "ft",
    "by",
    "vikonthebeat",
}


def extract_song_family_key(title: str, artist: str = "") -> str:
    """Normalize track title into a canonical song-family key (e.g. all Kabira uploads -> 'kabira')."""
    raw = str(title or "")
    # Remove bracketed tags like (Encore), (Slowed+Reverb), [slowed], {lofi}
    raw = re.sub(r"[\(\[\{][^\)\]\}]*[\)\]\}]", " ", raw)
    raw = re.sub(r"\blo[\s\-]*fi\b", " ", raw, flags=re.IGNORECASE)
    # Normalize dotted/spaced separators between song & artist into pipe
    raw = re.sub(r"\s+[\.\-~\|\•/]+\s+", " | ", raw)
    raw = re.sub(r"[~\|\•/]+", " | ", raw)
    raw = re.sub(r"[^a-zA-Z0-9\s\|]", " ", raw.lower())

    artist_tokens = {
        tok
        for tok in re.sub(r"[^a-z0-9\s]", " ", str(artist or "").lower()).split()
        if len(tok) >= 2
    }

    best_segment_words: list[str] = []
    for seg in raw.split("|"):
        seg_clean = " ".join(seg.split())
        if not seg_clean or seg_clean in _KNOWN_ARTIST_PHRASES:
            continue
        words = seg_clean.split()
        # Drop pure artist segments or modifier words; preserve artist tokens only if nothing else exists
        filtered = [
            w for w in words
            if w not in _SONG_MODIFIER_WORDS
            and w not in artist_tokens
            and w not in _KNOWN_ARTIST_TOKENS
        ]
        if filtered:
            best_segment_words = filtered
            break

    if not best_segment_words:
        all_words = re.sub(r"[^a-z0-9\s]", " ", raw.replace("|", " ")).split()
        best_segment_words = [
            w for w in all_words
            if w not in _SONG_MODIFIER_WORDS and w not in artist_tokens
        ]
    return " ".join(best_segment_words[:3])


def _matches_song_family(song_key: str, blocked_keys: set[str]) -> bool:
    """Return True if `song_key` belongs to the same song family as any key in `blocked_keys`."""
    if not song_key or not blocked_keys:
        return False
    if song_key in blocked_keys:
        return True
    first_tok = song_key.split()[0]
    for blocked in blocked_keys:
        if not blocked:
            continue
        if len(blocked) >= 4 and len(song_key) >= 4:
            if song_key.startswith(blocked + " ") or blocked.startswith(song_key + " "):
                return True
        b_first = blocked.split()[0]
        if len(first_tok) >= 5 and len(b_first) >= 5 and (first_tok.startswith(b_first) or b_first.startswith(first_tok)):
            if len(song_key.split()) == 1 or len(blocked.split()) == 1:
                return True
        if len(song_key) >= 7 and len(blocked) >= 7 and SequenceMatcher(None, song_key, blocked).ratio() >= 0.86:
            return True
    return False


def _is_junk_ig_audio_title(title: str, artist: str = "") -> bool:
    """Return True if track title/artist looks like a remix, mashup, amateur cover, or non-song noise."""
    combined = f"{title} {artist}".strip()
    if _JUNK_IG_AUDIO_RE.search(combined):
        return True
    # Collapse emojis/symbols so two-song mashups like "Channa mereya 💔 X maine roya 💔" get caught cleanly
    ascii_title = " ".join(re.sub(r"[^a-zA-Z0-9\s]", " ", str(title or "")).split())
    if re.search(
        r"\bx\s+(?!slowed\b|reverb\b|lofi\b|lo\s*fi\b|edit\b|chill\b|ambient\b)[a-z]{3,}",
        ascii_title,
        re.IGNORECASE,
    ):
        return True
    return False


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
        "relatable": (
            [
                (87.31, [174.61, 220.00, 261.63, 329.63]),
                (98.00, [196.00, 246.94, 293.66, 392.00]),
                (82.41, [164.81, 246.94, 293.66, 392.00]),
                (110.00, [220.00, 261.63, 329.63, 440.00]),
            ],
            0.80,
            0.006,
        ),
        "sarcasm": (
            [
                (110.00, [220.00, 261.63, 329.63, 392.00]),
                (98.00, [196.00, 233.08, 293.66, 349.23]),
                (87.31, [174.61, 220.00, 261.63, 329.63]),
                (82.41, [164.81, 207.65, 246.94, 329.63]),
            ],
            0.70,
            0.003,
        ),
        "peace": (
            [
                (98.00, [196.00, 246.94, 293.66, 392.00]),
                (130.81, [196.00, 261.63, 329.63, 440.00]),
                (87.31, [174.61, 220.00, 261.63, 349.23]),
                (98.00, [196.00, 246.94, 293.66, 392.00]),
            ],
            0.88,
            0.002,
        ),
        "lyrics": (
            [
                (82.41, [164.81, 246.94, 293.66, 392.00]),
                (110.00, [220.00, 261.63, 329.63, 440.00]),
                (98.00, [196.00, 246.94, 293.66, 392.00]),
                (73.42, [146.83, 220.00, 293.66, 369.99]),
            ],
            0.82,
            0.004,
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


_BROWSER_HEADERS: dict[str, str] = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json",
}

_SAFE_AUDIO_FALLBACK_SUFFIXES: tuple[str, ...] = (
    ".apple.com",
    ".mzstatic.com",
    ".dzcdn.net",
    ".deezer.com",
    ".cdninstagram.com",
    ".fbcdn.net",
)


def _is_safe_audio_fallback_url(url: str) -> bool:
    """Allow only HTTPS audio preview URLs from known Apple/Deezer/Meta media CDNs."""
    raw = str(url or "").strip()
    if not raw:
        return False
    try:
        parsed = urlparse(raw)
    except Exception:
        return False
    if parsed.scheme.lower() != "https":
        return False
    host = (parsed.hostname or "").lower().strip(".")
    if not host:
        return False
    return any(
        host == suffix.lstrip(".") or host.endswith(suffix)
        for suffix in _SAFE_AUDIO_FALLBACK_SUFFIXES
    )


def _download_ig_audio(url: str, out_path: Path) -> Path | None:
    """Download an audio preview stream (IG /ig_audio, iTunes, or Deezer) for verification and rendering."""
    try:
        with httpx.Client(timeout=25.0, follow_redirects=True, headers={"User-Agent": _BROWSER_HEADERS["User-Agent"]}) as client:
            resp = client.get(url)
            if resp.status_code == 200 and len(resp.content) > 10_000:
                out_path.parent.mkdir(parents=True, exist_ok=True)
                out_path.write_bytes(resp.content)
                return out_path
    except Exception as exc:
        logger.debug("Audio preview download failed (%s): %s", out_path.name, exc)
    return None


def safe_audio_file_stem(audio_id: str) -> str:
    """Return a filesystem-safe stem for `audio_id` (Windows forbids ':' in filenames)."""
    return re.sub(r"[^a-zA-Z0-9_-]", "_", str(audio_id or "track")).strip("_") or "track"


_CATALOG_QUERY_MODIFIER_RE = re.compile(
    r"\b(slowed|reverb|lofi|lo[\s\-]*fi|edit|edits|audio|status|version|ringtone|reprise)\b",
    re.IGNORECASE,
)


def _clean_catalog_query(query: str) -> str:
    """Strip viral-edit tags (slowed/reverb/lofi) before querying studio music catalogs."""
    raw = str(query or "").strip()
    if not raw:
        return ""
    cleaned = _CATALOG_QUERY_MODIFIER_RE.sub(" ", raw)
    cleaned = re.sub(r"[^a-zA-Z0-9\s'&-]", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned or raw


def _audio_ext_for_track(track: AudioTrack) -> str:
    """Choose the local container extension matching `track.source` / `track.download_url`."""
    dl = (track.download_url or "").lower()
    if track.source == "deezer" or ".mp3" in dl:
        return ".mp3"
    if track.source == "itunes" or ".m4a" in dl:
        return ".m4a"
    return ".mp4"


def search_itunes_audio(
    query: str,
    *,
    country: str = "IN",
    limit: int = 8,
) -> list[AudioTrack]:
    """Search Apple Music / iTunes Search API (free, no key) for 30s studio AAC previews."""
    clean_q = _clean_catalog_query(query)
    if not clean_q:
        return []
    try:
        with httpx.Client(timeout=10.0, follow_redirects=True, headers=_BROWSER_HEADERS) as client:
            resp = client.get(
                "https://itunes.apple.com/search",
                params={
                    "term": clean_q,
                    "media": "music",
                    "entity": "song",
                    "country": (country or "IN").strip().upper(),
                    "limit": max(1, min(25, int(limit))),
                },
            )
            if resp.status_code != 200:
                return []
            items = resp.json().get("results") or []
    except Exception as exc:
        logger.debug("iTunes search failed for %r: %s", clean_q, exc)
        return []

    tracks: list[AudioTrack] = []
    seen_ids: set[str] = set()
    for item in items:
        track_id = str(item.get("trackId") or "").strip()
        preview_url = str(item.get("previewUrl") or "").strip()
        if not track_id or not preview_url:
            continue
        aid = f"itunes_{track_id}"
        if aid in seen_ids:
            continue
        seen_ids.add(aid)
        tracks.append(
            AudioTrack(
                audio_id=aid,
                source="itunes",
                title=str(item.get("trackName") or "Untitled Track").strip(),
                artist=str(item.get("artistName") or "Unknown").strip(),
                duration_ms=30000,
                mood_tags=[query, "itunes_studio"],
                download_url=preview_url,
                preview_link=str(item.get("trackViewUrl") or "").strip() or None,
            )
        )
    return tracks


def fetch_itunes_track_by_id(track_id: str, *, country: str = "IN") -> AudioTrack | None:
    """Look up a single iTunes track by ID to get a fresh 30s preview URL."""
    numeric_id = re.sub(r"\D", "", str(track_id or "").strip())
    if not numeric_id:
        return None
    primary_country = (country or "IN").strip().upper()
    storefronts = list(dict.fromkeys([primary_country, "US", ""]))
    items: list[dict] = []
    try:
        with httpx.Client(timeout=10.0, follow_redirects=True, headers=_BROWSER_HEADERS) as client:
            for sf in storefronts:
                params: dict[str, str] = {"id": numeric_id}
                if sf:
                    params["country"] = sf
                resp = client.get("https://itunes.apple.com/lookup", params=params)
                if resp.status_code != 200:
                    continue
                found_items = resp.json().get("results") or []
                if any(str(it.get("previewUrl") or "").strip() for it in found_items):
                    items = found_items
                    break
    except Exception as exc:
        logger.debug("iTunes lookup failed for %s: %s", numeric_id, exc)
        return None

    for item in items:
        preview_url = str(item.get("previewUrl") or "").strip()
        if not preview_url:
            continue
        return AudioTrack(
            audio_id=f"itunes_{numeric_id}",
            source="itunes",
            title=str(item.get("trackName") or f"Apple Music {numeric_id}").strip(),
            artist=str(item.get("artistName") or "Unknown").strip(),
            duration_ms=30000,
            mood_tags=["custom_pick", "itunes_studio"],
            download_url=preview_url,
            preview_link=str(item.get("trackViewUrl") or "").strip() or None,
        )
    return None


def search_deezer_audio(query: str, *, limit: int = 8) -> list[AudioTrack]:
    """Search Deezer public API (free, no key) for 30s studio MP3 previews."""
    clean_q = _clean_catalog_query(query)
    if not clean_q:
        return []
    try:
        with httpx.Client(timeout=10.0, follow_redirects=True) as client:
            resp = client.get(
                "https://api.deezer.com/search",
                params={"q": clean_q, "limit": max(1, min(25, int(limit)))},
            )
            if resp.status_code != 200:
                return []
            items = resp.json().get("data") or []
    except Exception as exc:
        logger.debug("Deezer search failed for %r: %s", clean_q, exc)
        return []

    tracks: list[AudioTrack] = []
    seen_ids: set[str] = set()
    for item in items:
        item_id = str(item.get("id") or "").strip()
        preview_url = str(item.get("preview") or "").strip()
        if not item_id or not preview_url:
            continue
        aid = f"deezer_{item_id}"
        if aid in seen_ids:
            continue
        seen_ids.add(aid)
        artist_obj = item.get("artist") or {}
        artist_name = str(artist_obj.get("name") or "Unknown").strip() if isinstance(artist_obj, dict) else "Unknown"
        tracks.append(
            AudioTrack(
                audio_id=aid,
                source="deezer",
                title=str(item.get("title") or "Untitled Track").strip(),
                artist=artist_name,
                duration_ms=30000,
                mood_tags=[query, "deezer_studio"],
                download_url=preview_url,
                preview_link=str(item.get("link") or "").strip() or None,
            )
        )
    return tracks


def fetch_deezer_track_by_id(track_id: str) -> AudioTrack | None:
    """Look up a single Deezer track by ID to get a fresh 30s preview URL."""
    numeric_id = re.sub(r"\D", "", str(track_id or "").strip())
    if not numeric_id:
        return None
    try:
        with httpx.Client(timeout=10.0, follow_redirects=True) as client:
            resp = client.get(f"https://api.deezer.com/track/{numeric_id}")
            if resp.status_code != 200:
                return None
            item = resp.json()
    except Exception as exc:
        logger.debug("Deezer lookup failed for %s: %s", numeric_id, exc)
        return None

    preview_url = str(item.get("preview") or "").strip()
    if not preview_url:
        return None
    artist_obj = item.get("artist") or {}
    artist_name = str(artist_obj.get("name") or "Unknown").strip() if isinstance(artist_obj, dict) else "Unknown"
    return AudioTrack(
        audio_id=f"deezer_{numeric_id}",
        source="deezer",
        title=str(item.get("title") or f"Deezer {numeric_id}").strip(),
        artist=artist_name,
        duration_ms=30000,
        mood_tags=["custom_pick", "deezer_studio"],
        download_url=preview_url,
        preview_link=str(item.get("link") or "").strip() or None,
    )


def _format_song_taste_context(
    song_taste_profile: dict[str, list[str]] | None,
    top_performing_songs: list[dict] | None,
    music_learning_ctx: dict[str, object] | None = None,
) -> str:
    """Format owner's song taste memory + top-performing Reel songs + learned rules compactly for Gemini prompts."""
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
    if music_learning_ctx:
        from insta_agent.music_feedback import format_music_learning_prompt_block

        learned_block = format_music_learning_prompt_block(music_learning_ctx).strip()
        if learned_block:
            parts.append(learned_block)
    return ("\n" + "\n".join(parts) + "\n") if parts else ""


def _discover_trending_vocal_queries(
    settings: Settings,
    *,
    pillar: Pillar,
    language: Language,
    quote_text: str,
    exclude_queries: list[str] | None = None,
    exclude_song_keys: set[str] | None = None,
    song_taste_profile: dict[str, list[str]] | None = None,
    top_performing_songs: list[dict] | None = None,
    music_learning_ctx: dict[str, object] | None = None,
    song_mood_pillar: Pillar | None = None,
    desired_count: int = 5,
) -> list[str]:
    """Ask Gemini + Google Search for top viral Instagram Reels songs formatted as 'Song Artist' or 'Song slowed'."""
    if not settings.has_gemini:
        return []
    effective_pillar: Pillar = song_mood_pillar or pillar
    req_count = max(5, min(10, int(desired_count)))
    lang_note = (
        "Hindi, Urdu, Punjabi, or Indian Indie (Anuv Jain, Aditya Rikhari, The Local Train, Prateek Kuhad, Arijit Singh, KK, Mohit Chauhan, Atif Aslam, AUR, Maanu, Kushagra, Abdul Hannan)"
        if language == "hi"
        else "English indie / pop / acoustic slowed+reverb viral vocal (Coldplay, Cigarettes After Sex, Lord Huron, Tom Odell, Novo Amor, Stephen Sanchez, d4vd, Vance Joy)"
    )
    avoid_parts = [*(exclude_queries or [])[:8], *sorted(exclude_song_keys or ())[:8]]
    avoid_clause = (
        f"\nDO NOT suggest any of these already-shown/recent songs or variants: {', '.join(avoid_parts)}."
        if avoid_parts
        else ""
    )
    taste_block = _format_song_taste_context(song_taste_profile, top_performing_songs, music_learning_ctx)
    extra_pillar_guidance = (
        (
            f"- Since this is a `lyrics` Reel with mood `{effective_pillar}` ({PILLAR_CONFIG[effective_pillar]['description']}), "
            f"pick ICONIC lyric-heavy songs fitting `{effective_pillar}` whose sung chorus lines are universally loved and crystal clear to transcribe!\n"
        )
        if pillar == "lyrics"
        else (
            "- Since pillar is `peace`, pick warm, serene, uplifting calm-mind songs — NO sad breakup songs!\n"
            if effective_pillar == "peace"
            else ""
        )
    )
    subject_line = (
        f"matches the '{effective_pillar}' lyrics mood ({PILLAR_CONFIG[effective_pillar]['description']}): \"{quote_text}\"."
        if pillar == "lyrics"
        else f"fits this '{effective_pillar}' quote: \"{quote_text}\"."
    )
    prompt = (
        f"Search Google for TOP {req_count} currently viral/trending Instagram Reels {lang_note} songs whose LYRIC MEANING or deep emotional atmosphere "
        f"{subject_line}\n"
        f"{taste_block}"
        f"STRICT VARIETY & QUALITY RULES:\n"
        f"{extra_pillar_guidance}"
        f"- Return {req_count} COMPLETELY DIFFERENT SONG TITLES from at least 4 DIFFERENT ARTISTS (never 2 versions of the same song!).\n"
        f"- {'STRICTLY HINDI / URDU / PUNJABI / INDIAN INDIE SONGS ONLY — ZERO English or Western songs (NO Coldplay, NO Cigarettes After Sex, NO Paper Kites, NO Tom Odell, NO Lord Huron)!' if language == 'hi' else 'Keep ALL picks STRICTLY in ENGLISH (indie acoustic / dreamy pop / slowed+reverb vocals) — ZERO Hindi or Punjabi songs!'}\n"
        f"- If quote is about mother/parents/home ('maa', 'papa', 'ghar') -> pick ONLY family/home/warm nostalgia songs. NEVER breakup songs!\n"
        f"- If quote is about betrayal/fake people/two-faced loyalty -> pick betrayal/lonely-strength/regret songs.\n"
        f"- If quote is about old friends/school/memories -> pick friendship/memory songs.\n"
        f"- If quote is about life exhaustion, wanting peace, solo escape, missing carefree youth, or relatable burnout -> pick soulful indie/acoustic/peaceful slowed songs — avoid loud party tracks or overplayed clichés.{avoid_clause}\n"
        f"- Format EACH result strictly as 2 to 3 short searchable words ONLY: 'Song Artist' or 'Song slowed' "
        f"(e.g. 'Ilahi Mohit', 'Alag Aasmaan', 'Safarnama slowed' — NEVER include movie names or 4+ words!).\n"
        f"Return ONLY the {req_count} queries, comma-separated."
    )
    try:
        client = genai.Client(api_key=settings.gemini_api_key)
        res = client.models.generate_content(
            model=settings.gemini_utility_model,
            contents=prompt,
            config=types.GenerateContentConfig(
                tools=[types.Tool(google_search=types.GoogleSearch())],
                temperature=0.55,
            ),
        )
        raw = (res.text or "").strip()
        seen_lower = {q.strip().lower() for q in (exclude_queries or []) if q.strip()}
        blocked_keys = set(exclude_song_keys or ())
        seen_new_keys: set[str] = set()
        queries: list[str] = []
        for part in re.split(r"[,\n;|]+", raw):
            clean = re.sub(r"^\d+[\).\s-]+", "", part.strip())
            clean = re.sub(r"[^a-zA-Z0-9\s]", "", clean).strip()
            words = clean.split()
            if len(words) > 3:
                clean = " ".join(words[:3])
                words = clean.split()
            if 1 <= len(words) <= 4 and 3 <= len(clean) <= 38:
                lower = clean.lower()
                q_key = extract_song_family_key(clean)
                if (
                    lower not in {"music", "instrumental", "hindi song", "trending song", "sad song", "love song"}
                    and lower not in seen_lower
                    and not _matches_song_family(q_key, blocked_keys)
                    and not _matches_song_family(q_key, seen_new_keys)
                ):
                    seen_lower.add(lower)
                    if q_key:
                        seen_new_keys.add(q_key)
                    queries.append(clean)
            if len(queries) >= req_count:
                break
        logger.info("Discovered trending vocal queries (%s/%s): %s", language, effective_pillar, queries)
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
    music_learning_ctx: dict[str, object] | None = None,
    song_mood_pillar: Pillar | None = None,
    top_k: int = 8,
) -> list[AudioTrack]:
    """Ask Gemini to rank Instagram tracks strictly favoring clean studio / slowed+reverb songs."""
    if not (settings.has_gemini and tracks):
        return tracks
    effective_pillar: Pillar = song_mood_pillar or pillar
    k_limit = max(6, min(16, int(top_k)))
    shortlist = tracks[:25]
    catalog_lines = [
        f"[{idx}] source={t.source} | type={t.mood_tags} | title={t.title!r} | artist={t.artist!r} | dur={round(t.duration_ms / 1000.0, 1)}s | has_stream={bool(t.download_url)}"
        for idx, t in enumerate(shortlist)
    ]
    requested_line = (
        f"\nUser specifically requested song/vibe/artist: {music_query_override!r} — PRIORITIZE exact matches for this request!"
        if music_query_override.strip()
        else ""
    )
    taste_block = _format_song_taste_context(song_taste_profile, top_performing_songs, music_learning_ctx)
    prompt = f"""
Pick the TOP {k_limit} audio tracks (from Instagram `/ig_audio`, Apple Music / iTunes studio previews, and Deezer studio previews) that are CLEAN STUDIO SONGS or VIRAL SLOWED+REVERB EDITS fitting this Reel.
Pillar: {effective_pillar} ({PILLAR_CONFIG[effective_pillar]['description']})
Language: {language}
Desired mood: {mood_hint or PILLAR_CONFIG[effective_pillar]['audio_mood']}{requested_line}
Context / Quote: "{quote_text}"
{taste_block}
Candidate tracks:
{chr(10).join(catalog_lines)}

Strict selection rules:
- {('IGNORE language restrictions because the user explicitly requested a song/artist above — STRICTLY prioritize tracks matching `' + music_query_override.strip() + '` in ANY language!') if music_query_override.strip() else ('STRONGLY PREFER ' + ('recognizable studio / slowed+reverb English Indie / Acoustic / Pop songs matching the mood — REJECT any Hindi or Punjabi songs!' if language == 'en' else 'recognizable studio / slowed+reverb HINDI, URDU, PUNJABI, or INDIAN INDIE songs (Anuv Jain, Aditya Rikhari, Prateek Kuhad, The Local Train, AUR, Arijit Singh, KK, Mohit Chauhan, Atif Aslam) — REJECT any English/Western tracks like Coldplay, Cigarettes After Sex, Paper Kites, Tom Odell, Lord Huron!'))}
- DIVERSITY REQUIREMENT: Unless user explicitly requested one specific song title above, EVERY track index you return MUST be a DIFFERENT SONG TITLE (never select two versions or uploads of the same song!).
- PREFER 10s–45s viral slowed Reel cuts (they usually start directly on the best chorus line).
- CRITICAL SUBJECT MATCH: Unless user specifically requested a song title above, match the mood of `{effective_pillar}` accurately (e.g. romantic for love, calm for peace, emotional/breakup for heartbreak).
- REJECT anything marked remix, mashup ("X another song"), hip-hop beat edit, sped up, DNB, EDM, amateur cover ("My Version", guitar/piano/violin cover), instrumental loop, or spoken monologue, plus any style consistently skipped by the owner.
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
        gemini_ordered: list[AudioTrack] = []
        seen_idx: set[int] = set()
        for idx in nums:
            if 0 <= idx < len(shortlist) and idx not in seen_idx:
                gemini_ordered.append(shortlist[idx])
                seen_idx.add(idx)
        for idx, tr in enumerate(tracks):
            if idx >= len(shortlist) or idx not in seen_idx:
                gemini_ordered.append(tr)
        if music_query_override.strip():
            return gemini_ordered
        # Enforce 1st-pass diversity: place 1 track per unique song family upfront, duplicates as backups
        unique_front: list[AudioTrack] = []
        dup_backups: list[AudioTrack] = []
        seen_families: set[str] = set()
        for tr in gemini_ordered:
            skey = extract_song_family_key(tr.title, tr.artist)
            if _matches_song_family(skey, seen_families):
                dup_backups.append(tr)
            else:
                if skey:
                    seen_families.add(skey)
                unique_front.append(tr)
        return [*unique_front, *dup_backups]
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
    song_mood_pillar: Pillar | None = None,
    language: Language = "hi",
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
        suf = local_audio_path.suffix.lower()
        mime_type = "audio/wav" if suf == ".wav" else ("audio/mpeg" if suf == ".mp3" else "audio/mp4")

        genai_client = genai.Client(api_key=settings.gemini_api_key)
        effective_pillar: Pillar = song_mood_pillar or pillar
        pillar_desc = PILLAR_CONFIG[effective_pillar]["description"]
        quote_clause = f'Quote on screen: "{quote_text}".' if quote_text else ""
        req_clause = f' User explicitly asked for song/artist: "{music_query_override}".' if music_query_override.strip() else ""
        language_rule_note = ""
        if not music_query_override.strip():
            if language == "hi":
                language_rule_note = (
                    "CRITICAL LANGUAGE RULE: The Reel language is HINDI. The vocals MUST be sung in Hindi, Urdu, or Punjabi! "
                    "If the singer is singing in English (Western/English lyrics), you MUST set `subject_match=False`, `approved=False`, and `mood_fit_score <= 2.5`."
                )
            else:
                language_rule_note = (
                    "CRITICAL LANGUAGE RULE: The Reel language is ENGLISH. The vocals MUST be sung in English! "
                    "If the singer is singing in Hindi, Urdu, or Punjabi, you MUST set `subject_match=False`, `approved=False`, and `mood_fit_score <= 2.5`."
                )
        lyrics_only_note = (
            "CRITICAL ANTI-HALLUCINATION RULE FOR LYRICS MODE: Listen carefully first to check whether an ACTUAL HUMAN VOICE IS SINGING WORDS! If this file is a piano/guitar/violin instrumental cover or ambient beat WITHOUT human singing, set `has_singing_vocals=False` and `approved=False` (write '(instrumental melody)' in `lyric_snippet` — NEVER hallucinate lyrics from the song title!). Prefer a section with clear sung words over wordless humming ('woah'/'ooh')."
            if pillar == "lyrics"
            else ""
        )

        prompt = f"""
Listen carefully to the ENTIRE uploaded audio file ("{track.title}" by {track.artist}, total duration ~{dur_sec}s).
We are placing a {target_duration_sec:.1f}-second slice of this track behind an Instagram quote Reel ({pillar}: {pillar_desc}).
{quote_clause}{req_clause}
{language_rule_note}
{lyrics_only_note}

Evaluate strictly:
1. quote_subject: Briefly state who/what the quote on screen is actually about (e.g. 'missing mother/home', 'betrayal by fake loved ones', 'romantic heartbreak', 'deep love', 'childhood friendship').
2. song_lyric_subject: Briefly state what the sung lyrics or vocal melody in this clip are actually about.
3. subject_match: Set True ONLY if `song_lyric_subject` genuinely fits `quote_subject` (or universal atmospheric emotional mood with zero contradiction). Set False if they clash.
4. has_singing_vocals: True ONLY if a singer or melodic vocal/humming is singing (or iconic emotional humming like 'I met her again' when user explicitly requested that track). False if purely empty beat/piano with zero melody.
5. is_spoken_monologue: True if it is spoken shayari recitation, podcast talking, vlog narration, comedy dialogue, or ad speech without singing.
6. is_studio_or_clean_slowed_edit: True ONLY if the audio sounds like a clean commercial release or clean viral slowed+reverb edit (good studio mix, smooth reverb, no heavy phone-mic echo, no clipping distortion).
7. is_amateur_cover_or_remix: True if it sounds like an amateur bathroom/bedroom karaoke cover, off-key singing, a two-song DJ mashup, hip-hop beat remix, or a fast club/EDM/DNB/bass-boosted edit.
8. audio_quality_score (1.0 to 10.0): Rate mix clarity, studio polish, and emotional Instagram Reel suitability. Amateur covers, two-song mashups, or harsh remixes MUST score <= 4.0.
9. mood_fit_score (1.0 to 10.0): Strictly score BOTH musical vibe AND `subject_match`. If `subject_match` is False and user didn't explicitly request this song, score MUST be <= 4.0.
10. best_start_sec: {'Pick the exact timestamp in seconds (between 0.0 and ' + str(max_start) + ') where REAL MEANINGFUL SUNG LYRICS WITH FULL WORDS start — NEVER pick a wordless vocalization/humming part like "woah woah" or "ooh"!' if pillar == 'lyrics' else 'Pick the exact timestamp in seconds (between 0.0 and ' + str(max_start) + ') where the MOST ICONIC, EMOTIONAL, MEMORABLE LINE / CHORUS / HOOK DROP starts (skip long dead intros/silence!). Prefer clean vocal starts; if the iconic line already starts at 0.0s, pick 0.0.'}
11. lyric_snippet: TRANSCRIBE ONLY the actual sung words you literally hear in the uploaded audio file starting right at best_start_sec (in Romanized Hinglish or English). NEVER copy, echo, or paraphrase the "Quote on screen" text into lyric_snippet! If only wordless humming/melody is heard, write "(melodic humming)".
12. approved: Set True ONLY IF `has_singing_vocals` is True, `is_spoken_monologue` is False, `is_amateur_cover_or_remix` is False, `is_studio_or_clean_slowed_edit` is True, `subject_match` is True, `audio_quality_score >= 7.5`, and `mood_fit_score >= 7.5`{' (AND starting right at meaningful sung words, NOT wordless "woah/ooh" humming!)' if pillar == 'lyrics' else ''}.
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
        if pillar == "lyrics":
            non_humming = re.sub(
                r"\b(woah+|whoa+|ooh+|oh+|aah+|ah+|la+|na+|hm+|melodic|humming)\b",
                "",
                re.sub(r"[^a-z\s]", " ", (analysis.lyric_snippet or "").lower()),
            ).strip()
            if len(non_humming) < 5:
                analysis.approved = False
                analysis.mood_fit_score = min(float(analysis.mood_fit_score), 4.5)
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
    exclude_song_keys: set[str] | None = None,
    out_queries: list[str] | None = None,
    song_taste_profile: dict[str, list[str]] | None = None,
    top_performing_songs: list[dict] | None = None,
    music_learning_ctx: dict[str, object] | None = None,
    song_mood_pillar: Pillar | None = None,
    min_queries: int = 6,
    min_downloadable: int = 3,
    recent_repeat_window: int = 10,
) -> list[AudioTrack]:
    effective_pillar: Pillar = song_mood_pillar or pillar
    max_search_cnt = max(6, int(min_queries))
    min_dl_cnt = max(3, int(min_downloadable))
    repeat_win = max(0, int(recent_repeat_window))
    searches: list[tuple[str, str]] = []
    override_clean = music_query_override.strip()
    recent_titles = db.get_recent_audio_titles(limit=repeat_win) if (not override_clean and repeat_win > 0) else []
    recent_title_keys = {k for t in recent_titles if (k := extract_song_family_key(t))}
    blocked_entries = db.get_blocked_music_entries(pillar=effective_pillar) if not override_clean else []
    hard_blocked_keys = {
        k
        for e in blocked_entries
        if (k := extract_song_family_key(str(e.get("audio_title") or ""), str(e.get("audio_artist") or "")))
    }
    hard_blocked_ids = {
        str(e.get("audio_id") or "").strip()
        for e in blocked_entries
        if str(e.get("audio_id") or "").strip()
    }
    explicit_blocked_keys = {k for k in (exclude_song_keys or ()) if k} | hard_blocked_keys
    all_blocked_keys = explicit_blocked_keys | recent_title_keys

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
            exclude_song_keys=all_blocked_keys,
            song_taste_profile=song_taste_profile,
            top_performing_songs=top_performing_songs,
            music_learning_ctx=music_learning_ctx,
            song_mood_pillar=song_mood_pillar,
            desired_count=max(5, min_dl_cnt + 2),
        )
        source_pool_map = PILLAR_IG_AUDIO_QUERIES_EN if language == "en" else PILLAR_IG_AUDIO_QUERIES
        pillar_pool = list(source_pool_map.get(effective_pillar, source_pool_map.get("peace", ["Alag Aasmaan"])))
        random.shuffle(pillar_pool)
        seen_q: set[str] = {q.strip().lower() for q in (exclude_queries or []) if q.strip()}
        seen_q_keys: set[str] = set()
        for raw_q in [
            *trend_queries[:3],
            music_search_query.strip(),
            *trend_queries[3:],
            *pillar_pool,
            mood_hint.strip(),
        ]:
            clean = raw_q.strip()
            if not clean or clean.lower() in seen_q:
                continue
            q_key = extract_song_family_key(clean)
            if _matches_song_family(q_key, all_blocked_keys) or _matches_song_family(q_key, seen_q_keys):
                continue
            seen_q.add(clean.lower())
            if q_key:
                seen_q_keys.add(q_key)
            searches.append(("original_sound", clean))
            if len(searches) >= max_search_cnt:
                break

    if out_queries is not None:
        out_queries.extend(q for _atype, q in searches)

    has_ig = (
        settings.enable_native_ig_audio
        and settings.has_meta
        and settings.meta_auth_mode == "facebook_login"
    )
    has_catalog = bool(settings.enable_catalog_music)
    itunes_country = (settings.itunes_country or "IN").strip().upper() if language == "hi" else "US"

    def _query_catalog_tracks(query_str: str, *, itunes_limit: int = 3, deezer_limit: int = 2) -> list[AudioTrack]:
        if not has_catalog or not query_str.strip():
            return []
        found = search_itunes_audio(query_str, country=itunes_country, limit=itunes_limit)
        if not found:
            found = search_deezer_audio(query_str, limit=deezer_limit)
        return found

    by_id: dict[str, AudioTrack] = {}
    per_query_tracks: list[list[AudioTrack]] = []
    ig_client = InstagramClient(settings, db=db) if has_ig else None
    try:
        for audio_type, q in searches:
            q_list: list[AudioTrack] = []
            if ig_client is not None:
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
                        q_list.append(tr)
                except Exception as exc:
                    logger.warning("IG audio query (%s, %r) failed: %s", audio_type, q, exc)

            if has_catalog and not override_clean:
                cat_fetched = _query_catalog_tracks(q, itunes_limit=3, deezer_limit=2)
                if cat_fetched:
                    db.upsert_audio_tracks(cat_fetched)
                for tr in cat_fetched:
                    if tr.duration_ms < 8000:
                        continue
                    if exclude_audio_ids and tr.audio_id in exclude_audio_ids:
                        continue
                    if tr.audio_id not in by_id:
                        by_id[tr.audio_id] = tr
                    q_list.append(tr)

            if q_list:
                per_query_tracks.append(q_list)

        if override_clean and has_catalog:
            it_tracks = search_itunes_audio(override_clean, country=itunes_country, limit=6)
            alt_country = "US" if itunes_country != "US" else "IN"
            if len(it_tracks) < 3:
                it_alt = search_itunes_audio(override_clean, country=alt_country, limit=4)
                seen_it = {t.audio_id for t in it_tracks}
                it_tracks.extend(t for t in it_alt if t.audio_id not in seen_it)
            dz_tracks = search_deezer_audio(override_clean, limit=4)
            combined_cat = [*it_tracks, *dz_tracks]
            if combined_cat:
                db.upsert_audio_tracks(combined_cat)
            for tr in combined_cat:
                if tr.duration_ms < 8000:
                    continue
                if exclude_audio_ids and tr.audio_id in exclude_audio_ids:
                    continue
                if tr.audio_id not in by_id:
                    by_id[tr.audio_id] = tr

        lang_fallback_map = PILLAR_IG_AUDIO_QUERIES_EN if language == "en" else PILLAR_IG_AUDIO_QUERIES
        fallback_default = ["Sparks Coldplay"] if language == "en" else ["Alag Aasmaan"]
        dl_count = sum(1 for t in by_id.values() if t.download_url)

        dl_count = sum(1 for t in by_id.values() if t.download_url)
        distinct_dl_families = {
            k
            for t in by_id.values()
            if t.download_url and not _is_junk_ig_audio_title(t.title, t.artist)
            and (k := extract_song_family_key(t.title, t.artist))
        }
        if not override_clean and len(distinct_dl_families) < (min_dl_cnt + 1):
            queried_lower = {q.strip().lower() for _at, q in searches}
            for extra_q in pillar_pool:
                if extra_q.strip().lower() in queried_lower:
                    continue
                q_key = extract_song_family_key(extra_q)
                if _matches_song_family(q_key, all_blocked_keys):
                    continue
                queried_lower.add(extra_q.strip().lower())
                q_extra_list: list[AudioTrack] = []
                if ig_client is not None:
                    try:
                        fetched = ig_client.fetch_trending_audio(audio_type="original_sound", search_query=extra_q)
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
                            q_extra_list.append(tr)
                            if tr.download_url and not _is_junk_ig_audio_title(tr.title, tr.artist):
                                sk = extract_song_family_key(tr.title, tr.artist)
                                if sk:
                                    distinct_dl_families.add(sk)
                    except Exception as exc:
                        logger.warning("Top-up IG audio query %r failed: %s", extra_q, exc)
                if has_catalog:
                    cat_extra = _query_catalog_tracks(extra_q, itunes_limit=2, deezer_limit=2)
                    if cat_extra:
                        db.upsert_audio_tracks(cat_extra)
                    for tr in cat_extra:
                        if tr.duration_ms < 8000:
                            continue
                        if exclude_audio_ids and tr.audio_id in exclude_audio_ids:
                            continue
                        if tr.audio_id not in by_id:
                            by_id[tr.audio_id] = tr
                        q_extra_list.append(tr)
                        if tr.download_url and not _is_junk_ig_audio_title(tr.title, tr.artist):
                            sk = extract_song_family_key(tr.title, tr.artist)
                            if sk:
                                distinct_dl_families.add(sk)
                if q_extra_list:
                    per_query_tracks.append(q_extra_list)
                if len(distinct_dl_families) >= (min_dl_cnt + 2):
                    break

        dl_count = sum(1 for t in by_id.values() if t.download_url)
        if dl_count < min_dl_cnt and ig_client is not None:
            supp_q = override_clean or lang_fallback_map.get(effective_pillar, fallback_default)[0]
            try:
                fetched = ig_client.fetch_trending_audio(audio_type="music", search_query=supp_q)
                if fetched:
                    db.upsert_audio_tracks(fetched)
                q_supp: list[AudioTrack] = []
                for tr in fetched:
                    if tr.duration_ms >= 8000 and tr.audio_id not in by_id:
                        if not (exclude_audio_ids and tr.audio_id in exclude_audio_ids):
                            by_id[tr.audio_id] = tr
                            q_supp.append(tr)
                if q_supp:
                    per_query_tracks.append(q_supp)
            except Exception as exc:
                logger.warning("Supplementary IG music query %r failed: %s", supp_q, exc)
    finally:
        if ig_client is not None:
            ig_client.close()

    recent_ids = (db.get_recent_audio_ids(limit=repeat_win) if repeat_win > 0 else set()) | hard_blocked_ids
    if override_clean:
        tracks = list(by_id.values())
        clean_tracks = [t for t in tracks if not _is_junk_ig_audio_title(t.title, t.artist)]
        if sum(1 for t in clean_tracks if t.download_url) >= 2:
            tracks = clean_tracks
        # Keep studio catalog hits upfront within Gemini's [:25] shortlist alongside clean IG hits
        it_front = [t for t in tracks if t.download_url and t.source == "itunes"][:6]
        dz_front = [t for t in tracks if t.download_url and t.source == "deezer"][:4]
        ig_front = [t for t in tracks if t.download_url and t.source == "ig_audio"][:15]
        front_ids = {t.audio_id for t in [*it_front, *dz_front, *ig_front]}
        rest = sorted(
            [t for t in tracks if t.audio_id not in front_ids],
            key=lambda t: (1 if t.download_url else 0),
            reverse=True,
        )
        return [*it_front, *dz_front, *ig_front, *rest]

    # Non-override mode: cap tracks per query & round-robin interleave so Gemini sees diverse songs
    def _build_interleaved(
        *,
        blocked_keys: set[str],
        blocked_ids: set[str],
        drop_junk: bool,
        max_per_query: int = 2,
    ) -> list[AudioTrack]:
        filtered_pools: list[list[AudioTrack]] = []
        picked_across_pools: set[str] = set()
        for q_list in per_query_tracks:
            sorted_q = sorted(q_list, key=lambda t: (1 if t.download_url else 0), reverse=True)
            accepted_q: list[AudioTrack] = []
            seen_q_local_keys: dict[str, int] = {}
            for tr in sorted_q:
                if tr.audio_id in blocked_ids or tr.audio_id in picked_across_pools:
                    continue
                if drop_junk and _is_junk_ig_audio_title(tr.title, tr.artist):
                    continue
                skey = extract_song_family_key(tr.title, tr.artist)
                if _matches_song_family(skey, blocked_keys):
                    continue
                if skey and seen_q_local_keys.get(skey, 0) >= 1 and len(accepted_q) >= 1:
                    continue
                if skey:
                    seen_q_local_keys[skey] = seen_q_local_keys.get(skey, 0) + 1
                accepted_q.append(tr)
                picked_across_pools.add(tr.audio_id)
                if len(accepted_q) >= max_per_query:
                    break
            if accepted_q:
                filtered_pools.append(accepted_q)

        interleaved: list[AudioTrack] = []
        seen_tr_ids: set[str] = set()
        family_counts: dict[str, int] = {}
        max_len = max((len(p) for p in filtered_pools), default=0)
        for idx in range(max_len):
            for pool in filtered_pools:
                if idx >= len(pool):
                    continue
                tr = pool[idx]
                if tr.audio_id in seen_tr_ids:
                    continue
                skey = extract_song_family_key(tr.title, tr.artist)
                if skey and family_counts.get(skey, 0) >= 2:
                    continue
                seen_tr_ids.add(tr.audio_id)
                if skey:
                    family_counts[skey] = family_counts.get(skey, 0) + 1
                interleaved.append(tr)
        return interleaved

    tracks = _build_interleaved(
        blocked_keys=all_blocked_keys,
        blocked_ids=recent_ids,
        drop_junk=True,
    )
    if sum(1 for t in tracks if t.download_url) < min_dl_cnt:
        # Fallback: relax past-reel memory while keeping explicit + mood/global blocks & junk filter
        tracks = _build_interleaved(
            blocked_keys=explicit_blocked_keys,
            blocked_ids=hard_blocked_ids,
            drop_junk=True,
        )
    if sum(1 for t in tracks if t.download_url) < 2:
        tracks = sorted(
            [
                t
                for t in by_id.values()
                if t.audio_id not in hard_blocked_ids
                and not _matches_song_family(extract_song_family_key(t.title, t.artist), hard_blocked_keys)
            ],
            key=lambda t: (1 if t.download_url else 0),
            reverse=True,
        )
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
    exclude_song_keys: set[str] | None = None,
    out_queries: list[str] | None = None,
    target_duration_sec: float = 7.0,
    song_mood_pillar: Pillar | None = None,
    recent_repeat_window: int = 10,
) -> list[tuple[AudioTrack, AudioLyricAnalysis]]:
    """Return top `max_results` distinct, downloaded & Gemini-verified IG audio tracks with chorus timestamps."""
    del trend_brief
    work_dir = temp_dir or (settings.output_dir / "_tmp_audio")
    work_dir.mkdir(parents=True, exist_ok=True)

    has_ig_audio = (
        settings.enable_native_ig_audio
        and settings.has_meta
        and settings.meta_auth_mode == "facebook_login"
    )
    if mock or not (has_ig_audio or settings.enable_catalog_music):
        return []

    has_override = bool(music_query_override.strip())
    effective_pillar: Pillar = song_mood_pillar or pillar
    song_taste_profile = db.get_song_taste_profile(pillar=pillar, liked_limit=8, disliked_limit=5)
    top_performing_songs = db.get_top_performing_songs(min_reach=50, limit=5)
    music_learning_ctx = db.get_music_learning_context(pillar=effective_pillar)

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
        exclude_song_keys=exclude_song_keys if not has_override else None,
        out_queries=out_queries,
        song_taste_profile=song_taste_profile,
        top_performing_songs=top_performing_songs,
        music_learning_ctx=music_learning_ctx,
        song_mood_pillar=song_mood_pillar,
        min_queries=max(6, int(max_results) + 3),
        min_downloadable=max(3, int(max_results)),
        recent_repeat_window=recent_repeat_window,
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
        music_learning_ctx=music_learning_ctx,
        song_mood_pillar=song_mood_pillar,
        top_k=max(8, min(14, int(max_results) * 2 + 2)),
    )
    ranked.sort(key=lambda t: 1 if t.download_url else 0, reverse=True)

    evaluated: list[tuple[AudioTrack, AudioLyricAnalysis]] = []
    strong_approved = 0
    evaluated_good_song_keys: set[str] = set()

    for track in ranked[:max(14, int(max_results) * 4)]:
        if not track.download_url:
            continue
        skey = extract_song_family_key(track.title, track.artist) if not has_override else ""
        if not has_override and _matches_song_family(skey, evaluated_good_song_keys):
            continue
        dl_path = work_dir / f"audio_{safe_audio_file_stem(track.audio_id)}{_audio_ext_for_track(track)}"
        local_audio = _download_ig_audio(track.download_url, dl_path)
        if not local_audio:
            continue
        if track.source in {"itunes", "deezer"}:
            probed_sec = _probe_audio_duration_sec(local_audio, settings)
            if probed_sec > 1.0:
                track.duration_ms = int(round(probed_sec * 1000))
        analysis = _gemini_analyze_song_segment(
            settings,
            track,
            pillar,
            local_audio,
            quote_text=quote_text,
            music_query_override=music_query_override,
            target_duration_sec=target_duration_sec,
            song_mood_pillar=song_mood_pillar,
            language=language,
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

        is_usable_song = (
            analysis.has_singing_vocals
            and not analysis.is_spoken_monologue
            and not analysis.is_amateur_cover_or_remix
            and analysis.mood_fit_score >= 7.0
        )
        if not has_override and skey and (analysis.approved or is_usable_song):
            evaluated_good_song_keys.add(skey)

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
            dl_fb = work_dir / f"audio_{safe_audio_file_stem(fallback_track.audio_id)}{_audio_ext_for_track(fallback_track)}"
            dl = _download_ig_audio(fallback_track.download_url, dl_fb)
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

    def _query_match_score(query: str, title: str, artist: str) -> float:
        q_clean = _clean_catalog_query(query).lower()
        q_toks = [w for w in re.sub(r"[^a-z0-9\s]", " ", q_clean).split() if len(w) >= 2]
        if not q_toks:
            return 0.0
        meta_toks = set(re.sub(r"[^a-z0-9\s]", " ", f"{title} {artist}".lower()).split())
        hits = sum(1 for t in q_toks if t in meta_toks)
        return hits / len(q_toks)

    def _sort_key(pair: tuple[AudioTrack, AudioLyricAnalysis]) -> tuple:
        tr, an = pair
        avg_score = (an.mood_fit_score + an.audio_quality_score) / 2.0
        native_bonus = 0.35 if (tr.source == "ig_audio" and tr.start_sec <= 2.5) else 0.0
        if has_override:
            q_match = _query_match_score(music_query_override, tr.title, tr.artist)
            match_tier = 2 if q_match >= 0.7 else (1 if q_match >= 0.34 else 0)
            return (
                match_tier,
                1 if (an.has_singing_vocals and not an.is_spoken_monologue and not an.is_amateur_cover_or_remix) else 0,
                1 if (an.approved and an.has_singing_vocals) else 0,
                round(avg_score + q_match + (0.25 if (tr.source == "ig_audio" and tr.start_sec <= 2.5) else 0.0), 3),
            )
        return (
            1 if (an.approved and an.subject_match and not an.is_amateur_cover_or_remix) else 0,
            1 if (an.subject_match and an.has_singing_vocals and not an.is_spoken_monologue and not an.is_amateur_cover_or_remix) else 0,
            round(avg_score + native_bonus, 3),
        )

    evaluated.sort(key=_sort_key, reverse=True)
    if has_override:
        return evaluated[:max_results]

    deduped: list[tuple[AudioTrack, AudioLyricAnalysis]] = []
    chosen_keys: set[str] = set()
    for tr, an in evaluated:
        skey = extract_song_family_key(tr.title, tr.artist)
        if _matches_song_family(skey, chosen_keys):
            continue
        if skey:
            chosen_keys.add(skey)
        deduped.append((tr, an))
        if len(deduped) >= max_results:
            break
    if not deduped:
        return evaluated[:max_results]
    return deduped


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
    target_duration_sec: float = 10.5,
    song_mood_pillar: Pillar | None = None,
    recent_repeat_window: int = 10,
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
        target_duration_sec=target_duration_sec,
        song_mood_pillar=song_mood_pillar,
        recent_repeat_window=recent_repeat_window,
    )
    if not candidates and music_query_override.strip():
        candidates = select_audio_candidates(
            settings,
            db,
            pillar,
            quote_text=quote_text,
            mood_hint=mood_hint,
            music_search_query=music_search_query,
            music_query_override="",
            language=language,
            trend_brief=trend_brief,
            temp_dir=work_dir,
            mock=mock,
            max_results=1,
            target_duration_sec=target_duration_sec,
            song_mood_pillar=song_mood_pillar,
            recent_repeat_window=recent_repeat_window,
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
                target_duration_sec=target_duration_sec,
                language=language,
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
        "peace": "Golden Morning Stillness Piano (Peace)",
        "lyrics": "Atmospheric Indie Chords (Lyrics)",
        "sarcasm": "Midnight Deadpan Lo-Fi Groove (Sarcasm)",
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


def extract_ig_audio_id_from_text(text: str) -> str | None:
    """Extract numeric Instagram audio_id from a pasted reel/audio URL or bare ID."""
    raw = str(text or "").strip()
    if not raw:
        return None
    url_match = re.search(r"instagram\.com/(?:reels?/)?audio/(\d{8,22})", raw, re.IGNORECASE)
    if url_match:
        return url_match.group(1)
    if re.fullmatch(r"\d{12,22}", raw):
        return raw
    return None


def resolve_audio_track_by_id(
    settings: Settings,
    db: Database,
    audio_id: str,
    pillar: Pillar,
    *,
    quote_text: str = "",
    temp_dir: Path | None = None,
    target_duration_sec: float = 10.5,
    custom_start_sec: float | None = None,
    fallback_download_url: str = "",
    fallback_title: str = "",
    fallback_artist: str = "",
) -> AudioTrack | None:
    """Fetch a specific IG/iTunes/Deezer track by ID, download stream, and locate chorus or clamp user timestamp."""
    raw_id = str(audio_id or "").strip()
    if not raw_id:
        return None
    work_dir = temp_dir or (settings.output_dir / "_tmp_audio")
    work_dir.mkdir(parents=True, exist_ok=True)

    track: AudioTrack | None = None
    if raw_id.startswith(("itunes_", "itunes:")):
        if settings.enable_catalog_music:
            track = fetch_itunes_track_by_id(raw_id, country=settings.itunes_country)
    elif raw_id.startswith(("deezer_", "deezer:")):
        if settings.enable_catalog_music:
            track = fetch_deezer_track_by_id(raw_id)
    elif settings.enable_native_ig_audio and settings.has_meta and settings.meta_auth_mode == "facebook_login":
        ig_client = InstagramClient(settings, db=db)
        try:
            track = ig_client.fetch_audio_by_id(raw_id)
        finally:
            ig_client.close()

    safe_fb_url = fallback_download_url.strip() if _is_safe_audio_fallback_url(fallback_download_url) else ""
    if (track is None or not track.download_url) and safe_fb_url:
        inferred_source: Literal["itunes", "deezer", "ig_audio"] = (
            "itunes"
            if raw_id.startswith(("itunes_", "itunes:"))
            else ("deezer" if raw_id.startswith(("deezer_", "deezer:")) else "ig_audio")
        )
        track = AudioTrack(
            audio_id=raw_id,
            source=inferred_source,
            title=fallback_title.strip() or raw_id,
            artist=fallback_artist.strip() or "Unknown",
            duration_ms=30000,
            mood_tags=["custom_pick"],
            download_url=safe_fb_url,
        )

    local_audio: Path | None = None
    if track is not None and track.download_url:
        dl_path = work_dir / f"audio_{safe_audio_file_stem(track.audio_id)}{_audio_ext_for_track(track)}"
        local_audio = _download_ig_audio(track.download_url, dl_path)
        if local_audio is None and safe_fb_url and safe_fb_url != track.download_url:
            track.download_url = safe_fb_url
            dl_path = work_dir / f"audio_{safe_audio_file_stem(track.audio_id)}{_audio_ext_for_track(track)}"
            local_audio = _download_ig_audio(safe_fb_url, dl_path)

    if (track is None or local_audio is None) and settings.enable_catalog_music and fallback_title.strip():
        search_q = f"{fallback_title.strip()} {fallback_artist.strip()}".strip()
        cand_lists: list[list[AudioTrack]] = []
        if raw_id.startswith(("itunes_", "itunes:")):
            cand_lists.append(search_deezer_audio(search_q, limit=5))
            cand_lists.append(search_itunes_audio(search_q, country=settings.itunes_country, limit=5))
            if (settings.itunes_country or "IN").strip().upper() != "US":
                cand_lists.append(search_itunes_audio(search_q, country="US", limit=5))
        else:
            cand_lists.append(search_itunes_audio(search_q, country=settings.itunes_country, limit=5))
            if (settings.itunes_country or "IN").strip().upper() != "US":
                cand_lists.append(search_itunes_audio(search_q, country="US", limit=5))
            cand_lists.append(search_deezer_audio(search_q, limit=5))
        for cand_list in cand_lists:
            for cand in cand_list:
                if not cand.download_url:
                    continue
                dl_cand = work_dir / f"audio_{safe_audio_file_stem(cand.audio_id)}{_audio_ext_for_track(cand)}"
                got = _download_ig_audio(cand.download_url, dl_cand)
                if got is not None:
                    track = cand
                    local_audio = got
                    break
            if local_audio is not None:
                break

    if track is None or local_audio is None:
        return None

    db.upsert_audio_tracks([track])
    track.local_path = str(local_audio)
    if track.source in {"itunes", "deezer"}:
        probed_sec = _probe_audio_duration_sec(local_audio, settings)
        if probed_sec > 1.0:
            track.duration_ms = int(round(probed_sec * 1000))

    dur_sec = max(track.duration_ms / 1000.0, target_duration_sec)
    max_start = max(0.0, dur_sec - target_duration_sec)
    if custom_start_sec is not None and custom_start_sec >= 0.0:
        track.start_sec = round(min(float(custom_start_sec), max_start), 2)
    elif settings.has_gemini:
        analysis = _gemini_analyze_song_segment(
            settings,
            track,
            pillar,
            local_audio,
            quote_text=quote_text,
            music_query_override=track.title,
            target_duration_sec=target_duration_sec,
        )
        if analysis is not None:
            track.start_sec = round(max(0.0, min(analysis.best_start_sec, max_start)), 2)
            track.lyric_snippet = analysis.lyric_snippet.strip()
    return track


def _probe_audio_duration_sec(audio_path: Path, settings: Settings | None = None) -> float:
    try:
        ffmpeg_exe = resolve_ffmpeg_exe(settings)
        proc = subprocess.run([ffmpeg_exe, "-i", str(audio_path)], capture_output=True, text=True, check=False)
        m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", proc.stderr or "")
        if m:
            hrs, mins, secs = int(m.group(1)), int(m.group(2)), float(m.group(3))
            return max(1.0, hrs * 3600 + mins * 60 + secs)
    except Exception:
        pass
    return 30.0


def prepare_custom_local_audio(
    settings: Settings,
    audio_path: Path,
    pillar: Pillar,
    *,
    quote_text: str = "",
    title: str = "Custom Audio",
    target_duration_sec: float = 10.5,
) -> AudioTrack:
    """Wrap a user-uploaded Telegram MP3/voice clip as an AudioTrack and detect chorus start if longer."""
    dur_sec = _probe_audio_duration_sec(audio_path, settings)
    track = AudioTrack(
        audio_id=f"tg_audio:{audio_path.stem}",
        source="local",
        title=title.strip() or "Custom Uploaded Song",
        artist="Custom Upload",
        duration_ms=int(round(dur_sec * 1000)),
        mood_tags=[pillar, "custom_upload"],
        local_path=str(audio_path),
    )
    if settings.has_gemini and dur_sec > (target_duration_sec + 3.0):
        analysis = _gemini_analyze_song_segment(
            settings,
            track,
            pillar,
            audio_path,
            quote_text=quote_text,
            music_query_override=track.title,
            target_duration_sec=target_duration_sec,
        )
        if analysis is not None:
            max_start = max(0.0, dur_sec - target_duration_sec)
            track.start_sec = round(max(0.0, min(analysis.best_start_sec, max_start)), 2)
            track.lyric_snippet = analysis.lyric_snippet.strip()
    return track


def _clean_song_lookup_terms(title: str, artist: str = "") -> str:
    """Strip bracketed edit tags and viral-upload filler words to get clean Song Artist search terms."""
    clean_t = re.sub(r"[\(\[\{][^\)\]\}]*[\)\]\}]", " ", str(title or ""))
    clean_t = re.sub(
        r"\b(slowed|reverb|lofi|edit|edits|audio|lyrics?|status|official|video|version|original|remix|mashup|hd|hq|reprise|unplugged|acoustic|cover|by|from|feat|ft|sound|songs?)\b",
        " ",
        clean_t,
        flags=re.IGNORECASE,
    )
    clean_t = re.sub(r"[^a-zA-Z0-9\s]", " ", clean_t)
    clean_t = re.sub(r"\s+", " ", clean_t).strip()

    clean_a = str(artist or "").strip()
    if clean_a.lower() in {"", "unknown", "custom upload", "various artists"}:
        clean_a = ""
    else:
        clean_a = re.sub(r"[^a-zA-Z0-9\s]", " ", clean_a)
        clean_a = re.sub(r"\s+", " ", clean_a).strip()

    if clean_a and clean_a.lower() not in clean_t.lower():
        return f"{clean_t} {clean_a}".strip()
    return clean_t


def _fetch_official_lyrics_reference(settings: Settings, title: str, artist: str = "") -> str:
    """Fetch official song lyrics via LRCLIB (free API) with Gemini Google Search fallback."""
    query_full = _clean_song_lookup_terms(title, artist)
    query_short = _clean_song_lookup_terms(title, "")
    title_prefix = " ".join(query_short.split()[:2]).strip()
    queries = [q for q in (query_full, query_short, title_prefix) if q]
    target_tokens = {w for w in query_full.lower().split() if len(w) >= 2}
    seen_q: set[str] = set()
    for q in queries:
        ql = q.lower()
        if ql in seen_q:
            continue
        seen_q.add(ql)
        try:
            with httpx.Client(timeout=8.0, follow_redirects=True) as client:
                resp = client.get("https://lrclib.net/api/search", params={"q": q})
                if resp.status_code == 200:
                    items = resp.json()
                    if isinstance(items, list) and items:
                        def _lrclib_score(it: dict) -> tuple[int, int, int]:
                            meta_str = f"{it.get('trackName', '')} {it.get('artistName', '')}".lower()
                            meta_toks = {w for w in re.sub(r"[^a-z0-9\s]", " ", meta_str).split() if len(w) >= 2}
                            tok_overlap = len(target_tokens & meta_toks)
                            has_plain = 1 if it.get("plainLyrics") else 0
                            has_synced = 1 if it.get("syncedLyrics") else 0
                            return (tok_overlap, has_plain, has_synced)

                        items_sorted = sorted(items, key=_lrclib_score, reverse=True)
                        top = items_sorted[0]
                        plain = str(top.get("plainLyrics") or "").strip()
                        if not plain and top.get("syncedLyrics"):
                            plain = re.sub(r"\[\d{1,2}:\d{2}(?:\.\d{1,3})?\]", "", str(top["syncedLyrics"])).strip()
                        plain = re.sub(r"[\u0900-\u097F]+", "", plain).strip()
                        if len(plain) >= 30:
                            logger.info("LRCLIB matched official lyrics for %r (%s - %s)", q, top.get("trackName"), top.get("artistName"))
                            return plain[:3800]
        except Exception as exc:
            logger.debug("LRCLIB lyrics lookup failed for %r: %s", q, exc)

    if settings.has_gemini and query_full:
        try:
            client = genai.Client(api_key=settings.gemini_api_key)
            res = client.models.generate_content(
                model=settings.gemini_utility_model,
                contents=(
                    f"Search Google for the COMPLETE full official lyrics (all verses and chorus) of the song '{query_full}'. "
                    f"Return ONLY the song's clean lyrics in Romanized Hinglish / English letters (ZERO Devanagari, no intro/outro chatter)."
                ),
                config=types.GenerateContentConfig(
                    tools=[types.Tool(google_search=types.GoogleSearch())],
                    temperature=0.1,
                ),
            )
            txt = re.sub(r"[\u0900-\u097F]+", "", (res.text or "")).strip()
            if len(txt) >= 30:
                logger.info("Gemini search matched lyrics reference for %r (%d chars)", query_full, len(txt))
                return txt[:3800]
        except Exception as exc:
            logger.debug("Gemini lyrics search fallback skipped: %s", exc)
    return ""


@functools.lru_cache(maxsize=1)
def _get_mms_aligner():
    """Load and cache Meta MMS-300M INT8 ONNX forced-alignment session + vocab."""
    import onnxruntime as ort  # type: ignore[import-not-found]
    from huggingface_hub import hf_hub_download  # type: ignore[import-not-found]

    repo = "onnx-community/mms-300m-1130-forced-aligner-ONNX"
    model_path = hf_hub_download(repo, "onnx/model_int8.onnx")
    vocab_path = hf_hub_download(repo, "vocab.json")
    vocab = json.loads(Path(vocab_path).read_text(encoding="utf-8"))
    sess_opts = ort.SessionOptions()
    sess_opts.inter_op_num_threads = 2
    sess = ort.InferenceSession(model_path, sess_options=sess_opts, providers=["CPUExecutionProvider"])
    return sess, vocab


def _force_align_words_mms_onnx(
    audio_path: Path,
    lines: Sequence[str],
    *,
    settings: Settings,
    duration_sec: float,
) -> list[LyricCue]:
    """Run CTC Viterbi forced alignment via Meta MMS-300M ONNX (20ms acoustic precision)."""
    if not audio_path.exists() or not lines:
        return []
    align_wav = audio_path.with_name(f"_mms_{audio_path.stem}.wav")
    try:
        import numpy as np  # type: ignore[import-not-found]

        ffmpeg_exe = resolve_ffmpeg_exe(settings)
        proc = subprocess.run(
            [
                ffmpeg_exe,
                "-y",
                "-i",
                str(audio_path),
                "-vn",
                "-c:a",
                "pcm_s16le",
                "-ar",
                "16000",
                "-ac",
                "1",
                str(align_wav),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode != 0 or not align_wav.exists() or align_wav.stat().st_size < 4000:
            return []

        with wave.open(str(align_wav), "rb") as wf:
            sr = wf.getframerate()
            pcm = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
        if len(pcm) < sr * 0.5:
            return []

        dur = len(pcm) / max(sr, 1)
        pcm = (pcm - pcm.mean()) / (pcm.std() + 1e-7)

        sess, vocab = _get_mms_aligner()
        blank_id = int(vocab["<blank>"])
        in_name = sess.get_inputs()[0].name
        logits = sess.run(None, {in_name: pcm[None, :]})[0][0]
        T, V = logits.shape
        if T < 5:
            return []
        frame_sec = dur / T

        max_l = logits.max(axis=-1, keepdims=True)
        log_probs = logits - max_l - np.log(np.exp(logits - max_l).sum(axis=-1, keepdims=True))
        star_id = V
        star_col = np.full((T, 1), -1.2, dtype=np.float32)
        lp = np.concatenate([log_probs, star_col], axis=-1)

        seq: list[int] = [blank_id, star_id, blank_id]
        word_char_spans: list[tuple[int, str, int, int]] = []
        for l_idx, raw_line in enumerate(lines):
            cleaned_line = re.sub(r"[\u0900-\u097F]+", "", str(raw_line or "")).strip()
            for tok in cleaned_line.split():
                clean_chars = re.sub(r"[^a-z']", "", tok.lower())
                char_ids = [int(vocab[ch]) for ch in clean_chars if ch in vocab]
                if not char_ids:
                    continue
                c_start = len(seq)
                for cid in char_ids:
                    seq.append(cid)
                    seq.append(blank_id)
                c_end = len(seq) - 2
                word_char_spans.append((l_idx, tok, c_start, c_end))
                seq.append(star_id)
                seq.append(blank_id)

        if not word_char_spans:
            return []

        S = len(seq)
        seq_arr = np.array(seq, dtype=np.int32)
        can_skip2 = np.zeros(S, dtype=bool)
        if S > 2:
            can_skip2[2:] = (
                ((seq_arr[2:] != blank_id) & (seq_arr[2:] != seq_arr[:-2]))
                | (seq_arr[2:] == star_id)
            )

        neg_inf = np.float32(-1e9)
        dp = np.full((T, S), neg_inf, dtype=np.float32)
        bp = np.zeros((T, S), dtype=np.int32)
        dp[0, 0] = lp[0, seq_arr[0]]
        if S > 1:
            dp[0, 1] = lp[0, seq_arr[1]]

        state_indices = np.arange(S, dtype=np.int32)
        for t in range(1, T):
            prev_row = dp[t - 1]
            best = prev_row.copy()
            src = state_indices.copy()

            prev1 = np.empty(S, dtype=np.float32)
            prev1[0] = neg_inf
            prev1[1:] = prev_row[:-1]
            m1 = prev1 > best
            best = np.where(m1, prev1, best)
            src = np.where(m1, state_indices - 1, src)

            prev2 = np.empty(S, dtype=np.float32)
            prev2[:2] = neg_inf
            prev2[2:] = np.where(can_skip2[2:], prev_row[:-2], neg_inf)
            m2 = prev2 > best
            best = np.where(m2, prev2, best)
            src = np.where(m2, state_indices - 2, src)

            dp[t] = best + lp[t, seq_arr]
            bp[t] = src

        tail_start = max(0, S - 3)
        s_cur = int(np.argmax(dp[T - 1, tail_start:])) + tail_start
        path = np.zeros(T, dtype=np.int32)
        for t in range(T - 1, -1, -1):
            path[t] = s_cur
            s_cur = int(bp[t, s_cur])

        aligned_by_line: dict[int, list[WordTiming]] = {}
        cur_floor = 0.0
        effective_dur = max(dur, duration_sec)
        for l_idx, w_tok, cs, ce in word_char_spans:
            ts = np.where((path >= cs) & (path <= ce))[0]
            if len(ts) == 0:
                continue
            ws = max(cur_floor, min(round(float(ts[0]) * frame_sec, 2), effective_dur - 0.14))
            we = max(ws + 0.12, min(round(float(ts[-1] + 1) * frame_sec, 2), effective_dur - 0.02))
            aligned_by_line.setdefault(l_idx, []).append(
                WordTiming(start_sec=round(ws, 2), end_sec=round(we, 2), word=w_tok)
            )
            cur_floor = we

        cues_out: list[LyricCue] = []
        for l_idx in sorted(aligned_by_line.keys()):
            w_list = aligned_by_line[l_idx]
            if not w_list:
                continue
            # Split line cleanly if MMS detected a musical breath/pause >= 1.6s inside a line
            chunk: list[WordTiming] = [w_list[0]]
            for nxt in w_list[1:]:
                if nxt.start_sec - chunk[-1].end_sec >= 1.6:
                    cues_out.append(
                        LyricCue(
                            start_sec=chunk[0].start_sec,
                            end_sec=chunk[-1].end_sec,
                            text=" ".join(w.word for w in chunk),
                            words=chunk,
                        )
                    )
                    chunk = [nxt]
                else:
                    chunk.append(nxt)
            if chunk:
                cues_out.append(
                    LyricCue(
                        start_sec=chunk[0].start_sec,
                        end_sec=chunk[-1].end_sec,
                        text=" ".join(w.word for w in chunk),
                        words=chunk,
                    )
                )
        logger.info("MMS-300M ONNX aligned %d lines / %d words across %.2fs", len(cues_out), sum(len(c.words) for c in cues_out), dur)
        return cues_out
    except ImportError as exc:
        logger.warning("MMS-300M forced alignment unavailable (missing dependency: %s); install onnxruntime.", exc)
        return []
    except Exception as exc:
        logger.warning("MMS-300M ONNX alignment skipped (%s): %s", audio_path.name, exc)
        return []
    finally:
        align_wav.unlink(missing_ok=True)


def _sanitize_word_timings(
    cue: LyricCue,
    dur: float,
    *,
    min_start: float = 0.0,
) -> list[WordTiming]:
    """Normalize per-word timestamps deterministically so every word aligns monotonically within [min_start, dur]."""
    clean_text = re.sub(r"[\u0900-\u097F]+", "", str(cue.text or "")).strip()
    clean_text = re.sub(r"\s+", " ", clean_text)
    line_tokens = [tok for tok in clean_text.split() if tok]
    if not line_tokens:
        return []

    st_bound = max(min_start, min(float(cue.start_sec), max(min_start, dur - 0.35)))
    en_bound = max(st_bound + 0.30, min(float(cue.end_sec), dur - 0.05))

    raw_words: list[WordTiming] = []
    for w in cue.words or []:
        wt = re.sub(r"[\u0900-\u097F]+", "", str(w.word or "")).strip()
        if wt:
            raw_words.append(WordTiming(start_sec=float(w.start_sec), end_sec=float(w.end_sec), word=wt))

    if not raw_words or abs(len(raw_words) - len(line_tokens)) > max(1, len(line_tokens) // 2):
        # Fallback: proportional character-weight distribution across [st_bound, en_bound]
        weights = [max(2, len(t)) for t in line_tokens]
        total_w = sum(weights)
        span = max(0.30, en_bound - st_bound)
        cur = st_bound
        raw_words = []
        for idx, (tok, wt) in enumerate(zip(line_tokens, weights)):
            w_dur = (span * (wt / total_w)) if idx < len(line_tokens) - 1 else max(0.12, en_bound - cur)
            raw_words.append(WordTiming(start_sec=cur, end_sec=cur + w_dur, word=tok))
            cur += w_dur

    out: list[WordTiming] = []
    cur_floor = min_start
    for w in raw_words:
        ws = max(cur_floor, min(float(w.start_sec), dur - 0.14))
        we = max(ws + 0.12, min(float(w.end_sec), dur - 0.04))
        if we <= ws:
            continue
        out.append(WordTiming(start_sec=round(ws, 2), end_sec=round(we, 2), word=w.word))
        cur_floor = we
    return out


def _extract_matching_lyrics_window(
    heard_text: str,
    official_lyrics: str,
    *,
    window_lines: int = 8,
    pad_lines: int = 0,
) -> str:
    """Locate the contiguous stanza of `official_lyrics` matching what was heard, plus optional `pad_lines` context."""
    if not heard_text.strip() or not official_lyrics.strip():
        return ""
    lines = [ln.strip() for ln in official_lyrics.splitlines() if ln.strip()]
    if not lines:
        return ""
    if len(lines) <= window_lines + (2 * pad_lines):
        return "\n".join(lines)

    heard_norm = re.sub(r"[^a-z0-9\s]", "", heard_text.lower()).strip()
    heard_toks = {t for t in heard_norm.split() if len(t) >= 2}
    if not heard_toks:
        return ""

    best_score = 0.0
    best_idx = 0
    step = max(1, len(lines) - window_lines + 1)
    for idx in range(step):
        chunk = lines[idx : idx + window_lines]
        chunk_norm = re.sub(r"[^a-z0-9\s]", "", " ".join(chunk).lower()).strip()
        chunk_toks = {t for t in chunk_norm.split() if len(t) >= 2}
        overlap = len(heard_toks & chunk_toks) / max(len(heard_toks), 1)
        seq = SequenceMatcher(None, heard_norm, chunk_norm).ratio()
        score = 0.65 * overlap + 0.35 * seq
        if score > best_score:
            best_score = score
            best_idx = idx
    if best_score < 0.28:
        return ""
    start_i = max(0, best_idx - max(0, int(pad_lines)))
    end_i = min(len(lines), best_idx + window_lines + max(0, int(pad_lines)))
    return "\n".join(lines[start_i:end_i])


def extract_synced_lyrics_from_audio(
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
    """Run LyricTranscriberAgent + LyricSyncAgent to produce word-by-word synced lyrics."""
    from insta_agent.lyrics_agents import run_lyrics_subagents

    return run_lyrics_subagents(
        settings,
        audio_track,
        start_sec=start_sec,
        duration_sec=duration_sec,
        language=language,
        temp_dir=temp_dir,
        mock=mock,
        mood_category=mood_category,
    )




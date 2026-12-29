"""TTS voiceover, lip-sync energy envelope, procedural comedy SFX & BGM mixer for Story2D Reels."""

from __future__ import annotations

import asyncio
import logging
import math
import os
import re
import subprocess
import wave
from pathlib import Path
from typing import Sequence

import httpx
import numpy as np
from scipy.signal import butter, filtfilt

from insta_agent.config import Settings, resolve_ffmpeg_exe
from insta_agent.story2d.schemas import BgmMood, Story2DDialogueTurn, Story2DReelPlan

logger = logging.getLogger(__name__)

SR = 44100

EDGE_VOICES: dict[tuple[str, str], str] = {
    ("hi", "male"): "hi-IN-MadhurNeural",
    ("hi", "female"): "hi-IN-SwaraNeural",
    ("en", "male"): "en-IN-PrabhatNeural",
    ("en", "female"): "en-IN-NeerjaNeural",
}

GCP_VOICES: dict[tuple[str, str], str] = {
    ("hi", "male"): "hi-IN-Chirp3-HD-Orus",
    ("hi", "female"): "hi-IN-Chirp3-HD-Aoede",
    ("en", "male"): "en-IN-Chirp3-HD-Orus",
    ("en", "female"): "en-IN-Chirp3-HD-Aoede",
}

GEMINI_TTS_VOICES: dict[tuple[str, str], str] = {
    ("hi", "male"): "Puck",
    ("hi", "female"): "Aoede",
    ("en", "male"): "Puck",
    ("en", "female"): "Kore",
}

_INLINE_VOCAL_TAG_RE = re.compile(r"<\s*(?:laugh|sigh|gasp|breath|short\s+pause)\s*>", re.IGNORECASE)
_EDGE_TTS_UNAVAILABLE = False
_GTTS_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 Chrome/126.0.0.0 Safari/537.36"
)


def _lowpass(sig: np.ndarray, cutoff_hz: float) -> np.ndarray:
    if len(sig) < 16:
        return sig
    nyq = SR * 0.5
    wn = max(0.005, min(0.99, cutoff_hz / nyq))
    b, a = butter(3, wn, btype="low")
    return filtfilt(b, a, sig).astype(np.float32)


def _bandpass(sig: np.ndarray, lo_hz: float, hi_hz: float) -> np.ndarray:
    if len(sig) < 16:
        return sig
    nyq = SR * 0.5
    lo = max(0.005, min(0.95, lo_hz / nyq))
    hi = max(lo + 0.01, min(0.99, hi_hz / nyq))
    b, a = butter(2, [lo, hi], btype="band")
    return filtfilt(b, a, sig).astype(np.float32)


def _mix_into(dest: np.ndarray, src: np.ndarray, start_sec: float, gain: float = 1.0) -> None:
    i0 = int(round(max(0.0, start_sec) * SR))
    if i0 >= len(dest):
        return
    n = min(len(src), len(dest) - i0)
    if n > 0:
        dest[i0 : i0 + n] += src[:n] * float(gain)


def _write_wav_mono(path: Path, samples: np.ndarray) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    pcm = np.clip(samples, -1.0, 1.0)
    pcm16 = (pcm * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm16.tobytes())
    return path


def _load_wav_mono(ffmpeg_exe: str, src: Path, tmp_wav: Path, audio_filter: str = "") -> np.ndarray:
    cmd = [ffmpeg_exe, "-y", "-loglevel", "error", "-i", str(src)]
    if audio_filter:
        cmd.extend(["-af", audio_filter])
    cmd.extend(["-ac", "1", "-ar", str(SR), str(tmp_wav)])
    subprocess.run(cmd, check=True)
    with wave.open(str(tmp_wav), "rb") as wf:
        return np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0


def _trim_silence(samples: np.ndarray, thresh: float = 0.015, pad_sec: float = 0.06) -> np.ndarray:
    if len(samples) == 0:
        return samples
    abs_s = np.abs(samples)
    idx = np.where(abs_s > thresh)[0]
    if len(idx) == 0:
        return samples
    pad = int(SR * pad_sec)
    i0 = max(0, int(idx[0]) - pad)
    i1 = min(len(samples), int(idx[-1]) + pad)
    return samples[i0:i1]


def compute_speech_envelope(samples: np.ndarray, fps: int = 30) -> list[float]:
    """Compute normalized 0.0..1.0 RMS energy per video frame for crisp lip-sync mouth movement."""
    if len(samples) == 0:
        return [0.0]
    hop = max(1, int(round(SR / float(fps))))
    n_frames = max(1, int(math.ceil(len(samples) / hop)))
    vals: list[float] = []
    for f in range(n_frames):
        seg = samples[f * hop : (f + 1) * hop]
        rms = float(np.sqrt(np.mean(seg * seg))) if len(seg) else 0.0
        vals.append(rms)
    peak = max(vals) if vals else 0.0
    if peak < 1e-4:
        return [0.0] * n_frames
    return [round(min(1.0, (v / peak) ** 0.75), 3) for v in vals]


async def _edge_tts_save(text: str, voice: str, rate: str, out_mp3: Path) -> None:
    import edge_tts

    comm = edge_tts.Communicate(text=text, voice=voice, rate=rate)
    await comm.save(str(out_mp3))


def _split_tts_chunks(text: str, max_chars: int = 180) -> list[str]:
    """Split Hindi/English narration cleanly into <= max_chars chunks without dropping words."""
    normalized = re.sub(r"\s+", " ", (text or "").strip())
    if not normalized:
        return []
    if len(normalized) <= max_chars:
        return [normalized]

    parts = [p.strip() for p in re.split(r"(?<=[।.!?,;:\n])\s+", normalized) if p.strip()]
    chunks: list[str] = []
    buf = ""

    def _push_long(segment: str) -> None:
        nonlocal buf
        words = segment.split(" ")
        for word in words:
            if not word:
                continue
            if len(word) > max_chars:
                if buf:
                    chunks.append(buf)
                    buf = ""
                for i in range(0, len(word), max_chars):
                    chunks.append(word[i : i + max_chars])
                continue
            if not buf:
                buf = word
            elif len(buf) + 1 + len(word) <= max_chars:
                buf = f"{buf} {word}"
            else:
                chunks.append(buf)
                buf = word

    for part in parts:
        if len(part) > max_chars:
            if buf:
                chunks.append(buf)
                buf = ""
            _push_long(part)
        elif not buf:
            buf = part
        elif len(buf) + 1 + len(part) <= max_chars:
            buf = f"{buf} {part}"
        else:
            chunks.append(buf)
            buf = part
    if buf:
        chunks.append(buf)
    return [c.strip() for c in chunks if c.strip()]


def _gtts_http_save(text: str, language: str, out_mp3: Path) -> bool:
    tl = "hi" if language == "hi" else "en"
    chunks = _split_tts_chunks(text, max_chars=180)
    if not chunks:
        return False
    chunks_bytes: list[bytes] = []
    try:
        with httpx.Client(
            timeout=20.0,
            follow_redirects=True,
            headers={"User-Agent": _GTTS_USER_AGENT},
        ) as client:
            for chunk in chunks:
                resp = client.get(
                    "https://translate.google.com/translate_tts",
                    params={"ie": "UTF-8", "client": "tw-ob", "tl": tl, "q": chunk},
                )
                if resp.status_code != 200 or len(resp.content) <= 200:
                    logger.warning(
                        "gTTS HTTP chunk failed (%s, %d bytes)",
                        resp.status_code,
                        len(resp.content),
                    )
                    return False
                chunks_bytes.append(resp.content)
        out_mp3.write_bytes(b"".join(chunks_bytes))
        return out_mp3.exists() and out_mp3.stat().st_size > 200
    except Exception as exc:
        logger.warning("gTTS HTTP error: %s", exc)
        return False


def _gcp_tts_save(text: str, voice_name: str, api_key: str, out_mp3: Path) -> bool:
    import base64

    lang_code = "-".join(voice_name.split("-")[:2]) or "hi-IN"
    attempts = [
        {"audioEncoding": "MP3", "speakingRate": 1.06},
        {"audioEncoding": "MP3"},
    ]
    try:
        with httpx.Client(timeout=30.0) as client:
            for idx, audio_cfg in enumerate(attempts):
                payload = {
                    "input": {"text": text},
                    "voice": {"languageCode": lang_code, "name": voice_name},
                    "audioConfig": audio_cfg,
                }
                resp = client.post(
                    "https://texttospeech.googleapis.com/v1/text:synthesize",
                    params={"key": api_key},
                    json=payload,
                )
                if resp.status_code == 200:
                    audio_b64 = (resp.json() or {}).get("audioContent") or ""
                    if not audio_b64:
                        logger.warning("GCP TTS returned empty audioContent for voice %s", voice_name)
                        return False
                    out_mp3.write_bytes(base64.b64decode(audio_b64))
                    return True
                err_msg = (resp.text or "").replace(api_key, "***")[:240]
                if resp.status_code == 400 and idx == 0:
                    logger.info(
                        "GCP TTS returned 400 with speakingRate for %s; retrying without speakingRate: %s",
                        voice_name,
                        err_msg,
                    )
                    continue
                logger.warning("GCP TTS failed (%s) for %s: %s", resp.status_code, voice_name, err_msg)
                return False
        return False
    except Exception as exc:
        logger.warning("GCP TTS error (%s): %s", type(exc).__name__, str(exc).replace(api_key, "***")[:200])
        return False


def _strip_inline_vocal_tags(text: str) -> str:
    """Remove Gemini inline vocal tags before sending text to non-Gemini TTS engines."""
    cleaned = _INLINE_VOCAL_TAG_RE.sub(" ", str(text or ""))
    return re.sub(r"\s+", " ", cleaned).strip()


def _build_gemini_tts_payload(
    text: str,
    voice_name: str,
    voice_direction: str,
    language: str,
) -> dict:
    default_dir = (
        "Expressive, charismatic Indian storyteller speaking natural conversational Hindi "
        "with lively emotion, crisp comic timing, and authentic Instagram Reel energy."
        if language == "hi"
        else "Expressive, charismatic storyteller speaking with natural human emotion, "
        "vivid emphasis, and crisp Instagram Reel pacing."
    )
    direction = (voice_direction or "").strip() or default_dir
    return {
        "contents": [
            {
                "role": "user",
                "parts": [
                    {
                        "text": text,
                        "speechMetadata": {"style": direction},
                    }
                ],
            }
        ],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {
                "voiceConfig": {
                    "prebuiltVoiceConfig": {"voiceName": voice_name}
                }
            },
        },
    }


def _write_pcm16_to_wav(path: Path, pcm_bytes: bytes, sample_rate: int = 24000) -> None:
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm_bytes)


def _estimate_speaker_timeline(turns: Sequence[Story2DDialogueTurn]) -> list[list]:
    """Estimate normalized [start_frac, end_frac, speaker_name] windows for turn-aware lip-sync."""
    clean = [t for t in (turns or []) if (t.text or "").strip() and (t.speaker or "").strip()]
    if not clean:
        return []
    weights = [max(4, len(_strip_inline_vocal_tags(t.text))) for t in clean]
    total = float(sum(weights))
    out: list[list] = []
    cur = 0.0
    for idx, (t, w) in enumerate(zip(clean, weights)):
        end = 1.0 if idx == len(clean) - 1 else round(cur + (w / total), 4)
        out.append([round(cur, 4), end, t.speaker.strip()])
        cur = end
    return out


def _build_gemini_multispeaker_payload(
    turns: Sequence[Story2DDialogueTurn],
    speaker_voice_map: dict[str, str] | None,
    language: str,
) -> dict:
    default_dir = (
        "Natural expressive Indian dialogue with lively emotion and crisp Reel comedic timing."
        if language == "hi"
        else "Natural expressive dialogue with vivid emotion and crisp Reel comedic timing."
    )
    vmap = {str(k).strip().lower(): str(v).strip() for k, v in (speaker_voice_map or {}).items()}
    ordered_speakers: list[str] = []
    parts: list[dict] = []
    for t in turns:
        spk = (t.speaker or "").strip()
        txt = (t.text or "").strip()
        if not spk or not txt:
            continue
        if spk not in ordered_speakers:
            if len(ordered_speakers) >= 2:
                # Gemini multi-speaker strictly requires exactly 2 speakers; fold extras into speaker #2
                spk = ordered_speakers[1]
            else:
                ordered_speakers.append(spk)
        parts.append(
            {
                "text": txt,
                "speechMetadata": {
                    "speaker": spk,
                    "style": (t.voice_direction or "").strip() or default_dir,
                },
            }
        )
    fallback_voices = ("Puck", "Charon")
    speaker_configs = [
        {
            "speaker": spk,
            "voiceConfig": {
                "prebuiltVoiceConfig": {
                    "voiceName": vmap.get(spk.lower()) or fallback_voices[i % 2]
                }
            },
        }
        for i, spk in enumerate(ordered_speakers[:2])
    ]
    return {
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {
                "multiSpeakerVoiceConfig": {
                    "speakerVoiceConfigs": speaker_configs
                }
            },
        },
    }


def _gemini_tts_save_payload(
    payload: dict,
    api_key: str,
    out_wav: Path,
    *,
    models: Sequence[str] = ("gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts"),
) -> str:
    """POST a single- or multi-speaker Gemini TTS payload and save WAV audio. Returns model name or ''."""
    import base64

    try:
        with httpx.Client(timeout=60.0) as client:
            for model in models:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
                resp = client.post(url, params={"key": api_key}, json=payload)
                if resp.status_code != 200:
                    err_msg = (resp.text or "").replace(api_key, "***")[:240]
                    logger.warning("Gemini TTS failed (%s) on %s: %s", resp.status_code, model, err_msg)
                    continue
                data = resp.json() or {}
                candidates = data.get("candidates") or []
                if not candidates:
                    logger.warning("Gemini TTS returned no candidates on %s", model)
                    continue
                parts = ((candidates[0].get("content") or {}).get("parts")) or []
                inline = next((p.get("inlineData") for p in parts if isinstance(p, dict) and p.get("inlineData")), None)
                if not inline or not inline.get("data"):
                    logger.warning("Gemini TTS returned no inlineData audio on %s", model)
                    continue
                raw_bytes = base64.b64decode(inline["data"])
                mime = str(inline.get("mimeType") or "").lower()
                if "wav" in mime or raw_bytes[:4] == b"RIFF":
                    out_wav.write_bytes(raw_bytes)
                else:
                    rate_m = re.search(r"rate=(\d+)", mime)
                    pcm_rate = int(rate_m.group(1)) if rate_m else 24000
                    _write_pcm16_to_wav(out_wav, raw_bytes, sample_rate=pcm_rate)
                if out_wav.exists() and out_wav.stat().st_size > 2000:
                    return model
        return ""
    except Exception as exc:
        logger.warning("Gemini TTS error (%s): %s", type(exc).__name__, str(exc).replace(api_key, "***")[:200])
        return ""


def _gemini_tts_save(
    text: str,
    voice_name: str,
    api_key: str,
    out_wav: Path,
    *,
    voice_direction: str = "",
    language: str = "hi",
    models: Sequence[str] = ("gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts"),
) -> str:
    """Synthesize expressive acting narration via Gemini TTS. Returns model name used or ''."""
    payload = _build_gemini_tts_payload(text, voice_name, voice_direction, language)
    return _gemini_tts_save_payload(payload, api_key, out_wav, models=models)


def synthesize_scene_voiceover(
    settings: Settings,
    text: str,
    out_wav: Path,
    *,
    language: str = "hi",
    voice_gender: str = "male",
    voice_engine: str = "auto",
    voice_direction: str = "",
    dialogue: Sequence[Story2DDialogueTurn] = (),
    speaker_voice_map: dict[str, str] | None = None,
    fps: int = 30,
    mock: bool = False,
) -> tuple[np.ndarray, float, list[float]]:
    """Synthesize one scene's narration (or 2-speaker dialogue) to 44.1 kHz mono + lip-sync envelope."""
    global _EDGE_TTS_UNAVAILABLE
    turns = [t for t in (dialogue or []) if (t.text or "").strip()]
    joined_turns_text = " ".join((t.text or "").strip() for t in turns).strip()
    clean_text = joined_turns_text or (text or "").strip()
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    if mock or not clean_text:
        dur = max(1.6, min(4.0, len(clean_text.split()) * 0.25 if clean_text else 2.0))
        t = np.linspace(0.0, dur, int(SR * dur), endpoint=False, dtype=np.float32)
        cadence = np.maximum(0.0, np.sin(2.0 * np.pi * 2.4 * t)) ** 0.7
        sig = (np.sin(2.0 * np.pi * 175.0 * t) * 0.22 + np.sin(2.0 * np.pi * 350.0 * t) * 0.08) * cadence
        sig = sig.astype(np.float32)
        _write_wav_mono(out_wav, sig)
        return sig, dur, compute_speech_envelope(sig, fps=fps)

    ffmpeg_exe = resolve_ffmpeg_exe(settings)
    raw_mp3 = out_wav.with_suffix(".mp3")
    raw_src_wav = out_wav.with_name(f"_gem_{out_wav.name}")
    src_audio_path = raw_mp3
    plain_text = _strip_inline_vocal_tags(clean_text) or clean_text
    lang_key = "hi" if language == "hi" else "en"
    gen_key = "female" if voice_gender == "female" else "male"
    vmap_ci = {str(k).strip().lower(): str(v).strip() for k, v in (speaker_voice_map or {}).items()}

    used_engine = ""
    used_voice = ""
    if voice_engine in ("auto", "gemini_tts"):
        gem_key = (
            getattr(settings, "gemini_api_key", "")
            or os.getenv("GEMINI_API_KEY", "")
        ).strip()
        if gem_key:
            distinct_speakers = list(dict.fromkeys((t.speaker or "").strip() for t in turns if (t.speaker or "").strip()))
            if len(turns) >= 2 and len(distinct_speakers) >= 2:
                ms_payload = _build_gemini_multispeaker_payload(turns, speaker_voice_map, lang_key)
                used_model = _gemini_tts_save_payload(ms_payload, gem_key, raw_src_wav)
                if used_model:
                    used_engine = "gemini_tts"
                    used_voice = f"{used_model}:{distinct_speakers[0]}+{distinct_speakers[1]}"
                    src_audio_path = raw_src_wav
            if not used_engine:
                default_voice = GEMINI_TTS_VOICES[(lang_key, gen_key)]
                if turns:
                    spk_key = (turns[0].speaker or "").strip().lower()
                    gem_voice = vmap_ci.get(spk_key) or default_voice
                    eff_dir = (turns[0].voice_direction or voice_direction or "").strip()
                else:
                    gem_voice = default_voice
                    eff_dir = voice_direction
                used_model = _gemini_tts_save(
                    clean_text,
                    gem_voice,
                    gem_key,
                    raw_src_wav,
                    voice_direction=eff_dir,
                    language=lang_key,
                )
                if used_model:
                    used_engine = "gemini_tts"
                    used_voice = f"{used_model}:{gem_voice}"
                    src_audio_path = raw_src_wav

    if not used_engine and voice_engine in ("auto", "google_cloud"):
        gcp_key = (
            getattr(settings, "google_cloud_tts_api_key", "")
            or os.getenv("GOOGLE_CLOUD_TTS_API_KEY", "")
        ).strip()
        if gcp_key:
            gcp_voice = GCP_VOICES[(lang_key, gen_key)]
            if _gcp_tts_save(plain_text, gcp_voice, gcp_key, raw_mp3):
                used_engine = "google_cloud"
                used_voice = gcp_voice

    if not used_engine and voice_engine in ("auto", "edge") and not _EDGE_TTS_UNAVAILABLE:
        voice = EDGE_VOICES[(lang_key, gen_key)]
        rate = "+6%" if lang_key == "hi" else "+5%"
        try:
            asyncio.run(_edge_tts_save(plain_text, voice, rate, raw_mp3))
            if raw_mp3.exists() and raw_mp3.stat().st_size > 200:
                used_engine = "edge"
                used_voice = voice
            else:
                _EDGE_TTS_UNAVAILABLE = True
                logger.warning("edge-tts returned empty audio for %s; falling back to gtts.", voice)
        except Exception as exc:
            _EDGE_TTS_UNAVAILABLE = True
            logger.warning("edge-tts unavailable (%s); falling back to gtts for remaining scenes.", exc)

    if not used_engine:
        if _gtts_http_save(plain_text, lang_key, raw_mp3):
            used_engine = "gtts"
            used_voice = f"gtts-{lang_key}"

    if not used_engine:
        raise RuntimeError("All TTS backends failed (gemini_tts, google_cloud, edge, gtts)")

    logger.info("Scene VO synthesized via %s (%s)", used_engine, used_voice)

    if used_engine == "gtts" and gen_key == "male":
        audio_filter = "aresample=44100,asetrate=44100*0.91,aresample=44100,atempo=1.18"
    elif used_engine == "gtts":
        audio_filter = "aresample=44100,atempo=1.08"
    else:
        audio_filter = ""

    tmp_raw = out_wav.with_name(f"_raw_{out_wav.name}")
    samples = _load_wav_mono(ffmpeg_exe, src_audio_path, tmp_raw, audio_filter=audio_filter)
    tmp_raw.unlink(missing_ok=True)
    raw_mp3.unlink(missing_ok=True)
    raw_src_wav.unlink(missing_ok=True)
    samples = _trim_silence(samples, thresh=0.012, pad_sec=0.07)
    if len(samples) < int(SR * 0.6):
        pad = np.zeros(int(SR * 0.6) - len(samples), dtype=np.float32)
        samples = np.concatenate([samples, pad])
    _write_wav_mono(out_wav, samples)
    dur = len(samples) / float(SR)
    return samples, dur, compute_speech_envelope(samples, fps=fps)


# ---------------------------------------------------------------------------
# Procedural Comedy & Story SFX Bank (₹0.00 cost, 44.1 kHz crisp synthesis)
# ---------------------------------------------------------------------------


def synthesize_story_sfx(name: str, seed: int = 42) -> np.ndarray:
    """Synthesize a crisp cartoon / meme / story sound effect matching `SfxName`."""
    rng = np.random.default_rng(seed)
    low = (name or "pop").strip().lower()

    if low == "pop":
        dur = 0.18
        t = np.linspace(0.0, dur, int(SR * dur), endpoint=False, dtype=np.float32)
        f = 340.0 + 980.0 * (1.0 - np.exp(-t * 28.0))
        sig = np.sin(2.0 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 26.0)
        return np.clip(sig * 0.85, -1.0, 1.0).astype(np.float32)

    if low == "whatsapp_ding":
        dur = 0.36
        t = np.linspace(0.0, dur, int(SR * dur), endpoint=False, dtype=np.float32)
        n1 = np.sin(2.0 * np.pi * 1046.5 * t) * np.exp(-t * 12.0) * 0.6
        n2_env = np.where(t >= 0.08, np.exp(-(t - 0.08) * 10.0), 0.0)
        n2 = np.sin(2.0 * np.pi * 1396.9 * t) * n2_env * 0.65
        return np.clip(n1 + n2, -1.0, 1.0).astype(np.float32)

    if low == "dhadaam":
        dur = 0.85
        t = np.linspace(0.0, dur, int(SR * dur), endpoint=False, dtype=np.float32)
        f = 190.0 * np.exp(-t * 7.0) + 42.0
        sub = np.sin(2.0 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 5.2) * 0.95
        thwack = _bandpass(rng.normal(0.0, 1.0, len(t)).astype(np.float32), 250.0, 2600.0) * np.exp(-t * 22.0) * 0.75
        return np.tanh((sub + thwack) * 1.45).astype(np.float32) * 0.92

    if low == "alarm":
        dur = 0.95
        buf = np.zeros(int(SR * dur), dtype=np.float32)
        for rep in (0.0, 0.24, 0.48, 0.72):
            nt = int(SR * 0.16)
            t = np.linspace(0.0, 0.16, nt, endpoint=False, dtype=np.float32)
            ring = (
                np.sin(2.0 * np.pi * 1760.0 * t) * 0.45
                + np.sin(2.0 * np.pi * 2217.0 * t) * 0.35
                + np.sin(2.0 * np.pi * 3520.0 * t) * 0.15
            ) * (0.65 + 0.35 * np.sign(np.sin(2.0 * np.pi * 36.0 * t))) * np.exp(-t * 4.0)
            _mix_into(buf, ring, rep, 0.75)
        return np.clip(buf, -1.0, 1.0)

    if low == "ghost_fade":
        dur = 0.90
        t = np.linspace(0.0, dur, int(SR * dur), endpoint=False, dtype=np.float32)
        f = 780.0 * np.exp(-t * 2.1) + 220.0
        tone = np.sin(2.0 * np.pi * np.cumsum(f) / SR) * np.sin((t / dur) * math.pi) * 0.55
        air = _bandpass(rng.normal(0.0, 0.35, len(t)).astype(np.float32), 600.0, 3200.0) * np.sin((t / dur) * math.pi)
        return np.clip(tone + air * 0.45, -1.0, 1.0).astype(np.float32)

    if low == "boing":
        dur = 0.55
        t = np.linspace(0.0, dur, int(SR * dur), endpoint=False, dtype=np.float32)
        f = 220.0 + 180.0 * (1.0 - np.exp(-t * 8.0)) + 95.0 * np.sin(2.0 * np.pi * 14.0 * t) * np.exp(-t * 3.5)
        return np.clip(np.sin(2.0 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 4.5) * 0.78, -1.0, 1.0).astype(np.float32)

    if low == "whoosh":
        dur = 0.42
        t = np.linspace(0.0, dur, int(SR * dur), endpoint=False, dtype=np.float32)
        noise = rng.normal(0.0, 0.7, len(t)).astype(np.float32)
        return np.clip(_bandpass(noise, 320.0, 2800.0) * (np.sin((t / dur) * math.pi) ** 1.3), -1.0, 1.0).astype(np.float32)

    if low == "tick_up":
        dur = 0.58
        buf = np.zeros(int(SR * dur), dtype=np.float32)
        for i in range(6):
            st = i * 0.085
            nt = int(SR * 0.045)
            t = np.linspace(0.0, 0.045, nt, endpoint=False, dtype=np.float32)
            freq = 620.0 + i * 115.0
            tk = np.sin(2.0 * np.pi * freq * t) * np.exp(-t * 58.0) * 0.6
            _mix_into(buf, tk, st, 0.9)
        return np.clip(buf, -1.0, 1.0)

    if low == "sad_trombone":
        dur = 1.45
        buf = np.zeros(int(SR * dur), dtype=np.float32)
        notes = [(0.0, 0.30, 311.1), (0.32, 0.30, 293.7), (0.64, 0.30, 277.2), (0.96, 0.48, 261.6)]
        for st, nd, f0 in notes:
            nt = int(SR * nd)
            t = np.linspace(0.0, nd, nt, endpoint=False, dtype=np.float32)
            vib = 1.0 + (0.015 * np.sin(2.0 * np.pi * 6.0 * t) if f0 < 270.0 else 0.0)
            drop = (1.0 - 0.06 * (t / nd)) if f0 < 270.0 else 1.0
            sig = (
                np.sin(2.0 * np.pi * np.cumsum(f0 * vib * drop) / SR) * 0.55
                + np.sin(2.0 * np.pi * np.cumsum(2.0 * f0 * vib * drop) / SR) * 0.25
            )
            env = np.minimum(1.0, t / 0.03) * np.minimum(1.0, (nd - t) / 0.06)
            _mix_into(buf, _lowpass(sig * env, 1100.0), st, 0.85)
        return np.clip(buf, -1.0, 1.0)

    if low == "chime":
        dur = 0.95
        t = np.linspace(0.0, dur, int(SR * dur), endpoint=False, dtype=np.float32)
        sig = (np.sin(2.0 * np.pi * 880.0 * t) * 0.5 + np.sin(2.0 * np.pi * 1318.5 * t) * 0.3) * np.exp(-t * 3.8)
        return np.clip(sig, -1.0, 1.0).astype(np.float32)

    if low == "sparkle":
        dur = 0.72
        buf = np.zeros(int(SR * dur), dtype=np.float32)
        for i, fr in enumerate((1318.5, 1568.0, 2093.0, 2637.0)):
            nt = int(SR * 0.28)
            t = np.linspace(0.0, 0.28, nt, endpoint=False, dtype=np.float32)
            _mix_into(buf, np.sin(2.0 * np.pi * fr * t) * np.exp(-t * 10.0) * 0.45, i * 0.09, 1.0)
        return np.clip(buf, -1.0, 1.0)

    if low == "stamp":
        dur = 0.28
        t = np.linspace(0.0, dur, int(SR * dur), endpoint=False, dtype=np.float32)
        thump = np.sin(2.0 * np.pi * (150.0 * np.exp(-t * 18.0) + 55.0) * t) * np.exp(-t * 14.0)
        snap = _bandpass(rng.normal(0.0, 1.0, len(t)).astype(np.float32), 700.0, 3800.0) * np.exp(-t * 48.0)
        return np.clip(thump * 0.8 + snap * 0.65, -1.0, 1.0).astype(np.float32)

    if low == "sigh":
        dur = 0.75
        t = np.linspace(0.0, dur, int(SR * dur), endpoint=False, dtype=np.float32)
        noise = rng.normal(0.0, 0.45, len(t)).astype(np.float32)
        return np.clip(_bandpass(noise, 350.0, 1600.0) * np.sin((t / dur) * math.pi) * np.exp(-t * 1.1), -1.0, 1.0).astype(np.float32)

    if low == "keyboard":
        dur = 0.65
        buf = np.zeros(int(SR * dur), dtype=np.float32)
        for st in (0.0, 0.08, 0.17, 0.24, 0.34, 0.42, 0.51):
            nt = int(SR * 0.03)
            t = np.linspace(0.0, 0.03, nt, endpoint=False, dtype=np.float32)
            click = _bandpass(rng.normal(0.0, 1.0, nt).astype(np.float32), 1800.0, 5800.0) * np.exp(-t * 110.0)
            _mix_into(buf, click, st, 0.6)
        return np.clip(buf, -1.0, 1.0)

    if low == "cash":
        dur = 0.62
        buf = np.zeros(int(SR * dur), dtype=np.float32)
        for st, fr in ((0.0, 1568.0), (0.07, 2093.0)):
            nt = int(SR * 0.45)
            t = np.linspace(0.0, 0.45, nt, endpoint=False, dtype=np.float32)
            bell = (np.sin(2.0 * np.pi * fr * t) + 0.35 * np.sin(2.0 * np.pi * fr * 2.0 * t)) * np.exp(-t * 7.5)
            _mix_into(buf, bell * 0.48, st, 1.0)
        return np.clip(buf, -1.0, 1.0)

    if low == "record_scratch":
        dur = 0.45
        t = np.linspace(0.0, dur, int(SR * dur), endpoint=False, dtype=np.float32)
        f = 950.0 * np.exp(-t * 4.5) * (1.0 + 0.6 * np.sin(2.0 * np.pi * 18.0 * t))
        return np.clip(_bandpass(np.sin(2.0 * np.pi * np.cumsum(f) / SR), 400.0, 3400.0) * np.exp(-t * 3.5) * 0.75, -1.0, 1.0).astype(np.float32)

    if low == "clock_tick":
        dur = 0.65
        buf = np.zeros(int(SR * dur), dtype=np.float32)
        for st, fr in ((0.0, 2400.0), (0.32, 1950.0)):
            nt = int(SR * 0.04)
            t = np.linspace(0.0, 0.04, nt, endpoint=False, dtype=np.float32)
            _mix_into(buf, np.sin(2.0 * np.pi * fr * t) * np.exp(-t * 90.0) * 0.6, st, 1.0)
        return np.clip(buf, -1.0, 1.0)

    return synthesize_story_sfx("pop", seed=seed)


def synthesize_story_bgm(mood: BgmMood, total_dur: float) -> np.ndarray:
    """Synthesize a clean, copyright-free 44.1 kHz cartoon/story BGM loop matched to `mood`."""
    n = max(1, int(round(total_dur * SR)))
    t = np.linspace(0.0, total_dur, n, endpoint=False, dtype=np.float32)

    if mood == "corporate_upbeat":
        # Bouncy C-major office marimba-like groove
        bpm = 114.0
        beat_dur = 60.0 / bpm
        notes = [261.63, 329.63, 392.00, 329.63, 293.66, 349.23, 440.00, 392.00]
        buf = np.zeros(n, dtype=np.float32)
        cur = 0.0
        idx = 0
        while cur < total_dur:
            fr = notes[idx % len(notes)]
            nt = int(SR * 0.24)
            tt = np.linspace(0.0, 0.24, nt, endpoint=False, dtype=np.float32)
            pluck = (np.sin(2.0 * np.pi * fr * tt) * 0.5 + np.sin(2.0 * np.pi * fr * 2.0 * tt) * 0.16) * np.exp(-tt * 11.0)
            _mix_into(buf, pluck, cur, 0.35)
            cur += beat_dur * 0.5
            idx += 1
        sig = _lowpass(buf, 2200.0)
    elif mood == "nostalgia_warm":
        # Warm electric piano chords (Fmaj7 - Em7 - Dm7 - Cmaj7)
        chords = [
            (174.61, 220.00, 261.63, 329.63),
            (164.81, 196.00, 246.94, 293.66),
            (146.83, 174.61, 220.00, 261.63),
            (130.81, 164.81, 196.00, 246.94),
        ]
        buf = np.zeros(n, dtype=np.float32)
        bar = 2.6
        cur = 0.0
        idx = 0
        while cur < total_dur:
            nt = int(SR * bar)
            tt = np.linspace(0.0, bar, nt, endpoint=False, dtype=np.float32)
            env = np.minimum(1.0, tt / 0.12) * np.exp(-tt * 0.55)
            ch = sum(np.sin(2.0 * np.pi * f * tt) for f in chords[idx % len(chords)]) * 0.12 * env
            _mix_into(buf, ch.astype(np.float32), cur, 1.0)
            cur += bar
            idx += 1
        sig = _lowpass(buf, 1400.0)
    elif mood == "dramatic_reveal":
        pad = (
            np.sin(2.0 * np.pi * 55.0 * t) * 0.30
            + np.sin(2.0 * np.pi * 82.41 * t) * 0.18
            + np.sin(2.0 * np.pi * 116.54 * t) * 0.12
        )
        pulse = 0.65 + 0.35 * (np.maximum(0.0, np.sin(2.0 * np.pi * 1.6 * t)) ** 2.4)
        sig = _lowpass((pad * pulse).astype(np.float32), 360.0)
    else:
        # `comedy_quirky`: bouncy pizzicato bass + light woodblock vibe
        bpm = 112.0
        beat_dur = 60.0 / bpm
        bass_notes = [196.0, 246.94, 293.66, 246.94, 220.0, 261.63, 329.63, 293.66]
        buf = np.zeros(n, dtype=np.float32)
        cur = 0.0
        idx = 0
        while cur < total_dur:
            fr = bass_notes[idx % len(bass_notes)]
            nt = int(SR * 0.22)
            tt = np.linspace(0.0, 0.22, nt, endpoint=False, dtype=np.float32)
            pizz = (np.sin(2.0 * np.pi * fr * tt) * 0.65 + np.sin(2.0 * np.pi * fr * 1.5 * tt) * 0.15) * np.exp(-tt * 14.0)
            _mix_into(buf, pizz, cur, 0.42 if idx % 2 == 0 else 0.26)
            cur += beat_dur * 0.5
            idx += 1
        sig = _lowpass(buf, 1600.0)

    fade_in = np.minimum(1.0, t / 0.5)
    fade_out = np.minimum(1.0, (total_dur - t) / 0.8)
    return np.clip(sig * fade_in * fade_out, -1.0, 1.0).astype(np.float32)


def build_story2d_master_audio(
    settings: Settings,
    plan: Story2DReelPlan,
    work_dir: Path,
    *,
    voice_engine: str = "auto",
    fps: int = 30,
    mock: bool = False,
) -> tuple[Path, float, list[dict]]:
    """Generate per-scene TTS, compute exact scene windows, mix ducked BGM + SFX, and loudnorm to -14 LUFS."""
    work_dir.mkdir(parents=True, exist_ok=True)
    gap_sec = 0.22
    lead_in_sec = 0.15
    tail_pad_sec = 0.55

    scene_clips: list[tuple[np.ndarray, float, list[float], float, float]] = []
    speaker_voice_map = {sv.speaker: sv.voice_name for sv in (getattr(plan, "speaker_voices", None) or [])}
    cursor = lead_in_sec
    for sc in plan.scenes:
        wav_path = work_dir / f"scene_{sc.scene_index:02d}_vo.wav"
        samples, dur, env = synthesize_scene_voiceover(
            settings,
            sc.narration_text,
            wav_path,
            language=plan.language,
            voice_gender=plan.voice_gender,
            voice_engine=voice_engine,
            voice_direction=getattr(sc, "voice_direction", ""),
            dialogue=getattr(sc, "dialogue", []),
            speaker_voice_map=speaker_voice_map,
            fps=fps,
            mock=mock,
        )
        start_s = cursor
        end_s = start_s + dur + gap_sec
        scene_clips.append((samples, dur, env, start_s, end_s))
        cursor = end_s

    total_dur = max(2.0, cursor + tail_pad_sec)
    n_total = int(round(total_dur * SR))
    vo_bus = np.zeros(n_total, dtype=np.float32)
    sfx_bus = np.zeros(n_total, dtype=np.float32)
    speech_mask = np.zeros(n_total, dtype=np.float32)

    timed_scenes: list[dict] = []
    for idx, (sc, (samples, dur, env, start_s, end_s)) in enumerate(zip(plan.scenes, scene_clips)):
        # Extend final scene smoothly through tail padding
        eff_end = total_dur if idx == len(plan.scenes) - 1 else end_s
        _mix_into(vo_bus, samples, start_s, gain=0.95)
        i0 = int(round(start_s * SR))
        i1 = min(n_total, i0 + len(samples))
        if i1 > i0:
            speech_mask[i0:i1] = 1.0

        for cue_idx, cue in enumerate(sc.sfx_cues):
            cue_t = start_s + max(0.0, cue.at_frac) * (eff_end - start_s)
            gain = 10.0 ** (float(cue.volume_db) / 20.0)
            sfx_sig = synthesize_story_sfx(cue.sfx, seed=100 + idx * 17 + cue_idx)
            _mix_into(sfx_bus, sfx_sig, cue_t, gain=gain * 0.85)

        sc_dict = sc.model_dump()
        sc_dict["start_sec"] = round(start_s, 3)
        sc_dict["end_sec"] = round(eff_end, 3)
        sc_dict["duration_sec"] = round(eff_end - start_s, 3)
        sc_dict["speech_duration_sec"] = round(dur, 3)
        sc_dict["audio_envelope"] = env
        sc_dict["active_speaker_timeline"] = _estimate_speaker_timeline(getattr(sc, "dialogue", []))
        timed_scenes.append(sc_dict)

    # Smooth ducking envelope: -21 dB during speech, -14 dB in pauses
    bgm_raw = synthesize_story_bgm(plan.bgm_mood, total_dur)
    smooth_speech = _lowpass(speech_mask, 4.0)
    smooth_speech = np.clip(smooth_speech, 0.0, 1.0)
    bgm_gain = 0.22 - 0.13 * smooth_speech  # dips cleanly under Hindi/English voiceover
    mixed = np.tanh((vo_bus + sfx_bus + bgm_raw * bgm_gain) * 1.05).astype(np.float32)

    pre_wav = work_dir / "_pre_loudnorm.wav"
    _write_wav_mono(pre_wav, mixed)
    master_wav = work_dir / "master_audio.wav"
    ffmpeg_exe = resolve_ffmpeg_exe(settings)
    proc = subprocess.run(
        [
            ffmpeg_exe,
            "-y",
            "-loglevel", "error",
            "-i", str(pre_wav),
            "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
            "-ar", str(SR),
            "-ac", "2",
            str(master_wav),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0 or not master_wav.exists():
        logger.warning("loudnorm fallback copy used: %s", proc.stderr[-300:])
        subprocess.run(
            [ffmpeg_exe, "-y", "-loglevel", "error", "-i", str(pre_wav), "-ar", str(SR), "-ac", "2", str(master_wav)],
            check=True,
        )
    pre_wav.unlink(missing_ok=True)
    return master_wav, total_dur, timed_scenes

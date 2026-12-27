"""Smart music scouting (iTunes preview + real sub-bass drop/beat DSP) and procedural SFX synthesis."""

from __future__ import annotations

import logging
import wave
from pathlib import Path
from typing import Any

import httpx
import numpy as np

from insta_agent.studio.media_analysts import get_ffmpeg_exe, probe_media_ffmpeg

logger = logging.getLogger(__name__)


def _choose_music_queries(subjects_blob: str, mood_hint: str = "", search_hint: str = "") -> list[str]:
    if search_hint.strip():
        return [search_hint.strip(), "phonk cinematic road trip instrumental"]
    low = f"{subjects_blob} {mood_hint}".lower()
    if any(k in low for k in ("motorcycle", "bike", "ride", "road", "mountain")) and any(k in low for k in ("guitar", "music", "car", "friend")):
        return [
            "punjabi road trip bass boosted instrumental",
            "synthwave night drive instrumental",
            "indie rock road trip beat",
        ]
    if any(k in low for k in ("motorcycle", "bike", "supercar", "car", "porsche", "lamborghini", "ferrari")):
        return [
            "drift phonk instrumental",
            "dark synthwave night drive",
            "electronic bass drop instrumental",
        ]
    if any(k in low for k in ("travel", "mountain", "ocean", "nature", "sunset")):
        return [
            "cinematic travel electronic instrumental",
            "indie road trip uplifting instrumental",
        ]
    return ["modern energetic electronic instrumental", "cinematic hip hop beat instrumental"]


def scout_music_track(
    out_path: Path,
    *,
    subjects_blob: str,
    mood_hint: str = "",
    search_hint: str = "",
    target_duration_sec: float = 22.0,
) -> dict[str, Any] | None:
    """Fetch a real preview track from iTunes Search API (no API keys required) and analyze real beats/drop."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    queries = _choose_music_queries(subjects_blob, mood_hint=mood_hint, search_hint=search_hint)
    headers = {"User-Agent": "InstaReelStudio/1.0"}

    downloaded_meta: dict[str, Any] | None = None
    try:
        with httpx.Client(timeout=20.0, follow_redirects=True, headers=headers) as client:
            for q in queries:
                resp = client.get("https://itunes.apple.com/search", params={"term": q, "media": "music", "limit": 10})
                if resp.status_code != 200:
                    continue
                for tr in resp.json().get("results", []):
                    prev_url = str(tr.get("previewUrl") or "").strip()
                    if not prev_url:
                        continue
                    ar = client.get(prev_url)
                    if ar.status_code != 200 or len(ar.content) < 60_000:
                        continue
                    out_path.write_bytes(ar.content)
                    pr = probe_media_ffmpeg(out_path)
                    if pr["has_audio"] and pr["duration_sec"] >= min(18.0, target_duration_sec):
                        downloaded_meta = {
                            "path": str(out_path),
                            "title": str(tr.get("trackName") or q),
                            "artist": str(tr.get("artistName") or "Unknown"),
                            "query": q,
                            "duration_sec": pr["duration_sec"],
                        }
                        break
                if downloaded_meta:
                    break
    except Exception as exc:
        logger.warning("Music scouting failed: %s", exc)
        return None

    if not downloaded_meta:
        return None

    # Real sub-bass drop & beat analysis using the repo's battle-tested DSP module
    drop_work = out_path.parent / "_music_drop_dsp"
    try:
        from insta_agent.viral_vfx import analyze_music_drop_and_beats

        di = analyze_music_drop_and_beats(
            out_path,
            ffmpeg_exe=get_ffmpeg_exe(),
            work_dir=drop_work,
            target_duration_sec=target_duration_sec,
            buildup_sec=min(5.0, max(2.8, target_duration_sec * 0.23)),
        )
        downloaded_meta["window_start_sec"] = round(float(di.window_start_sec), 3)
        downloaded_meta["drop_offset_sec"] = round(max(1.5, float(di.drop_time_in_window_sec)), 3)
        downloaded_meta["bpm"] = round(float(di.bpm), 1)
        rel_beats = [
            round(float(b), 3)
            for b in (di.beat_times_sec or ())
            if 0.0 <= float(b) <= target_duration_sec + 1.0
        ]
        downloaded_meta["beat_timestamps"] = rel_beats
        downloaded_meta["beats_confidence"] = 0.80 if len(rel_beats) >= 6 else 0.45
    except Exception as exc:
        logger.warning("Drop DSP fallback (%s); using track start.", exc)
        downloaded_meta["window_start_sec"] = 0.0
        downloaded_meta["drop_offset_sec"] = round(min(4.8, target_duration_sec * 0.24), 3)
        downloaded_meta["bpm"] = None
        downloaded_meta["beat_timestamps"] = []
        downloaded_meta["beats_confidence"] = 0.0
    finally:
        import shutil

        shutil.rmtree(drop_work, ignore_errors=True)

    return downloaded_meta


# ---------------------------------------------------------------------------
# Procedural SFX WAV Generators (real synthesized audio, deterministic DSP)
# ---------------------------------------------------------------------------

def _write_mono_wav(path: Path, samples: np.ndarray, sr: int = 44100) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    clipped = np.clip(samples, -0.95, 0.95)
    pcm16 = (clipped * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm16.tobytes())
    return path


def synthesize_sfx_wav(sfx_type: str, out_path: Path, duration_sec: float = 0.6, sr: int = 44100) -> Path:
    """Synthesize clean riser / sub-bass drop hit / directional whip whoosh WAVs."""
    dur = max(0.18, float(duration_sec))
    n = int(round(dur * sr))
    t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
    rng = np.random.default_rng(42)

    if sfx_type == "hit":
        # Punchy cinematic sub-bass drop hit (120Hz -> 36Hz pitch sweep + subtle crunch)
        freq = 36.0 + 95.0 * np.exp(-t * 9.0)
        phase = 2.0 * np.pi * np.cumsum(freq) / sr
        sub = np.sin(phase) * np.exp(-t * 3.8)
        click = rng.normal(0.0, 0.25, n).astype(np.float32) * np.exp(-t * 48.0)
        sig = 0.85 * sub + 0.30 * click
    elif sfx_type == "riser":
        # Smooth pre-drop tension sweep (noise + rising sine)
        env = (t / dur) ** 2.1
        f_sweep = 160.0 + 900.0 * ((t / dur) ** 1.7)
        tone = np.sin(2.0 * np.pi * np.cumsum(f_sweep) / sr)
        noise = rng.normal(0.0, 1.0, n).astype(np.float32)
        # Soft moving average lowpass
        noise = np.convolve(noise, np.ones(9, dtype=np.float32) / 9.0, mode="same")
        sig = (0.35 * tone + 0.45 * noise) * env * 0.72
        # Quick fade at peak so it doesn't click into the drop
        tail = min(n // 8, int(0.03 * sr))
        if tail > 0:
            sig[-tail:] *= np.linspace(1.0, 0.0, tail, dtype=np.float32)
    elif sfx_type == "whoosh":
        # Fast bandpass noise sweep peaking at ~55% of duration
        noise = rng.normal(0.0, 1.0, n).astype(np.float32)
        smooth = np.convolve(noise, np.ones(15, dtype=np.float32) / 15.0, mode="same")
        env = np.sin(np.pi * np.clip(t / dur, 0.0, 1.0)) ** 1.8
        mod = 0.65 + 0.35 * np.sin(2.0 * np.pi * (4.0 * t + 12.0 * (t ** 2)))
        sig = smooth * env * mod * 0.85
    else:
        sig = np.zeros(n, dtype=np.float32)

    return _write_mono_wav(out_path, sig, sr=sr)

"""Autonomous invideo CLI video-editor backend driven by Gemini 3.8 Flash.

Uses the official `invideo` CLI (`--json`) so the same code works on a local
Windows/macOS machine now and on a headless Linux VPS later (after one-time
`INVIDEO_NO_BROWSER=1 invideo auth login`).

Key Capabilities:
1. Music-First Editing:
   - Accepts a user's own music file (`--music-file` or Telegram audio upload)
     OR searches a song by name (`--song`) via iTunes/Deezer (`audio.py`).
   - Automatically selects the catchiest/highest-energy clip window (e.g. best
     15s from a full 3-minute MP3 like `OG - Shubh.mp3`) using RMS/onset peak
     shortlisting + Gemini 3.8 Flash audio listening.
   - Uploads and probes the music (`audio.beats`, `audio.sections`,
     `audio.loudness`, `audio.onsets`) FIRST, before writing the edit script, so
     cuts, slow-mo, transitions, and SFX hits are born synced to the music.
2. Post-Edit Music Swap & Captions (`--edit-url`):
   - Reopens any existing invideo timeline to add/swap music (re-syncing drop
     timing or nudging cuts) and/or inject word-by-word captions.
3. Gemini / MMS-300M Captions (`--captions`):
   - Uses `gemini-3.8-flash` speech transcription or `extract_synced_lyrics_from_audio`
     (Gemini + MMS-300M ONNX aligner) to pass exact `CueInput[]` into invideo's
     native `tl.captions.add(...)` with animated highlighting.
4. Self-Healing Script & Visual QA Loop:
   - Runs `check` -> `plan` (enforces `credits_new == 0.0` unless explicitly
     allowed) -> `apply` -> `capture` -> Gemini Vision QA -> optional repair ->
     `edit check` -> `1080p` export -> `notebook show` -> download -> `verify_mp4`.
"""

from __future__ import annotations

import json
import logging
import re
import shutil
import subprocess
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal, Sequence

import httpx
import numpy as np
from google import genai
from google.genai import types
from pydantic import BaseModel, Field

from insta_agent.audio import (
    _download_ig_audio,
    _probe_audio_duration_sec,
    extract_synced_lyrics_from_audio,
    search_deezer_audio,
    search_itunes_audio,
)
from insta_agent.config import Settings, resolve_ffmpeg_exe
from insta_agent.editor_agents import probe_media_asset
from insta_agent.models import AudioTrack, EditMediaAsset, Language
from insta_agent.notifier import send_telegram_message, send_telegram_video
from insta_agent.pro_effects import build_video_analysis_proxy
from insta_agent.renderer import REEL_FPS, REEL_HEIGHT, REEL_WIDTH, verify_mp4

logger = logging.getLogger(__name__)

_CODE_FENCE_RE = re.compile(r"```(?:ts|typescript|js|javascript)?\s*\n(.*?)```", re.DOTALL | re.IGNORECASE)
_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}
_AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".aac", ".ogg", ".oga", ".flac"}


class InvideoCliError(RuntimeError):
    """Raised when an `invideo` CLI invocation fails or returns unexpected output."""

    def __init__(self, message: str, *, returncode: int = -1, payload: Any = None, stderr: str = "") -> None:
        super().__init__(message)
        self.returncode = returncode
        self.payload = payload
        self.stderr = stderr


class VisualQaReview(BaseModel):
    """Structured Gemini Vision QA critique of captured invideo preview frames."""

    looks_polished: bool = Field(
        default=True,
        description="True when titles/captions are readable, faces aren't blocked, framing fills 9:16 cleanly, and color/contrast look cinematic.",
    )
    needs_fix: bool = Field(
        default=False,
        description="True only when a clear visual defect exists (unreadable text, text covering subject's face, black frame, extreme color cast, black bars).",
    )
    issues: list[str] = Field(default_factory=list)
    fix_instructions: str = Field(default="")


class MusicWindowPick(BaseModel):
    """Gemini audio-listener choice of the best music segment for a Reel."""

    candidate_index: int = Field(default=0, description="Zero-based index of the best candidate snippet.")
    reasoning: str = Field(default="")
    energy_vibe: str = Field(default="")


class SpeechCaptionWord(BaseModel):
    text: str
    start_sec: float
    end_sec: float


class SpeechCaptionCue(BaseModel):
    text: str
    start_sec: float
    end_sec: float
    words: list[SpeechCaptionWord] = Field(default_factory=list)


class SpeechCaptionPlan(BaseModel):
    cues: list[SpeechCaptionCue] = Field(default_factory=list)


@dataclass
class PreparedMusicClip:
    """Result of resolving and slicing the best clip window from a music track."""

    original_path: Path
    clip_path: Path
    title: str
    artist: str = ""
    source: str = "local"
    start_sec: float = 0.0
    duration_sec: float = 0.0
    full_duration_sec: float = 0.0
    reasoning: str = ""


def resolve_invideo_exe(settings: Settings | None = None) -> str:
    """Resolve the `invideo` CLI binary path across Windows/macOS/Linux."""
    if settings and settings.invideo_cli_path.strip():
        return settings.invideo_cli_path.strip()
    found = shutil.which("invideo")
    if found:
        return found
    for candidate in ("invideo.cmd", "invideo.exe"):
        found_alt = shutil.which(candidate)
        if found_alt:
            return found_alt
    raise InvideoCliError(
        "The `invideo` CLI is not installed or not on PATH. Install with `npm install -g invideo`."
    )


def _extract_json_payload(raw_stdout: str) -> Any:
    """Parse JSON from CLI stdout, tolerating leading/trailing log lines."""
    text = (raw_stdout or "").strip()
    if not text:
        return {}
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    for idx, ch in enumerate(text):
        if ch in "{[":
            try:
                return json.loads(text[idx:])
            except json.JSONDecodeError:
                continue
    return {"raw": text}


def extract_ts_code(raw_text: str) -> str:
    """Strip markdown fences if Gemini wrapped the TypeScript edit script."""
    text = (raw_text or "").strip()
    match = _CODE_FENCE_RE.search(text)
    if match:
        return match.group(1).strip() + "\n"
    return text + ("\n" if text and not text.endswith("\n") else "")


def _find_first_str(obj: Any, keys: Sequence[str]) -> str:
    if isinstance(obj, dict):
        for k in keys:
            val = obj.get(k)
            if isinstance(val, str) and val.strip():
                return val.strip()
        for val in obj.values():
            found = _find_first_str(val, keys)
            if found:
                return found
    elif isinstance(obj, list):
        for item in obj:
            found = _find_first_str(item, keys)
            if found:
                return found
    return ""


def _find_sequence_assets(obj: Any) -> list[dict[str, Any]]:
    """Extract uploaded video/audio sequences from `invideo asset show` JSON."""
    found: list[dict[str, Any]] = []
    seen: set[str] = set()

    def _walk(node: Any) -> None:
        if isinstance(node, dict):
            seqs = node.get("sequences")
            if isinstance(seqs, list):
                for seq in seqs:
                    if not isinstance(seq, dict):
                        continue
                    url = str(seq.get("url") or "")
                    kind = str(seq.get("kind") or "").lower()
                    if not url or kind not in {"video", "audio", "image"} or url in seen:
                        continue
                    seen.add(url)
                    found.append(seq)
            for val in node.values():
                _walk(val)
        elif isinstance(node, list):
            for entry in node:
                _walk(entry)

    _walk(obj)
    return found


def _find_bin_items(obj: Any) -> list[dict[str, Any]]:
    """Extract asset/bin entries from `invideo edit show` or `asset show` JSON."""
    items: list[dict[str, Any]] = []

    def _walk(node: Any) -> None:
        if isinstance(node, dict):
            if "assets" in node and isinstance(node["assets"], list):
                for entry in node["assets"]:
                    if isinstance(entry, dict):
                        items.append(entry)
            elif "items" in node and isinstance(node["items"], list):
                for entry in node["items"]:
                    if isinstance(entry, dict) and ("id" in entry or "name" in entry or "asset_id" in entry):
                        items.append(entry)
            elif any(k in node for k in ("asset_id", "media_url")) and ("name" in node or "filename" in node or "id" in node):
                items.append(node)
            else:
                for val in node.values():
                    _walk(val)
        elif isinstance(node, list):
            for entry in node:
                _walk(entry)

    _walk(obj)
    seen: set[str] = set()
    deduped: list[dict[str, Any]] = []
    for entry in items:
        key = str(entry.get("id") or entry.get("asset_id") or entry.get("url") or entry.get("name") or "")
        if key and key in seen:
            continue
        if key:
            seen.add(key)
        deduped.append(entry)
    return deduped


def _extract_credits_new(payload: Any) -> float:
    if not isinstance(payload, dict):
        return 0.0
    for key in ("credits_new", "credits_used", "credits"):
        val = payload.get(key)
        if isinstance(val, (int, float)) and not isinstance(val, bool):
            return float(val)
    plan = payload.get("plan")
    if isinstance(plan, dict):
        return _extract_credits_new(plan)
    return 0.0


def _collect_script_diagnostics(payload: Any) -> list[str]:
    diags: list[str] = []
    if not isinstance(payload, dict):
        return [str(payload)] if payload else []
    for key in ("diagnostics", "errors", "lints", "findings"):
        raw = payload.get(key)
        if isinstance(raw, list):
            for entry in raw:
                if isinstance(entry, dict):
                    msg = str(entry.get("message") or entry.get("msg") or entry.get("text") or entry)
                    line = entry.get("line")
                    prefix = f"line {line}: " if line is not None else ""
                    diags.append(f"{prefix}{msg}")
                elif entry:
                    diags.append(str(entry))
    err_str = payload.get("error")
    if err_str and isinstance(err_str, str):
        diags.append(err_str)
    elif isinstance(err_str, dict):
        diags.append(str(err_str.get("message") or err_str))
    return diags


def _extract_export_download_url(payload: Any) -> str:
    if isinstance(payload, dict):
        exp = payload.get("export")
        if isinstance(exp, dict):
            files = exp.get("files")
            if isinstance(files, list) and files:
                first = files[0]
                if isinstance(first, dict):
                    for k in ("file", "url", "download_url"):
                        val = first.get(k)
                        if isinstance(val, str) and val.startswith("http"):
                            return val
        files_top = payload.get("files")
        if isinstance(files_top, list) and files_top:
            first = files_top[0]
            if isinstance(first, dict):
                for k in ("file", "url", "download_url"):
                    val = first.get(k)
                    if isinstance(val, str) and val.startswith("http"):
                        return val
        for val in payload.values():
            found = _extract_export_download_url(val)
            if found:
                return found
    elif isinstance(payload, list):
        for item in payload:
            found = _extract_export_download_url(item)
            if found:
                return found
    return ""


def _gemini_model_candidates(settings: Settings) -> list[str]:
    return [
        m
        for m in dict.fromkeys(
            (
                settings.gemini_video_editor_model,
                "gemini-3.8-flash",
                "gemini-2.5-flash",
                settings.gemini_text_model,
            )
        )
        if m
    ]


def resolve_music_by_query(settings: Settings, query: str, out_dir: Path) -> tuple[Path, AudioTrack] | None:
    """Search iTunes & Deezer via `audio.py` and download the best matching preview clip."""
    cleaned = (query or "").strip()
    if not cleaned:
        return None
    out_dir.mkdir(parents=True, exist_ok=True)
    candidates: list[AudioTrack] = []
    try:
        candidates.extend(search_itunes_audio(cleaned, country=settings.itunes_country, limit=5))
    except Exception as exc:
        logger.debug("iTunes search skipped for %r: %s", cleaned, exc)
    try:
        candidates.extend(search_deezer_audio(cleaned, limit=5))
    except Exception as exc:
        logger.debug("Deezer search skipped for %r: %s", cleaned, exc)
    for track in candidates:
        dl_url = track.download_url or ""
        if not dl_url:
            continue
        ext = ".m4a" if ".m4a" in dl_url.lower() else ".mp3"
        safe_name = re.sub(r"[^A-Za-z0-9_-]+", "_", f"{track.title}_{track.artist}").strip("_")[:48] or "song"
        dest = out_dir / f"{safe_name}{ext}"
        saved = _download_ig_audio(dl_url, dest)
        if saved and saved.exists():
            track.local_path = str(saved)
            return saved, track
    return None


def _compute_energy_windows(
    audio_path: Path,
    ffmpeg_exe: str,
    *,
    window_sec: float,
    total_dur: float,
    max_candidates: int = 4,
) -> list[tuple[float, float]]:
    """Find top non-overlapping high-energy windows (start_sec, score) using FFmpeg PCM + NumPy."""
    if total_dur <= window_sec + 1.0:
        return [(0.0, 1.0)]
    sr = 8000
    cmd = [
        ffmpeg_exe,
        "-v",
        "error",
        "-i",
        str(audio_path),
        "-vn",
        "-ac",
        "1",
        "-ar",
        str(sr),
        "-f",
        "s16le",
        "pipe:1",
    ]
    proc = subprocess.run(cmd, capture_output=True, check=False, timeout=45)
    if proc.returncode != 0 or len(proc.stdout) < sr * 2:
        # Evenly spaced fallback ignoring intro/outro
        usable = max(0.0, total_dur - window_sec)
        return [(round(usable * frac, 2), 1.0 - idx * 0.05) for idx, frac in enumerate((0.25, 0.45, 0.65, 0.15))][:max_candidates]

    samples = np.frombuffer(proc.stdout, dtype=np.int16).astype(np.float32) / 32768.0
    hop = sr // 2  # 0.5s bins
    n_bins = len(samples) // hop
    if n_bins < 4:
        return [(0.0, 1.0)]
    frames = samples[: n_bins * hop].reshape(n_bins, hop)
    rms = np.sqrt(np.mean(frames * frames, axis=1) + 1e-8)
    onset = np.maximum(0.0, np.diff(rms, prepend=rms[0]))
    # Score combines sustained chorus loudness (70%) + punchy beat transients (30%)
    energy = 0.7 * (rms / (float(np.max(rms)) + 1e-6)) + 0.3 * (onset / (float(np.max(onset)) + 1e-6))

    win_bins = max(1, int(round(window_sec * 2)))
    if win_bins >= len(energy):
        return [(0.0, float(np.mean(energy)))]

    # Slight skip of very start (intro silence) and very tail (fade-out)
    min_start = min(len(energy) - win_bins, 8) if total_dur > window_sec + 16 else 0
    max_start = max(min_start + 1, len(energy) - win_bins - (6 if total_dur > window_sec + 16 else 0))

    scored: list[tuple[float, float]] = []
    for b in range(min_start, max_start):
        seg = energy[b : b + win_bins]
        # Reward segments that have a noticeable punch/lift early on (great for Reel drops!)
        mean_e = float(np.mean(seg))
        peak_e = float(np.percentile(seg, 90))
        scored.append((round(b * 0.5, 2), round(0.65 * mean_e + 0.35 * peak_e, 4)))

    scored.sort(key=lambda x: x[1], reverse=True)
    picked: list[tuple[float, float]] = []
    min_sep = max(window_sec * 0.65, 8.0)
    for st, sc in scored:
        if all(abs(st - prev_st) >= min_sep for prev_st, _ in picked):
            picked.append((st, sc))
        if len(picked) >= max_candidates:
            break
    return picked or [(0.0, 1.0)]


def _slice_audio_clip_hq(
    ffmpeg_exe: str,
    input_audio: Path,
    output_mp3: Path,
    *,
    start_sec: float,
    duration_sec: float,
) -> Path:
    """Slice a clean high-quality MP3 clip with subtle micro-fades to avoid clicks."""
    output_mp3.parent.mkdir(parents=True, exist_ok=True)
    dur = max(1.0, float(duration_sec))
    fade_out_st = max(0.2, dur - 0.5)
    cmd = [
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
        f"afade=t=in:st=0:d=0.18,afade=t=out:st={fade_out_st:.2f}:d=0.50",
        "-c:a",
        "libmp3lame",
        "-b:a",
        "192k",
        "-ar",
        "44100",
        "-ac",
        "2",
        str(output_mp3),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0 or not output_mp3.exists():
        raise RuntimeError(f"Failed slicing audio clip ({proc.returncode}): {(proc.stderr or '')[-400:]}")
    return output_mp3


def select_best_music_window(
    settings: Settings,
    audio_path: Path,
    *,
    clip_duration_sec: float,
    work_dir: Path,
    prompt_hint: str = "",
    title: str = "",
    artist: str = "",
    source: str = "local",
) -> PreparedMusicClip:
    """Pick the single best `clip_duration_sec` window from a song using DSP + Gemini 3.8 Flash listening."""
    ffmpeg_exe = resolve_ffmpeg_exe(settings)
    full_dur = _probe_audio_duration_sec(audio_path, settings)
    target_dur = max(3.0, min(full_dur if full_dur > 0 else clip_duration_sec, float(clip_duration_sec)))
    if not title:
        title = audio_path.stem

    if full_dur <= target_dur + 2.0:
        return PreparedMusicClip(
            original_path=audio_path,
            clip_path=audio_path,
            title=title,
            artist=artist,
            source=source,
            start_sec=0.0,
            duration_sec=round(full_dur or target_dur, 2),
            full_duration_sec=round(full_dur or target_dur, 2),
            reasoning="Track already fits within target clip duration.",
        )

    candidates = _compute_energy_windows(audio_path, ffmpeg_exe, window_sec=target_dur, total_dur=full_dur, max_candidates=4)
    chosen_start, _chosen_score = candidates[0]
    reasoning = "Selected highest sustained energy & beat transient window."

    if settings.has_gemini and len(candidates) > 1:
        parts: list[object] = []
        cand_desc: list[str] = []
        for idx, (st, sc) in enumerate(candidates):
            preview_p = work_dir / f"_music_cand_{idx}.mp3"
            cmd = [
                ffmpeg_exe,
                "-y",
                "-ss",
                f"{st:.2f}",
                "-t",
                f"{target_dur:.2f}",
                "-i",
                str(audio_path),
                "-vn",
                "-c:a",
                "libmp3lame",
                "-b:a",
                "64k",
                "-ac",
                "1",
                "-ar",
                "22050",
                str(preview_p),
            ]
            proc = subprocess.run(cmd, capture_output=True, check=False)
            if proc.returncode == 0 and preview_p.exists():
                parts.append(types.Part.from_bytes(data=preview_p.read_bytes(), mime_type="audio/mpeg"))
                cand_desc.append(f"Candidate {idx}: {st:.1f}s -> {st + target_dur:.1f}s (energy_score={sc:.3f})")

        if len(parts) > 1:
            parts.append(
                f"""
You are a top Instagram Reels music supervisor picking the SINGLE BEST {target_dur:.0f}-second clip from "{title}" for this edit:
Edit vibe: {prompt_hint or 'High-impact cinematic viral Instagram Reel with crisp cuts, slow-mo, and transitions.'}

Attached audio candidates (in exact order 0..{len(parts)-1}):
{chr(10).join(cand_desc)}

Pick the candidate that hits HARDEST for a viral Reel:
- Most iconic/recognizable hook, chorus, or hard bass drop (NOT a boring bridge or quiet intro)
- Strong clear beat rhythm ideal for video cuts, flash/zoom transitions, and slow-mo reveals
- Clean opening (doesn't awkwardly cut right in the middle of a single word if avoidable)
Return `MusicWindowPick` JSON.
"""
            )
            client = genai.Client(api_key=settings.gemini_api_key)
            for model_name in _gemini_model_candidates(settings):
                try:
                    res = client.models.generate_content(
                        model=model_name,
                        contents=parts,
                        config=types.GenerateContentConfig(
                            response_mime_type="application/json",
                            response_schema=MusicWindowPick,
                            temperature=0.1,
                        ),
                    )
                    pick = MusicWindowPick.model_validate_json(res.text)
                    idx = max(0, min(len(candidates) - 1, int(pick.candidate_index)))
                    chosen_start = candidates[idx][0]
                    reasoning = (pick.reasoning or reasoning).strip()[:240]
                    break
                except Exception as exc:
                    logger.warning("Gemini music window picker failed on %s: %s", model_name, exc)

    safe_stem = re.sub(r"[^A-Za-z0-9_-]+", "_", audio_path.stem).strip("_")[:36] or "music"
    out_clip = work_dir / f"{safe_stem}_best_{int(round(target_dur))}s.mp3"
    _slice_audio_clip_hq(ffmpeg_exe, audio_path, out_clip, start_sec=chosen_start, duration_sec=target_dur)
    return PreparedMusicClip(
        original_path=audio_path,
        clip_path=out_clip,
        title=title,
        artist=artist,
        source=source,
        start_sec=chosen_start,
        duration_sec=round(target_dur, 2),
        full_duration_sec=round(full_dur, 2),
        reasoning=reasoning,
    )


def generate_invideo_caption_cues(
    settings: Settings,
    *,
    music_clip: PreparedMusicClip | None = None,
    video_assets: Sequence[EditMediaAsset] = (),
    mode: Literal["auto", "speech", "lyrics"] = "auto",
    music_start_on_timeline_sec: float = 0.0,
    language: Language = "hi",
    work_dir: Path,
) -> list[dict[str, Any]]:
    """Generate exact word-by-word `CueInput[]` dicts for invideo's `tl.captions.add(...)`."""
    resolved_mode = mode
    if resolved_mode == "auto":
        resolved_mode = "lyrics" if music_clip is not None else "speech"

    if resolved_mode == "lyrics" and music_clip is not None:
        try:
            track = AudioTrack(
                audio_id=f"local_{music_clip.clip_path.stem}",
                source="local",
                title=music_clip.title,
                artist=music_clip.artist or "Unknown",
                duration_ms=int(round(music_clip.duration_sec * 1000)),
                local_path=str(music_clip.clip_path),
                start_sec=0.0,
            )
            plan = extract_synced_lyrics_from_audio(
                settings,
                track,
                start_sec=0.0,
                duration_sec=music_clip.duration_sec,
                language=language,
                temp_dir=work_dir / "_lyrics",
            )
            cues_out: list[dict[str, Any]] = []
            offset = max(0.0, float(music_start_on_timeline_sec))
            for cue in plan.cues:
                st = round(offset + float(cue.start_sec), 2)
                en = round(offset + float(cue.end_sec), 2)
                if en <= st + 0.15 or not cue.text.strip():
                    continue
                words = [
                    {
                        "text": w.word.strip(),
                        "at": round(offset + float(w.start_sec), 2),
                        "end": round(max(offset + float(w.start_sec) + 0.05, offset + float(w.end_sec)), 2),
                    }
                    for w in cue.words
                    if w.word.strip()
                ]
                cues_out.append({"text": cue.text.strip(), "at": st, "end": en, "words": words})
            if cues_out:
                return cues_out
        except Exception as exc:
            logger.warning("Lyrics caption extraction failed, falling back to Gemini audio captions: %s", exc)

    # Direct Gemini 3.8 Flash multimodal audio transcription fallback / speech mode
    source_path: Path | None = None
    offset = 0.0
    if resolved_mode == "lyrics" and music_clip is not None:
        source_path = music_clip.clip_path
        offset = max(0.0, float(music_start_on_timeline_sec))
    elif video_assets:
        for asset in video_assets:
            if asset.kind == "video" and asset.has_audio:
                source_path = Path(asset.local_path)
                break
    if source_path is None or not source_path.exists() or not settings.has_gemini:
        return []

    ffmpeg_exe = resolve_ffmpeg_exe(settings)
    audio_tmp = work_dir / "_caption_audio.mp3"
    subprocess.run(
        [
            ffmpeg_exe,
            "-y",
            "-i",
            str(source_path),
            "-vn",
            "-c:a",
            "libmp3lame",
            "-b:a",
            "64k",
            "-ac",
            "1",
            "-ar",
            "16000",
            str(audio_tmp),
        ],
        capture_output=True,
        check=False,
    )
    if not audio_tmp.exists():
        return []

    client = genai.Client(api_key=settings.gemini_api_key)
    prompt = (
        "Transcribe ALL spoken words or sung lyrics cleanly in Romanized Hinglish/Punjabi/English (zero Devanagari/Gurmukhi script) "
        "into short 2-5 word captions with exact `start_sec` and `end_sec` timestamps (and per-word timings inside `words`). "
        "Skip pure instrumental/silent gaps. Return `SpeechCaptionPlan` JSON."
    )
    for model_name in _gemini_model_candidates(settings):
        try:
            res = client.models.generate_content(
                model=model_name,
                contents=[types.Part.from_bytes(data=audio_tmp.read_bytes(), mime_type="audio/mpeg"), prompt],
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=SpeechCaptionPlan,
                    temperature=0.1,
                ),
            )
            parsed = SpeechCaptionPlan.model_validate_json(res.text)
            cues_out = []
            for c in parsed.cues:
                st = round(offset + max(0.0, c.start_sec), 2)
                en = round(offset + max(c.start_sec + 0.25, c.end_sec), 2)
                if not c.text.strip():
                    continue
                words = [
                    {
                        "text": w.text.strip(),
                        "at": round(offset + max(0.0, w.start_sec), 2),
                        "end": round(offset + max(w.start_sec + 0.05, w.end_sec), 2),
                    }
                    for w in c.words
                    if w.text.strip()
                ]
                cues_out.append({"text": c.text.strip(), "at": st, "end": en, "words": words})
            return cues_out
        except Exception as exc:
            logger.warning("Gemini speech captions failed on %s: %s", model_name, exc)
    return []


class InvideoCli:
    """Thin JSON-mode wrapper around the official `invideo` CLI."""

    def __init__(self, executable: str, *, agent_name: str = "insta-reel-agent", default_timeout_sec: int = 180) -> None:
        self.executable = executable
        self.agent_name = agent_name
        self.default_timeout_sec = default_timeout_sec

    def _run(
        self,
        args: Sequence[str],
        *,
        timeout_sec: int | None = None,
        check: bool = True,
        json_mode: bool = True,
    ) -> tuple[int, Any, str, str]:
        cmd = [self.executable, *args]
        if json_mode and "--json" not in cmd:
            cmd.append("--json")
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_sec or self.default_timeout_sec,
            check=False,
        )
        stdout = proc.stdout or ""
        stderr = proc.stderr or ""
        payload = _extract_json_payload(stdout) if json_mode else stdout.strip()
        if check and proc.returncode != 0:
            err_detail = stderr.strip() or (json.dumps(payload)[:600] if isinstance(payload, dict) else stdout.strip()[:600])
            raise InvideoCliError(
                f"`invideo {' '.join(args[:3])}` failed (exit {proc.returncode}): {err_detail}",
                returncode=proc.returncode,
                payload=payload,
                stderr=stderr,
            )
        return proc.returncode, payload, stdout, stderr

    def auth_status(self) -> tuple[bool, str]:
        rc, _payload, stdout, stderr = self._run(["auth", "status"], check=False, json_mode=False, timeout_sec=30)
        msg = (stdout.strip() or stderr.strip()).splitlines()[0] if (stdout.strip() or stderr.strip()) else ""
        low = msg.lower()
        ok = rc == 0 and "aren't signed in" not in low and "not signed in" not in low
        return ok, msg

    def project_new(self, title: str) -> str:
        _, payload, _, _ = self._run(["project", "new", "--title", title], timeout_sec=60)
        url = _find_first_str(payload, ("url", "project_url"))
        if not url:
            raise InvideoCliError(f"`invideo project new` did not return a URL: {str(payload)[:400]}", payload=payload)
        return url

    def agent_register(self, project_url: str, *, model: str = "gemini-3.8-flash") -> dict[str, Any]:
        _, payload, _, _ = self._run(
            ["agent", "register", project_url, "--name", self.agent_name, "--model", model],
            timeout_sec=60,
        )
        return payload if isinstance(payload, dict) else {"raw": payload}

    def edit_new(
        self,
        project_url: str,
        *,
        name: str,
        width: int = REEL_WIDTH,
        height: int = REEL_HEIGHT,
        fps: int = REEL_FPS,
    ) -> tuple[str, str]:
        _, payload, _, _ = self._run(
            [
                "edit", "new", project_url,
                "--name", name, "--width", str(width), "--height", str(height), "--fps", str(fps),
                "--as", self.agent_name,
            ],
            timeout_sec=90,
        )
        edit_url = _find_first_str(payload, ("url", "edit_url", "timeline_url"))
        timeline_id = _find_first_str(payload, ("timeline_id", "id"))
        if not edit_url:
            raise InvideoCliError(f"`invideo edit new` did not return an edit URL: {str(payload)[:400]}", payload=payload)
        return edit_url, timeline_id

    def asset_upload_one(self, target_url: str, file_path: Path, *, timeline_id: str = "") -> dict[str, Any]:
        args = ["asset", "upload", target_url, str(file_path), "--as", self.agent_name]
        if timeline_id:
            args.extend(["--timeline", timeline_id])
        _, payload, _, _ = self._run(args, timeout_sec=300)
        return payload if isinstance(payload, dict) else {"raw": payload}

    def edit_show(self, edit_url: str) -> dict[str, Any]:
        _, payload, _, _ = self._run(["edit", "show", edit_url, "--as", self.agent_name], timeout_sec=60)
        return payload if isinstance(payload, dict) else {"raw": payload}

    def asset_show(self, project_or_edit_url: str) -> dict[str, Any]:
        _, payload, _, _ = self._run(["asset", "show", project_or_edit_url, "--as", self.agent_name], timeout_sec=60)
        return payload if isinstance(payload, dict) else {"raw": payload}

    def notebook_show(self, seq_url: str) -> dict[str, Any]:
        _, payload, _, _ = self._run(["notebook", "show", seq_url, "--as", self.agent_name], timeout_sec=60)
        return payload if isinstance(payload, dict) else {"raw": payload}

    def media_call(self, subcommand: str, asset_url: str) -> dict[str, Any]:
        rc, payload, _, _ = self._run(["media", subcommand, asset_url, "--as", self.agent_name], check=False, timeout_sec=120)
        if rc != 0:
            return {"ok": False, "error": str(payload)[:300]}
        return payload if isinstance(payload, dict) else {"raw": payload}

    def edit_script(
        self,
        edit_url: str,
        code_path: Path,
        *,
        mode: Literal["check", "plan", "apply"],
        timeline_id: str = "",
        idempotency_key: str = "",
    ) -> tuple[int, dict[str, Any]]:
        args = ["edit", "script", edit_url, "--code", f"@{code_path}", "--mode", mode, "--as", self.agent_name]
        if timeline_id:
            args.extend(["--timeline-id", timeline_id])
        if idempotency_key and mode == "apply":
            args.extend(["--idempotency-key", idempotency_key])
        rc, payload, _, stderr = self._run(args, check=False, timeout_sec=180)
        data = payload if isinstance(payload, dict) else {"raw": payload}
        if stderr.strip() and "stderr" not in data:
            data["stderr"] = stderr.strip()[:1200]
        return rc, data

    def edit_check(self, edit_url: str) -> dict[str, Any]:
        _, payload, _, _ = self._run(["edit", "check", edit_url, "--as", self.agent_name], check=False, timeout_sec=90)
        return payload if isinstance(payload, dict) else {"raw": payload}

    def edit_capture(self, edit_url: str, at_seconds: Sequence[float], out_dir: Path, *, timeline_id: str = "") -> list[Path]:
        out_dir.mkdir(parents=True, exist_ok=True)
        at_list = ",".join(f"{max(0.0, float(t)):.2f}" for t in list(at_seconds)[:12])
        args = ["edit", "capture", edit_url, "--at", at_list, "--out", str(out_dir), "--as", self.agent_name]
        if timeline_id:
            args.extend(["--timeline", timeline_id])
        self._run(args, check=False, timeout_sec=120)
        return sorted([p for p in out_dir.rglob("*") if p.is_file() and p.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}])

    def edit_export(
        self,
        edit_url: str,
        *,
        file_name: str,
        quality: str = "1080",
        fps: int = REEL_FPS,
        target_lufs: int = -14,
        encode_quality: str = "good",
        idempotency_key: str = "",
        timeline_id: str = "",
    ) -> dict[str, Any]:
        args = [
            "edit", "export", edit_url,
            "--format", "video", "--mode", "video",
            "--quality", str(quality), "--fps", str(fps),
            "--encode-quality", encode_quality, "--target-lufs", str(target_lufs),
            "--file-name", file_name,
            "--idempotency-key", idempotency_key or f"export-{uuid.uuid4().hex[:12]}",
            "--as", self.agent_name,
        ]
        if timeline_id:
            args.extend(["--timeline", timeline_id])
        _, payload, _, _ = self._run(args, timeout_sec=120)
        return payload if isinstance(payload, dict) else {"raw": payload}

    def status_wait(self, watch_url: str, *, timeout_sec: int = 360) -> dict[str, Any]:
        _, payload, _, _ = self._run(
            ["status", watch_url, "--wait", "--timeout", str(timeout_sec), "--as", self.agent_name],
            timeout_sec=timeout_sec + 60,
        )
        return payload if isinstance(payload, dict) else {"raw": payload}


def is_invideo_ready(settings: Settings) -> tuple[bool, str]:
    """Return (True, status_msg) when `invideo` CLI is installed and signed in on this machine."""
    try:
        exe = resolve_invideo_exe(settings)
    except InvideoCliError as exc:
        return False, str(exc)
    try:
        cli = InvideoCli(exe, agent_name=settings.invideo_agent_name)
        ok, msg = cli.auth_status()
        return ok, (msg or ("signed in" if ok else "not signed in"))
    except Exception as exc:
        return False, str(exc)


_INVIDEO_SDK_GUIDE = """
=== VERIFIED INVIDEO TYPESCRIPT EDIT SDK REFERENCE (ES module, `@iv/edit`) ===
You MUST return ONLY a valid TypeScript ES module (`export default () => { ... }`).
No markdown explanation before or after. No DOM/Node APIs. No `gen.*` paid calls.

Imports:
  import edit, { frames, seconds, time } from "@iv/edit";

Core Timeline API:
  const tl = edit.timeline(); // Active 1080x1920 30fps timeline (default tracks already exist: A-roll [V1 bottom], B-roll [V2 middle], Titles [V3 top]!)
  const items = edit.bin.items(); // Array of { id, name, kind, length, ... }
  tl.setDuration(frames(totalFrames));
  // CRITICAL TRACK LAYERING RULE (order ascending = bottom to top!):
  // Put main video clips on "A-roll" (NOT a newly created "Video" track, which would render ABOVE "Titles" and hide your text!).
  // Put Cinema Grade adjustment clip on "B-roll" (above A-roll, below Titles).
  // Put text overlays on "Titles" (always rendered ON TOP of video and grade!).
  const musicTrack = tl.track("Music", "audio");
  const sfxTrack = tl.track("SFX", "audio");
  const clip = tl.placeMedia(binItem, {
    track: "A-roll",
    at: frames(0),          // timeline start (Time)
    length: frames(60),     // clip duration on timeline (Time)
    sourceIn: seconds(1.0), // trim start inside source file
    fit: "cover",
    audio: true,            // false to mute clip's built-in audio!
    audioTrack: "Original Audio",
  });
  clip.fillFrame(); // Full 1080x1920 edge-to-edge coverage (zero black bars!)
  clip.resetSpeed().speed(0.5); // Slow-mo (0.5x = half speed, plays 2x longer!) or fast ramp (1.5x)! Check source length >= length * speed!
  clip.setAudioGain(-6);        // dB (negative = quieter)
  clip.setAudioFades(frames(6), frames(10));
  clip.animate({ zoom: [1.0, 1.07] }, { at: frames(0), over: clip.length, ease: "ease_out" });
  clip.fadeIn(frames(4));
  clip.fadeOut(frames(6));

Transitions (use exact names):
  tl.addTransition(leftClip, rightClip, "flash" | "cross_zoom" | "cross_zoom_blur" | "light_leak" | "light_leak_bokeh" | "shake_zoom" | "shake_flash" | "slide_blur" | "fade" | "blur" | "impact" | "wipe", { length: frames(6) });

Adjustment layer / LUT / Color (`GradeSettings` exact neutral scales!):
  const adj = tl.addAdjustment({ at: frames(0), end: frames(totalFrames), track: "B-roll" });
  const luts = edit.bin.luts();
  const lut = luts.find((l) => /cinema|film|teal|kodak|warm/i.test(l.name));
  if (lut) adj.applyLut(lut, { strength: 0.28 });
  // CRITICAL GRADE SCALE:
  //   0..1 sliders (NEUTRAL = 0.5, NOT 0!): exposure, contrast, brightness, highlights, shadows, saturation, vignette
  //     Mild cinematic boost -> contrast: 0.56, saturation: 0.54, highlights: 0.46, shadows: 0.53, vignette: 0.55
  //  -1..1 sliders (NEUTRAL = 0, NOT 0.5!): temperature, tint, vibrance, sharpness, hue, offset
  //     Mild warmth -> temperature: 0.04 (NEVER 0.5+ unless you want extreme orange tint!)
  adj.grade({ contrast: 0.56, saturation: 0.54, highlights: 0.46, shadows: 0.53, temperature: 0.03, vibrance: 0.05 });

Audio Effects (EXACT name is "eq", NOT "eq_8_band"!):
  const origAudioTrack = tl.track("Original Audio", "audio");
  origAudioTrack.addEffect("eq", {
    band1_type: "high_pass", band1_freq: 130, band1_bypass: false,
    band3_type: "bell", band3_freq: 210, band3_gain: 3.0, band3_q: 1.0, band3_bypass: false,
    band7_type: "high_shelf", band7_freq: 5500, band7_gain: -2.5, band7_bypass: false,
  });

Text Titles (clean, crisp, zero ugly pill boxes! Placed on "Titles" track ON TOP of video!):
  // `y` is px OR percentage string FROM FRAME CENTER ("-28%" = upper zone, "+32%" = lower zone; do NOT pass numeric 0.2!).
  // TextStyle does NOT have `letterSpacing` or `tracking`; shadow uses `offset: [x, y]` (NOT `x`/`y`!).
  const t = tl.addText("TITLE", {
    track: "Titles",
    at: frames(6),
    end: frames(84),
    y: "+30%",
    style: {
      fontSize: 60,
      color: "#FFFFFF",
      fontWeight: 800,
      align: "center",
      stroke: { color: "#000000", width: 4 },
      shadow: { color: "#000000EE", blur: 18, offset: [0, 4] },
    },
  });
  t.fadeIn(frames(4));
  t.fadeOut(frames(8));

Captions (when caption cues are supplied — exact API):
  tl.captions.add(
    [
      {
        text: "Sample line",
        at: seconds(1.0),
        end: seconds(2.5),
        words: [{ text: "Sample", at: seconds(1.0), end: seconds(1.7) }, { text: "line", at: seconds(1.7), end: seconds(2.5) }],
      },
    ],
    { animation: "highlight", highlightColor: "#FFE27A" }
  );

IMPORTANT RULES:
1. ZERO paid calls: NEVER import `@iv/gen` or call `gen.*` or `edit.bin.add` on stock libraries.
2. Keep clip source usage strictly inside each source asset's real duration (remember: if `speed(0.5)` plays half speed, `length: frames(90)` only consumes `45` frames = `1.5s` of source! If `speed(1.5)` plays faster, `length: frames(60)` consumes `90` frames = `3.0s` of source!).
3. Compute `totalFrames` precisely at 30fps (`target_duration_sec * 30`, e.g. `600` frames = `20.0s`).
4. MUSIC-FIRST SYNC: Align ALL major video cuts, slow-mo reveals, and transitions directly onto the EXACT music beat timestamps & drop offsets provided!
5. Make sure video clips are contiguous with zero black gaps from frame 0 to `totalFrames`.
6. Use `clip.fillFrame()` on every placed video clip so there are zero black bars (especially on mixed aspect-ratio clips!).
7. Never place titles across a person's face/head/turban — choose open sky or clean lower-third zone (`y: "+30%"` or `"-32%"`).
8. Return a concise summary object like `return { clips: placed.length, durationFrames: totalFrames };`.
"""


def _probe_uploaded_assets(
    cli: InvideoCli,
    project_url: str,
    edit_url: str,
    uploaded_names: dict[str, str],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Inspect bin items and probe audio beats/sections/loudness/onsets via uploaded sequence URLs."""
    show_data = cli.edit_show(edit_url)
    bin_items = _find_bin_items(show_data)
    asset_show_data = cli.asset_show(project_url)
    seq_assets = _find_sequence_assets(asset_show_data)
    if not bin_items:
        bin_items = seq_assets

    audio_analysis: dict[str, Any] = {}
    music_stems = {Path(name).stem.lower() for name, role in uploaded_names.items() if role == "music"}
    for seq in seq_assets:
        name = str(seq.get("name") or "")
        asset_url = str(seq.get("url") or "")
        kind = str(seq.get("kind") or "").lower()
        stem = Path(name.replace("\\", "/")).stem.lower()
        if not asset_url:
            continue
        is_music = stem in music_stems or (kind == "audio" and "sfx" not in stem and "bass_hit" not in stem and "whoosh" not in stem)
        if is_music:
            beats = cli.media_call("audio.beats", asset_url)
            sections = cli.media_call("audio.sections", asset_url)
            loudness = cli.media_call("audio.loudness", asset_url)
            onsets = cli.media_call("audio.onsets", asset_url)
            audio_analysis[stem or name] = {
                "url": asset_url,
                "beats": beats,
                "sections": sections,
                "loudness": loudness,
                "onsets": onsets,
            }
        elif kind == "video" and len(audio_analysis) < 4:
            audio_analysis[stem or name] = {"url": asset_url, "loudness": cli.media_call("audio.loudness", asset_url)}
    return bin_items, audio_analysis


def _generate_invideo_script(
    settings: Settings,
    *,
    prompt_instructions: str,
    target_duration_sec: float,
    video_assets: Sequence[EditMediaAsset],
    prepared_music: PreparedMusicClip | None,
    sfx_files: Sequence[Path],
    bin_items: Sequence[dict[str, Any]],
    audio_analysis: dict[str, Any],
    proxy_parts: Sequence[types.Part],
    caption_cues: Sequence[dict[str, Any]] = (),
    existing_timeline_json: str = "",
    previous_script: str = "",
    error_feedback: str = "",
) -> tuple[str, str]:
    client = genai.Client(api_key=settings.gemini_api_key)

    asset_lines = [
        f"- id={m.media_id} | file={m.filename} | kind={m.kind} | dur={m.duration_sec:.2f}s | {m.width}x{m.height} | has_audio={m.has_audio}"
        for m in video_assets
    ]
    music_block = "None"
    if prepared_music is not None:
        music_block = (
            f"- file={prepared_music.clip_path.name} (title={prepared_music.title!r}, "
            f"clip_duration={prepared_music.duration_sec:.2f}s, sliced from {prepared_music.start_sec:.2f}s of {prepared_music.full_duration_sec:.2f}s track)\n"
            f"  Why selected: {prepared_music.reasoning}"
        )
        if prepared_music.duration_sec < target_duration_sec - 0.5:
            lead = round(target_duration_sec - prepared_music.duration_sec, 2)
            music_block += (
                f"\n  CRITICAL TIMING: Music clip is {prepared_music.duration_sec:.1f}s inside a {target_duration_sec:.1f}s Reel! "
                f"Play the atmospheric intro/hook (e.g. `0.0s -> {lead:.1f}s` = `frames({int(round(lead*REEL_FPS))})`) with subtle original audio or slow-mo buildup, "
                f"then DROP the full `{prepared_music.clip_path.name}` clip at `at: frames({int(round(lead*REEL_FPS))})` through frame `{int(round(target_duration_sec*REEL_FPS))}` "
                f"(add smooth fade-out near end, and sync ALL beats from `audio_analysis` offset by `+{lead:.2f}s` onto the timeline!)."
            )
    sfx_lines = [f"- {p.name} (sfx)" for p in sfx_files]

    caption_block = ""
    if caption_cues:
        caption_block = f"""
=== CAPTIONS TO INJECT (`tl.captions.add`) ===
Include these exact timed caption cues in the script via `tl.captions.add(cues, {{ animation: "highlight", highlightColor: "#FFE27A" }})`:
{json.dumps(list(caption_cues), indent=2)[:8000]}
"""

    existing_block = ""
    if existing_timeline_json:
        existing_block = f"""
=== POST-EDIT MODE (EXISTING TIMELINE TO MODIFY) ===
Modify this existing timeline cleanly (replace Music track with the newly uploaded music clip, re-sync cuts/SFX/sourceIn if requested, and/or add captions without breaking existing footage!):
{existing_timeline_json[:10000]}
"""

    repair_block = ""
    if previous_script and error_feedback:
        repair_block = f"""
=== REPAIR REQUEST ===
Your previous TypeScript script failed checking or visual QA. Fix EVERY issue below and return the complete corrected ES module.

Issues / Diagnostics:
{error_feedback[:4000]}

Previous Script:
```ts
{previous_script[:18000]}
```
"""

    prompt = f"""
You are a senior commercial film & Instagram Reels editor writing an autonomous invideo TypeScript edit script (`@iv/edit`).
Watch EVERY attached video proxy carefully (top-left white timestamp badges) and build a WOW-factor {target_duration_sec:.1f}s (`{int(round(target_duration_sec * REEL_FPS))}` frames at 30fps) vertical `1080x1920` reel.

USER EDIT REQUEST:
{prompt_instructions or f"Create a breathtaking {target_duration_sec:.0f}s cinematic beat-synced reel with dynamic cuts, slow-mo, transitions, cohesive color grade, and crisp audio mix."}

LOCAL MEDIA ASSETS (already uploaded into `edit.bin.items()`):
{chr(10).join(asset_lines) or 'None'}
Selected Music (ALREADY analyzed — edit the video to MATCH this music FIRST!):
{music_block}
SFX files:
{chr(10).join(sfx_lines) or 'None'}

INVIDEO BIN ITEMS JSON (`edit.bin.items()`):
{json.dumps(list(bin_items), indent=2)[:8000]}

INVIDEO MUSIC-FIRST AUDIO ANALYSIS (`audio.beats`, `audio.sections`, `audio.onsets`, `audio.loudness`):
{json.dumps(audio_analysis, indent=2)[:12000]}
{caption_block}
{existing_block}

CREATIVE DIRECTION (MUSIC-FIRST PRO EDIT):
1. Study ALL attached video proxies first — choose the sharpest expressions, gestures, movements, and scenic peaks (cut out dead starts, awkward pauses, or blurry whip frames).
2. MUSIC-FIRST SYNC: Every major cut, transition (`flash`, `shake_flash`, `cross_zoom_blur`, `light_leak`, `shake_zoom`, `slide_blur`), slow-mo beat reveal (`speed(0.55–0.75)`), and fast energy punch (`speed(1.25–1.5)`) MUST land directly on the music's beat/onset/section timestamps (shifted by the music clip's timeline start offset if the music enters after an intro hook!).
3. Mix clips rhythmically using ALL uploaded clips with intentional pacing (hook -> buildup -> hard beat drop -> tight multi-beat cuts -> smooth slow-mo hero moment -> crisp outro hold).
4. Apply a cohesive cinema grade on `"B-roll"` (subtle LUT + balanced `contrast: 0.56`, `saturation: 0.53`, `temperature: 0.03`, `vignette: 0.54`, ZERO heavy orange tint).
5. Respect human subjects & faces: NEVER cover faces/heads/turbans with titles! Place any short uppercase title only in open clean space (`y: "+30%"` or `"-32%"`) or keep it super minimal if the shot is portrait-dominant.
6. Keep original clip audio subtle/muted under the music during slow-mo or fast-speed cuts (mute heavily speed-changed clips so audio never sounds robotic/warped!).
7. If SFX files are uploaded, fire them right on the main drop & key transitions (`-4` to `-8` dB).
8. ZERO paid calls (`@iv/gen` forbidden; `credits_new` MUST remain `0`).

{_INVIDEO_SDK_GUIDE}
{repair_block}

Output ONLY the complete TypeScript ES module code (no explanations).
"""
    contents: list[object] = [*proxy_parts, prompt]
    last_err: Exception | None = None
    for model_name in _gemini_model_candidates(settings):
        try:
            cfg_kwargs: dict[str, object] = {"temperature": 0.25}
            use_thinking = True
            for _attempt in range(2):
                try:
                    if use_thinking:
                        cfg_kwargs["thinking_config"] = types.ThinkingConfig(thinking_budget=2048)
                    else:
                        cfg_kwargs.pop("thinking_config", None)
                    res = client.models.generate_content(
                        model=model_name,
                        contents=contents,
                        config=types.GenerateContentConfig(**cfg_kwargs),  # type: ignore[arg-type]
                    )
                    code = extract_ts_code(res.text or "")
                    if "export default" not in code or "@iv/edit" not in code:
                        raise ValueError(f"Model {model_name} returned invalid edit script.")
                    return code, model_name
                except Exception as exc:
                    if use_thinking and "thinking" in str(exc).lower():
                        use_thinking = False
                        continue
                    raise
        except Exception as exc:
            last_err = exc
            logger.warning("invideo script gen failed on %s: %s", model_name, exc)
    raise RuntimeError(f"Gemini failed to generate invideo edit script: {last_err}")


def _inspect_captured_frames(
    settings: Settings,
    frames: Sequence[Path],
    *,
    prompt_instructions: str,
    target_duration_sec: float,
) -> VisualQaReview:
    if not frames:
        return VisualQaReview(looks_polished=True, needs_fix=False)
    client = genai.Client(api_key=settings.gemini_api_key)
    parts: list[object] = []
    for p in list(frames)[:6]:
        try:
            mime = "image/png" if p.suffix.lower() == ".png" else "image/jpeg"
            parts.append(types.Part.from_bytes(data=p.read_bytes(), mime_type=mime))
        except OSError:
            continue
    if not parts:
        return VisualQaReview(looks_polished=True, needs_fix=False)
    parts.append(
        f"""
Inspect these rendered 9:16 vertical frames from our {target_duration_sec:.1f}s invideo edit.
User goal: {prompt_instructions or 'Cinematic high-impact Instagram Reel.'}

Check rigorously for real visual defects:
1. Title/caption readability (is text washed out over bright background?)
2. Face/head obstruction (is any text overlapping a person's face, eyes, or turban?)
3. Framing / black bars / sideways rotation / cropped subject
4. Solid black/blank frames or extreme unnatural orange/green tint

Only set `needs_fix = true` if there is a clear defect that hurts viewer quality.
Return `VisualQaReview` JSON with concrete `fix_instructions`.
"""
    )
    for model_name in _gemini_model_candidates(settings):
        try:
            res = client.models.generate_content(
                model=model_name,
                contents=parts,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=VisualQaReview,
                    temperature=0.1,
                ),
            )
            return VisualQaReview.model_validate_json(res.text)
        except Exception as exc:
            logger.warning("Visual QA failed on %s: %s", model_name, exc)
    return VisualQaReview(looks_polished=True, needs_fix=False)


def _download_file(url: str, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    with httpx.stream("GET", url, follow_redirects=True, timeout=180.0) as resp:
        resp.raise_for_status()
        with open(dest, "wb") as f:
            for chunk in resp.iter_bytes():
                f.write(chunk)
    return dest


def _prepare_music_asset(
    settings: Settings,
    *,
    custom_music_paths: Sequence[Path] | None,
    song_query: str,
    target_duration_sec: float,
    music_clip_duration_sec: float | None,
    prompt_instructions: str,
    work_dir: Path,
) -> PreparedMusicClip | None:
    """Resolve user music file OR song name query, then pick best clip window if longer."""
    music_files = [Path(p) for p in (custom_music_paths or []) if Path(p).exists() and Path(p).suffix.lower() in _AUDIO_EXTS]
    raw_music_path: Path | None = None
    title = ""
    artist = ""
    source = "local"

    if music_files:
        raw_music_path = music_files[0]
        title = raw_music_path.stem
    elif song_query.strip():
        resolved = resolve_music_by_query(settings, song_query, work_dir / "_music_search")
        if resolved:
            raw_music_path, track = resolved
            title = track.title
            artist = track.artist
            source = track.source

    if raw_music_path is None:
        return None

    clip_len = float(music_clip_duration_sec) if music_clip_duration_sec and music_clip_duration_sec > 0 else float(target_duration_sec)
    clip_len = min(clip_len, float(target_duration_sec))
    return select_best_music_window(
        settings,
        raw_music_path,
        clip_duration_sec=clip_len,
        work_dir=work_dir / "_music_slice",
        prompt_hint=prompt_instructions,
        title=title,
        artist=artist,
        source=source,
    )


def _run_script_qa_export(
    cli: InvideoCli,
    settings: Settings,
    *,
    project_url: str,
    edit_url: str,
    timeline_id: str,
    title: str,
    stamp: str,
    edit_dir: Path,
    tmp_dir: Path,
    frames_dir: Path,
    dur_target: float,
    instructions: str,
    probed_assets: Sequence[EditMediaAsset],
    prepared_music: PreparedMusicClip | None,
    sfx_files: Sequence[Path],
    bin_items: Sequence[dict[str, Any]],
    audio_analysis: dict[str, Any],
    proxy_parts: Sequence[types.Part],
    caption_cues: Sequence[dict[str, Any]],
    existing_timeline_json: str = "",
    notify_telegram: bool | None = None,
    max_script_attempts: int = 4,
    max_qa_repairs: int = 1,
) -> dict[str, object]:
    script_path = edit_dir / "edit_script.ts"
    current_code = ""
    model_used = settings.gemini_video_editor_model
    error_feedback = ""
    credits_used = 0.0
    applied_ok = False
    apply_payload: dict[str, Any] = {}

    for attempt in range(1, max_script_attempts + 1):
        current_code, model_used = _generate_invideo_script(
            settings,
            prompt_instructions=instructions,
            target_duration_sec=dur_target,
            video_assets=probed_assets,
            prepared_music=prepared_music,
            sfx_files=sfx_files,
            bin_items=bin_items,
            audio_analysis=audio_analysis,
            proxy_parts=proxy_parts,
            caption_cues=caption_cues,
            existing_timeline_json=existing_timeline_json,
            previous_script=current_code if attempt > 1 else "",
            error_feedback=error_feedback if attempt > 1 else "",
        )
        script_path.write_text(current_code, encoding="utf-8")

        rc_chk, chk_payload = cli.edit_script(edit_url, script_path, mode="check", timeline_id=timeline_id)
        chk_diags = _collect_script_diagnostics(chk_payload)
        if rc_chk != 0 or chk_diags:
            error_feedback = f"check mode failed (attempt {attempt}):\n" + "\n".join(chk_diags or [json.dumps(chk_payload)[:1500]])
            logger.warning("invideo check failed on attempt %d: %s", attempt, error_feedback[:400])
            continue

        rc_plan, plan_payload = cli.edit_script(edit_url, script_path, mode="plan", timeline_id=timeline_id)
        plan_credits = _extract_credits_new(plan_payload)
        if rc_plan != 0:
            plan_diags = _collect_script_diagnostics(plan_payload)
            error_feedback = f"plan mode failed (attempt {attempt}):\n" + "\n".join(plan_diags or [json.dumps(plan_payload)[:1500]])
            continue
        if not settings.invideo_allow_paid_credits and plan_credits > 0.0:
            error_feedback = (
                f"SAFETY BLOCK: plan requested {plan_credits} paid invideo credits! "
                "Remove ALL paid stock/generation calls so credits_new is strictly 0."
            )
            continue

        rc_app, apply_payload = cli.edit_script(
            edit_url, script_path, mode="apply", timeline_id=timeline_id,
            idempotency_key=f"insta-agent-apply-{stamp}-a{attempt}",
        )
        if rc_app != 0:
            app_diags = _collect_script_diagnostics(apply_payload)
            error_feedback = f"apply mode failed (attempt {attempt}):\n" + "\n".join(app_diags or [json.dumps(apply_payload)[:1500]])
            continue

        credits_used = _extract_credits_new(apply_payload)
        applied_ok = True
        break

    if not applied_ok:
        return {
            "status": "SCRIPT_FAILED",
            "engine": "invideo",
            "project_url": project_url,
            "edit_url": edit_url,
            "script_path": str(script_path),
            "error": error_feedback[:1200],
        }

    # Visual QA loop (`capture` -> Gemini Vision -> optional repair with retry)
    qa_review = VisualQaReview()
    qa_times = [round(t, 2) for t in (0.5, min(2.0, dur_target * 0.12), dur_target * 0.35, dur_target * 0.65, max(0.5, dur_target - 1.4))]
    for qa_round in range(max_qa_repairs + 1):
        round_dir = frames_dir / f"round_{qa_round}"
        captured = cli.edit_capture(edit_url, qa_times, round_dir, timeline_id=timeline_id)
        qa_review = _inspect_captured_frames(settings, captured, prompt_instructions=instructions, target_duration_sec=dur_target)
        if not qa_review.needs_fix or qa_round >= max_qa_repairs:
            break
        repair_msg = "VISUAL QA DEFECTS FOUND:\n" + "\n".join(f"- {x}" for x in qa_review.issues) + f"\nFIX:\n{qa_review.fix_instructions}"
        qa_applied = False
        qa_code = current_code
        for qa_try in range(2):
            repaired_code, model_used = _generate_invideo_script(
                settings,
                prompt_instructions=instructions,
                target_duration_sec=dur_target,
                video_assets=probed_assets,
                prepared_music=prepared_music,
                sfx_files=sfx_files,
                bin_items=bin_items,
                audio_analysis=audio_analysis,
                proxy_parts=proxy_parts,
                caption_cues=caption_cues,
                existing_timeline_json=existing_timeline_json,
                previous_script=qa_code,
                error_feedback=repair_msg,
            )
            repaired_path = edit_dir / f"edit_script_qa{qa_round + 1}_t{qa_try + 1}.ts"
            repaired_path.write_text(repaired_code, encoding="utf-8")
            rc_c, c_pay = cli.edit_script(edit_url, repaired_path, mode="check", timeline_id=timeline_id)
            if rc_c != 0:
                diags = _collect_script_diagnostics(c_pay)
                repair_msg = "QA repair check failed:\n" + "\n".join(diags or [json.dumps(c_pay)[:1200]])
                qa_code = repaired_code
                continue
            rc_p, p_pay = cli.edit_script(edit_url, repaired_path, mode="plan", timeline_id=timeline_id)
            if rc_p != 0 or (not settings.invideo_allow_paid_credits and _extract_credits_new(p_pay) > 0.0):
                repair_msg = f"QA repair plan failed (rc={rc_p}, credits={_extract_credits_new(p_pay)}): {json.dumps(p_pay)[:800]}"
                qa_code = repaired_code
                continue
            rc_a, a_pay = cli.edit_script(
                edit_url, repaired_path, mode="apply", timeline_id=timeline_id,
                idempotency_key=f"insta-agent-qa-{stamp}-r{qa_round + 1}-t{qa_try + 1}",
            )
            if rc_a == 0:
                current_code = repaired_code
                script_path = repaired_path
                apply_payload = a_pay
                qa_applied = True
                break
            repair_msg = f"QA repair apply failed: {json.dumps(a_pay)[:800]}"
            qa_code = repaired_code
        if not qa_applied:
            logger.warning("QA repair round %d could not apply; keeping previous timeline.", qa_round + 1)

    timeline_check = cli.edit_check(edit_url)
    export_name = re.sub(r"[^A-Za-z0-9_-]+", "_", title).strip("_")[:48] or f"AI_Reel_Edit_{stamp}"
    exp_start = cli.edit_export(
        edit_url,
        file_name=export_name,
        quality=settings.invideo_export_quality,
        fps=REEL_FPS,
        target_lufs=-14,
        encode_quality="good",
        idempotency_key=f"export-{stamp}-{uuid.uuid4().hex[:8]}",
        timeline_id=timeline_id,
    )
    watch_url = _find_first_str(exp_start, ("watch_url", "url"))
    final_status = cli.status_wait(watch_url, timeout_sec=360) if watch_url else exp_start
    download_url = _extract_export_download_url(final_status)
    if not download_url and watch_url:
        final_status = cli.notebook_show(watch_url)
        download_url = _extract_export_download_url(final_status)
    if not download_url:
        return {
            "status": "EXPORT_FAILED",
            "engine": "invideo",
            "project_url": project_url,
            "edit_url": edit_url,
            "watch_url": watch_url,
            "error": f"Export completed without a download URL: {json.dumps(final_status)[:600]}",
        }

    out_video = edit_dir / f"{export_name}.mp4"
    _download_file(download_url, out_video)
    mp4_info = verify_mp4(out_video, settings)
    shutil.rmtree(tmp_dir, ignore_errors=True)

    music_meta = (
        {
            "title": prepared_music.title,
            "artist": prepared_music.artist,
            "source": prepared_music.source,
            "start_sec": prepared_music.start_sec,
            "duration_sec": prepared_music.duration_sec,
            "full_duration_sec": prepared_music.full_duration_sec,
            "reasoning": prepared_music.reasoning,
        }
        if prepared_music
        else None
    )
    meta_path = edit_dir / "edit_metadata.json"
    meta_payload = {
        "engine": "invideo",
        "model_used": model_used,
        "project_url": project_url,
        "edit_url": edit_url,
        "watch_url": watch_url,
        "credits_used": credits_used,
        "music": music_meta,
        "captions_count": len(caption_cues),
        "script_path": str(script_path),
        "video_path": str(out_video),
        "mp4_info": mp4_info,
        "timeline_check": timeline_check,
        "qa_review": qa_review.model_dump(),
        "apply_summary": apply_payload,
    }
    meta_path.write_text(json.dumps(meta_payload, indent=2), encoding="utf-8")

    should_notify = settings.has_telegram if notify_telegram is None else notify_telegram
    telegram_delivered: bool | None = None
    if should_notify and settings.has_telegram:
        music_line = f"\nMusic: {prepared_music.title} ({prepared_music.start_sec:.1f}s, {prepared_music.duration_sec:.1f}s)" if prepared_music else ""
        caption = (
            f"🎬 [AI invideo Edit · {model_used}]{music_line}\n"
            f"Watch: {watch_url}\n"
            f"Edit: {project_url}\n"
            f"Credits used: {credits_used}"
        )
        telegram_delivered = send_telegram_video(settings, out_video, caption=caption)
        if not telegram_delivered:
            send_telegram_message(settings, caption)

    return {
        "status": "EDITED",
        "engine": "invideo",
        "model_used": model_used,
        "project_url": project_url,
        "edit_url": edit_url,
        "watch_url": watch_url,
        "video_path": str(out_video),
        "script_path": str(script_path),
        "meta_path": str(meta_path),
        "credits_used": credits_used,
        "music": music_meta,
        "captions_count": len(caption_cues),
        "duration_sec": mp4_info["duration_sec"],
        "mp4_info": mp4_info,
        "timeline_check": timeline_check,
        "qa_review": qa_review.model_dump(),
        "telegram_delivered": telegram_delivered,
    }


def _normalize_media_to_9_16(
    ffmpeg_exe: str,
    media_items: Sequence[tuple[Literal["video", "image"], Path]],
    probed_assets: Sequence[EditMediaAsset],
    work_dir: Path,
) -> tuple[list[tuple[Literal["video", "image"], Path]], list[EditMediaAsset]]:
    """Pre-crop wider-than-9:16 videos/images to native 1080x1920 so invideo zoom animations never letterbox."""
    from PIL import Image, ImageOps

    out_media: list[tuple[Literal["video", "image"], Path]] = []
    out_probed: list[EditMediaAsset] = []
    norm_dir = work_dir / "_vertical_9x16"

    for (kind, path), asset in zip(media_items, probed_assets):
        w, h = int(asset.width or 0), int(asset.height or 0)
        aspect = (w / h) if (w > 0 and h > 0) else 0.0
        # Leave native 9:16 (and slightly wider portrait shots up to ~2:3) untouched.
        if aspect <= 0.65:
            out_media.append((kind, path))
            out_probed.append(asset)
            continue

        norm_dir.mkdir(parents=True, exist_ok=True)
        try:
            if kind == "image":
                dst = norm_dir / f"{path.stem}_9x16.jpg"
                with Image.open(path) as im:
                    im = ImageOps.exif_transpose(im).convert("RGB")
                    fitted = ImageOps.fit(
                        im, (REEL_WIDTH, REEL_HEIGHT), method=Image.Resampling.LANCZOS, centering=(0.5, 0.5)
                    )
                    fitted.save(dst, format="JPEG", quality=92)
                updated = probe_media_asset(ffmpeg_exe, dst, kind="image", media_id=asset.media_id)
                out_media.append((kind, dst))
                out_probed.append(updated)
                logger.info("Pre-cropped image %s (%dx%d) -> 1080x1920", path.name, w, h)
                continue

            dst = norm_dir / f"{path.stem}_9x16.mp4"
            vf = (
                f"scale={REEL_WIDTH}:{REEL_HEIGHT}:force_original_aspect_ratio=increase:flags=lanczos,"
                f"crop={REEL_WIDTH}:{REEL_HEIGHT}"
            )
            cmd = [
                ffmpeg_exe, "-y", "-loglevel", "error", "-i", str(path),
                "-vf", vf,
                "-c:v", "libx264", "-preset", "fast", "-crf", "19", "-pix_fmt", "yuv420p",
            ]
            if asset.has_audio:
                cmd.extend(["-c:a", "aac", "-b:a", "192k"])
            else:
                cmd.append("-an")
            cmd.extend(["-movflags", "+faststart", str(dst)])
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
            if proc.returncode != 0 or not dst.exists() or dst.stat().st_size == 0:
                logger.warning("9:16 pre-crop failed for %s (%s); keeping original.", path.name, (proc.stderr or "")[:200])
                out_media.append((kind, path))
                out_probed.append(asset)
                continue
            updated = probe_media_asset(ffmpeg_exe, dst, kind="video", media_id=asset.media_id)
            out_media.append((kind, dst))
            out_probed.append(updated)
            logger.info("Pre-cropped video %s (%dx%d) -> %dx%d", path.name, w, h, updated.width, updated.height)
        except Exception as exc:
            logger.warning("9:16 pre-crop error for %s (%s); keeping original.", path.name, exc)
            out_media.append((kind, path))
            out_probed.append(asset)

    return out_media, out_probed


def run_invideo_editor_pipeline(
    settings: Settings,
    *,
    media_paths: Sequence[Path] = (),
    custom_music_paths: Sequence[Path] | None = None,
    song_query: str = "",
    sfx_paths: Sequence[Path] | None = None,
    text_instructions: Sequence[str] | None = None,
    target_duration_sec: float = 20.0,
    music_clip_duration_sec: float | None = None,
    add_captions: bool = False,
    captions_mode: Literal["auto", "speech", "lyrics"] = "auto",
    captions_language: Language = "hi",
    project_title: str = "",
    notify_telegram: bool | None = None,
    max_script_attempts: int = 4,
    max_qa_repairs: int = 1,
) -> dict[str, object]:
    """Run the autonomous music-first Gemini 3.8 Flash + invideo CLI editor end-to-end."""
    if not settings.has_gemini:
        return {"status": "ERROR", "engine": "invideo", "error": "GEMINI_API_KEY is required."}

    valid_media: list[tuple[Literal["video", "image"], Path]] = []
    for raw_p in media_paths:
        p = Path(raw_p)
        if not p.exists():
            continue
        kind: Literal["video", "image"] = "image" if p.suffix.lower() in _IMAGE_EXTS else "video"
        valid_media.append((kind, p))
    if not valid_media:
        return {"status": "NO_MEDIA", "engine": "invideo", "error": "No valid media files provided."}

    sfx_files = [Path(p) for p in (sfx_paths or []) if Path(p).exists() and Path(p).suffix.lower() in _AUDIO_EXTS]
    instructions = " ".join(s.strip() for s in (text_instructions or []) if s and s.strip()).strip()
    dur_target = max(4.0, min(90.0, float(target_duration_sec or 20.0)))

    try:
        cli = InvideoCli(resolve_invideo_exe(settings), agent_name=settings.invideo_agent_name)
    except InvideoCliError as exc:
        return {"status": "CLI_MISSING", "engine": "invideo", "error": str(exc)}

    signed_in, auth_msg = cli.auth_status()
    if not signed_in:
        return {
            "status": "AUTH_REQUIRED",
            "engine": "invideo",
            "error": (
                f"invideo CLI is not signed in ({auth_msg or 'no session'}). "
                "Run `invideo auth login` once on this machine (or `INVIDEO_NO_BROWSER=1 invideo auth login` on a VPS)."
            ),
        }

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    edit_dir = settings.output_dir / f"invideo_edit_{settings.account_key}_{stamp}"
    tmp_dir = edit_dir / "_tmp"
    frames_dir = edit_dir / "_qa_frames"
    edit_dir.mkdir(parents=True, exist_ok=True)
    tmp_dir.mkdir(parents=True, exist_ok=True)

    # STEP 1 (MUSIC-FIRST): resolve music file or song name & slice best clip BEFORE editing!
    prepared_music = _prepare_music_asset(
        settings,
        custom_music_paths=custom_music_paths,
        song_query=song_query,
        target_duration_sec=dur_target,
        music_clip_duration_sec=music_clip_duration_sec,
        prompt_instructions=instructions,
        work_dir=tmp_dir,
    )

    ffmpeg_exe = resolve_ffmpeg_exe(settings)
    probed_assets: list[EditMediaAsset] = [
        probe_media_asset(ffmpeg_exe, p, kind=kind, media_id=f"m{i + 1}")
        for i, (kind, p) in enumerate(valid_media)
    ]
    valid_media, probed_assets = _normalize_media_to_9_16(ffmpeg_exe, valid_media, probed_assets, tmp_dir)

    # Optional Gemini/MMS-300M caption cues
    caption_cues: list[dict[str, Any]] = []
    if add_captions:
        music_lead = max(0.0, dur_target - prepared_music.duration_sec) if prepared_music else 0.0
        caption_cues = generate_invideo_caption_cues(
            settings,
            music_clip=prepared_music,
            video_assets=probed_assets,
            mode=captions_mode,
            music_start_on_timeline_sec=music_lead,
            language=captions_language,
            work_dir=tmp_dir,
        )

    # Build compact timecoded analysis proxies for ALL uploaded clips (up to 8, 18MB cap)
    proxy_font = settings.assets_dir / "fonts" / "DMSans-Medium.ttf"
    proxy_parts: list[types.Part] = []
    proxy_bytes = 0
    for idx, asset in enumerate(probed_assets[:8]):
        if asset.kind != "video":
            try:
                proxy_parts.append(types.Part.from_bytes(data=Path(asset.local_path).read_bytes(), mime_type="image/jpeg"))
            except OSError:
                pass
            continue
        proxy_path = tmp_dir / f"_proxy_{idx}_{asset.media_id}.mp4"
        built = build_video_analysis_proxy(
            ffmpeg_exe, Path(asset.local_path), proxy_path,
            font_path=proxy_font if proxy_font.exists() else None, max_bytes=4_000_000,
        )
        if built and built.exists():
            raw = built.read_bytes()
            if proxy_bytes + len(raw) <= 18_000_000:
                proxy_bytes += len(raw)
                proxy_parts.append(types.Part.from_bytes(data=raw, mime_type="video/mp4"))

    title = project_title.strip() or f"AI Reel Edit ({stamp})"
    project_url = cli.project_new(title)
    cli.agent_register(project_url, model=settings.gemini_video_editor_model)
    edit_url, timeline_id = cli.edit_new(
        project_url, name=f"AI Edit {int(round(dur_target))}s",
        width=REEL_WIDTH, height=REEL_HEIGHT, fps=REEL_FPS,
    )

    uploaded_roles: dict[str, str] = {}
    # Upload MUSIC first so its beats/sections are immediately ready to probe
    if prepared_music is not None:
        cli.asset_upload_one(edit_url, prepared_music.clip_path, timeline_id=timeline_id)
        uploaded_roles[prepared_music.clip_path.name] = "music"
    for _, p in valid_media:
        cli.asset_upload_one(edit_url, p, timeline_id=timeline_id)
        uploaded_roles[p.name] = "media"
    for p in sfx_files:
        cli.asset_upload_one(edit_url, p, timeline_id=timeline_id)
        uploaded_roles[p.name] = "sfx"

    bin_items, audio_analysis = _probe_uploaded_assets(cli, project_url, edit_url, uploaded_roles)

    return _run_script_qa_export(
        cli, settings,
        project_url=project_url, edit_url=edit_url, timeline_id=timeline_id,
        title=title, stamp=stamp, edit_dir=edit_dir, tmp_dir=tmp_dir, frames_dir=frames_dir,
        dur_target=dur_target, instructions=instructions,
        probed_assets=probed_assets, prepared_music=prepared_music, sfx_files=sfx_files,
        bin_items=bin_items, audio_analysis=audio_analysis, proxy_parts=proxy_parts,
        caption_cues=caption_cues, notify_telegram=notify_telegram,
        max_script_attempts=max_script_attempts, max_qa_repairs=max_qa_repairs,
    )


def run_invideo_post_edit(
    settings: Settings,
    *,
    edit_url: str,
    custom_music_paths: Sequence[Path] | None = None,
    song_query: str = "",
    music_clip_duration_sec: float | None = None,
    add_captions: bool = False,
    captions_mode: Literal["auto", "speech", "lyrics"] = "auto",
    captions_language: Language = "hi",
    resync_cuts: bool = True,
    text_instructions: Sequence[str] | None = None,
    target_duration_sec: float = 20.0,
    notify_telegram: bool | None = None,
) -> dict[str, object]:
    """Post-edit an existing invideo timeline to swap/add music and/or inject Gemini captions."""
    if not settings.has_gemini:
        return {"status": "ERROR", "engine": "invideo", "error": "GEMINI_API_KEY is required."}
    try:
        cli = InvideoCli(resolve_invideo_exe(settings), agent_name=settings.invideo_agent_name)
    except InvideoCliError as exc:
        return {"status": "CLI_MISSING", "engine": "invideo", "error": str(exc)}
    signed_in, auth_msg = cli.auth_status()
    if not signed_in:
        return {"status": "AUTH_REQUIRED", "engine": "invideo", "error": f"invideo CLI not signed in ({auth_msg})."}

    # Derive project URL from edit URL (`.../tree/main/seq-...`)
    project_url = edit_url.split("/tree/")[0] if "/tree/" in edit_url else edit_url
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    edit_dir = settings.output_dir / f"invideo_post_{settings.account_key}_{stamp}"
    tmp_dir = edit_dir / "_tmp"
    frames_dir = edit_dir / "_qa_frames"
    edit_dir.mkdir(parents=True, exist_ok=True)
    tmp_dir.mkdir(parents=True, exist_ok=True)

    show_data = cli.edit_show(edit_url)
    timeline_id = _find_first_str(show_data, ("main_timeline_id", "timeline_id")) or "T1"
    instructions = " ".join(s.strip() for s in (text_instructions or []) if s and s.strip()).strip()
    if resync_cuts:
        instructions += " Re-sync cuts, SFX hits, and transitions tightly to the new music beats/drop."

    prepared_music = _prepare_music_asset(
        settings,
        custom_music_paths=custom_music_paths,
        song_query=song_query,
        target_duration_sec=target_duration_sec,
        music_clip_duration_sec=music_clip_duration_sec,
        prompt_instructions=instructions,
        work_dir=tmp_dir,
    )
    uploaded_roles: dict[str, str] = {}
    if prepared_music is not None:
        cli.asset_upload_one(edit_url, prepared_music.clip_path, timeline_id=timeline_id)
        uploaded_roles[prepared_music.clip_path.name] = "music"

    bin_items, audio_analysis = _probe_uploaded_assets(cli, project_url, edit_url, uploaded_roles)
    caption_cues: list[dict[str, Any]] = []
    if add_captions:
        music_lead = max(0.0, target_duration_sec - prepared_music.duration_sec) if prepared_music else 0.0
        caption_cues = generate_invideo_caption_cues(
            settings,
            music_clip=prepared_music,
            mode=captions_mode,
            music_start_on_timeline_sec=music_lead,
            language=captions_language,
            work_dir=tmp_dir,
        )

    return _run_script_qa_export(
        cli, settings,
        project_url=project_url, edit_url=edit_url, timeline_id=timeline_id,
        title=f"Post_Edit_{stamp}", stamp=stamp, edit_dir=edit_dir, tmp_dir=tmp_dir, frames_dir=frames_dir,
        dur_target=target_duration_sec, instructions=instructions,
        probed_assets=[], prepared_music=prepared_music, sfx_files=[],
        bin_items=bin_items, audio_analysis=audio_analysis, proxy_parts=[],
        caption_cues=caption_cues, existing_timeline_json=json.dumps(show_data, indent=2),
        notify_telegram=notify_telegram,
    )

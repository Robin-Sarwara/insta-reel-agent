"""Programmatic real-media generators for studio integration & unit tests."""

from __future__ import annotations

import math
import subprocess
import wave
from pathlib import Path

import cv2
import imageio_ffmpeg
import numpy as np


def _ffmpeg() -> str:
    return imageio_ffmpeg.get_ffmpeg_exe()


def create_test_video(
    out_path: Path,
    *,
    width: int = 640,
    height: int = 360,
    fps: float = 24.0,
    duration_sec: float = 3.0,
    color_bgr: tuple[int, int, int] = (40, 140, 210),
    dark: bool = False,
    blurry: bool = False,
    with_audio: bool = False,
    speech_audio: bool = False,
    scene_cut: bool = False,
) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    raw_mp4 = out_path.with_suffix(".raw.mp4") if with_audio else out_path
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(raw_mp4), fourcc, fps, (width, height))
    n_frames = max(2, int(round(duration_sec * fps)))
    for i in range(n_frames):
        if dark:
            frame = np.full((height, width, 3), (12, 12, 14), dtype=np.uint8)
        else:
            bg = color_bgr if (not scene_cut or i < n_frames // 2) else (200, 60, 120)
            frame = np.full((height, width, 3), bg, dtype=np.uint8)
            # Crisp high-contrast moving shapes so CV detects motion & sharpness
            x = int((i / max(1, n_frames - 1)) * (width - 120)) + 60
            y = height // 2 + int(math.sin(i * 0.25) * (height * 0.16))
            cv2.rectangle(frame, (x - 40, y - 40), (x + 40, y + 40), (245, 245, 245), -1)
            cv2.rectangle(frame, (x - 32, y - 32), (x + 32, y + 32), (20, 30, 50), 3)
            cv2.circle(frame, (width - x, height // 2), 26, (255, 220, 60), -1)
            cv2.putText(frame, f"F{i}", (20, 48), cv2.FONT_HERSHEY_SIMPLEX, 1.1, (255, 255, 255), 3)
        if blurry:
            frame = cv2.GaussianBlur(frame, (31, 31), 12)
        writer.write(frame)
    writer.release()

    if with_audio:
        wav_path = out_path.with_suffix(".tmp.wav")
        if speech_audio:
            create_speech_like_wav(wav_path, duration_sec=duration_sec)
        else:
            create_beat_music_wav(wav_path, duration_sec=duration_sec, bpm=120.0)
        subprocess.run(
            [
                _ffmpeg(), "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(raw_mp4), "-i", str(wav_path),
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest",
                str(out_path),
            ],
            check=True,
        )
        raw_mp4.unlink(missing_ok=True)
        wav_path.unlink(missing_ok=True)
    return out_path


def create_test_image(
    out_path: Path,
    *,
    width: int = 1080,
    height: int = 1350,
    sharp_subject: bool = True,
    dark: bool = False,
    blurry: bool = False,
    accent_bgr: tuple[int, int, int] = (230, 140, 40),
) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if dark:
        img = np.full((height, width, 3), (18, 18, 22), dtype=np.uint8)
    else:
        img = np.full((height, width, 3), (38, 48, 66), dtype=np.uint8)
        if sharp_subject:
            # Draw sharp centered object with clean empty border so depth separation is high
            cx, cy = width // 2, height // 2
            rw, rh = int(width * 0.22), int(height * 0.22)
            cv2.rectangle(img, (cx - rw, cy - rh), (cx + rw, cy + rh), accent_bgr, -1)
            for k in range(-4, 5):
                cv2.line(img, (cx - rw, cy + k * 25), (cx + rw, cy + k * 25), (250, 250, 250), 3)
                cv2.line(img, (cx + k * 25, cy - rh), (cx + k * 25, cy + rh), (15, 25, 35), 2)
    if blurry:
        img = cv2.GaussianBlur(img, (35, 35), 14)
    cv2.imwrite(str(out_path), img, [cv2.IMWRITE_JPEG_QUALITY, 92])
    return out_path


def create_beat_music_wav(out_path: Path, *, duration_sec: float = 8.0, bpm: float = 120.0, sr: int = 22050) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    n = int(round(duration_sec * sr))
    t = np.arange(n, dtype=np.float32) / sr
    sig = 0.08 * np.sin(2 * np.pi * 220.0 * t) + 0.05 * np.sin(2 * np.pi * 330.0 * t)
    period = 60.0 / bpm
    beat_t = 0.0
    while beat_t < duration_sec:
        i0 = int(beat_t * sr)
        ilen = min(n - i0, int(0.14 * sr))
        if ilen > 0:
            bt = np.arange(ilen, dtype=np.float32) / sr
            kick = 0.72 * np.sin(2 * np.pi * (110.0 * np.exp(-bt * 16.0)) * bt) * np.exp(-bt * 22.0)
            sig[i0 : i0 + ilen] += kick
        beat_t += period
    sig = np.clip(sig, -0.92, 0.92)
    pcm16 = (sig * 32767.0).astype(np.int16)
    with wave.open(str(out_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm16.tobytes())
    return out_path


def create_speech_like_wav(out_path: Path, *, duration_sec: float = 6.0, sr: int = 22050) -> Path:
    """Create speech-band (300-3400Hz) syllable-modulated waveform for deterministic DSP tests."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    n = int(round(duration_sec * sr))
    t = np.arange(n, dtype=np.float32) / sr
    carrier = (
        0.35 * np.sin(2 * np.pi * 440.0 * t)
        + 0.28 * np.sin(2 * np.pi * 880.0 * t)
        + 0.18 * np.sin(2 * np.pi * 1500.0 * t)
    )
    # Syllable envelope (~3.2 Hz bursts with pauses)
    env = np.clip(np.sin(2 * np.pi * 3.2 * t), 0.0, 1.0) ** 2
    pause_mask = ((np.floor(t / 1.5) % 2) == 0).astype(np.float32) * 0.85 + 0.15
    sig = np.clip(carrier * env * pause_mask * 0.9, -0.88, 0.88)
    pcm16 = (sig * 32767.0).astype(np.int16)
    with wave.open(str(out_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm16.tobytes())
    return out_path


def create_corrupted_audio(out_path: Path) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(b"NOT_A_REAL_AUDIO_FILE_HEADER_000123456789")
    return out_path

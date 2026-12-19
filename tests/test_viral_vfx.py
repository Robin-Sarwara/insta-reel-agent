"""Unit tests for the 60fps Viral VFX & Beat-Drop Engine."""

from __future__ import annotations

import random
import wave
from pathlib import Path

import numpy as np

from insta_agent.config import get_settings, resolve_ffmpeg_exe
from insta_agent.viral_vfx import (
    VIRAL_MUSIC_POOL,
    VIRAL_STYLE_CHOICES,
    _build_stomp_progression,
    _build_style_choreography,
    analyze_music_drop_and_beats,
    apply_bass_flutter,
)


def _make_synthetic_drop_wav(path: Path, *, sr: int = 22050, total_sec: float = 20.0, drop_sec: float = 9.0) -> Path:
    """Create a synthetic track: quiet mid-tone intro 0..drop_sec, then heavy 60Hz 120BPM bass kicks."""
    t = np.linspace(0.0, total_sec, int(sr * total_sec), endpoint=False, dtype=np.float32)
    sig = 0.06 * np.sin(2.0 * np.pi * 440.0 * t)
    # After drop_sec, fire strong 60Hz sub-bass kicks every 0.5s (120 BPM)
    post = t >= drop_sec
    beat_phase = (t - drop_sec) % 0.5
    kick_env = np.where(post, np.exp(-beat_phase * 14.0), 0.0)
    sig += 0.85 * kick_env * np.sin(2.0 * np.pi * 62.0 * t)
    pcm = np.clip(sig * 32767.0, -32767, 32767).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return path


def test_analyze_music_drop_skips_quiet_intro_and_locks_drop(tmp_path: Path) -> None:
    wav = _make_synthetic_drop_wav(tmp_path / "synth_drop.wav", total_sec=20.0, drop_sec=9.0)
    ffmpeg = resolve_ffmpeg_exe(get_settings())
    res = analyze_music_drop_and_beats(
        wav,
        ffmpeg_exe=ffmpeg,
        work_dir=tmp_path / "work",
        target_duration_sec=12.0,
        buildup_sec=2.5,
    )
    assert res.sliced_audio_path.exists()
    # Should skip the quiet 0..6s intro and start ~2.5s before the 9.0s drop!
    assert 5.5 <= res.window_start_sec <= 7.5
    assert 1.8 <= res.drop_time_in_window_sec <= 3.3
    assert len(res.beat_times_sec) >= 12
    assert len(res.bass_env_100hz) > 100


def test_style_choreographies_are_distinct_and_non_repeating() -> None:
    assert len(VIRAL_STYLE_CHOICES) == 5
    assert len(VIRAL_MUSIC_POOL) >= 12
    c1 = _build_style_choreography(
        style="viral_mashup", num_plates=5, num_macros=6, cutout_indices=[0, 1, 2], rng=random.Random(1)
    )
    c2 = _build_style_choreography(
        style="viral_mashup", num_plates=5, num_macros=6, cutout_indices=[0, 1, 2], rng=random.Random(99)
    )
    kinds1 = [k for _, k, _ in c1]
    kinds2 = [k for _, k, _ in c2]
    assert kinds1 != kinds2
    cut_style = [k for _, k, _ in _build_style_choreography(style="car_cutout_funk", num_plates=5, num_macros=6, cutout_indices=[0, 1], rng=random.Random(7))]
    split_style = [k for _, k, _ in _build_style_choreography(style="split_panel_velocity", num_plates=5, num_macros=6, cutout_indices=[0, 1], rng=random.Random(7))]
    assert cut_style.count("cutout_drop") > split_style.count("cutout_drop")
    assert split_style.count("split_vert") + split_style.count("pip_card") > cut_style.count("pip_card")


def test_stomp_progression_and_bass_flutter_shape() -> None:
    steps = _build_stomp_progression("AVENTADOR")
    assert steps[-1] == "AVENTADOR"
    assert len(steps) >= 3
    img = np.full((1920, 1080, 3), 80, dtype=np.uint8)
    out = apply_bass_flutter(img, bass_level=0.95, beat_imp=0.85, frame_idx=12)
    assert out.shape == img.shape
    assert out.dtype == np.uint8

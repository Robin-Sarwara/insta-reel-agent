"""Acceptance tests for real multi-video crazy cut & VFX editing (no screenshot slideshows)."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from insta_agent.config import Settings, resolve_ffmpeg_exe
from insta_agent.db import Database
from insta_agent.editing_skills import EditingSkillPlan, validate_edit_output
from insta_agent.editor_agents import run_editor_pipeline
from insta_agent.video_crazy_edit import render_crazy_video_montage


def _make_moving_clip(ffmpeg_exe: str, out_mp4: Path, *, size: str, dur: float, dead_black_intro: float = 0.0, hue: str = "0") -> Path:
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    if dead_black_intro > 0:
        w, h = size.split("x")
        vf = f"[0:v][1:v]concat=n=2:v=1:a=0,format=yuv420p"
        cmd = [
            ffmpeg_exe, "-y", "-loglevel", "error",
            "-f", "lavfi", "-i", f"color=c=black:s={w}x{h}:r=30:d={dead_black_intro:.2f}",
            "-f", "lavfi", "-i", f"testsrc2=size={size}:rate=30:duration={dur - dead_black_intro:.2f}",
            "-f", "lavfi", "-i", f"sine=frequency=220:sample_rate=44100:duration={dur:.2f}",
            "-filter_complex", vf,
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "24", "-c:a", "aac", "-shortest", str(out_mp4),
        ]
    else:
        cmd = [
            ffmpeg_exe, "-y", "-loglevel", "error",
            "-f", "lavfi", "-i", f"testsrc2=size={size}:rate=30:duration={dur:.2f}",
            "-f", "lavfi", "-i", f"sine=frequency=330:sample_rate=44100:duration={dur:.2f}",
            "-vf", f"hue=h={hue},format=yuv420p",
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "24", "-c:a", "aac", "-shortest", str(out_mp4),
        ]
    subprocess.run(cmd, check=True)
    return out_mp4


def _make_beat_audio(ffmpeg_exe: str, out_wav: Path, *, dur: float = 16.0) -> Path:
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    # Build pulsing bass rhythm so beat/drop detector locks cleanly
    expr = "0.5*sin(2*PI*55*t)*(0.3+0.7*gt(mod(t,0.5),0.32))+0.25*sin(2*PI*220*t)*gt(t,3.0)"
    subprocess.run(
        [ffmpeg_exe, "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"aevalsrc='{expr}':s=44100:d={dur:.1f}", str(out_wav)],
        check=True,
    )
    return out_wav


def test_multi_video_crazy_montage_cuts_real_motion_and_strips_dead_black_segments(tmp_path: Path) -> None:
    settings = Settings()
    ff = resolve_ffmpeg_exe(settings)
    v1 = _make_moving_clip(ff, tmp_path / "bike_vert.mp4", size="540x960", dur=6.0, dead_black_intro=1.5)
    v2 = _make_moving_clip(ff, tmp_path / "bike_wide.mp4", size="960x540", dur=6.0, hue="90")
    aud = _make_beat_audio(ff, tmp_path / "beat.wav", dur=16.0)
    out_mp4 = tmp_path / "crazy_demo.mp4"

    res = render_crazy_video_montage(
        settings,
        video_paths=[v1, v2],
        audio_path=aud,
        output_mp4=out_mp4,
        work_dir=tmp_path / "_work",
        title_main="GT 650",
        title_sub="TEST RUN",
        target_duration_sec=10.0,
        buildup_sec=2.8,
        mock=True,
    )
    assert out_mp4.exists()
    assert res["engine"] == "video_crazy_edit"
    assert res["scenes_count"] >= 4
    assert set(res["sources_used"]) == {"bike_vert.mp4", "bike_wide.mp4"}
    assert res["mean_interframe_motion"] > 2.0

    # Dead black intro [0.0..1.5s] on bike_vert.mp4 must NEVER be included in kept cuts!
    v1_cuts = [c for c in res["cuts"] if c["source_name"] == "bike_vert.mp4"]
    assert v1_cuts and all(c["source_start_sec"] >= 1.4 for c in v1_cuts), v1_cuts

    report_path = Path(res["report_path"])
    assert report_path.exists()
    rep = json.loads(report_path.read_text(encoding="utf-8"))
    assert rep["engine"] == "video_crazy_edit"

    val = validate_edit_output(
        settings,
        out_mp4,
        plan=EditingSkillPlan(goal="test crazy montage", target_duration_sec=10.0),
        step_metadata={},
    )
    assert val.passed is True, [(c.name, c.passed, c.detail) for c in val.checks if not c.passed]


def test_editor_pipeline_routes_videos_to_crazy_montage_not_screenshots(tmp_path: Path) -> None:
    settings = Settings(output_dir=tmp_path / "out", data_dir=tmp_path / "data")
    ff = resolve_ffmpeg_exe(settings)
    v1 = _make_moving_clip(ff, tmp_path / "v1.mp4", size="540x960", dur=6.0)
    v2 = _make_moving_clip(ff, tmp_path / "v2.mp4", size="960x540", dur=6.0, hue="120")
    aud = _make_beat_audio(ff, tmp_path / "song.wav", dur=16.0)
    db = Database(tmp_path / "test.db")

    res = run_editor_pipeline(
        settings,
        db,
        media_paths=[v1, v2],
        custom_music_paths=[aud],
        viral_style="viral_mashup",
        interactive_telegram=False,
        mock=True,
    )
    assert res.get("engine") == "video_crazy_edit"
    assert res.get("scenes_count", 0) >= 4
    assert res.get("mean_interframe_motion", 0.0) > 2.0
    assert Path(res["video_path"]).exists()

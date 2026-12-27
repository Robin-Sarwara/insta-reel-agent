"""Unit and synthetic end-to-end tests for the Long-Form Biopic Documentary Assembler."""

from __future__ import annotations

import subprocess
from pathlib import Path

from insta_agent.biopic_builder import (
    build_biopic_ass_file,
    parse_biopic_upload_details,
    parse_integration_guide,
    parse_timecode_sec,
    render_biopic_video,
)
from insta_agent.config import Settings
from insta_agent.studio.media_analysts import probe_media_ffmpeg
from studio_fixtures import create_test_image


SAMPLE_GUIDE = """Alakh Pandey Biopic — Complete Integration & Audio-Visual Sync Guide
Canvas Dimensions\t1920 × 1080
Timebase / Frame Rate\t24.00 fps
Default Transition\t0.4s Cross Dissolve

Chapter 1: परिचय | संपूर्ण बायोपिक
* Timecode Range: 00:00.0 – 00:03.0
* Top-Left Overlay: परिचय | संपूर्ण बायोपिक
* Key Stat Badge: 18 नवंबर 2025 | ₹3,480 करोड़ IPO

Beat
\tTimecode Range
\tDur.
\tSource Asset Filename
\tMotion Profile
\tNarrative Cue & Visual Content
\t01
\t00:00.0 – 00:01.0
\t1.0s
\t01_W1_Real.jpg
\tZoom In
\tReal Photo: Hook shot (Title Card: अलख पांडे - फिजिक्स वाला)
\t02
\t00:01.0 – 00:02.0
\t1.0s
\t02_A1_Scene.jpg
\tPan Right
\tPrayagraj early life scene
\t03
\t00:02.0 – 00:03.0
\t1.0s
\t03_W2_Final.jpg
\tZoom Out
\tClosing portrait shot
"""

SAMPLE_UPLOAD_DOC = """Alakh Pandey Biopic — YouTube Upload Details
1. Video Titles (Select One)
* Primary (Highest CTR): ₹5,000 से Billionaire तक | Alakh Pandey Complete Biopic in Hindi
* Option 2: College Dropout से IPO तक
2. Video Description
Prayagraj की तंग गलियों से Billionaire बनने तक की कहानी।

Timestamps
00:00 Intro
3. Video Tags
\uec03alakh pandey biography in hindi, physics wallah success story, alakh pandey biopic\uec02
4. Pinned Comment
सबसे अच्छा पल कौन सा था?
5. Upload Settings Checklist
Setting Field
\tTarget Value
\tCategory
\tEducation (Alternative: People & Blogs)
\tMade for Kids
\tNo (Not Made for Kids)
"""


def test_parse_integration_guide_and_upload_details() -> None:
    spec = parse_integration_guide(SAMPLE_GUIDE)
    assert (spec.width, spec.height, spec.fps, spec.transition_sec) == (1920, 1080, 24.0, 0.4)
    assert len(spec.chapters) == 1
    assert spec.chapters[0].top_left_overlay == "परिचय | संपूर्ण बायोपिक"
    assert "3,480" in spec.chapters[0].key_stat_badge
    assert len(spec.beats) == 3
    assert spec.beats[0].title_card == "अलख पांडे - फिजिक्स वाला"
    assert spec.beats[0].motion == "zoom_in"
    assert spec.beats[1].motion == "pan_right"
    assert spec.beats[2].motion == "zoom_out"
    assert parse_timecode_sec("01:02.5") == 62.5
    assert parse_timecode_sec("00:00:04,300") == 4.3

    meta = parse_biopic_upload_details(SAMPLE_UPLOAD_DOC, person_name="Alakh Pandey")
    assert "Alakh Pandey" in meta.title
    assert "00:00 Intro" in meta.description
    assert meta.tags == ["alakh pandey biography in hindi", "physics wallah success story", "alakh pandey biopic"]
    assert "सबसे अच्छा पल" in meta.pinned_comment
    assert meta.category_id == "27"
    assert meta.made_for_kids is False


def test_build_biopic_ass_and_synthetic_render(tmp_path: Path) -> None:
    import imageio_ffmpeg

    spec = parse_integration_guide(SAMPLE_GUIDE)
    # Downscale for ultra-fast unit test render
    fast_spec = spec.__class__(
        width=640,
        height=360,
        fps=12.0,
        transition_sec=0.4,
        chapters=spec.chapters,
        beats=spec.beats,
    )
    srt_text = (
        "1\n00:00:00,200 --> 00:00:01,500\n"
        '<font face="Noto Sans Devanagari" size="46"><b>अठारह नवंबर, दो हज़ार पच्चीस।</b></font>\n\n'
        "2\n00:00:01,600 --> 00:00:02,800\n"
        "<b>यह एक असली कहानी है।</b>\n"
    )
    ass_path = build_biopic_ass_file(fast_spec, srt_text, tmp_path / "test.ass")
    ass_content = ass_path.read_text(encoding="utf-8")
    assert "<font" not in ass_content and "<b>" not in ass_content
    assert "अठारह नवंबर, दो हज़ार पच्चीस।" in ass_content
    assert "अलख पांडे - फिजिक्स वाला" in ass_content
    assert "परिचय | संपूर्ण बायोपिक" in ass_content

    imgs_dir = tmp_path / "images"
    imgs_dir.mkdir()
    create_test_image(imgs_dir / "01_W1_Real.jpg", width=640, height=360)
    create_test_image(imgs_dir / "02_A1_Scene.jpg", width=640, height=360)
    create_test_image(imgs_dir / "03_W2_Final.jpg", width=640, height=360)

    srt_path = tmp_path / "subs.srt"
    srt_path.write_text(srt_text, encoding="utf-8")
    audio_path = tmp_path / "master.mp3"
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    subprocess.run(
        [ff, "-y", "-f", "lavfi", "-i", "sine=frequency=440:duration=3.0", "-q:a", "4", str(audio_path)],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    out_mp4 = tmp_path / "out" / "synthetic_biopic.mp4"
    res = render_biopic_video(
        Settings(assets_dir=Path("assets")),
        fast_spec,
        images_dir=imgs_dir,
        audio_path=audio_path,
        srt_path=srt_path,
        out_mp4_path=out_mp4,
    )
    assert out_mp4.exists() and out_mp4.stat().st_size > 10_000
    assert Path(res["qc_sheet_path"]).exists()
    pr = probe_media_ffmpeg(out_mp4)
    assert pr["has_video"] and pr["has_audio"]
    assert pr["width"] == 640 and pr["height"] == 360
    assert 2.5 <= pr["duration_sec"] <= 3.5

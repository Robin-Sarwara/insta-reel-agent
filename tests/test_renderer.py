"""Tests for single-block quote typography, cover generation, B-roll rendering, and FFmpeg MP4 output."""

from __future__ import annotations

import subprocess
from pathlib import Path

from PIL import Image

from insta_agent.audio import generate_ambient_wav
from insta_agent.config import Settings, resolve_ffmpeg_exe
from insta_agent.renderer import render_reel_video, verify_mp4
from insta_agent.visuals import acquire_visual_asset, generate_mock_background


def test_end_to_end_single_block_reel_render(tmp_path: Path) -> None:
    settings = Settings(
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "output",
        assets_dir=tmp_path / "assets",
    )
    settings.ensure_directories()

    bg_path = tmp_path / "bg.png"
    wav_path = tmp_path / "audio.wav"
    video_path = tmp_path / "reel.mp4"
    cover_path = tmp_path / "cover.png"

    generate_mock_background(bg_path, pillar="heartbreak", style_preset="midnight_glow", seed=7)
    generate_ambient_wav(wav_path, pillar="heartbreak", duration_sec=8.5)

    artifacts = render_reel_video(
        settings,
        background_path=bg_path,
        hook="Kya kaha ishq javedani hai?\nAakhiri baar mil rahi ho kya...",
        payoff="— Jaun Elia",
        output_video_path=video_path,
        output_cover_path=cover_path,
        audio_path=wav_path,
        style_preset="midnight_glow",
        language="hi",
        work_dir=tmp_path / "_render_tmp",
    )

    assert artifacts.video_path.exists()
    assert artifacts.cover_path.exists()

    with Image.open(cover_path) as cover_img:
        assert cover_img.size == (1080, 1920)

    info = verify_mp4(video_path, settings)
    assert info["exists"] is True
    assert int(info["size_bytes"]) > 50_000
    assert info["resolution"] == "1080x1920"
    assert info["video_codec"] == "h264"
    assert info["audio_codec"] == "aac"
    assert info["fps"] == 30.0
    assert 6.3 <= float(info["duration_sec"]) <= 7.3


def test_broll_video_render_and_visual_fallback(tmp_path: Path) -> None:
    settings = Settings(
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "output",
        assets_dir=tmp_path / "assets",
        gemini_api_key="",
        pexels_api_key="",
        pixabay_api_key="",
        cloudflare_account_id="",
        cloudflare_api_token="",
        visual_provider="pexels_video",
    )
    settings.ensure_directories()

    asset = acquire_visual_asset(
        settings,
        prompt="rainy night window",
        pillar="emotional",
        style_preset="dark_minimal",
        out_dir=tmp_path / "fallback",
        mock=False,
    )
    assert asset.kind == "image"
    assert asset.source == "mock_procedural"
    assert asset.path.exists()

    ffmpeg_exe = resolve_ffmpeg_exe(settings)
    broll_mp4 = tmp_path / "sample_broll.mp4"
    proc = subprocess.run(
        [
            ffmpeg_exe,
            "-y",
            "-f",
            "lavfi",
            "-i",
            "color=c=0x182436:s=720x1280:d=2:r=30",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(broll_mp4),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0 and broll_mp4.exists()

    wav_path = tmp_path / "music.wav"
    generate_ambient_wav(wav_path, pillar="emotional", duration_sec=8.5)
    video_path = tmp_path / "broll_reel.mp4"
    cover_path = tmp_path / "broll_cover.png"

    artifacts = render_reel_video(
        settings,
        background_video_path=broll_mp4,
        hook="Hum bhi dariya hain humein apna hunar maloom hai,\njis taraf bhi chal padenge raasta ho jayega.",
        payoff="— Bashir Badr",
        output_video_path=video_path,
        output_cover_path=cover_path,
        audio_path=wav_path,
        style_preset="cinematic_film",
        language="hi",
        work_dir=tmp_path / "_broll_tmp",
    )
    assert artifacts.video_path.exists()
    info = verify_mp4(video_path, settings)
    assert info["resolution"] == "1080x1920"
    assert info["video_codec"] == "h264"
    assert info["audio_codec"] == "aac"


def test_bundled_editorial_fonts_resolve() -> None:
    from insta_agent.config import STYLE_PRESETS
    from insta_agent.renderer import _find_font_path, _load_font

    settings = Settings()
    expected = {
        "dark_minimal": "Poppins-SemiBold.ttf",
        "cinematic_film": "PlayfairDisplay-SemiBold.ttf",
        "midnight_glow": "Lora-SemiBold.ttf",
        "whisper_minimal": "DMSans-Medium.ttf",
        "poetic_serif": "EBGaramond-Medium.ttf",
        "golden_editorial": "Oswald-Medium.ttf",
        "typewriter_indie": "CourierPrime-Regular.ttf",
        "diary_handwritten": "Caveat-SemiBold.ttf",
    }
    for preset_name, filename in expected.items():
        role = str(STYLE_PRESETS[preset_name]["font_role"])
        resolved = _find_font_path(settings, role, italic=False)
        assert resolved is not None and resolved.exists()
        assert resolved.name == filename
        loaded = _load_font(settings, role, size=40, italic=bool(STYLE_PRESETS[preset_name].get("italic", False)))
        assert loaded is not None


def test_two_part_timed_reveal_render(tmp_path: Path) -> None:
    settings = Settings(
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "output",
        assets_dir=tmp_path / "assets",
    )
    settings.ensure_directories()
    bg_path = tmp_path / "bg.png"
    wav_path = tmp_path / "audio.wav"
    video_path = tmp_path / "reveal_reel.mp4"
    cover_path = tmp_path / "reveal_cover.png"

    generate_mock_background(bg_path, pillar="heartbreak", style_preset="cinematic_film", seed=11)
    generate_ambient_wav(wav_path, pillar="heartbreak", duration_sec=10.5)

    artifacts = render_reel_video(
        settings,
        background_path=bg_path,
        hook="Usse lagta hai mujhe uski yaad nahi aati...",
        payoff="Kaise bataun ki har minute woh dimaag mein hai.",
        output_video_path=video_path,
        output_cover_path=cover_path,
        audio_path=wav_path,
        style_preset="cinematic_film",
        language="hi",
        work_dir=tmp_path / "_reveal_tmp",
    )
    assert artifacts.video_path.exists()
    assert artifacts.cover_path.exists()
    info = verify_mp4(video_path, settings)
    assert info["resolution"] == "1080x1920"
    assert info["video_codec"] == "h264"
    assert info["audio_codec"] == "aac"
    assert 9.5 <= float(info["duration_sec"]) <= 10.5


def test_viral_templates_montage_black_drop_and_letterbox(tmp_path: Path) -> None:
    settings = Settings(
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "output",
        assets_dir=tmp_path / "assets",
    )
    settings.ensure_directories()
    ffmpeg_exe = resolve_ffmpeg_exe(settings)

    clips: list[Path] = []
    for idx, color in enumerate(("0x1b2b34", "0x2c3e50", "0x4a2c2a")):
        clip = tmp_path / f"clip_{idx}.mp4"
        proc = subprocess.run(
            [
                ffmpeg_exe,
                "-y",
                "-f",
                "lavfi",
                "-i",
                f"color=c={color}:s=720x1280:d=4:r=30",
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                str(clip),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        assert proc.returncode == 0 and clip.exists()
        clips.append(clip)

    wav_path = tmp_path / "music.wav"
    generate_ambient_wav(wav_path, pillar="travel", duration_sec=11.0)

    cases = [
        ("scenic_montage", "poetic_serif", "Kabhi kabhi lagta hai, bas sabse door kahin nikal jaun.", ""),
        ("black_drop", "golden_editorial", "Cigarettes or Alcohol?", "Pahadon ki subah aur thandi hawa."),
        ("cinema_letterbox", "typewriter_indie", "Sab theek hai, lekin achha kuch nahi lag raha.", ""),
    ]
    for tpl, style, hook_txt, payoff_txt in cases:
        v_path = tmp_path / f"{tpl}.mp4"
        c_path = tmp_path / f"{tpl}.png"
        art = render_reel_video(
            settings,
            background_video_paths=clips,
            hook=hook_txt,
            payoff=payoff_txt,
            output_video_path=v_path,
            output_cover_path=c_path,
            audio_path=wav_path,
            style_preset=style,  # type: ignore[arg-type]
            template=tpl,  # type: ignore[arg-type]
            language="hi",
            work_dir=tmp_path / f"_tmp_{tpl}",
        )
        assert art.video_path.exists()
        assert art.cover_path.exists()
        info = verify_mp4(v_path, settings)
        assert info["resolution"] == "1080x1920"
        assert info["video_codec"] == "h264"
        assert info["audio_codec"] == "aac"
        assert 10.0 <= float(info["duration_sec"]) <= 11.0


def test_adaptive_text_color_bright_and_busy_bg(tmp_path: Path) -> None:
    from insta_agent.renderer import _choose_adaptive_text_style, _sample_bg_stats

    bright_png = tmp_path / "bright.png"
    Image.new("RGB", (1080, 1920), (228, 232, 236)).save(bright_png)
    stats_bright = _sample_bg_stats([bright_png], center_x=525, center_y=860)
    hook_b, _pf_b, sw_b, _sc_b, scrim_b = _choose_adaptive_text_style(
        (255, 255, 255, 255), (230, 230, 230, 255), stats_bright
    )
    assert hook_b[0] < 40 and hook_b[1] < 40 and hook_b[2] < 40
    assert sw_b >= 1 and scrim_b == 0

    _hook_c, _pf_c, sw_busy, _sc_busy, scrim_busy = _choose_adaptive_text_style(
        (244, 241, 234, 255), (220, 216, 206, 255), (92.0, 56.0, (80.0, 90.0, 115.0))
    )
    assert sw_busy >= 2 and scrim_busy > 0


def test_rapid_list_template_render(tmp_path: Path) -> None:
    settings = Settings(
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "output",
        assets_dir=tmp_path / "assets",
    )
    settings.ensure_directories()
    ffmpeg_exe = resolve_ffmpeg_exe(settings)

    clips: list[Path] = []
    for idx, color in enumerate(("0x16222a", "0x3a6073", "0x2c3e50", "0x1f1c2c")):
        clip = tmp_path / f"rl_clip_{idx}.mp4"
        proc = subprocess.run(
            [
                ffmpeg_exe,
                "-y",
                "-f",
                "lavfi",
                "-i",
                f"color=c={color}:s=720x1280:d=3:r=30",
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                str(clip),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        assert proc.returncode == 0 and clip.exists()
        clips.append(clip)

    wav_path = tmp_path / "sarcasm.wav"
    generate_ambient_wav(wav_path, pillar="sarcasm", duration_sec=11.0)

    v_path = tmp_path / "rapid_list.mp4"
    c_path = tmp_path / "rapid_list.png"
    art = render_reel_video(
        settings,
        background_video_paths=clips,
        hook="Mere saath kaun hi khelega?",
        payoff="Zindagi. | Kismat. | Waqt. | Aur mere apne.",
        output_video_path=v_path,
        output_cover_path=c_path,
        audio_path=wav_path,
        style_preset="golden_editorial",
        template="rapid_list",
        language="hi",
        work_dir=tmp_path / "_tmp_rapid_list",
    )
    assert art.video_path.exists()
    assert art.cover_path.exists()
    info = verify_mp4(v_path, settings)
    assert info["resolution"] == "1080x1920"
    assert info["video_codec"] == "h264"
    assert info["audio_codec"] == "aac"
    assert 10.0 <= float(info["duration_sec"]) <= 11.0


def test_lyric_sync_template_render(tmp_path: Path) -> None:
    from insta_agent.models import LyricCue, WordTiming

    settings = Settings(
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "output",
        assets_dir=tmp_path / "assets",
    )
    settings.ensure_directories()
    ffmpeg_exe = resolve_ffmpeg_exe(settings)

    clips: list[Path] = []
    for idx, color in enumerate(("0x14332a", "0x244a42", "0x1b2b34")):
        clip = tmp_path / f"ls_clip_{idx}.mp4"
        proc = subprocess.run(
            [
                ffmpeg_exe,
                "-y",
                "-f",
                "lavfi",
                "-i",
                f"color=c={color}:s=720x1280:d=5:r=30",
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                str(clip),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        assert proc.returncode == 0 and clip.exists()
        clips.append(clip)

    wav_path = tmp_path / "lyrics.wav"
    generate_ambient_wav(wav_path, pillar="lyrics", duration_sec=14.5)

    v_path = tmp_path / "lyric_sync.mp4"
    c_path = tmp_path / "lyric_sync.png"
    word_cues = [
        LyricCue(
            start_sec=0.5,
            end_sec=3.6,
            text="Zara si dil mein",
            words=[
                WordTiming(start_sec=0.50, end_sec=1.20, word="Zara"),
                WordTiming(start_sec=1.20, end_sec=1.75, word="si"),
                WordTiming(start_sec=1.75, end_sec=2.55, word="dil"),
                WordTiming(start_sec=2.55, end_sec=3.60, word="mein"),
            ],
        ),
        LyricCue(
            start_sec=4.2,
            end_sec=8.2,
            text="de jagah tu",
            words=[
                WordTiming(start_sec=4.20, end_sec=5.10, word="de"),
                WordTiming(start_sec=5.10, end_sec=6.80, word="jagah"),
                WordTiming(start_sec=6.80, end_sec=8.20, word="tu"),
            ],
        ),
        LyricCue(start_sec=9.0, end_sec=13.4, text="Zara sa apna le bana"),
    ]
    art = render_reel_video(
        settings,
        background_video_paths=clips,
        hook="Zara si dil mein",
        payoff="de jagah tu | Zara sa apna le bana",
        output_video_path=v_path,
        output_cover_path=c_path,
        audio_path=wav_path,
        style_preset="poetic_serif",
        template="lyric_sync",
        language="hi",
        work_dir=tmp_path / "_tmp_lyric_sync",
        lyric_cues=word_cues,
        song_label="Zara Sa - KK",
    )
    assert art.video_path.exists()
    assert art.cover_path.exists()
    info = verify_mp4(v_path, settings)
    assert info["resolution"] == "1080x1920"
    assert info["video_codec"] == "h264"
    assert info["audio_codec"] == "aac"
    assert 13.5 <= float(info["duration_sec"]) <= 14.5


def test_multi_image_and_mixed_video_image_custom_duration_render(tmp_path: Path) -> None:
    settings = Settings(
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "output",
        assets_dir=tmp_path / "assets",
    )
    settings.ensure_directories()
    ffmpeg_exe = resolve_ffmpeg_exe(settings)

    imgs: list[Path] = []
    for idx, pillar in enumerate(("peace", "love", "travel")):
        p = tmp_path / f"img_{idx}.png"
        generate_mock_background(p, pillar=pillar, style_preset="poetic_serif", seed=10 + idx)
        imgs.append(p)

    # 1. Multi-image slideshow (3 images, custom 8.0s silent MP4)
    slideshow_mp4 = tmp_path / "slideshow.mp4"
    slideshow_png = tmp_path / "slideshow_cover.png"
    render_reel_video(
        settings,
        background_video_paths=imgs,
        hook="Peace starts when you stop explaining yourself.",
        payoff="",
        output_video_path=slideshow_mp4,
        output_cover_path=slideshow_png,
        use_silent_audio=True,
        duration_sec=8.0,
        style_preset="poetic_serif",
        template="scenic_montage",
        language="en",
        work_dir=tmp_path / "_tmp_slideshow",
    )
    s_info = verify_mp4(slideshow_mp4, settings)
    assert s_info["resolution"] == "1080x1920"
    assert s_info["video_codec"] == "h264"
    assert s_info["audio_codec"] == "aac"
    assert 7.5 <= float(s_info["duration_sec"]) <= 8.5

    # 2. Mixed Video + Images (1 video + 2 images, custom short 6.0s on black_drop)
    vid_clip = tmp_path / "mix_vid.mp4"
    proc = subprocess.run(
        [
            ffmpeg_exe,
            "-y",
            "-f",
            "lavfi",
            "-i",
            "color=c=navy:s=720x1280:d=4:r=30",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(vid_clip),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0 and vid_clip.exists()

    mix_mp4 = tmp_path / "mixed.mp4"
    mix_png = tmp_path / "mixed_cover.png"
    render_reel_video(
        settings,
        background_video_paths=[vid_clip, imgs[0], imgs[1]],
        hook="Stillness hits harder?",
        payoff="Once noise stops.",
        output_video_path=mix_mp4,
        output_cover_path=mix_png,
        use_silent_audio=True,
        duration_sec=6.0,
        style_preset="dark_minimal",
        template="black_drop",
        language="en",
        work_dir=tmp_path / "_tmp_mix",
    )
    m_info = verify_mp4(mix_mp4, settings)
    assert m_info["resolution"] == "1080x1920"
    assert m_info["video_codec"] == "h264"
    assert m_info["audio_codec"] == "aac"
    assert 5.5 <= float(m_info["duration_sec"]) <= 6.5




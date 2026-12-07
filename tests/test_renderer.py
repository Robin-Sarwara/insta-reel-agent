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

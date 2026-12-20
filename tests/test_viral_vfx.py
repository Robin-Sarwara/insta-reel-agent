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
    assert len(VIRAL_STYLE_CHOICES) == 10
    assert VIRAL_STYLE_CHOICES[0][0] == "auto_best"
    assert any(k == "part_flash_glow" for k, _ in VIRAL_STYLE_CHOICES)
    assert any(k == "lyrical_car_edit" for k, _ in VIRAL_STYLE_CHOICES)
    assert any(k == "portal_slide_reveal" for k, _ in VIRAL_STYLE_CHOICES)
    assert any(k == "soft_cinema_slowmo" and "Smooth" in lbl for k, lbl in VIRAL_STYLE_CHOICES)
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
    out_bal = apply_bass_flutter(img, bass_level=0.95, beat_imp=0.85, frame_idx=12, intensity="balanced")
    assert out_bal.shape == img.shape


def test_universal_creative_planner_adapts_to_travel_portrait_gym_and_cars(tmp_path: Path) -> None:
    from insta_agent.config import Settings
    from insta_agent.viral_vfx import (
        _hex_to_rgb,
        grade_cinematic_travel,
        grade_clean_portrait,
        plan_viral_vfx_creative_options,
    )

    s = Settings(gemini_api_key="", output_dir=tmp_path / "out", data_dir=tmp_path / "data")
    trip = plan_viral_vfx_creative_options(s, image_paths=[], user_instructions="Kasol mountain trip photos", mock=True)
    assert trip.detected_category == "travel"
    assert trip.recommended_grade == "cinematic_travel"
    assert trip.recommended_flutter == "balanced"
    assert len(trip.title_options) == 3
    assert len(trip.recommended_songs) == 3

    port = plan_viral_vfx_creative_options(s, image_paths=[], user_instructions="my solo aesthetic portraits", mock=True)
    assert port.detected_category == "portrait"
    assert port.recommended_grade == "clean_portrait"

    car = plan_viral_vfx_creative_options(s, image_paths=[], user_instructions="lamborghini night car edit", mock=True)
    assert car.detected_category == "auto"
    assert car.recommended_grade == "aggressive_auto"
    assert car.recommended_flutter == "intense"

    assert _hex_to_rgb("#84EB26") == (132, 235, 38)
    sample = np.full((120, 80, 3), 120, dtype=np.uint8)
    assert grade_cinematic_travel(sample).shape == sample.shape
    assert grade_clean_portrait(sample).shape == sample.shape


def test_interactive_telegram_viral_flow_asks_style_title_music_and_duration(tmp_path: Path, monkeypatch) -> None:
    from PIL import Image
    from unittest.mock import patch
    from insta_agent import editor_agents
    from insta_agent.config import Settings
    from insta_agent.db import Database

    img1 = tmp_path / "trip1.jpg"
    Image.new("RGB", (1080, 1920), color=(40, 110, 90)).save(img1, format="JPEG")
    fake_mp3 = tmp_path / "ilahi.m4a"
    fake_mp3.write_bytes(b"FAKEAUDIO")
    out_dir = tmp_path / "out"

    s = Settings(
        gemini_api_key="",
        telegram_bot_token="123:tok",
        telegram_chat_id="999",
        output_dir=out_dir,
        data_dir=tmp_path / "data",
    )
    db = Database(s.db_path)

    # Simulate 5 Telegram interactive choices: Style #1 (viral_mashup, after #0 auto_best), custom Title, Song #1, Duration #2 (22s), Destination #0 (telegram)
    responses = iter([
        ("pick", 1),
        ("custom", "KASOL | HILLS"),
        ("pick", 1),
        ("pick", 2),
        ("pick", 0),
    ])
    captured_render_kwargs: dict = {}

    def _fake_choice(cfg, question, options, **kw):
        return next(responses)

    def _fake_render(cfg, **kw):
        captured_render_kwargs.update(kw)
        kw["output_mp4"].parent.mkdir(parents=True, exist_ok=True)
        kw["output_mp4"].write_bytes(b"MP4")
        return {
            "status": "EDITED",
            "engine": "viral_vfx_60fps",
            "style": kw["style"],
            "video_path": str(kw["output_mp4"]),
            "duration_sec": kw["target_duration_sec"],
            "music_window_start_sec": 5.0,
            "music_drop_in_reel_sec": 3.0,
            "bpm": 118.0,
            "scenes_count": 14,
        }

    with (
        patch.object(editor_agents, "telegram_polling_session"),
        patch.object(editor_agents, "request_telegram_creative_choice", side_effect=_fake_choice),
        patch.object(editor_agents, "fetch_fresh_viral_music", return_value=(fake_mp3, "Khaabon Ke Parinday", "Shankar")),
        patch.object(editor_agents, "render_viral_car_edit", side_effect=_fake_render),
        patch.object(editor_agents, "verify_mp4", return_value={"exists": True, "duration_sec": 22.0}),
        patch.object(editor_agents, "send_telegram_message"),
        patch.object(editor_agents, "send_telegram_video", return_value=True),
    ):
        res = editor_agents.run_editor_pipeline(
            s,
            db,
            media_paths=[img1],
            text_instructions=["Kasol mountain trip edit"],
            interactive_telegram=True,
            mock=False,
        )

    assert res["status"] == "EDITED"
    assert captured_render_kwargs["style"] == "viral_mashup"
    assert captured_render_kwargs["title_main"] == "KASOL"
    assert captured_render_kwargs["title_sub"] == "HILLS"
    assert captured_render_kwargs["grade_mode"] == "cinematic_travel"
    assert captured_render_kwargs["flutter_intensity"] == "balanced"
    assert captured_render_kwargs["target_duration_sec"] == 22.0
    assert captured_render_kwargs["no_title"] is False


def test_all_15_images_covered_across_all_5_viral_styles() -> None:
    from insta_agent.viral_vfx import MAX_VIRAL_IMAGES, _auto_macro_crops_for_images

    assert MAX_VIRAL_IMAGES == 15
    fake_paths = [Path(f"img_{i:02d}.jpg") for i in range(15)]
    macros = _auto_macro_crops_for_images(fake_paths)
    assert len(macros) == 15
    assert {idx for idx, _ in macros} == set(range(15))

    for style_key, _ in VIRAL_STYLE_CHOICES:
        if style_key == "auto_best":
            continue
        seq = _build_style_choreography(
            style=style_key,
            num_plates=15,
            num_macros=15,
            cutout_indices=[0, 7, 14],
            rng=random.Random(42),
        )
        seen: set[int] = set()
        for _span, kind, params in seq:
            for k in ("plate", "panel", "card", "a", "b", "c", "macro", "top", "bot", "cutout_idx"):
                if k in params and isinstance(params[k], int):
                    seen.add(int(params[k]))
        assert seen == set(range(15)), f"Style {style_key} missed plates: {set(range(15)) - seen}"


def test_landscape_image_preserves_full_subject_width_in_9_16(tmp_path: Path) -> None:
    from PIL import Image
    from insta_agent.viral_vfx import load_cover_9_16

    # Draw a 16:9 image with bright red markers near left (12%) and right (88%) edges (representing front/rear bumpers!)
    im = Image.new("RGB", (1600, 900), color=(30, 35, 45))
    px = im.load()
    for y in range(360, 540):
        for x in range(180, 260):
            px[x, y] = (240, 20, 20)  # left bumper
        for x in range(1340, 1420):
            px[x, y] = (20, 240, 20)  # right rear tail
    p = tmp_path / "car_16x9.png"
    im.save(p)

    out = load_cover_9_16(p, width=1080, height=1920, zoom_margin=1.0)
    assert out.shape == (1920, 1080, 3)
    # Both left red bumper and right green tail must still be present (not cropped off!)
    assert int(out[:, :250, 2].max()) > 200  # BGR Red channel near left edge
    assert int(out[:, 830:, 1].max()) > 200  # BGR Green channel near right edge


def test_soft_cinema_slowmo_transitions_and_choreography() -> None:
    from insta_agent.viral_vfx import (
        VIRAL_SOFT_SLOWMO_MUSIC_POOL,
        render_light_leak_sweep,
        render_soft_focus_dissolve,
        render_soft_zoom_dissolve,
    )

    assert len(VIRAL_SOFT_SLOWMO_MUSIC_POOL) >= 8
    img_a = np.full((1920, 1080, 3), 40, dtype=np.uint8)
    img_b = np.full((1920, 1080, 3), 180, dtype=np.uint8)
    assert render_soft_focus_dissolve(img_a, img_b, 0.5).shape == img_a.shape
    assert render_light_leak_sweep(img_a, img_b, 0.5).shape == img_a.shape
    assert render_soft_zoom_dissolve(img_a, img_b, 0.5).shape == img_a.shape

    seq = _build_style_choreography(
        style="soft_cinema_slowmo",
        num_plates=5,
        num_macros=6,
        cutout_indices=[0, 2, 4],
        rng=random.Random(7),
    )
    assert all(kind == "soft_slowmo" for _, kind, _ in seq)
    assert {int(p["plate"]) for _, _, p in seq} == set(range(5))


def test_focal_ken_burns_and_macro_shot_fallback(tmp_path: Path) -> None:
    from insta_agent.config import Settings
    from insta_agent.viral_vfx import detect_focal_macro_shots, render_focal_ken_burns

    s = Settings(gemini_api_key="", output_dir=tmp_path / "out", data_dir=tmp_path / "data")
    shots = detect_focal_macro_shots(s, [Path(f"car_{i}.png") for i in range(5)], mock=True)
    assert len(shots) == 5
    assert all(sh.zoom0 >= 2.2 and sh.zoom1 <= 1.1 for sh in shots)

    canvas = np.full((1920, 1080, 3), 70, dtype=np.uint8)
    # Draw bright dot on headlight spot (0.25, 0.65)
    canvas[int(1920 * 0.65) - 10 : int(1920 * 0.65) + 10, int(1080 * 0.25) - 10 : int(1080 * 0.25) + 10] = (255, 255, 255)
    macro = render_focal_ken_burns(canvas, fx=0.25, fy=0.65, zoom=2.4)
    assert macro.shape == (1920, 1080, 3)
    # Macro zoom centered on headlight should show bright pixels right near the center of the frame
    assert int(macro[880:1040, 460:620].max()) == 255


def test_smooth_soft_cinema_shots_log_zoom_and_moody_grade() -> None:
    from insta_agent.viral_vfx import (
        FocalMacroShot,
        _build_soft_cinema_shots,
        _log_zoom,
        grade_luxury_soft_cinema,
    )

    # Log-space zoom moves at constant relative ratio per step
    r1 = _log_zoom(1.0, 1.08, 0.25) / _log_zoom(1.0, 1.08, 0.0)
    r2 = _log_zoom(1.0, 1.08, 0.75) / _log_zoom(1.0, 1.08, 0.50)
    assert abs(r1 - r2) < 1e-6

    shots = _build_soft_cinema_shots(
        num_plates=5,
        focal_shots=[FocalMacroShot(part_name=f"p{i}") for i in range(5)],
        total_duration_sec=15.0,
        beat_times_sec=[1.8, 3.6, 5.4, 7.2, 9.0, 10.8, 12.6],
    )
    # Alternating wide & dedicated crisp macro cuts (matching slowedit1/slowmoedit2 pacing!)
    assert len(shots) >= 8
    assert shots[0]["params"]["mode"] == "wide"
    assert shots[-1]["params"]["mode"] == "wide"
    assert any(s["params"]["mode"] == "macro" for s in shots)
    # Every shot has gentle glacial zoom (no violent 2.4x whip zoom!)
    for s in shots:
        z0 = float(s["params"]["zoom0"])
        z1 = float(s["params"]["zoom1"])
        assert abs(z1 - z0) <= 0.10
        assert float(s["t1"]) - float(s["t0"]) >= 0.90

    bright = np.full((120, 80, 3), 150, dtype=np.uint8)
    graded = grade_luxury_soft_cinema(bright)
    assert graded.shape == bright.shape
    # Moody low-key grade should be gently darker than bright source
    assert float(graded.mean()) < float(bright.mean())


def test_part_flash_glow_masks_bloom_and_pulse(tmp_path: Path) -> None:
    from insta_agent.config import Settings
    from insta_agent.viral_vfx import (
        apply_part_flash_pulse,
        build_part_glow_layer,
        detect_car_part_flash_masks,
    )

    s = Settings(gemini_api_key="", output_dir=tmp_path / "out", data_dir=tmp_path / "data")
    plans = detect_car_part_flash_masks(s, [Path("c0.png"), Path("c1.png")], mock=True)
    assert len(plans) == 2
    assert len(plans[0]) >= 3
    head_reg = plans[0][0]
    core, glow = build_part_glow_layer((1920, 1080), head_reg)
    assert core.shape == (1920, 1080)
    assert glow.shape == (1920, 1080, 3)

    dark_car = np.full((1920, 1080, 3), 40, dtype=np.uint8)
    flashed = apply_part_flash_pulse(dark_car, core, glow, 1.0, glow_tint=head_reg.glow_tint)
    assert flashed.shape == dark_car.shape
    # Glowing polygon region must blaze near pure white while far background corner stays dark!
    assert float(flashed[int(1920 * 0.59), int(1080 * 0.24)].mean()) > 235.0
    assert float(flashed[40, 40].mean()) < 55.0

    seq = _build_style_choreography(
        style="part_flash_glow",
        num_plates=5,
        num_macros=5,
        cutout_indices=[0, 2, 4],
        rng=random.Random(3),
    )
    assert all(k == "part_flash" for _, k, _ in seq)
    assert {int(p["plate"]) for _, _, p in seq} == set(range(5))


def test_lyrical_car_edit_events_teal_grade_and_giant_word(tmp_path: Path) -> None:
    from insta_agent.models import LyricCue, WordTiming
    from insta_agent.viral_vfx import (
        VIRAL_LYRICAL_CAR_MUSIC_POOL,
        build_lyrical_word_events,
        grade_teal_cinema,
        render_lyrical_word_layer,
    )

    assert len(VIRAL_LYRICAL_CAR_MUSIC_POOL) >= 8
    cues = [
        LyricCue(
            start_sec=0.5,
            end_sec=3.0,
            text="Take me to the moon",
            words=[
                WordTiming(start_sec=0.5, end_sec=0.85, word="Take"),
                WordTiming(start_sec=0.85, end_sec=1.15, word="me"),
                WordTiming(start_sec=1.15, end_sec=1.40, word="to"),
                WordTiming(start_sec=1.40, end_sec=1.70, word="the"),
                WordTiming(start_sec=1.70, end_sec=2.95, word="moon"),
            ],
        )
    ]
    events = build_lyrical_word_events(cues, duration_sec=4.0)
    assert len(events) == 5
    # Final word forced accent crimson OR hero giant for long sustained power word
    assert events[-1].word == "MOON"
    assert events[-1].kind in {"accent", "hero_giant"}

    font_p = get_settings().assets_dir / "fonts" / "Oswald-Medium.ttf"
    if font_p.exists():
        from insta_agent.viral_vfx import LyricalWordEvent

        giant = render_lyrical_word_layer(
            LyricalWordEvent(word="MOON", start_sec=1.7, end_sec=2.9, kind="hero_giant"),
            font_path=font_p,
        )
        assert giant.shape == (1920, 1080, 4)
        assert int(giant[:, :, 3].max()) >= 150

    sample = np.full((120, 80, 3), 120, dtype=np.uint8)
    teal = grade_teal_cinema(sample)
    assert teal.shape == sample.shape
    # Teal grade boosts blue/green relative to red in mid-dark shadows!
    assert float(teal[:, :, 0].mean()) > float(teal[:, :, 2].mean())

    seq = _build_style_choreography(
        style="lyrical_car_edit",
        num_plates=5,
        num_macros=5,
        cutout_indices=[0, 2, 4],
        rng=random.Random(5),
    )
    assert all(k == "lyrical_word" for _, k, _ in seq)
    assert {int(p["plate"]) for _, _, p in seq} == set(range(5))


def test_portal_slide_reveal_ghost_flow_and_diagonal_mirror_mask() -> None:
    from insta_agent.viral_vfx import (
        render_diagonal_mirror_mask_reveal,
        render_ghost_slide_flow,
    )

    p1 = np.full((320, 180, 3), (20, 20, 210), dtype=np.uint8)
    p2 = np.full((320, 180, 3), (20, 210, 20), dtype=np.uint8)
    p3 = np.full((320, 180, 3), (210, 60, 20), dtype=np.uint8)

    # Staggered dual-track ghost-slide must produce crisp frame and blend overlapping clips
    mid = render_ghost_slide_flow([p1, p2, p3], t_sec=0.35, clip_dur=0.60, direction=1, shift_px=40.0)
    assert mid.shape == (320, 180, 3)
    assert mid.dtype == np.uint8

    # Diagonal mirror-mask reveal: hairline closed slit at p=0 keeps background visible in corners;
    # fully open at p=1 reveals montage across corners while foreground cutout stays on top!
    bg = np.full((320, 180, 3), (20, 20, 20), dtype=np.uint8)
    montage = np.full((320, 180, 3), (40, 180, 240), dtype=np.uint8)
    cutout = np.zeros((320, 180, 4), dtype=np.uint8)
    cutout[110:210, 60:120, :3] = (30, 30, 230)  # BGR red hero subject in center
    cutout[110:210, 60:120, 3] = 255

    closed = render_diagonal_mirror_mask_reveal(bg, montage, cutout, progress=0.0, angle_deg=-27.0)
    opened = render_diagonal_mirror_mask_reveal(bg, montage, cutout, progress=1.0, angle_deg=-27.0)
    assert closed.shape == bg.shape and opened.shape == bg.shape
    # Corners stay dark when slit is closed, turn bright montage color when fully open!
    assert float(closed[10, 10].mean()) < 40.0
    assert float(opened[10, 10].mean()) > 120.0
    # Center hero cutout remains cleanly on top in front of the opening portal!
    assert int(opened[160, 90, 2]) > 200  # BGR Red channel

    seq = _build_style_choreography(
        style="portal_slide_reveal",
        num_plates=5,
        num_macros=5,
        cutout_indices=[0, 2, 4],
        rng=random.Random(11),
    )
    kinds = [k for _, k, _ in seq]
    assert "ghost_slide" in kinds and "portal_reveal" in kinds


def test_drive_queue_and_auto_best_interactive_flow(tmp_path: Path) -> None:
    from unittest.mock import patch
    from PIL import Image
    from insta_agent import editor_agents
    from insta_agent.config import Settings
    from insta_agent.db import Database
    from insta_agent.drive_queue import (
        DriveItem,
        _parse_gdrive_ls_output,
        is_ground_vehicle_category,
        pick_next_unedited_folder,
    )
    from insta_agent.viral_vfx import allowed_viral_styles_for_category, select_best_viral_style_ai

    # 1. Ground vehicle classification & style filtering
    assert is_ground_vehicle_category("Cars") is True
    assert is_ground_vehicle_category("Bikes") is True
    assert is_ground_vehicle_category("Luxury SUVs") is True
    assert is_ground_vehicle_category("Trucks") is True
    assert is_ground_vehicle_category("Superheroes") is False
    assert is_ground_vehicle_category("Fighter Jets") is False
    assert is_ground_vehicle_category("Yachts") is False

    hero_styles = [k for k, _ in allowed_viral_styles_for_category("Superheroes")]
    car_styles = [k for k, _ in allowed_viral_styles_for_category("Cars")]
    assert "auto_best" in hero_styles and "part_flash_glow" not in hero_styles
    assert "auto_best" in car_styles and "part_flash_glow" in car_styles

    # 2. gdrive ls parser & next-unedited selection (skips archives & already-edited folders)
    sample_out = (
        "ID                                 Name                   Type    Size\n"
        "---------------------------------  ---------------------  ------  ----\n"
        "id_arch                            Archive - Landscape    folder  0 B\n"
        "id_1                               Aston Martin DB12      folder  0 B\n"
        "id_2                               Bugatti Chiron         folder  0 B\n"
    )
    parsed = _parse_gdrive_ls_output(sample_out)
    assert len(parsed) == 3
    nxt = pick_next_unedited_folder(parsed, {"id_1"})
    assert nxt is not None and nxt.id == "id_2"

    # 3. auto_best AI decision fallback never picks part_flash_glow on Superheroes & rotates away from recent
    s = Settings(gemini_api_key="", telegram_bot_token="123:tok", telegram_chat_id="999", output_dir=tmp_path / "out", data_dir=tmp_path / "data")
    dec1 = select_best_viral_style_ai(s, image_paths=[], category_name="Superheroes", subject_name="Spider-Man", mock=True)
    assert dec1.selected_style == "portal_slide_reveal"
    dec2 = select_best_viral_style_ai(s, image_paths=[], category_name="Superheroes", subject_name="Spider-Man", recent_styles=["portal_slide_reveal"], mock=True)
    assert dec2.selected_style != "portal_slide_reveal"
    assert dec2.selected_style != "part_flash_glow"

    # 4. Full interactive Drive -> Category -> Subfolder -> auto_best -> Destination=telegram -> DB history
    db = Database(s.db_path)
    dl_img = tmp_path / "spidey_01.png"
    Image.new("RGB", (756, 1344), color=(180, 20, 30)).save(dl_img)
    fake_mp3 = tmp_path / "neon.m4a"
    fake_mp3.write_bytes(b"FAKEAUDIO")

    # Source=Drive(0), Category=Superheroes(0), Subfolder=Next Unedited(0), Style=auto_best(0), Title(0), Song(0), Duration(1), Destination=telegram(0)
    picks = iter([
        ("pick", 0), ("pick", 0), ("pick", 0), ("pick", 0),
        ("pick", 0), ("pick", 0), ("pick", 1), ("pick", 0),
    ])
    captured: dict = {}

    def _fake_render(cfg, **kw):
        captured.update(kw)
        kw["output_mp4"].parent.mkdir(parents=True, exist_ok=True)
        kw["output_mp4"].write_bytes(b"MP4")
        return {
            "status": "EDITED",
            "engine": "viral_vfx_60fps",
            "style": kw["style"],
            "video_path": str(kw["output_mp4"]),
            "duration_sec": kw["target_duration_sec"],
            "music_window_start_sec": 3.0,
            "music_drop_in_reel_sec": 2.0,
            "bpm": 140.0,
            "scenes_count": 6,
        }

    with (
        patch.object(editor_agents, "telegram_polling_session"),
        patch.object(editor_agents, "is_drive_available", return_value=(True, "cli")),
        patch.object(editor_agents, "list_drive_categories", return_value=[DriveItem(id="cat_h", name="Superheroes", is_folder=True)]),
        patch.object(editor_agents, "list_drive_subfolders", return_value=[DriveItem(id="sf_spidey", name="Spider-Man", is_folder=True)]),
        patch.object(editor_agents, "download_drive_folder_media", return_value=[dl_img]),
        patch.object(editor_agents, "request_telegram_creative_choice", side_effect=lambda *a, **k: next(picks)),
        patch.object(editor_agents, "fetch_fresh_viral_music", return_value=(fake_mp3, "Neon Blade", "MoonDeity")),
        patch.object(editor_agents, "render_viral_car_edit", side_effect=_fake_render),
        patch.object(editor_agents, "verify_mp4", return_value={"exists": True, "duration_sec": 17.0}),
        patch.object(editor_agents, "send_telegram_message"),
        patch.object(editor_agents, "send_telegram_video", return_value=True),
    ):
        res = editor_agents.run_editor_pipeline(s, db, interactive_telegram=True, mock=False)

    assert res["status"] == "EDITED"
    assert res["drive_category"] == "Superheroes"
    assert res["drive_folder_id"] == "sf_spidey"
    assert res["requested_style"] == "auto_best"
    assert captured["style"] == "portal_slide_reveal"
    assert "sf_spidey" in db.get_edited_drive_folder_ids()
    assert db.get_recent_edit_styles(limit=1) == ["portal_slide_reveal"]

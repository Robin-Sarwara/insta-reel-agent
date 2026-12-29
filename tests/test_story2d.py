"""Unit and offline end-to-end tests for the 2D HTML/CSS/SVG Story Reel Engine."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from insta_agent.config import Settings
from insta_agent.story2d import run_story2d_pipeline
from insta_agent.story2d.schemas import sanitize_custom_svg
from insta_agent.story2d.tts_audio import (
    _build_gemini_tts_payload,
    _split_tts_chunks,
    _strip_inline_vocal_tags,
    synthesize_story_bgm,
    synthesize_story_sfx,
)
from insta_agent.studio.media_analysts import probe_media_ffmpeg


def test_sanitize_custom_svg_strips_scripts_and_events() -> None:
    dirty = (
        '<svg viewBox="0 0 100 100" onload="alert(1)">'
        '<script>evil()</script>'
        '<foreignObject>bad</foreignObject>'
        '<a href="javascript:alert(2)"><circle cx="50" cy="50" r="40" onclick="x()" fill="#FFE047"/></a>'
        '</svg>'
    )
    clean = sanitize_custom_svg(dirty)
    assert "<script" not in clean.lower()
    assert "<foreignobject" not in clean.lower()
    assert "onload=" not in clean.lower()
    assert "onclick=" not in clean.lower()
    assert "javascript:" not in clean.lower()
    assert "<circle" in clean


def test_all_procedural_sfx_and_bgm_are_valid_and_audible() -> None:
    all_sfx = [
        "pop", "whatsapp_ding", "dhadaam", "alarm", "ghost_fade", "boing",
        "whoosh", "tick_up", "sad_trombone", "chime", "sparkle", "stamp",
        "sigh", "keyboard", "cash", "record_scratch", "clock_tick",
    ]
    for name in all_sfx:
        wav = synthesize_story_sfx(name)
        assert len(wav) > 1000, name
        assert np.isfinite(wav).all(), name
        assert float(np.max(np.abs(wav))) > 0.05, name

    for mood in ("comedy_quirky", "corporate_upbeat", "nostalgia_warm", "dramatic_reveal"):
        bgm = synthesize_story_bgm(mood, 3.0)  # type: ignore[arg-type]
        assert len(bgm) > 44100, mood
        assert np.isfinite(bgm).all(), mood
        assert float(np.max(np.abs(bgm))) > 0.02, mood


def test_split_tts_chunks_preserves_hindi_and_english_words() -> None:
    sample = (
        "दोस्तों का गोवा प्लान दुनिया का सबसे बड़ा साइंस फिक्शन है! "
        "पहले दिन WhatsApp ग्रुप में 50 मैसेज आते हैं, सब बोलते हैं भाई मैं पक्का चल रहा हूँ। "
        "तीसरे दिन बुकिंग का टाइम आता है तो एक-एक करके सब गायब हो जाते हैं, "
        "किसी का बॉस मना करता है और किसी की मम्मी बोलती है पहले शादी कर ले। "
        "And by Friday night, the entire group is eating momos near the metro station."
    )
    assert len(sample) > 260
    chunks = _split_tts_chunks(sample, max_chars=180)
    assert len(chunks) >= 2
    assert all(0 < len(c) <= 180 for c in chunks)
    assert " ".join(sample.split()) == " ".join(" ".join(chunks).split())


def test_strip_inline_vocal_tags_and_gemini_prompt() -> None:
    line = "अरे भाई! <laugh> टिकट देखी? <short pause> दादी बीमार! <gasp> बस अब मोमोज़ खाओ <sigh>।"
    stripped = _strip_inline_vocal_tags(line)
    assert "<laugh>" not in stripped
    assert "<short pause>" not in stripped
    assert "<gasp>" not in stripped
    assert "<sigh>" not in stripped
    assert "अरे भाई!" in stripped and "दादी बीमार!" in stripped

    payload = _build_gemini_tts_payload(line, "Puck", "Cheeky Indian stand-up comic", "hi")
    part = payload["contents"][0]["parts"][0]
    assert part["text"] == line
    assert "# AUDIO PROFILE" not in part["text"]
    assert "DIRECTOR'S NOTES" not in part["text"]
    assert part["speechMetadata"]["style"] == "Cheeky Indian stand-up comic"
    assert payload["generationConfig"]["speechConfig"]["voiceConfig"]["prebuiltVoiceConfig"]["voiceName"] == "Puck"


def test_story2d_offline_end_to_end_render(tmp_path: Path) -> None:
    settings = Settings(gemini_api_key="", output_dir=tmp_path / "out")
    out_dir = tmp_path / "demo_2d"
    res = run_story2d_pipeline(
        settings,
        "Doston ka Goa plan duniya ka sabse bada science fiction hai!",
        handle="@realsarcastic3151",
        language="en",  # mock English produces 1 fast scene (~2s)
        fps=15,
        output_dir=out_dir,
        mock=True,
    )
    assert res["status"] == "RENDERED"
    mp4 = Path(str(res["video_path"]))
    assert mp4.exists() and mp4.stat().st_size > 15_000
    assert Path(str(res["html_path"])).exists()
    assert Path(str(res["qc_sheet_path"])).exists()
    assert Path(str(res["reel_info_path"])).exists()
    assert Path(str(res["storyboard_path"])).exists()
    probe = probe_media_ffmpeg(mp4)
    assert probe["has_video"] and probe["has_audio"]
    assert probe["width"] == 1080 and probe["height"] == 1920
    assert float(probe["duration_sec"]) >= 1.5

"""Tests for the Multi-Agent AI Video/Reel Editor (Voice, Director, Timeline, Overlay, Audio, Integrator)."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from types import SimpleNamespace

from insta_agent import cli, editor_agents, notifier
from insta_agent.config import Settings, resolve_ffmpeg_exe
from insta_agent.db import Database
from insta_agent.models import (
    AudioMixSpec,
    EditMediaAsset,
    EditTaskPlan,
    TextOverlaySpec,
    TimelineSegmentSpec,
    VoiceEditBrief,
)
from insta_agent.renderer import verify_mp4
from insta_agent.visuals import generate_mock_background


def _make_sample_video(ffmpeg_exe: str, out_mp4: Path, *, duration: float = 4.0, color: str = "navy", with_audio: bool = True) -> Path:
    cmd = [
        ffmpeg_exe,
        "-y",
        "-f",
        "lavfi",
        "-i",
        f"color=c={color}:s=1280x720:d={duration:.1f}:r=30",
    ]
    if with_audio:
        cmd.extend(["-f", "lavfi", "-i", f"sine=frequency=440:duration={duration:.1f}"])
    cmd.extend(["-c:v", "libx264", "-pix_fmt", "yuv420p"])
    if with_audio:
        cmd.extend(["-c:a", "aac", "-ar", "44100", "-shortest"])
    cmd.append(str(out_mp4))
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    assert proc.returncode == 0 and out_mp4.exists(), proc.stderr[-400:]
    return out_mp4


def test_voice_instruction_agent_gemini_and_mock(monkeypatch, tmp_path: Path) -> None:
    voice_ogg = tmp_path / "voice.ogg"
    voice_ogg.write_bytes(b"OggS" + b"\x00" * 512)

    settings = Settings(
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "out",
        gemini_api_key="fake_key",
    )

    # 1. Mock/offline parser handles Hinglish/English notes deterministically
    brief_mock = editor_agents.VoiceInstructionAgent.analyze(
        settings,
        voice_files=[voice_ogg],
        text_notes=["Moody color grade lagao, slow motion karo, add music \"Alag Aasmaan\", write \"Peace begins here\", 12s"],
        work_dir=tmp_path,
        mock=True,
    )
    assert brief_mock.requested_color_grade == "moody"
    assert brief_mock.add_music is True
    assert brief_mock.target_duration_sec == 12.0
    assert "Peace begins here" in brief_mock.requested_overlays

    # 2. Gemini multimodal voice note + text synthesis passes audio/ogg Part and parses brief
    seen_contents: list = []
    expected = VoiceEditBrief(
        raw_transcript="Pehle video ko moody color do aur Alag Aasmaan gaana lagao.",
        detected_language="hinglish",
        normalized_instructions="Apply moody color grade and add Alag Aasmaan background music.",
        requested_mood="calm moody",
        requested_color_grade="moody",
        requested_song_query="Alag Aasmaan",
        add_music=True,
        keep_original_audio=True,
        auto_subtitles=True,
        requested_overlays=["Sukoon"],
    )

    class _FakeModels:
        def generate_content(self, *, model: str, contents, config=None):
            seen_contents.append(contents)
            return SimpleNamespace(text=expected.model_dump_json())

    monkeypatch.setattr(editor_agents.genai, "Client", lambda api_key="": SimpleNamespace(models=_FakeModels()))

    brief_live = editor_agents.VoiceInstructionAgent.analyze(
        settings,
        voice_files=[voice_ogg],
        text_notes=["Also add English subtitles"],
        work_dir=tmp_path,
        mock=False,
    )
    assert brief_live.detected_language == "hinglish"
    assert brief_live.requested_song_query == "Alag Aasmaan"
    assert brief_live.auto_subtitles is True
    assert seen_contents and any(getattr(p, "inline_data", None) is not None for p in seen_contents[0])


def test_edit_director_sanitizer_clamps_invalid_specs() -> None:
    assets = [
        EditMediaAsset(
            media_id="m1",
            kind="video",
            local_path="clip1.mp4",
            duration_sec=5.0,
            width=1920,
            height=1080,
            has_audio=False,
            filename="clip1.mp4",
        ),
        EditMediaAsset(
            media_id="m2",
            kind="image",
            local_path="pic.png",
            duration_sec=0.0,
            width=1080,
            height=1920,
            has_audio=False,
            filename="pic.png",
        ),
    ]
    brief = VoiceEditBrief(
        normalized_instructions="Edit clips cleanly.",
        requested_color_grade="warm",
        add_music=False,
        keep_original_audio=True,
    )
    dirty_plan = EditTaskPlan(
        timeline_tasks=[
            TimelineSegmentSpec(
                source_type="user_media",
                media_id="m99",  # invalid -> maps to default m1
                trim_start_sec=0.5,
                trim_end_sec=45.0,  # exceeds 5.0 -> clamped to 5.0
                speed=4.0,  # exceeds 2.0 -> clamped to 2.0
                color_grade="warm",
            ),
            TimelineSegmentSpec(
                source_type="user_media",
                media_id="m2",
                display_duration_sec=0.1,  # too short -> clamped to 1.0
                speed=0.1,  # too slow -> clamped to 0.5
            ),
        ],
        overlay_tasks=[
            TextOverlaySpec(text="Hello", start_sec=0.0, end_sec=99.0, font_scale=5.0),
            TextOverlaySpec(text="   ", start_sec=0.0, end_sec=2.0),  # empty -> dropped
        ],
        audio_task=AudioMixSpec(mode="original_only", original_volume=1.0),
    )

    clean = editor_agents.sanitize_edit_plan(dirty_plan, assets, brief, has_custom_music=False)
    assert clean.timeline_tasks[0].media_id == "m1"
    assert clean.timeline_tasks[0].trim_end_sec == 5.0
    assert clean.timeline_tasks[0].speed == 2.0
    assert clean.timeline_tasks[1].display_duration_sec == 1.0
    assert clean.timeline_tasks[1].speed == 0.5
    total_dur = sum(s.display_duration_sec for s in clean.timeline_tasks)
    assert len(clean.overlay_tasks) == 1
    assert clean.overlay_tasks[0].end_sec <= total_dur + 0.01
    assert clean.overlay_tasks[0].font_scale == 1.6
    # Neither asset has audio -> original_only cleanly reconciles to silent
    assert clean.audio_task.mode == "silent"


def test_telegram_editor_intake_videos_photos_voice_and_cancel(monkeypatch, tmp_path: Path) -> None:
    settings = Settings(
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "out",
        telegram_bot_token="123:fake",
        telegram_chat_id="999",
        telegram_webhook_url="",
        telegram_webhook_secret="",
    )
    monkeypatch.setattr(notifier, "send_telegram_message", lambda *a, **kw: True)
    monkeypatch.setattr(notifier.time, "sleep", lambda *_a, **_kw: None)

    def _mock_intake(updates_seq):
        state = {"pick_id": "ed0", "idx": 0}

        class _Resp:
            def __init__(self, status_code: int, payload=None, content: bytes = b"") -> None:
                self.status_code = status_code
                self._payload = payload or {}
                self.content = content
                self.text = str(self._payload)

            def json(self) -> dict:
                return self._payload

        class _FakeClient:
            def __init__(self, *args, **kwargs) -> None:
                pass

            def __enter__(self):
                return self

            def __exit__(self, *args) -> None:
                return None

            def post(self, url: str, json: dict | None = None, **kw):
                if url.endswith("/sendMessage") and json and "reply_markup" in json:
                    cb = json["reply_markup"]["inline_keyboard"][0][0]["callback_data"]
                    state["pick_id"] = cb.split(":")[1]
                    return _Resp(200, {"ok": True, "result": {"message_id": 91}})
                return _Resp(200, {"ok": True})

            def get(self, url: str, params: dict | None = None, **kw):
                if url.endswith("/getFile"):
                    fid = (params or {}).get("file_id", "")
                    ext = "mp4" if "vid" in fid else ("jpg" if "pic" in fid else "ogg")
                    return _Resp(200, {"ok": True, "result": {"file_path": f"files/{fid}.{ext}"}})
                if "/file/bot" in url:
                    return _Resp(200, content=b"DATA" * 300)
                if (params or {}).get("timeout") == 0:
                    return _Resp(200, {"ok": True, "result": []})
                idx = state["idx"]
                state["idx"] += 1
                if idx >= len(updates_seq):
                    return _Resp(200, {"ok": True, "result": []})
                return _Resp(200, {"ok": True, "result": updates_seq[idx](state["pick_id"])})

        monkeypatch.setattr(notifier.httpx, "Client", _FakeClient)

    # 1. Video + Photo + Voice + Text + Start Editing button
    _mock_intake(
        [
            lambda pid: [{"update_id": 1, "message": {"chat": {"id": 999}, "video": {"file_id": "vid1"}, "caption": "Make it warm"}}],
            lambda pid: [{"update_id": 2, "message": {"chat": {"id": 999}, "photo": [{"file_id": "pic_s"}, {"file_id": "pic_lg"}]}}],
            lambda pid: [{"update_id": 3, "message": {"chat": {"id": 999}, "voice": {"file_id": "voice1"}}}],
            lambda pid: [{"update_id": 4, "message": {"chat": {"id": 999}, "text": "Add gentle lo-fi beat"}}],
            lambda pid: [{"update_id": 5, "callback_query": {"id": "cb_go", "data": f"edstart:{pid}", "message": {"chat": {"id": 999}}}}],
        ]
    )
    act, bundle = notifier.request_telegram_editor_intake(settings, work_dir=tmp_path / "intake1", timeout_sec=10)
    assert act == "ready"
    assert len(bundle["media_files"]) == 2
    assert bundle["media_files"][0][0] == "video" and bundle["media_files"][1][0] == "image"
    assert len(bundle["voice_files"]) == 1
    assert bundle["text_notes"] == ["Make it warm", "Add gentle lo-fi beat"]

    # 2. Cancel button aborts cleanly
    _mock_intake([lambda pid: [{"update_id": 6, "callback_query": {"id": "cb_x", "data": f"edcancel:{pid}", "message": {"chat": {"id": 999}}}}]])
    act2, _b2 = notifier.request_telegram_editor_intake(settings, work_dir=tmp_path / "intake2", timeout_sec=5)
    assert act2 == "cancel"


def test_multi_agent_editor_end_to_end_real_ffmpeg_render(tmp_path: Path) -> None:
    settings = Settings(
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "out",
        assets_dir=tmp_path / "assets",
        gemini_api_key="",
        telegram_webhook_url="",
        telegram_webhook_secret="",
    )
    settings.ensure_directories()
    db = Database(settings.for_account("hi").db_path)
    ffmpeg_exe = resolve_ffmpeg_exe(settings)

    sample_vid = _make_sample_video(ffmpeg_exe, tmp_path / "input.mp4", duration=3.5, with_audio=True)
    sample_img = tmp_path / "input.png"
    generate_mock_background(sample_img, pillar="peace", style_preset="poetic_serif", seed=5)
    sample_voice = tmp_path / "voice.ogg"
    sample_voice.write_bytes(b"OggS" + b"\x00" * 512)

    res = editor_agents.run_editor_pipeline(
        settings,
        db,
        media_paths=[sample_vid, sample_img],
        voice_paths=[sample_voice],
        text_instructions=[
            'Apply moody color grade, fit blur frame, add music, write "Moments like this"'
        ],
        interactive_telegram=False,
        mock=True,
    )
    assert res["status"] == "EDITED"
    assert res["segments_count"] == 2
    assert res["overlays_count"] == 1
    assert res["audio_mode"] == "original_plus_music"

    out_mp4 = Path(str(res["video_path"]))
    out_cover = Path(str(res["cover_path"]))
    out_meta = Path(str(res["meta_path"]))
    assert out_mp4.exists()
    assert out_cover.exists()
    assert out_meta.exists()

    info = verify_mp4(out_mp4, settings)
    assert info["resolution"] == "1080x1920"
    assert info["video_codec"] == "h264"
    assert info["audio_codec"] == "aac"
    assert info["fps"] == 30.0
    assert float(info["duration_sec"]) >= 4.0

    meta = json.loads(out_meta.read_text(encoding="utf-8"))
    assert meta["voice_brief"]["requested_color_grade"] == "moody"
    assert len(meta["media_assets"]) == 2


def test_cli_edit_subcommand_dispatch(monkeypatch, tmp_path: Path) -> None:
    vid = tmp_path / "clip.mp4"
    vid.write_bytes(b"MP4")
    settings = Settings(
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "out",
        telegram_webhook_url="",
        telegram_webhook_secret="",
    )
    calls: list[dict] = []
    monkeypatch.setattr(cli, "get_settings", lambda: settings)
    monkeypatch.setattr(cli, "Database", lambda db_path: Database(db_path))
    monkeypatch.setattr(
        cli,
        "run_editor_pipeline",
        lambda cfg, db, **kw: calls.append(dict(kw)) or {"status": "EDITED"},
    )

    rc = cli.main(
        [
            "edit",
            "--account",
            "hi",
            "--media",
            str(vid),
            "--prompt",
            "warm cinematic edit",
            "--mock",
            "--no-telegram",
        ]
    )
    assert rc == 0
    assert calls[0]["media_paths"] == [vid]
    assert calls[0]["text_instructions"] == ["warm cinematic edit"]
    assert calls[0]["mock"] is True
    assert calls[0]["interactive_telegram"] is False


def test_request_telegram_creative_choice_button_text_cancel_timeout(monkeypatch, tmp_path: Path) -> None:
    import httpx

    settings = Settings(
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "out",
        telegram_bot_token="123:fake",
        telegram_chat_id="999",
        telegram_webhook_url="",
        telegram_webhook_secret="",
    )
    monkeypatch.setattr(notifier, "send_telegram_message", lambda *a, **kw: True)
    monkeypatch.setattr(notifier.time, "sleep", lambda *_a, **_kw: None)

    def _mock_updates(updates_seq):
        state = {"pick_id": "cc0", "idx": 0}

        class _Resp:
            def __init__(self, status_code: int, payload=None) -> None:
                self.status_code = status_code
                self._payload = payload or {}
                self.text = str(self._payload)

            def json(self) -> dict:
                return self._payload

        class _FakeClient:
            def __init__(self, *args, **kwargs) -> None:
                pass

            def __enter__(self):
                return self

            def __exit__(self, *args) -> None:
                return None

            def post(self, url: str, json: dict | None = None, **kw):
                if url.endswith("/sendMessage") and json and "reply_markup" in json:
                    cb = json["reply_markup"]["inline_keyboard"][0][0]["callback_data"]
                    state["pick_id"] = cb.split(":")[1]
                    return _Resp(200, {"ok": True, "result": {"message_id": 71}})
                return _Resp(200, {"ok": True})

            def get(self, url: str, params: dict | None = None, **kw):
                if (params or {}).get("timeout") == 0:
                    return _Resp(200, {"ok": True, "result": []})
                idx = state["idx"]
                state["idx"] += 1
                if idx >= len(updates_seq):
                    return _Resp(200, {"ok": True, "result": []})
                return _Resp(200, {"ok": True, "result": updates_seq[idx](state["pick_id"])})

        monkeypatch.setattr(httpx, "Client", _FakeClient)

    opts = ["🎬 Cinematic", "🌅 Warm", "🌙 Moody"]

    # 1. Button click
    _mock_updates([lambda pid: [{"update_id": 1, "callback_query": {"id": "cb1", "data": f"cc:{pid}:1", "message": {"chat": {"id": 999}}}}]])
    assert notifier.request_telegram_creative_choice(settings, "Pick look", opts, timeout_sec=5) == ("pick", 1)

    # 2. Numeric text reply "3" -> index 2
    _mock_updates([lambda pid: [{"update_id": 2, "message": {"chat": {"id": 999}, "text": "3"}}]])
    assert notifier.request_telegram_creative_choice(settings, "Pick look", opts, timeout_sec=5) == ("pick", 2)

    # 3. Custom free-text reply preserves text
    _mock_updates([lambda pid: [{"update_id": 3, "message": {"chat": {"id": 999}, "text": "Golden Sunset Glow"}}]])
    assert notifier.request_telegram_creative_choice(settings, "Pick look", opts, timeout_sec=5) == ("custom", "Golden Sunset Glow")

    # 4. Cancel callback
    _mock_updates([lambda pid: [{"update_id": 4, "callback_query": {"id": "cb2", "data": f"cccancel:{pid}", "message": {"chat": {"id": 999}}}}]])
    assert notifier.request_telegram_creative_choice(settings, "Pick look", opts, default_index=0, timeout_sec=5) == ("cancel", 0)

    # 5. Timeout defaults to default_index
    _mock_updates([])
    assert notifier.request_telegram_creative_choice(settings, "Pick look", opts, default_index=2, timeout_sec=1) == ("timeout", 2)


def test_creative_consultant_offers_quotes_songs_and_style_choices(monkeypatch, tmp_path: Path) -> None:
    from insta_agent.ideation import MOCK_CANDIDATES
    from insta_agent.models import AudioLyricAnalysis, AudioTrack, CriticScore

    settings = Settings(
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "out",
        telegram_bot_token="123:fake",
        telegram_chat_id="999",
        telegram_webhook_url="",
        telegram_webhook_secret="",
        gemini_api_key="",
    )
    db = Database(settings.for_account("hi").db_path)
    media = [
        EditMediaAsset(
            media_id="m1",
            kind="image",
            local_path=str(tmp_path / "photo.png"),
            width=1080,
            height=1920,
            filename="photo.png",
        )
    ]
    brief = VoiceEditBrief(
        normalized_instructions="Write a peaceful quote on my photo and add a calm song.",
        detected_language="en",
        requested_color_grade="cinematic",
        add_music=True,
        wants_quote_options=True,
        wants_song_choices=True,
        requested_quote_pillar="peace",
    )

    sample_cand = MOCK_CANDIDATES["peace"][0]
    sample_score = CriticScore(
        candidate_index=0,
        scroll_stop=9.0,
        anti_cliche=9.0,
        shareability=9.0,
        audio_visual_fit=9.0,
        overall_score=9.0,
        reasoning="ok",
        approved=True,
    )
    song_file = tmp_path / "chosen_song.mp3"
    song_file.write_bytes(b"MP3" * 200)
    chosen_track = AudioTrack(
        audio_id="tr_1",
        source="deezer",
        title="Alag Aasmaan",
        artist="Anuv Jain",
        duration_ms=22000,
        local_path=str(song_file),
    )

    monkeypatch.setattr(editor_agents, "generate_ranked_candidates", lambda *a, **kw: (None, [(sample_cand, sample_score)]))
    monkeypatch.setattr(editor_agents, "request_telegram_quote_selection", lambda *a, **kw: ("pick", 0))
    monkeypatch.setattr(
        editor_agents,
        "select_audio_candidates",
        lambda *a, **kw: [
            (
                chosen_track,
                AudioLyricAnalysis(has_singing_vocals=True, is_spoken_monologue=False, mood_fit_score=9.3, audio_quality_score=9.1, approved=True),
            )
        ],
    )
    monkeypatch.setattr(editor_agents, "slice_audio_preview_clip", lambda *a, **kw: None)
    monkeypatch.setattr(editor_agents, "request_telegram_song_selection", lambda *a, **kw: ("pick", 0, ""))
    monkeypatch.setattr(editor_agents, "request_telegram_creative_choice", lambda *a, **kw: ("pick", 1))  # Warm Golden Hour
    monkeypatch.setattr(editor_agents, "send_telegram_message", lambda *a, **kw: True)

    res = editor_agents.CreativeConsultantAgent.consult(
        settings,
        db,
        brief=brief,
        media_assets=media,
        has_custom_music=False,
        work_dir=tmp_path,
        timeout_sec=5,
        mock=True,
    )
    assert res.status == "ok"
    assert res.chosen_quote_text == sample_cand.hook.strip()
    assert sample_cand.hook.strip() in res.brief.requested_overlays[0]
    assert res.chosen_audio_track is not None and res.chosen_audio_track.title == "Alag Aasmaan"
    assert res.brief.requested_color_grade == "warm"
    assert len(res.extra_notes) == 3

    # Cancel at song choice aborts cleanly with cancelled_stage
    monkeypatch.setattr(editor_agents, "request_telegram_song_selection", lambda *a, **kw: ("cancel", 0, ""))
    res_cancel = editor_agents.CreativeConsultantAgent.consult(
        settings,
        db,
        brief=brief,
        media_assets=media,
        has_custom_music=False,
        work_dir=tmp_path,
        timeout_sec=5,
        mock=True,
    )
    assert res_cancel.status == "cancel"
    assert res_cancel.cancelled_stage == "song_choice"


def test_editor_pipeline_song_lyrics_on_user_photo_end_to_end(tmp_path: Path) -> None:
    from insta_agent.audio import generate_ambient_wav

    settings = Settings(
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "out",
        assets_dir=tmp_path / "assets",
        gemini_api_key="",
        telegram_webhook_url="",
        telegram_webhook_secret="",
    )
    settings.ensure_directories()
    db = Database(settings.for_account("hi").db_path)

    photo = tmp_path / "portrait.png"
    generate_mock_background(photo, pillar="love", style_preset="poetic_serif", seed=21)
    custom_song = tmp_path / "song.wav"
    generate_ambient_wav(custom_song, pillar="love", duration_sec=6.0)

    res = editor_agents.run_editor_pipeline(
        settings,
        db,
        media_paths=[photo],
        custom_music_paths=[custom_song],
        text_instructions=["Add synced song lyrics on my photo, warm grade, 5s"],
        interactive_telegram=False,
        mock=True,
    )
    assert res["status"] == "EDITED"
    assert res["voice_brief"]["wants_lyrics_overlay"] is True
    assert res["overlays_count"] >= 2
    assert res["audio_mode"] == "music_only"
    info = verify_mp4(Path(str(res["video_path"])), settings)
    assert info["resolution"] == "1080x1920"
    assert info["video_codec"] == "h264"
    assert info["audio_codec"] == "aac"


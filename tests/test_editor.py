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


def test_creative_consultant_song_browser_audio_id_uses_exact_song_and_start_sec(monkeypatch, tmp_path: Path) -> None:
    from insta_agent.models import AudioLyricAnalysis, AudioTrack

    settings = Settings(
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "out",
        telegram_bot_token="123:fake",
        telegram_chat_id="999",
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
        normalized_instructions="Add music to my photo.",
        detected_language="en",
        requested_color_grade="warm",
        add_music=True,
        wants_quote_options=False,
        wants_song_choices=True,
        requested_quote_pillar="love",
    )

    cand_track = AudioTrack(
        audio_id="tr_default",
        source="deezer",
        title="Default Track",
        artist="Default Artist",
        duration_ms=25000,
    )
    picked_file = tmp_path / "picked.m4a"
    picked_file.write_bytes(b"M4A" * 500)
    exact_picked = AudioTrack(
        audio_id="itunes_1635014240",
        source="itunes",
        title="Kesariya",
        artist="Arijit Singh",
        duration_ms=30000,
        start_sec=11.0,
        local_path=str(picked_file),
    )

    select_calls: list[dict] = []
    resolve_calls: list[dict] = []

    def _fake_select(*args, **kwargs):
        select_calls.append(dict(kwargs))
        return [
            (
                cand_track,
                AudioLyricAnalysis(has_singing_vocals=True, is_spoken_monologue=False, mood_fit_score=9.0, audio_quality_score=9.0, approved=True),
            )
        ]

    def _fake_resolve(cfg, database, audio_id, pillar, **kwargs):
        resolve_calls.append({"audio_id": audio_id, **kwargs})
        return exact_picked

    monkeypatch.setattr(editor_agents, "select_audio_candidates", _fake_select)
    monkeypatch.setattr(editor_agents, "slice_audio_preview_clip", lambda *a, **kw: None)
    monkeypatch.setattr(
        editor_agents,
        "request_telegram_song_selection",
        lambda *a, **kw: (
            "audio_id",
            0,
            json.dumps(
                {
                    "audio_id": "itunes_1635014240",
                    "start_sec": 11,
                    "title": "Kesariya",
                    "artist": "Arijit Singh",
                    "preview_url": "https://audio-ssl.itunes.apple.com/preview.m4a",
                }
            ),
        ),
    )
    monkeypatch.setattr(editor_agents, "resolve_audio_track_by_id", _fake_resolve)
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
    assert len(select_calls) == 1
    assert len(resolve_calls) == 1
    assert resolve_calls[0]["audio_id"] == "itunes_1635014240"
    assert resolve_calls[0]["custom_start_sec"] == 11.0
    assert resolve_calls[0]["fallback_download_url"] == "https://audio-ssl.itunes.apple.com/preview.m4a"
    assert resolve_calls[0]["fallback_title"] == "Kesariya"
    assert resolve_calls[0]["fallback_artist"] == "Arijit Singh"
    assert res.chosen_audio_track is not None
    assert res.chosen_audio_track.audio_id == "itunes_1635014240"
    assert res.chosen_audio_track.title == "Kesariya"


def test_creative_consultant_more_then_search_then_pick_stays_in_loop(monkeypatch, tmp_path: Path) -> None:
    from insta_agent.models import AudioLyricAnalysis, AudioTrack

    settings = Settings(
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "out",
        telegram_bot_token="123:fake",
        telegram_chat_id="999",
        gemini_api_key="",
        telegram_audio_max_rounds=3,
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
        normalized_instructions="Add music",
        detected_language="en",
        requested_color_grade="warm",
        add_music=True,
        wants_quote_options=False,
        wants_song_choices=True,
        requested_quote_pillar="peace",
    )

    def _mk(aid: str, title: str):
        return (
            AudioTrack(audio_id=aid, source="deezer", title=title, artist="Artist", duration_ms=25000),
            AudioLyricAnalysis(has_singing_vocals=True, is_spoken_monologue=False, mood_fit_score=9.0, audio_quality_score=9.0, approved=True),
        )

    queries_seen: list[str] = []

    def _fake_select(*args, **kwargs):
        q = kwargs.get("music_query_override", "")
        queries_seen.append(q)
        if q == "Kun Faya Kun":
            return [_mk("dz_kfk", "Kun Faya Kun")]
        return [_mk(f"dz_{len(queries_seen)}", f"Trending {len(queries_seen)}")]

    actions = iter([("more", 0, ""), ("search", 0, "Kun Faya Kun"), ("pick", 0, "")])
    monkeypatch.setattr(editor_agents, "select_audio_candidates", _fake_select)
    monkeypatch.setattr(editor_agents, "slice_audio_preview_clip", lambda *a, **kw: None)
    monkeypatch.setattr(editor_agents, "request_telegram_song_selection", lambda *a, **kw: next(actions))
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
    assert queries_seen == ["", "", "Kun Faya Kun"]
    assert res.chosen_audio_track is not None
    assert res.chosen_audio_track.audio_id == "dz_kfk"
    assert res.chosen_audio_track.title == "Kun Faya Kun"


def test_creative_consultant_failed_audio_id_searches_selected_title_with_warning(monkeypatch, tmp_path: Path) -> None:
    from insta_agent.models import AudioLyricAnalysis, AudioTrack

    settings = Settings(
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "out",
        telegram_bot_token="123:fake",
        telegram_chat_id="999",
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
        normalized_instructions="Add song",
        detected_language="en",
        requested_color_grade="warm",
        add_music=True,
        wants_quote_options=False,
        wants_song_choices=True,
        requested_quote_pillar="love",
    )

    queries_seen: list[str] = []
    sent_msgs: list[str] = []

    def _fake_select(*args, **kwargs):
        q = kwargs.get("music_query_override", "")
        queries_seen.append(q)
        if q == "Pal Pal Dil Ke Paas":
            return [
                (
                    AudioTrack(audio_id="dz_pal", source="deezer", title="Pal Pal Dil Ke Paas", artist="Kishore Kumar", duration_ms=25000),
                    AudioLyricAnalysis(has_singing_vocals=True, is_spoken_monologue=False, mood_fit_score=9.2, audio_quality_score=9.0, approved=True),
                )
            ]
        return [
            (
                AudioTrack(audio_id="dz_init", source="deezer", title="Initial Song", artist="Artist", duration_ms=25000),
                AudioLyricAnalysis(has_singing_vocals=True, is_spoken_monologue=False, mood_fit_score=8.5, audio_quality_score=8.5, approved=True),
            )
        ]

    actions = iter(
        [
            ("audio_id", 0, json.dumps({"audio_id": "itunes_111222", "start_sec": -1, "title": "Pal Pal Dil Ke Paas"})),
            ("pick", 0, ""),
        ]
    )
    monkeypatch.setattr(editor_agents, "select_audio_candidates", _fake_select)
    monkeypatch.setattr(editor_agents, "slice_audio_preview_clip", lambda *a, **kw: None)
    monkeypatch.setattr(editor_agents, "request_telegram_song_selection", lambda *a, **kw: next(actions))
    monkeypatch.setattr(editor_agents, "resolve_audio_track_by_id", lambda *a, **kw: None)
    monkeypatch.setattr(editor_agents, "send_telegram_message", lambda cfg, msg: sent_msgs.append(msg) or True)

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
    assert queries_seen == ["", "Pal Pal Dil Ke Paas"]
    assert any("Pal Pal Dil Ke Paas" in m for m in sent_msgs)
    assert res.chosen_audio_track is not None
    assert res.chosen_audio_track.audio_id == "dz_pal"


def test_pro_effects_lut_photo_enhance_beats_and_negative_space(tmp_path: Path) -> None:
    import numpy as np
    from PIL import Image
    from insta_agent import pro_effects
    from insta_agent.audio import generate_ambient_wav

    # 1. 3D .cube LUT generation
    lut_path = tmp_path / "cine.cube"
    pro_effects.generate_cinema_lut_cube("cinematic", lut_path, size=17)
    lut_lines = lut_path.read_text(encoding="utf-8").splitlines()
    assert "LUT_3D_SIZE 17" in lut_lines
    assert len(lut_lines) == 4 + (17 ** 3)

    # 2. Bright clean sky top (y < 0.35), busy dark terrain bottom -> must choose upper_sky + dark_ink
    arr = np.zeros((960, 540, 3), dtype=np.uint8)
    arr[:350, :, :] = [215, 224, 232]
    rng = np.random.default_rng(7)
    arr[350:, :, :] = rng.integers(15, 110, size=(610, 540, 3), dtype=np.uint8)
    photo_path = tmp_path / "mountain_sky.png"
    Image.fromarray(arr, mode="RGB").save(photo_path, format="PNG")

    comp = pro_effects.analyze_image_negative_space(photo_path)
    assert comp.safe_zone == "upper_sky"
    assert comp.recommended_ink == "dark_ink"
    assert comp.zone_luma >= 0.70

    # 3. Studio OpenCV CLAHE dehaze + cinema grading + bloom + grain
    enhanced_path = tmp_path / "enhanced_9x16.png"
    pro_effects.enhance_cinema_photo(photo_path, enhanced_path, grade="cinematic")
    assert enhanced_path.exists()
    with Image.open(enhanced_path) as im:
        assert im.size == (1080, 1920)

    # 4. Rhythmic beat detection on audio
    wav_path = tmp_path / "beat.wav"
    generate_ambient_wav(wav_path, pillar="travel", duration_sec=6.0)
    beats = pro_effects.detect_audio_beats(wav_path, duration_sec=6.0)
    assert len(beats) >= 1
    assert all(0.25 <= b <= 5.75 for b in beats)


def test_visual_composition_agent_gemini_and_fallback(monkeypatch, tmp_path: Path) -> None:
    import types as pytypes
    import numpy as np
    from PIL import Image
    from insta_agent.config import resolve_ffmpeg_exe
    from insta_agent.models import VisualCompositionAnalysis

    arr = np.zeros((960, 540, 3), dtype=np.uint8)
    arr[:340, :, :] = [210, 220, 228]
    rng = np.random.default_rng(11)
    arr[340:, :, :] = rng.integers(10, 95, size=(620, 540, 3), dtype=np.uint8)
    img_path = tmp_path / "scene.png"
    Image.fromarray(arr, mode="RGB").save(img_path)

    asset = EditMediaAsset(
        media_id="m1",
        kind="image",
        local_path=str(img_path),
        width=540,
        height=960,
        filename="scene.png",
    )
    settings_mock = Settings(data_dir=tmp_path / "d", output_dir=tmp_path / "o", gemini_api_key="")
    ffmpeg_exe = resolve_ffmpeg_exe(settings_mock)

    fallback = editor_agents.VisualCompositionAgent.inspect(
        settings_mock,
        media_assets=[asset],
        ffmpeg_exe=ffmpeg_exe,
        work_dir=tmp_path,
        mock=True,
    )
    assert fallback.safe_zone == "upper_sky"
    assert fallback.recommended_ink == "dark_ink"

    fake_comp = VisualCompositionAnalysis(
        subject_box=[0.2, 0.4, 0.8, 0.95],
        safe_zone="upper_third",
        y_ratio=0.22,
        zone_luma=0.78,
        recommended_ink="dark_ink",
        recommended_grade="moody",
        eyebrow_hint="HIMALAYAS",
        scene_summary="Open mist above mountain ridge.",
    )

    class _FakeModels:
        def generate_content(self, **kwargs):
            return pytypes.SimpleNamespace(text=fake_comp.model_dump_json())

    class _FakeClient:
        def __init__(self, api_key: str = ""):
            self.models = _FakeModels()

    monkeypatch.setattr(editor_agents.genai, "Client", _FakeClient)
    settings_live = Settings(data_dir=tmp_path / "d2", output_dir=tmp_path / "o2", gemini_api_key="AIzaFakeKey123")
    vision = editor_agents.VisualCompositionAgent.inspect(
        settings_live,
        media_assets=[asset],
        ffmpeg_exe=ffmpeg_exe,
        work_dir=tmp_path,
        mock=False,
    )
    assert vision.safe_zone == "upper_third"
    assert vision.y_ratio == 0.22
    assert vision.eyebrow_hint == "HIMALAYAS"
    assert vision.recommended_grade == "moody"


def test_pro_editor_v2_xfade_lut_kinetic_text_and_loudnorm_render(tmp_path: Path) -> None:
    import re
    import subprocess
    import numpy as np
    from PIL import Image
    from insta_agent.audio import generate_ambient_wav
    from insta_agent.config import resolve_ffmpeg_exe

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

    # Photo with clean sky + video clip + quiet (-28 dB) audio track
    arr = np.zeros((1280, 720, 3), dtype=np.uint8)
    arr[:440, :, :] = [212, 222, 232]
    rng = np.random.default_rng(19)
    arr[440:, :, :] = rng.integers(20, 100, size=(840, 720, 3), dtype=np.uint8)
    photo = tmp_path / "mist_photo.png"
    Image.fromarray(arr, mode="RGB").save(photo)

    vid = tmp_path / "clip2.mp4"
    ffmpeg_exe = resolve_ffmpeg_exe(settings)
    subprocess.run(
        [
            ffmpeg_exe,
            "-y",
            "-f",
            "lavfi",
            "-i",
            "color=c=0x263238:s=720x1280:d=3.5:r=30",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(vid),
        ],
        capture_output=True,
        check=True,
    )

    loud_wav = tmp_path / "raw_music.wav"
    quiet_wav = tmp_path / "quiet_music.wav"
    generate_ambient_wav(loud_wav, pillar="peace", duration_sec=8.0)
    subprocess.run(
        [ffmpeg_exe, "-y", "-i", str(loud_wav), "-af", "volume=-16dB", str(quiet_wav)],
        capture_output=True,
        check=True,
    )

    res = editor_agents.run_editor_pipeline(
        settings,
        db,
        media_paths=[photo, vid],
        custom_music_paths=[quiet_wav],
        text_instructions=['Cinematic grade, 6.5s, write quote "Silence speaks loudest"'],
        interactive_telegram=False,
        mock=True,
    )
    assert res["status"] == "EDITED"
    out_mp4 = Path(str(res["video_path"]))
    info = verify_mp4(out_mp4, settings)
    assert info["resolution"] == "1080x1920"
    assert info["video_codec"] == "h264"
    assert info["audio_codec"] == "aac"
    # Multi-clip xfade shortens raw sum by transition overlap
    assert 5.0 <= float(res["duration_sec"]) <= 6.6

    meta = json.loads(Path(str(res["meta_path"])).read_text(encoding="utf-8"))
    assert meta["visual_composition"]["safe_zone"] == "upper_sky"
    assert isinstance(meta["detected_beats"], list) and len(meta["detected_beats"]) >= 1

    # Verify -14 LUFS loudnorm lifted the quiet -16dB input cleanly into broadcast loudness range
    vol_proc = subprocess.run(
        [ffmpeg_exe, "-i", str(out_mp4), "-af", "volumedetect", "-f", "null", "-"],
        capture_output=True,
        text=True,
        check=False,
    )
    m = re.search(r"mean_volume:\s*([-\d.]+)\s*dB", vol_proc.stderr or "")
    assert m is not None
    assert float(m.group(1)) > -20.5


def test_pro_effects_subject_depth_layers_inpainting_and_coverage_gate(monkeypatch, tmp_path: Path) -> None:
    import numpy as np
    from PIL import Image
    from insta_agent import pro_effects

    # Bright clean upper sky + textured ground/terrain + distinct red-orange foreground silhouette (~15% coverage)
    rng = np.random.default_rng(17)
    arr = np.zeros((960, 540, 3), dtype=np.uint8)
    arr[:340, :, :] = [210, 224, 236]
    arr[340:, :, :] = rng.integers(20, 95, size=(620, 540, 3), dtype=np.uint8)
    # Add left-side dark tree clutter in upper sky so horizontal clutter detector prefers right side
    arr[40:260, :180, :] = [22, 42, 24]
    # Foreground silhouette
    arr[320:820, 190:350, :] = [220, 50, 40]
    photo = tmp_path / "hiker_scene.png"
    Image.fromarray(arr, mode="RGB").save(photo)

    comp = pro_effects.analyze_image_negative_space(photo)
    assert comp.safe_zone == "upper_sky"
    assert comp.x_ratio >= 0.55

    # (a) Valid silhouette (~15.4% coverage) -> returns bg + fg depth layers
    def _fake_valid_mask(rgb_small: np.ndarray, model_name: str = "isnet-general-use") -> np.ndarray:
        h, w = rgb_small.shape[:2]
        mask = np.zeros((h, w), dtype=np.uint8)
        mask[int(h * 0.333) : int(h * 0.854), int(w * 0.352) : int(w * 0.648)] = 255
        return mask

    monkeypatch.setattr(pro_effects, "_compute_subject_alpha_mask", _fake_valid_mask)
    res_ok = pro_effects.extract_subject_depth_layers(photo, tmp_path / "depth_ok", seg_idx=0, mock=False)
    assert res_ok["has_subject"] is True
    assert 0.12 <= res_ok["coverage"] <= 0.22
    assert res_ok["bg_path"].exists()
    assert res_ok["fg_path"].exists()

    with Image.open(res_ok["fg_path"]) as fg_im:
        assert fg_im.mode == "RGBA"
        fg_arr = np.array(fg_im)
        assert fg_arr[20, 20, 3] == 0  # Transparent sky corner
        assert fg_arr[int(960 * 0.55), int(540 * 0.50), 3] > 230  # Opaque subject center

    # (b) Coverage gate: tiny 2% mask & huge 85% mask must disable parallax cleanly
    monkeypatch.setattr(
        pro_effects,
        "_compute_subject_alpha_mask",
        lambda rgb_s, model_name="isnet-general-use": np.pad(
            np.full((int(rgb_s.shape[0] * 0.14), int(rgb_s.shape[1] * 0.14)), 255, dtype=np.uint8),
            ((10, rgb_s.shape[0] - 10 - int(rgb_s.shape[0] * 0.14)), (10, rgb_s.shape[1] - 10 - int(rgb_s.shape[1] * 0.14))),
        ),
    )
    res_tiny = pro_effects.extract_subject_depth_layers(photo, tmp_path / "depth_tiny", seg_idx=1, mock=False)
    assert res_tiny["has_subject"] is False

    monkeypatch.setattr(
        pro_effects,
        "_compute_subject_alpha_mask",
        lambda rgb_s, model_name="isnet-general-use": np.full(rgb_s.shape[:2], 255, dtype=np.uint8),
    )
    res_huge = pro_effects.extract_subject_depth_layers(photo, tmp_path / "depth_huge", seg_idx=2, mock=False)
    assert res_huge["has_subject"] is False


def test_pro_editor_v2_option_b_25d_parallax_and_text_behind_subject_render(monkeypatch, tmp_path: Path) -> None:
    import subprocess
    import numpy as np
    from PIL import Image
    from insta_agent import pro_effects
    from insta_agent.audio import generate_ambient_wav
    from insta_agent.config import resolve_ffmpeg_exe
    from insta_agent.models import (
        AudioMixSpec,
        EditTaskPlan,
        TextOverlaySpec,
        TimelineSegmentSpec,
        VisualCompositionAnalysis,
    )

    settings = Settings(
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "out",
        assets_dir=Path("assets"),
        gemini_api_key="",
        telegram_bot_token="",
        telegram_chat_id="",
        telegram_webhook_url="",
    )
    settings.ensure_directories()
    db = Database(settings.for_account("hi").db_path)

    # Create clean 540x960 frame: bright sky top + centered crimson/gold subject torso (y 34%..88%, x 34%..66%)
    arr = np.zeros((960, 540, 3), dtype=np.uint8)
    arr[:340, :, :] = [208, 222, 235]
    arr[340:, :, :] = [52, 82, 66]
    arr[326:845, 184:356, :] = [215, 55, 45]
    photo = tmp_path / "subject_mountain.png"
    Image.fromarray(arr, mode="RGB").save(photo)

    wav = tmp_path / "peace.wav"
    generate_ambient_wav(wav, pillar="peace", duration_sec=6.0)

    def _fake_mask(rgb_small: np.ndarray, model_name: str = "isnet-general-use") -> np.ndarray:
        h, w = rgb_small.shape[:2]
        mask = np.zeros((h, w), dtype=np.uint8)
        mask[int(h * 0.34) : int(h * 0.88), int(w * 0.34) : int(w * 0.66)] = 255
        return mask

    monkeypatch.setattr(pro_effects, "_compute_subject_alpha_mask", _fake_mask)

    fake_brief = VoiceEditBrief(
        normalized_instructions='Write behind me "SUMMIT" with peace music 4s',
        detected_language="en",
        requested_color_grade="cinematic",
        add_music=True,
        requested_overlays=["SUMMIT"],
        target_duration_sec=4.0,
        auto_subtitles=False,
    )
    fake_comp = VisualCompositionAnalysis(
        subject_box=[0.34, 0.34, 0.66, 0.88],
        safe_zone="upper_sky",
        y_ratio=0.16,
        x_ratio=0.50,
        zone_luma=0.84,
        recommended_ink="dark_ink",
        recommended_grade="cinematic",
        use_depth_parallax=True,
        text_behind_subject=True,
        eyebrow_hint="SUMMIT",
        scene_summary="Hiker against bright sky.",
    )
    monkeypatch.setattr(editor_agents.VoiceInstructionAgent, "analyze", classmethod(lambda cls, *a, **kw: fake_brief))
    monkeypatch.setattr(editor_agents.VisualCompositionAgent, "inspect", classmethod(lambda cls, *a, **kw: fake_comp))

    res = editor_agents.run_editor_pipeline(
        settings,
        db,
        media_paths=[photo],
        custom_music_paths=[wav],
        text_instructions=['Write behind me "SUMMIT" with peace music 4s'],
        interactive_telegram=False,
        mock=False,
    )
    assert res["status"] == "EDITED"
    assert res["depth_parallax_segments"] == 1
    assert res["behind_subject_overlays"] >= 1

    out_mp4 = Path(str(res["video_path"]))
    info = verify_mp4(out_mp4, settings)
    assert info["resolution"] == "1080x1920"
    assert info["video_codec"] == "h264"
    assert info["audio_codec"] == "aac"

    # Extract mid frame to verify clean sky & behind-subject occlusion (no alpha corruption)
    exe = resolve_ffmpeg_exe(settings)
    frame_png = tmp_path / "mid_frame.png"
    subprocess.run(
        [exe, "-y", "-ss", "2.0", "-i", str(out_mp4), "-frames:v", "1", str(frame_png)],
        capture_output=True,
        check=True,
    )
    with Image.open(frame_png) as f_im:
        f_arr = np.array(f_im.convert("RGB"))
    # Upper corner sky must remain bright misty blue-white (zero black/green alpha artifacts)
    sky_px = f_arr[40, 40]
    assert int(sky_px[0]) > 140 and int(sky_px[1]) > 150 and int(sky_px[2]) > 160
    # Subject upper-center at y~40% must remain crimson subject color (text "SUMMIT" is behind it, not painted on top!)
    subj_px = f_arr[int(1920 * 0.42), int(1080 * 0.50)]
    assert int(subj_px[0]) > int(subj_px[1]) + 60 and int(subj_px[0]) > int(subj_px[2]) + 60


def test_natural_grade_preserves_original_colors_without_unrequested_filters(tmp_path: Path) -> None:
    import subprocess
    import numpy as np
    from PIL import Image
    from insta_agent import pro_effects
    from insta_agent.config import resolve_ffmpeg_exe
    from insta_agent.models import AudioMixSpec, EditTaskPlan, TextOverlaySpec, TimelineSegmentSpec

    # 1. Implicit brief defaults to natural / explicit_color_grade=False
    brief_plain = editor_agents._heuristic_voice_brief(['Add peace music and write "Stay calm"'], has_voice=False)
    assert brief_plain.requested_color_grade == "natural"
    assert brief_plain.explicit_color_grade is False

    # 2. Explicit filter mention sets grade and explicit_color_grade=True
    brief_warm = editor_agents._heuristic_voice_brief(["Make it cinematic with warm sunset vibe"], has_voice=False)
    assert brief_warm.requested_color_grade == "warm"
    assert brief_warm.explicit_color_grade is True

    # 3. sanitize_edit_plan clamps unrequested moody filter back to natural, and restricts behind_subject to <=4 words
    media = [
        EditMediaAsset(
            media_id="m1",
            kind="image",
            local_path=str(tmp_path / "img.png"),
            width=540,
            height=960,
            filename="img.png",
        )
    ]
    dirty_plan = EditTaskPlan(
        timeline_tasks=[
            TimelineSegmentSpec(source_type="user_media", media_id="m1", color_grade="moody", display_duration_sec=4.0),
        ],
        overlay_tasks=[
            TextOverlaySpec(text="SUMMIT", behind_subject=True, start_sec=0.5, end_sec=3.5),
            TextOverlaySpec(
                text="This is a much longer ten word sentence about mountain peace",
                behind_subject=True,
                start_sec=0.5,
                end_sec=3.5,
            ),
        ],
    )
    cleaned = editor_agents.sanitize_edit_plan(dirty_plan, media, brief_plain, has_custom_music=False)
    assert cleaned.timeline_tasks[0].color_grade == "natural"
    assert cleaned.overlay_tasks[0].behind_subject is True
    assert cleaned.overlay_tasks[1].behind_subject is False

    # 4. enhance_cinema_photo(grade="natural") preserves 100% untouched RGB pixels vs "cinematic"
    rng = np.random.default_rng(31)
    raw_arr = rng.integers(30, 220, size=(960, 540, 3), dtype=np.uint8)
    src_img = tmp_path / "raw_540x960.png"
    Image.fromarray(raw_arr, mode="RGB").save(src_img)

    out_nat = tmp_path / "nat_out.png"
    out_cin = tmp_path / "cin_out.png"
    pro_effects.enhance_cinema_photo(src_img, out_nat, grade="natural", target_width=540, target_height=960)
    pro_effects.enhance_cinema_photo(src_img, out_cin, grade="cinematic", target_width=540, target_height=960)

    nat_arr = np.array(Image.open(out_nat).convert("RGB"))
    cin_arr = np.array(Image.open(out_cin).convert("RGB"))
    assert int(np.max(np.abs(nat_arr.astype(np.int16) - raw_arr.astype(np.int16)))) == 0
    assert float(np.mean(np.abs(cin_arr.astype(np.float32) - raw_arr.astype(np.float32)))) > 2.0

    # 5. FinalIntegratorAgent with grade="natural" skips .cube LUT generation and renders valid 9:16 MP4
    settings = Settings(data_dir=tmp_path / "d", output_dir=tmp_path / "o", gemini_api_key="")
    exe = resolve_ffmpeg_exe(settings)
    vid = tmp_path / "clip.mp4"
    subprocess.run(
        [exe, "-y", "-f", "lavfi", "-i", "color=c=0x446688:s=540x960:d=2.0:r=30", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(vid)],
        capture_output=True,
        check=True,
    )
    work_dir = tmp_path / "integ_work"
    segs = [
        editor_agents.PreparedSegment(
            kind="image",
            source_path=src_img,
            styled_2x_path=out_nat,
            trim_start_sec=0.0,
            raw_duration_sec=2.0,
            effective_duration_sec=2.0,
            speed=1.0,
            crop_mode="fill",
            color_grade="natural",
            motion="zoom_in",
            transition_in="cut",
            has_audio=False,
            mute_clip_audio=True,
            label="nat_img",
        ),
        editor_agents.PreparedSegment(
            kind="video",
            source_path=vid,
            styled_2x_path=None,
            trim_start_sec=0.0,
            raw_duration_sec=2.0,
            effective_duration_sec=2.0,
            speed=1.0,
            crop_mode="fill",
            color_grade="natural",
            motion="none",
            transition_in="fade",
            has_audio=False,
            mute_clip_audio=True,
            label="nat_vid",
        ),
    ]
    out_mp4 = tmp_path / "out_nat.mp4"
    out_cov = tmp_path / "out_nat_cov.png"
    editor_agents.FinalIntegratorAgent.integrate(
        settings,
        segments=segs,
        overlays=[],
        audio_mix=editor_agents.PreparedAudioMix(mode="silent"),
        output_video_path=out_mp4,
        output_cover_path=out_cov,
        work_dir=work_dir,
    )
    assert out_mp4.exists()
    assert not list(work_dir.glob("*.cube"))
    info = verify_mp4(out_mp4, settings)
    assert info["resolution"] == "1080x1920"
    assert info["video_codec"] == "h264"


def _make_multiscene_raw_video(ffmpeg_exe: str, out_path: Path) -> Path:
    """Create a 12.0s multi-scene MP4: 0-2.5s black dead intro, 2.5-5.5s action A, 5.5-8.0s static gray pause, 8.0-11.0s action B, 11-12s black outro."""
    import subprocess

    cmd = [
        ffmpeg_exe,
        "-y",
        "-f",
        "lavfi",
        "-i",
        "color=c=black:s=720x1280:d=2.5:r=30",
        "-f",
        "lavfi",
        "-i",
        "testsrc2=size=720x1280:rate=30:duration=3.0",
        "-f",
        "lavfi",
        "-i",
        "color=c=0x808080:s=720x1280:d=2.5:r=30",
        "-f",
        "lavfi",
        "-i",
        "testsrc=size=720x1280:rate=30:duration=3.0",
        "-f",
        "lavfi",
        "-i",
        "color=c=black:s=720x1280:d=1.0:r=30",
        "-f",
        "lavfi",
        "-i",
        "sine=frequency=440:sample_rate=44100:duration=12.0",
        "-filter_complex",
        "[0:v][1:v][2:v][3:v][4:v]concat=n=5:v=1:a=0,format=yuv420p[v]",
        "-map",
        "[v]",
        "-map",
        "5:a",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-shortest",
        str(out_path),
    ]
    subprocess.run(cmd, capture_output=True, check=True)
    return out_path


def test_local_video_highlight_analyzer_cuts_black_dead_scenes_and_picks_sharp_highlights(tmp_path: Path) -> None:
    from insta_agent import pro_effects
    from insta_agent.config import resolve_ffmpeg_exe

    settings = Settings(data_dir=tmp_path / "d", output_dir=tmp_path / "o", gemini_api_key="")
    exe = resolve_ffmpeg_exe(settings)
    raw_vid = _make_multiscene_raw_video(exe, tmp_path / "raw_12s.mp4")

    highlights = pro_effects.analyze_video_highlights_local(
        raw_vid,
        media_id="m1",
        duration_sec=12.0,
    )
    assert len(highlights) >= 2
    assert highlights[0].transition_in == "cut"
    assert any(h.transition_in != "cut" for h in highlights[1:])
    # Dead black intro (0..2.0s) and black outro (11.2..12.0s) must not anchor the highlights
    assert highlights[0].start_sec >= 2.0
    assert highlights[-1].end_sec <= 11.4
    total_highlight_dur = sum(h.end_sec - h.start_sec for h in highlights)
    assert total_highlight_dur < 8.5


def test_video_understanding_agent_gemini_proxy_and_sanitizer(monkeypatch, tmp_path: Path) -> None:
    import types as pytypes
    from insta_agent import pro_effects
    from insta_agent.config import resolve_ffmpeg_exe
    from insta_agent.models import VideoHighlightClip, VideoUnderstandingReport

    settings = Settings(data_dir=tmp_path / "d", output_dir=tmp_path / "o", gemini_api_key="AIzaFakeVideoKey")
    exe = resolve_ffmpeg_exe(settings)
    raw_vid = _make_multiscene_raw_video(exe, tmp_path / "raw_12s.mp4")

    proxy = pro_effects.build_video_analysis_proxy(exe, raw_vid, tmp_path / "proxy.mp4")
    assert proxy is not None and proxy.exists()
    assert 500 <= proxy.stat().st_size <= 16_000_000

    asset = EditMediaAsset(
        media_id="m1",
        kind="video",
        local_path=str(raw_vid),
        duration_sec=12.0,
        width=720,
        height=1280,
        has_audio=True,
        filename="raw_12s.mp4",
    )
    brief = VoiceEditBrief(
        normalized_instructions="Cut dead parts and add smooth transitions.",
        detected_language="en",
        requested_color_grade="natural",
    )

    seen_mimes: list[str] = []
    # Return out-of-range timestamps + unknown media_id to test sanitizer clamping
    fake_report = VideoUnderstandingReport(
        overall_story="Action montage cutting dead black and static scenes.",
        recommended_music_mood="uplifting",
        cut_out_notes=["Removed 0-2.5s black intro", "Removed 5.5-8s static gray pause"],
        highlights=[
            VideoHighlightClip(media_id="wrong_id", start_sec=0.0, end_sec=2.0, transition_in="cut"),
            VideoHighlightClip(media_id="m1", start_sec=-1.0, end_sec=5.5, recommended_speed=1.0, transition_in="fade"),
            VideoHighlightClip(media_id="m1", start_sec=8.0, end_sec=25.0, recommended_speed=1.25, transition_in="zoomin"),
        ],
    )

    class _FakeModels:
        def generate_content(self, **kwargs):
            for part in kwargs.get("contents", []):
                inline = getattr(part, "inline_data", None)
                if inline is not None:
                    seen_mimes.append(getattr(inline, "mime_type", ""))
            return pytypes.SimpleNamespace(text=fake_report.model_dump_json())

    class _FakeClient:
        def __init__(self, api_key: str = ""):
            self.models = _FakeModels()

    monkeypatch.setattr(editor_agents.genai, "Client", _FakeClient)
    report = editor_agents.VideoUnderstandingAgent.inspect_videos(
        settings,
        media_assets=[asset],
        brief=brief,
        ffmpeg_exe=exe,
        work_dir=tmp_path / "vu_work",
        mock=False,
    )
    assert report is not None
    assert "video/mp4" in seen_mimes
    assert len(report.highlights) == 2
    assert report.highlights[0].start_sec == 0.0
    assert report.highlights[0].transition_in == "cut"
    assert report.highlights[1].end_sec == 12.0
    assert report.highlights[1].transition_in == "zoomin"
    assert report.highlights[1].recommended_speed == 1.25


def test_autonomous_video_editor_multi_cut_mixed_transitions_and_natural_colors(tmp_path: Path) -> None:
    from insta_agent.audio import generate_ambient_wav
    from insta_agent.config import resolve_ffmpeg_exe

    settings = Settings(
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "out",
        assets_dir=Path("assets"),
        gemini_api_key="",
        telegram_webhook_url="",
        telegram_webhook_secret="",
    )
    settings.ensure_directories()
    db = Database(settings.for_account("hi").db_path)
    exe = resolve_ffmpeg_exe(settings)

    raw_vid = _make_multiscene_raw_video(exe, tmp_path / "raw_12s.mp4")
    music_wav = tmp_path / "peace.wav"
    generate_ambient_wav(music_wav, pillar="peace", duration_sec=10.0)

    res = editor_agents.run_editor_pipeline(
        settings,
        db,
        media_paths=[raw_vid],
        custom_music_paths=[music_wav],
        text_instructions=["Edit this video nicely with smooth transitions and peace music"],
        interactive_telegram=False,
        mock=True,
    )
    assert res["status"] == "EDITED"
    assert res["highlights_count"] >= 2
    assert res["segments_count"] >= 2
    assert float(res["duration_sec"]) < 10.5
    assert all(seg["color_grade"] == "natural" for seg in res["edit_plan"]["timeline_tasks"])

    info = verify_mp4(Path(str(res["video_path"])), settings)
    assert info["resolution"] == "1080x1920"
    assert info["video_codec"] == "h264"
    assert info["audio_codec"] == "aac"
    assert info["fps"] == 30.0


def test_creative_consultant_matches_quotes_and_songs_to_uploaded_media(monkeypatch, tmp_path: Path) -> None:
    import types as pytypes
    from insta_agent.models import (
        AudioLyricAnalysis,
        AudioTrack,
        QuoteCandidate,
        VideoHighlightClip,
        VideoUnderstandingReport,
        VisualCompositionAnalysis,
    )

    settings = Settings(
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "out",
        telegram_bot_token="123:fake",
        telegram_chat_id="999",
        gemini_api_key="AIzaFakeKey",
        telegram_audio_max_rounds=2,
    )
    settings.ensure_directories()
    db = Database(settings.for_account("hi").db_path)
    media = [
        EditMediaAsset(
            media_id="m1",
            kind="video",
            local_path=str(tmp_path / "drive.mp4"),
            duration_sec=10.0,
            width=1080,
            height=1920,
            has_audio=True,
            filename="drive.mp4",
        )
    ]
    brief = VoiceEditBrief(
        normalized_instructions="Add a quote and music to my video",
        detected_language="hi",
        requested_color_grade="natural",
        explicit_color_grade=True,
        add_music=True,
        wants_quote_options=True,
        wants_song_choices=True,
        requested_quote_pillar="",
    )
    video_report = VideoUnderstandingReport(
        overall_story="Friends laughing on a late night highway car drive in rain",
        detected_pillar="nostalgia",
        recommended_music_mood="late night nostalgic drive",
        recommended_song_queries=["Khaabon Ke Parinday", "Ilahi road trip"],
        highlights=[VideoHighlightClip(media_id="m1", start_sec=0.0, end_sec=6.0, transition_in="cut")],
    )
    composition = VisualCompositionAnalysis(
        scene_summary="Raindrops on windshield with neon highway lights.",
        detected_pillar="travel",
        recommended_music_mood="calm highway drive",
        recommended_song_queries=["Safarnama"],
    )

    seen_quote_prompts: list[str] = []
    batch = editor_agents._MediaQuoteBatch(
        candidates=[
            QuoteCandidate(
                pillar="nostalgia",
                hook="Baarish aur highway — yeh raatein hamesha yaad rehti hain.",
                payoff="",
                visual_prompt="Rainy highway car ride",
                audio_mood="late night nostalgic drive",
                mood="nostalgic",
                caption="Late night drives with the right people.",
                hashtags=["nostalgia", "longdrive", "rainyday"],
            )
        ]
    )

    class _FakeModels:
        def generate_content(self, **kwargs):
            seen_quote_prompts.append(str(kwargs.get("contents") or ""))
            return pytypes.SimpleNamespace(text=batch.model_dump_json())

    class _FakeClient:
        def __init__(self, api_key: str = ""):
            self.models = _FakeModels()

    monkeypatch.setattr(editor_agents.genai, "Client", _FakeClient)
    monkeypatch.setattr(editor_agents, "request_telegram_quote_selection", lambda *a, **kw: ("pick", 0))

    audio_calls: list[dict] = []

    def _fake_select_audio(cfg, database, pillar, **kwargs):
        audio_calls.append({"pillar": pillar, **kwargs})
        idx = len(audio_calls)
        return [
            (
                AudioTrack(
                    audio_id=f"tr_{idx}",
                    source="itunes",
                    title=f"Matched Track {idx}",
                    artist="Singer",
                    duration_ms=24000,
                ),
                AudioLyricAnalysis(
                    has_singing_vocals=True,
                    is_spoken_monologue=False,
                    mood_fit_score=9.4,
                    audio_quality_score=9.2,
                    approved=True,
                ),
            )
        ]

    song_actions = iter([("more", 0, ""), ("pick", 0, "")])
    monkeypatch.setattr(editor_agents, "select_audio_candidates", _fake_select_audio)
    monkeypatch.setattr(editor_agents, "slice_audio_preview_clip", lambda *a, **kw: None)
    monkeypatch.setattr(editor_agents, "request_telegram_song_selection", lambda *a, **kw: next(song_actions))
    monkeypatch.setattr(editor_agents, "send_telegram_message", lambda *a, **kw: True)

    res = editor_agents.CreativeConsultantAgent.consult(
        settings,
        db,
        brief=brief,
        media_assets=media,
        has_custom_music=False,
        work_dir=tmp_path,
        composition=composition,
        video_report=video_report,
        timeout_sec=5,
        mock=False,
    )
    assert res.status == "ok"
    assert seen_quote_prompts and "late night highway car drive in rain" in seen_quote_prompts[0]
    assert "Baarish aur highway" in res.brief.requested_overlays[0]
    assert len(audio_calls) == 2
    assert audio_calls[0]["pillar"] == "nostalgia"
    assert "late night nostalgic drive" in audio_calls[0]["mood_hint"]
    assert "late night highway car drive in rain" in audio_calls[0]["quote_text"]
    assert audio_calls[0]["music_query_override"] == "Khaabon Ke Parinday"
    assert audio_calls[1]["music_query_override"] == "Ilahi road trip"
    assert res.chosen_audio_track is not None and res.chosen_audio_track.title == "Matched Track 2"


def test_send_telegram_video_retries_on_connection_reset(monkeypatch, tmp_path: Path) -> None:
    import httpx
    import insta_agent.notifier as notifier

    mp4 = tmp_path / "reel.mp4"
    mp4.write_bytes(b"\x00\x00\x00\x18ftypmp42" + b"0" * 512)
    settings = Settings(
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "out",
        telegram_bot_token="123:fake",
        telegram_chat_id="999",
    )

    calls = 0

    def _fake_post(self, url, **kwargs):
        nonlocal calls
        calls += 1
        if calls < 3:
            raise ConnectionResetError(104, "Connection reset by peer")
        return SimpleNamespace(status_code=200, text="ok")

    monkeypatch.setattr(httpx.Client, "post", _fake_post)

    ok = notifier.send_telegram_video(
        settings,
        mp4,
        caption="Test caption",
        max_attempts=4,
        retry_delays=(0.0, 0.0, 0.0),
    )
    assert ok is True
    assert calls == 3


def test_send_telegram_video_r2_fallback_and_failure_alert(monkeypatch, tmp_path: Path) -> None:
    import httpx
    import insta_agent.notifier as notifier
    import insta_agent.storage as storage_mod

    mp4 = tmp_path / "reel.mp4"
    mp4.write_bytes(b"\x00\x00\x00\x18ftypmp42" + b"0" * 512)

    # Case 1: R2 configured -> multipart sendVideo + sendDocument fail, R2 URL succeeds via sendMessage/sendVideo.
    settings_r2 = Settings(
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "out",
        telegram_bot_token="123:fake",
        telegram_chat_id="999",
        r2_endpoint_url="https://r2.example.com",
        r2_access_key_id="ak",
        r2_secret_access_key="sk",
        r2_bucket_name="bucket",
    )

    class _FakeR2:
        def __init__(self, cfg):
            self.cfg = cfg

        def upload_video_file(self, video_path: Path, prefix: str = "telegram-fallback") -> str:
            return "https://cdn.example.com/reel.mp4"

    posted_urls: list[tuple[str, dict]] = []

    def _fake_post_case1(self, url, **kwargs):
        data = dict(kwargs.get("data") or {})
        posted_urls.append((url, data))
        if "video" in data and data["video"] == "https://cdn.example.com/reel.mp4":
            return SimpleNamespace(status_code=200, text="ok")
        raise ConnectionResetError(104, "Connection reset by peer")

    monkeypatch.setattr(storage_mod, "R2Storage", _FakeR2)
    monkeypatch.setattr(httpx.Client, "post", _fake_post_case1)

    ok_r2 = notifier.send_telegram_video(
        settings_r2,
        mp4,
        caption="R2 fallback",
        max_attempts=2,
        retry_delays=(0.0, 0.0),
    )
    assert ok_r2 is True
    assert any(u.endswith("/sendVideo") and d.get("video") == "https://cdn.example.com/reel.mp4" for u, d in posted_urls)

    # Case 2: No R2 + all uploads fail -> returns False AND sends an explicit failure alert to Telegram.
    settings_no_r2 = Settings(
        data_dir=tmp_path / "data2",
        output_dir=tmp_path / "out2",
        telegram_bot_token="123:fake",
        telegram_chat_id="999",
    )
    sent_alerts: list[str] = []

    def _fake_post_always_fail(self, url, **kwargs):
        raise ConnectionResetError(104, "Connection reset by peer")

    monkeypatch.setattr(httpx.Client, "post", _fake_post_always_fail)
    monkeypatch.setattr(notifier, "send_telegram_message", lambda cfg, text, **kw: sent_alerts.append(text) or True)

    ok_fail = notifier.send_telegram_video(
        settings_no_r2,
        mp4,
        caption="Will fail",
        max_attempts=2,
        retry_delays=(0.0, 0.0),
        allow_r2_fallback=False,
    )
    assert ok_fail is False
    assert len(sent_alerts) == 1
    assert "Telegram upload failed after 2 attempts" in sent_alerts[0]


def test_build_quality_question_forces_original_no_filter_default(monkeypatch, tmp_path: Path) -> None:
    settings = Settings(
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "out",
        gemini_api_key="fake-key",
    )
    brief = VoiceEditBrief(
        normalized_instructions="Add mountain quote on my video.",
        detected_language="en",
        requested_color_grade="natural",
    )
    media = [
        EditMediaAsset(
            media_id="m1",
            kind="video",
            local_path=str(tmp_path / "clip.mp4"),
            width=1080,
            height=1920,
            duration_sec=5.0,
            filename="clip.mp4",
        )
    ]

    gemini_q = editor_agents.CreativeChoiceQuestion(
        question="What color grade would you like to set the mood for your mountain quote?",
        options=[
            "🌲 Moody Pine (Deep & Cinematic)",
            "🌅 Golden Hour",
            "🎬 Film Look",
        ],
        default_index=0,
        apply_field="color_grade",
    )

    class _FakeModels:
        def generate_content(self, **kwargs):
            return SimpleNamespace(text=gemini_q.model_dump_json())

    class _FakeClient:
        def __init__(self, api_key: str = ""):
            self.models = _FakeModels()

    monkeypatch.setattr(editor_agents.genai, "Client", _FakeClient)

    q = editor_agents.CreativeConsultantAgent._build_quality_question(
        settings,
        brief,
        media,
        mock=False,
    )
    assert q.options[0] == "✨ Original (No Filter)"
    assert q.default_index == 0
    assert q.apply_field == "color_grade"
    assert len(q.options) == 4


def test_measure_timeline_overlay_contrast_forces_light_ink_on_dark_or_busy_video(tmp_path: Path) -> None:
    import cv2
    import numpy as np
    from PIL import Image
    from insta_agent.models import AudioMixSpec, VisualCompositionAnalysis
    from insta_agent.pro_effects import measure_timeline_overlay_contrast

    settings = Settings(data_dir=tmp_path / "data", output_dir=tmp_path / "out")
    ffmpeg_exe = resolve_ffmpeg_exe(settings)

    # Build a 3.0s MP4: first 1.5s bright sky, second 1.5s dark noisy pine/rock texture (mirrors user's screenshot)
    raw_frames_mp4 = tmp_path / "mixed_sky_trees.mp4"
    sky_img = tmp_path / "sky_part.png"
    trees_img = tmp_path / "trees_part.png"
    Image.new("RGB", (540, 960), (235, 240, 246)).save(sky_img, format="PNG")
    rng = np.random.default_rng(7)
    noisy_dark = np.clip(rng.normal(loc=42, scale=28, size=(960, 540, 3)), 0, 140).astype(np.uint8)
    cv2.imwrite(str(trees_img), noisy_dark)

    proc = subprocess.run(
        [
            ffmpeg_exe,
            "-y",
            "-loop",
            "1",
            "-t",
            "1.5",
            "-i",
            str(sky_img),
            "-loop",
            "1",
            "-t",
            "1.5",
            "-i",
            str(trees_img),
            "-filter_complex",
            "[0:v][1:v]concat=n=2:v=1:a=0,fps=24,format=yuv420p[v]",
            "-map",
            "[v]",
            str(raw_frames_mp4),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr

    seg_vid = editor_agents.PreparedSegment(
        kind="video",
        source_path=raw_frames_mp4,
        styled_2x_path=None,
        trim_start_sec=0.0,
        raw_duration_sec=3.0,
        effective_duration_sec=3.0,
        speed=1.0,
        crop_mode="fill",
        color_grade="natural",
        motion="none",
        transition_in="cut",
        has_audio=False,
        mute_clip_audio=True,
        label="mixed_vid",
    )
    contrast = measure_timeline_overlay_contrast(
        [seg_vid],
        [0.0],
        start_sec=0.2,
        end_sec=2.8,
        x_ratio=0.5,
        y_ratio=0.25,
        sample_count=5,
    )
    assert contrast["has_samples"] is True
    assert contrast["recommended_ink"] == "light_ink"
    assert contrast["busy_bg"] is True

    # Even if upstream requested dark_ink, TextOverlayAgent MUST flip to white text on dark/busy video!
    plan = EditTaskPlan(
        timeline_tasks=[TimelineSegmentSpec(source_type="user_media", media_id="m1", display_duration_sec=3.0)],
        overlay_tasks=[
            TextOverlaySpec(
                text="Chai tastes different when mountains are around",
                start_sec=0.2,
                end_sec=2.8,
                position="top",
                y_ratio=0.25,
                ink_mode="dark_ink",
            )
        ],
        audio_task=AudioMixSpec(mode="silent"),
    )
    comp = VisualCompositionAnalysis(safe_zone="upper_third", y_ratio=0.25, zone_luma=0.78, recommended_ink="dark_ink")
    prepared_overlays = editor_agents.TextOverlayAgent.prepare(
        settings,
        plan=plan,
        segments=[seg_vid],
        work_dir=tmp_path / "ov_out",
        composition=comp,
        mock=True,
    )
    assert len(prepared_overlays) >= 1
    rgba = np.array(Image.open(prepared_overlays[-1].png_path).convert("RGBA"))
    # Text strokes are opaque (alpha >= 230) and bright white (RGB > 200), NOT black ink!
    bright_text = rgba[(rgba[..., 3] >= 230) & (rgba[..., 0] >= 200) & (rgba[..., 1] >= 200) & (rgba[..., 2] >= 200)]
    assert len(bright_text) > 150

    # Meanwhile a uniformly clean bright sky image MUST still receive dark_ink
    seg_sky = editor_agents.PreparedSegment(
        kind="image",
        source_path=sky_img,
        styled_2x_path=None,
        trim_start_sec=0.0,
        raw_duration_sec=3.0,
        effective_duration_sec=3.0,
        speed=1.0,
        crop_mode="fill",
        color_grade="natural",
        motion="none",
        transition_in="cut",
        has_audio=False,
        mute_clip_audio=True,
        label="sky_img",
    )
    sky_contrast = measure_timeline_overlay_contrast(
        [seg_sky],
        [0.0],
        start_sec=0.2,
        end_sec=2.8,
        x_ratio=0.5,
        y_ratio=0.25,
        sample_count=3,
    )
    assert sky_contrast["has_samples"] is True
    assert sky_contrast["recommended_ink"] == "dark_ink"


def test_video_understanding_uses_gemini_38_flash_and_beat_aligned_speed_ramps(monkeypatch, tmp_path: Path) -> None:
    from insta_agent.models import AudioMixSpec, VideoHighlightClip, VideoUnderstandingReport

    settings = Settings(
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "out",
        gemini_api_key="fake-key",
    )
    ffmpeg_exe = resolve_ffmpeg_exe(settings)
    vid1 = _make_sample_video(ffmpeg_exe, tmp_path / "clip1.mp4", duration=5.0, color="navy", with_audio=False)
    vid2 = _make_sample_video(ffmpeg_exe, tmp_path / "clip2.mp4", duration=5.0, color="darkgreen", with_audio=False)

    asset1 = editor_agents.probe_media_asset(ffmpeg_exe, vid1, kind="video", media_id="m1")
    asset2 = editor_agents.probe_media_asset(ffmpeg_exe, vid2, kind="video", media_id="m2")
    brief = VoiceEditBrief(normalized_instructions="Edit mountain video dynamically with music", detected_language="en")

    models_tried: list[str] = []
    fake_report = VideoUnderstandingReport(
        overall_story="Fast walk into dreamy mountain slow-mo reveal",
        recommended_music_mood="cinematic",
        detected_pillar="travel",
        recommended_song_queries=["The Nights"],
        cut_out_notes=["Cut 0.0-0.8s shaky start"],
        highlights=[
            VideoHighlightClip(
                media_id="m1",
                start_sec=0.8,
                end_sec=3.0,
                shot_role="speed_ramp",
                recommended_speed=1.75,
                motion="none",
                transition_in="cut",
            ),
            VideoHighlightClip(
                media_id="m2",
                start_sec=0.5,
                end_sec=2.0,
                shot_role="hero_slowmo",
                recommended_speed=0.6,
                motion="zoom_in",
                transition_in="zoomin",
            ),
        ],
    )

    class _FakeModels:
        def generate_content(self, **kwargs):
            models_tried.append(str(kwargs.get("model")))
            if len(models_tried) == 1:
                raise RuntimeError("transient error on first attempt")
            return SimpleNamespace(text=fake_report.model_dump_json())

    class _FakeClient:
        def __init__(self, api_key: str = ""):
            self.models = _FakeModels()

    monkeypatch.setattr(editor_agents.genai, "Client", _FakeClient)

    report = editor_agents.VideoUnderstandingAgent.inspect_videos(
        settings,
        media_assets=[asset1, asset2],
        brief=brief,
        ffmpeg_exe=ffmpeg_exe,
        work_dir=tmp_path / "vu_work",
        mock=False,
    )
    assert models_tried[0] == "gemini-3.8-flash"
    assert models_tried[1] == "gemini-3.7-flash"
    assert report is not None and len(report.highlights) == 2

    # If EditDirector LLM flattens cuts back to a single 1.0x clip, enforcement restores speed-ramp + hero slow-mo!
    flat_plan = EditTaskPlan(
        timeline_tasks=[
            TimelineSegmentSpec(source_type="user_media", media_id="m1", display_duration_sec=5.0, speed=1.0)
        ],
        audio_task=AudioMixSpec(mode="silent"),
    )
    restored = editor_agents.EditDirectorAgent._enforce_video_highlights_plan(
        flat_plan,
        report,
        [asset1, asset2],
        brief,
        has_custom_music=False,
    )
    assert len(restored.timeline_tasks) == 2
    assert restored.timeline_tasks[0].speed == 1.75
    assert restored.timeline_tasks[1].speed == 0.6
    assert restored.timeline_tasks[1].motion == "zoom_in"
    assert restored.timeline_tasks[1].transition_in == "zoomin"

    # Beat alignment snaps segment 0 transition boundary onto nearby beat without overflowing source duration
    seg_fast = editor_agents.PreparedSegment(
        kind="video",
        source_path=vid1,
        styled_2x_path=None,
        trim_start_sec=0.8,
        raw_duration_sec=2.2,
        effective_duration_sec=1.26,
        speed=1.75,
        crop_mode="fill",
        color_grade="natural",
        motion="none",
        transition_in="cut",
        has_audio=False,
        mute_clip_audio=True,
        label="fast_seg",
    )
    seg_slow = editor_agents.PreparedSegment(
        kind="video",
        source_path=vid2,
        styled_2x_path=None,
        trim_start_sec=0.5,
        raw_duration_sec=1.5,
        effective_duration_sec=2.5,
        speed=0.6,
        crop_mode="fill",
        color_grade="natural",
        motion="zoom_in",
        transition_in="zoomin",
        has_audio=False,
        mute_clip_audio=True,
        label="slow_seg",
    )
    # Current boundary with xf_d=0.42 is 1.26 - 0.42 = 0.84s; nearest beat at 1.05s (+0.21s delta)
    aligned = editor_agents._align_segments_to_beats(
        [seg_fast, seg_slow],
        beats=[0.4, 1.05, 2.2],
        media_assets=[asset1, asset2],
    )
    starts, xfs, _ = editor_agents._compute_timeline_starts_and_total(aligned)
    assert abs((aligned[0].effective_duration_sec - xfs[0]) - 1.05) <= 0.08
    assert aligned[0].trim_start_sec + aligned[0].raw_duration_sec <= 5.0

    # Render full slow-mo (0.6x with minterpolate blend + zoom_in) + fast speed-ramp (1.75x) + xfade MP4
    out_mp4 = tmp_path / "pro_speedramp.mp4"
    out_cover = tmp_path / "pro_speedramp_cover.png"
    editor_agents.FinalIntegratorAgent.integrate(
        settings,
        segments=aligned,
        overlays=[],
        audio_mix=editor_agents.PreparedAudioMix(mode="silent", original_volume=0.0, music_volume=0.0),
        output_video_path=out_mp4,
        output_cover_path=out_cover,
        work_dir=tmp_path / "render_work",
    )
    info = verify_mp4(out_mp4, settings)
    assert info["exists"] is True
    assert info["resolution"] == "1080x1920"
    assert info["video_codec"] == "h264"
    assert info["audio_codec"] == "aac"
    assert info["fps"] == 30.0


def test_voice_brief_catches_quite_typo_and_triggers_quote_and_duration_pickers(monkeypatch, tmp_path: Path) -> None:
    from insta_agent.models import AudioLyricAnalysis, AudioTrack, CriticScore, QuoteCandidate

    note = "mute video, pro slow mo, add travel or peace quite and music"
    heur = editor_agents._heuristic_voice_brief([note], has_voice=False)
    assert heur.wants_quote_options is True
    assert heur.requested_quote_pillar in {"travel", "peace"}

    llm_missed = VoiceEditBrief(
        raw_transcript=note,
        detected_language="en",
        normalized_instructions="Mute original audio, slow-mo edit, add travel or peace quote and music.",
        wants_quote_options=False,
        requested_quote_pillar="travel",
        add_music=True,
        wants_song_choices=True,
    )
    fixed = editor_agents._normalize_voice_brief_intent(llm_missed, [note])
    assert fixed.wants_quote_options is True

    settings = Settings(
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "out",
        telegram_bot_token="123:fake",
        telegram_chat_id="999",
    )
    db = Database(settings.for_account("hi").db_path)
    media = [
        EditMediaAsset(
            media_id="m1",
            kind="video",
            local_path=str(tmp_path / "mountain.mp4"),
            duration_sec=12.0,
            width=1080,
            height=1920,
            filename="mountain.mp4",
        )
    ]

    cand = QuoteCandidate(
        pillar="travel",
        hook="Mountains answer the questions city noise creates.",
        payoff="",
        visual_prompt="misty mountains",
        video_search_query="mountains",
        music_search_query="peaceful travel",
        audio_mood="peaceful",
        caption="Send to your travel buddy.",
        hashtags=["travel", "mountains", "peace"],
    )
    score = CriticScore(
        candidate_index=0,
        scroll_stop=9.0,
        anti_cliche=9.0,
        shareability=9.0,
        audio_visual_fit=9.0,
        overall_score=9.0,
        reasoning="Strong fit",
        approved=True,
    )
    track = AudioTrack(
        audio_id="tr_1",
        source="itunes",
        title="Mountain Breeze",
        artist="Indie",
        duration_ms=25000,
    )
    a_score = AudioLyricAnalysis(
        has_singing_vocals=False,
        is_spoken_monologue=False,
        mood_fit_score=9.0,
        audio_quality_score=9.0,
        approved=True,
    )

    duration_calls: list[dict] = []
    monkeypatch.setattr(editor_agents, "generate_ranked_candidates", lambda *a, **kw: ("", [(cand, score)]))
    monkeypatch.setattr(editor_agents, "request_telegram_quote_selection", lambda *a, **kw: ("pick", 0))
    monkeypatch.setattr(editor_agents, "select_audio_candidates", lambda *a, **kw: [(track, a_score)])
    monkeypatch.setattr(editor_agents, "slice_audio_preview_clip", lambda *a, **kw: None)
    monkeypatch.setattr(editor_agents, "request_telegram_song_selection", lambda *a, **kw: ("pick", 0, ""))
    monkeypatch.setattr(
        editor_agents,
        "request_telegram_duration_selection",
        lambda *a, **kw: duration_calls.append(dict(kw)) or ("pick", 10.0),
    )
    monkeypatch.setattr(editor_agents, "request_telegram_creative_choice", lambda *a, **kw: ("pick", 0))
    monkeypatch.setattr(editor_agents, "send_telegram_message", lambda *a, **kw: True)

    res = editor_agents.CreativeConsultantAgent.consult(
        settings,
        db,
        brief=fixed,
        media_assets=media,
        has_custom_music=False,
        work_dir=tmp_path,
        ask_duration=True,
        timeout_sec=5,
        mock=False,
    )
    assert res.status == "ok"
    assert len(duration_calls) == 1
    assert res.brief.target_duration_sec == 10.0
    assert res.chosen_quote_text == "Mountains answer the questions city noise creates."
    assert res.chosen_audio_track is not None and res.chosen_audio_track.title == "Mountain Breeze"

    # Short 4.8s 2-cut highlight plan expands cleanly toward 10.0s without exceeding 12.0s or overlapping cuts
    short_segs = [
        TimelineSegmentSpec(
            source_type="user_media",
            media_id="m1",
            trim_start_sec=0.0,
            trim_end_sec=1.5,
            display_duration_sec=1.5,
            speed=1.0,
        ),
        TimelineSegmentSpec(
            source_type="user_media",
            media_id="m1",
            trim_start_sec=2.5,
            trim_end_sec=4.75,
            display_duration_sec=3.75,
            speed=0.6,
        ),
    ]
    fitted = editor_agents._fit_segments_to_target_duration(short_segs, media, 10.0)
    total_fitted = sum(s.display_duration_sec for s in fitted)
    assert 8.5 <= total_fitted <= 10.8
    assert float(fitted[0].trim_end_sec or 0.0) <= float(fitted[1].trim_start_sec or 0.0) + 0.01
    assert float(fitted[1].trim_end_sec or 0.0) <= 12.0










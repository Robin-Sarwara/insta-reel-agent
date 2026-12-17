"""Tests for Direct Telegram `upload reel` agent, IG compatibility, caption AI & CLI/Worker wiring."""

from __future__ import annotations

import json
import subprocess
import types as pytypes
from pathlib import Path

from insta_agent import cli, notifier, upload_reel
from insta_agent.config import Settings, resolve_ffmpeg_exe
from insta_agent.db import Database
from insta_agent.models import UploadedReelMetadata


def _make_video(ffmpeg_exe: str, out_path: Path, *, with_audio: bool = True, duration: float = 2.5) -> Path:
    cmd = [
        ffmpeg_exe,
        "-y",
        "-f",
        "lavfi",
        "-i",
        f"testsrc2=size=720x1280:rate=30:duration={duration}",
    ]
    if with_audio:
        cmd.extend(["-f", "lavfi", "-i", f"sine=frequency=440:sample_rate=44100:duration={duration}"])
    cmd.extend(["-c:v", "libx264", "-pix_fmt", "yuv420p"])
    if with_audio:
        cmd.extend(["-c:a", "aac", "-shortest"])
    cmd.append(str(out_path))
    subprocess.run(cmd, capture_output=True, check=True)
    return out_path


def test_reel_caption_analyzer_gemini_video_and_mock(monkeypatch, tmp_path: Path) -> None:
    settings_mock = Settings(data_dir=tmp_path / "d1", output_dir=tmp_path / "o1", account_key="hi", gemini_api_key="")
    exe = resolve_ffmpeg_exe(settings_mock)
    vid = _make_video(exe, tmp_path / "sample.mp4", with_audio=True)

    meta_mock = upload_reel.ReelCaptionAnalyzerAgent.analyze(
        settings_mock,
        video_path=vid,
        user_note="calm mountain sunset travel",
        ffmpeg_exe=exe,
        work_dir=tmp_path / "w1",
        mock=True,
    )
    assert meta_mock.detected_pillar == "peace"
    assert "calm mountain sunset travel" in meta_mock.caption
    assert 1 <= len(meta_mock.hashtags) <= 5

    seen_mimes: list[str] = []
    fake_meta = UploadedReelMetadata(
        detected_language="hi",
        detected_pillar="travel",
        hook_summary="Himalayan solo trek morning",
        caption="Pahadon ki subah har thakaan mita deti hai ✨ Save this view.",
        hashtags=["mountains", "pahad", "solotravel", "reelsindia", "peace", "extra6"],
        visual_summary="Hiker walking above misty Himalayan ridges.",
    )

    class _FakeModels:
        def generate_content(self, **kwargs):
            for part in kwargs.get("contents", []):
                inline = getattr(part, "inline_data", None)
                if inline is not None:
                    seen_mimes.append(getattr(inline, "mime_type", ""))
            return pytypes.SimpleNamespace(text=fake_meta.model_dump_json())

    class _FakeClient:
        def __init__(self, api_key: str = ""):
            self.models = _FakeModels()

    monkeypatch.setattr(upload_reel.genai, "Client", _FakeClient)
    settings_live = Settings(data_dir=tmp_path / "d2", output_dir=tmp_path / "o2", account_key="hi", gemini_api_key="AIzaFakeKey")
    meta_live = upload_reel.ReelCaptionAnalyzerAgent.analyze(
        settings_live,
        video_path=vid,
        previous_captions=["Old boring caption"],
        ffmpeg_exe=exe,
        work_dir=tmp_path / "w2",
        mock=False,
    )
    assert "video/mp4" in seen_mimes
    assert meta_live.detected_pillar == "travel"
    assert "Pahadon ki subah" in meta_live.caption
    assert len(meta_live.hashtags) <= 5


def test_ensure_ig_compatible_mp4_passthrough_and_transcode(tmp_path: Path) -> None:
    from insta_agent.renderer import verify_mp4

    settings = Settings(data_dir=tmp_path / "d", output_dir=tmp_path / "o", gemini_api_key="")
    exe = resolve_ffmpeg_exe(settings)

    # 1. Already H.264 + AAC MP4 -> lossless remux
    src_ok = _make_video(exe, tmp_path / "ok.mp4", with_audio=True)
    out_ok = upload_reel.ensure_ig_compatible_mp4(exe, src_ok, tmp_path / "ready_ok.mp4")
    info_ok = verify_mp4(out_ok, settings)
    assert info_ok["video_codec"] == "h264"
    assert info_ok["audio_codec"] == "aac"

    # 2. Silent video -> adds compliant AAC stream cleanly with zero color grading
    src_silent = _make_video(exe, tmp_path / "silent.mp4", with_audio=False)
    out_silent = upload_reel.ensure_ig_compatible_mp4(exe, src_silent, tmp_path / "ready_silent.mp4")
    info_silent = verify_mp4(out_silent, settings)
    assert info_silent["video_codec"] == "h264"
    assert info_silent["audio_codec"] == "aac"


def test_telegram_upload_intake_and_caption_approval_flows(monkeypatch, tmp_path: Path) -> None:
    settings = Settings(
        data_dir=tmp_path / "d",
        output_dir=tmp_path / "o",
        telegram_bot_token="123:fake",
        telegram_chat_id="999",
    )
    sent_payloads: list[dict] = []

    class _FakeResp:
        def __init__(self, status_code: int, payload: dict | None = None, content: bytes = b"MP4DATA"):
            self.status_code = status_code
            self._payload = payload or {}
            self.content = content
            self.text = json.dumps(self._payload)

        def json(self) -> dict:
            return self._payload

    def _build_client(updates_seq: list[list[dict]]):
        idx_ref = {"i": 0}

        class _FakeClient:
            def __init__(self, *a, **kw):
                pass

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def get(self, url: str, params=None, **kw):
                if url.endswith("/getUpdates"):
                    if (params or {}).get("timeout") == 0:
                        return _FakeResp(200, {"ok": True, "result": []})
                    i = idx_ref["i"]
                    idx_ref["i"] += 1
                    res = updates_seq[i] if i < len(updates_seq) else []
                    return _FakeResp(200, {"ok": True, "result": res})
                if url.endswith("/getFile"):
                    return _FakeResp(200, {"ok": True, "result": {"file_path": "videos/reel.mp4", "file_size": 1024}})
                return _FakeResp(200, {}, content=b"FAKE_MP4_BYTES" * 40)

            def post(self, url: str, json=None, **kw):
                if url.endswith("/sendMessage"):
                    sent_payloads.append(json or {})
                    return _FakeResp(200, {"ok": True, "result": {"message_id": 50 + len(sent_payloads)}})
                return _FakeResp(200, {"ok": True, "result": True})

        return _FakeClient

    monkeypatch.setattr(notifier, "send_telegram_message", lambda *a, **kw: True)

    # Intake returns video + caption note
    monkeypatch.setattr(
        notifier.httpx,
        "Client",
        _build_client(
            [
                [
                    {
                        "update_id": 10,
                        "message": {
                            "chat": {"id": 999},
                            "video": {"file_id": "vid_123"},
                            "caption": "Morning ride in Spiti",
                        },
                    }
                ]
            ]
        ),
    )
    act, bundle = notifier.request_telegram_upload_reel_intake(settings, work_dir=tmp_path / "in", timeout_sec=5)
    assert act == "ready"
    assert Path(str(bundle["video_path"])).exists()
    assert bundle["user_note"] == "Morning ride in Spiti"

    # Approval returns publish when user replies 'publish'
    monkeypatch.setattr(
        notifier.httpx,
        "Client",
        _build_client([[{"update_id": 20, "message": {"chat": {"id": 999}, "text": "publish"}}]]),
    )
    ap_act, _ = notifier.request_telegram_upload_caption_approval(
        settings,
        caption="Spiti hits different ✨",
        hashtags=["spiti", "travel"],
        timeout_sec=5,
    )
    assert ap_act == "publish"


def test_run_upload_reel_pipeline_reroll_publish_and_cli_dispatch(monkeypatch, tmp_path: Path) -> None:
    settings = Settings(
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "out",
        assets_dir=Path("assets"),
        telegram_bot_token="123:fake",
        telegram_chat_id="999",
        gemini_api_key="",
        enable_trial_reels=False,
    )
    settings.ensure_directories()
    db = Database(settings.for_account("hi").db_path)
    exe = resolve_ffmpeg_exe(settings)
    user_vid = _make_video(exe, tmp_path / "ready_user.mp4", with_audio=True)

    import contextlib

    monkeypatch.setattr(upload_reel, "telegram_polling_session", lambda cfg: contextlib.nullcontext())
    monkeypatch.setattr(
        upload_reel,
        "request_telegram_upload_reel_intake",
        lambda *a, **kw: ("ready", {"video_path": user_vid, "user_note": "Mountain morning"}),
    )
    approvals = iter([("reroll", ""), ("publish", "")])
    monkeypatch.setattr(
        upload_reel,
        "request_telegram_upload_caption_approval",
        lambda *a, **kw: next(approvals),
    )
    monkeypatch.setattr(upload_reel, "send_telegram_message", lambda *a, **kw: True)
    def _fake_publish(cfg, database, *, reel_id, **kw):
        database.update_reel(reel_id, status="PUBLISHED", ig_media_id="ig_media_999")
        return ("ig_media_999", "ig_cont_888", False, "https://instagram.com/reel/TEST999/")

    monkeypatch.setattr(upload_reel, "_upload_and_publish_reel", _fake_publish)

    res = upload_reel.run_upload_reel_pipeline(
        settings,
        db,
        interactive_telegram=True,
        mock=False,
    )
    assert res["status"] == "PUBLISHED"
    assert res["ig_media_id"] == "ig_media_999"
    assert res["permalink"] == "https://instagram.com/reel/TEST999/"
    row = db.get_reel(int(res["reel_id"]))
    assert row is not None and row["status"] == "PUBLISHED"

    # CLI upload-reel dispatch
    calls: list[dict] = []
    monkeypatch.setattr(cli, "get_settings", lambda: settings)
    monkeypatch.setattr(cli, "Database", lambda p: Database(p))
    monkeypatch.setattr(
        cli,
        "run_upload_reel_pipeline",
        lambda cfg, d, **kw: calls.append(kw) or {"status": "DRY_RUN"},
    )
    rc = cli.main(["upload-reel", "--account", "hi", "--video", str(user_vid), "--dry-run", "--mock", "--no-telegram"])
    assert rc == 0
    assert calls and calls[0]["dry_run"] is True and calls[0]["mock"] is True

    # Validate Cloudflare Worker triggers
    worker_js = (Path(__file__).resolve().parent.parent / "cloudflare" / "worker.js").read_text(encoding="utf-8")
    assert "on_demand_upload" in worker_js
    assert '"upload reel"' in worker_js
    assert '"uplaod reel"' in worker_js
    assert '"trigger:cancel"' in worker_js

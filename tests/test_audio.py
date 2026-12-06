"""Unit tests for studio audio filtering, FFmpeg MP3 slicing, and Telegram playable song picker."""

from __future__ import annotations

from pathlib import Path

from insta_agent.audio import _is_junk_ig_audio_title, generate_ambient_wav, slice_audio_preview_clip
from insta_agent.config import Settings
from insta_agent.models import AudioLyricAnalysis, AudioTrack


def test_junk_ig_audio_title_filter() -> None:
    assert _is_junk_ig_audio_title("Anuv Jain - Husn (FROZT Liquid DNB Edit)") is True
    assert _is_junk_ig_audio_title("Ap Dhillon - With You (Chandan & Sagar Remix)") is True
    assert _is_junk_ig_audio_title("Tu Hai Kahan - My Version - RakshitOriginals") is True
    assert _is_junk_ig_audio_title("Guitar Cover - Kesariya") is True
    assert _is_junk_ig_audio_title("Motivation Podcast Episode 12") is True

    assert _is_junk_ig_audio_title("Ayat (Slowed+Reverb) Arijit Singh", "its_faizan_asghar") is False
    assert _is_junk_ig_audio_title("I met her again!", "maanpanu_") is False
    assert _is_junk_ig_audio_title("ALFAAZ - 🙂💔//-", "_shahidirshad06") is False
    assert _is_junk_ig_audio_title("Another Love - Tom Odell", "jasonfervento") is False


def test_slice_audio_preview_clip_creates_mp3(tmp_path: Path) -> None:
    wav_path = tmp_path / "source.wav"
    mp3_path = tmp_path / "preview.mp3"
    generate_ambient_wav(wav_path, pillar="heartbreak", duration_sec=9.0)
    out = slice_audio_preview_clip(wav_path, mp3_path, start_sec=1.5, duration_sec=7.0)
    assert out is not None
    assert out.exists()
    assert out.stat().st_size > 2000


def test_telegram_song_picker_pick_more_search_and_timeout(monkeypatch, tmp_path: Path) -> None:
    from insta_agent import notifier

    preview_mp3 = tmp_path / "clip1.mp3"
    preview_mp3.write_bytes(b"ID3" + b"\x00" * 2048)

    settings = Settings(
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "out",
        telegram_bot_token="123:fake",
        telegram_chat_id="999",
    )
    options = [
        (
            AudioTrack(
                audio_id=f"id_{i}",
                source="ig_audio",
                title=f"Song {i}",
                artist="Artist",
                duration_ms=25000,
                start_sec=1.0,
                preview_link=f"https://www.instagram.com/reels/audio/id_{i}/",
            ),
            AudioLyricAnalysis(
                has_singing_vocals=True,
                is_spoken_monologue=False,
                mood_fit_score=9.0,
                audio_quality_score=8.8,
                best_start_sec=1.0,
                lyric_snippet="Sample lyrics line",
                approved=True,
            ),
            preview_mp3 if i == 0 else None,
        )
        for i in range(3)
    ]

    class _Resp:
        def __init__(self, status_code: int, payload: dict) -> None:
            self.status_code = status_code
            self._payload = payload
            self.text = ""

        def json(self) -> dict:
            return self._payload

    def _run_scenario(mode: str):
        captured = {"pick_id": "", "audio_uploads": 0}
        ticks = {"t": 0.0}

        def fake_monotonic() -> float:
            ticks["t"] += 0.6
            return ticks["t"]

        class _FakeClient:
            def __init__(self, *args, **kwargs) -> None:
                pass

            def __enter__(self):
                return self

            def __exit__(self, *args) -> None:
                return None

            def post(self, url: str, json: dict | None = None, data: dict | None = None, files: dict | None = None):
                if url.endswith("/sendAudio"):
                    captured["audio_uploads"] += 1
                    return _Resp(200, {"ok": True, "result": {"message_id": 55}})
                if url.endswith("/sendMessage") and json and "reply_markup" in json:
                    cb_data = json["reply_markup"]["inline_keyboard"][0][0]["callback_data"]
                    captured["pick_id"] = cb_data.split(":")[1]
                    return _Resp(200, {"ok": True, "result": {"message_id": 78}})
                return _Resp(200, {"ok": True})

            def get(self, url: str, params: dict | None = None):
                if (params or {}).get("timeout") == 0:
                    return _Resp(200, {"ok": True, "result": []})
                pid = captured["pick_id"]
                if mode == "pick":
                    return _Resp(
                        200,
                        {
                            "ok": True,
                            "result": [
                                {
                                    "update_id": 20,
                                    "callback_query": {
                                        "id": "cb1",
                                        "data": f"song:{pid}:1",
                                        "message": {"chat": {"id": 999}},
                                    },
                                }
                            ],
                        },
                    )
                if mode == "more":
                    return _Resp(
                        200,
                        {
                            "ok": True,
                            "result": [
                                {
                                    "update_id": 21,
                                    "callback_query": {
                                        "id": "cb2",
                                        "data": f"songmore:{pid}",
                                        "message": {"chat": {"id": 999}},
                                    },
                                }
                            ],
                        },
                    )
                if mode == "search":
                    return _Resp(
                        200,
                        {
                            "ok": True,
                            "result": [
                                {
                                    "update_id": 22,
                                    "message": {"chat": {"id": 999}, "text": "i met her again"},
                                }
                            ],
                        },
                    )
                return _Resp(200, {"ok": True, "result": []})

        monkeypatch.setattr(notifier.httpx, "Client", _FakeClient)
        monkeypatch.setattr(notifier.time, "monotonic", fake_monotonic)
        res = notifier.request_telegram_song_selection(
            settings,
            "Sample quote line",
            "heartbreak",
            options,
            round_num=1,
            max_rounds=3,
            timeout_sec=1,
        )
        assert captured["audio_uploads"] == 1
        return res

    assert _run_scenario("pick") == ("pick", 1, "")
    assert _run_scenario("more") == ("more", 0, "")
    assert _run_scenario("search") == ("search", 0, "i met her again")
    assert _run_scenario("timeout") == ("timeout", 0, "")

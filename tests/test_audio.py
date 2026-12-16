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


def test_collect_ig_candidates_prioritizes_quote_music_search_query(monkeypatch, tmp_path: Path) -> None:
    from insta_agent import audio
    from insta_agent.db import Database

    cfg = Settings(
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "out",
        meta_access_token="tok",
        ig_user_id="123",
    )
    db = Database(tmp_path / "data" / "test.db")
    queried: list[str] = []

    class _FakeIGClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        def fetch_trending_audio(self, *, audio_type: str, search_query: str) -> list[AudioTrack]:
            queried.append(search_query)
            return [
                AudioTrack(
                    audio_id=f"aud_{len(queried)}",
                    source="ig_audio",
                    title=f"Track {search_query}",
                    artist="Artist",
                    duration_ms=20000,
                    download_url="https://cdn.ig/a.mp4",
                )
            ]

        def close(self) -> None:
            pass

    monkeypatch.setattr(
        audio,
        "_discover_trending_vocal_queries",
        lambda *args, **kwargs: ["Trend 1", "Trend 2", "Trend 3", "Trend 4", "Trend 5"],
    )
    monkeypatch.setattr(audio, "InstagramClient", _FakeIGClient)
    monkeypatch.setattr(audio, "search_itunes_audio", lambda *args, **kwargs: [])
    monkeypatch.setattr(audio, "search_deezer_audio", lambda *args, **kwargs: [])

    out_queries: list[str] = []
    audio._collect_ig_candidates(
        cfg,
        db,
        "relatable",
        quote_text="Sab theek hone tak dil hi mar gaya toh?",
        language="hi",
        mood_hint="soulful lofi",
        music_search_query="Kun Faya Kun slowed",
        out_queries=out_queries,
    )

    assert "Kun Faya Kun slowed" in out_queries[:6]
    assert out_queries[:4] == ["Trend 1", "Trend 2", "Trend 3", "Kun Faya Kun slowed"]


def test_extract_song_family_key_collapses_variants() -> None:
    from insta_agent.audio import _matches_song_family, extract_song_family_key

    kabira_variants = [
        "Kabira - Arijit Singh",
        "Kabira (Encore) . ArijitSingh",
        "Kabira (Unreleased - Arijit Singh)",
        "Kabira x slowed 🫀",
        "Kabira [ slowed + reverb ]",
        "Kabira (Slowed Reverb+lofi+Hip Hop) vikonthebeat",
    ]
    for title in kabira_variants:
        assert extract_song_family_key(title) == "kabira", f"Failed on {title!r}"

    assert _matches_song_family(extract_song_family_key("Kabir Arijit Singh"), {"kabira"}) is True
    assert _matches_song_family(extract_song_family_key("AUR-TU HAIN KAHAN"), {"tu hai kahan"}) is True
    assert _matches_song_family(extract_song_family_key("Faasle - Aditya Rikhari"), {"tu hai kahan"}) is False
    assert extract_song_family_key("The Night We Met - Lord Huron") == "night we met"
    assert extract_song_family_key("Lord Huron - The Night We Met") == "night we met"
    assert extract_song_family_key("Choo Lo - The Local Train") == "choo lo"
    assert extract_song_family_key("Alag Aasmaan - Anuv Jain") == "alag aasmaan"


def test_junk_and_mashup_filter_rejects_mashups_and_hiphop_edits() -> None:
    assert _is_junk_ig_audio_title("Channa mereya 💔 X maine roya 💔 [slowed]") is True
    assert _is_junk_ig_audio_title("Bikosmanna _The night we met Guitar version") is True
    assert _is_junk_ig_audio_title("Kabira (Slowed Reverb+lofi+Hip Hop) vikonthebeat") is True
    assert _is_junk_ig_audio_title("Safarnama Sped Up + Reverb") is True

    assert _is_junk_ig_audio_title("Kabira x slowed 🫀") is False
    assert _is_junk_ig_audio_title("Alag Aasmaan - Anuv Jain") is False
    assert _is_junk_ig_audio_title("Choo Lo (Slowed+Reverb) - The Local Train") is False


def test_select_audio_candidates_guarantees_3_distinct_songs_across_rounds(monkeypatch, tmp_path: Path) -> None:
    from insta_agent import audio
    from insta_agent.db import Database

    cfg = Settings(
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "out",
        meta_access_token="tok",
        ig_user_id="123",
    )
    db = Database(tmp_path / "data" / "test.db")

    pool = [
        AudioTrack(audio_id="k1", source="ig_audio", title="Kabira - Arijit Singh", artist="Arijit Singh", duration_ms=22000, download_url="https://cdn/k1.mp4"),
        AudioTrack(audio_id="k2", source="ig_audio", title="Kabira (Encore) . ArijitSingh", artist="Unknown", duration_ms=22000, download_url="https://cdn/k2.mp4"),
        AudioTrack(audio_id="k3", source="ig_audio", title="Kabira [ slowed + reverb ]", artist="Unknown", duration_ms=22000, download_url="https://cdn/k3.mp4"),
        AudioTrack(audio_id="s1", source="ig_audio", title="Choo Lo - The Local Train", artist="The Local Train", duration_ms=24000, download_url="https://cdn/s1.mp4"),
        AudioTrack(audio_id="s2", source="ig_audio", title="Alag Aasmaan - Anuv Jain", artist="Anuv Jain", duration_ms=24000, download_url="https://cdn/s2.mp4"),
        AudioTrack(audio_id="s3", source="ig_audio", title="Faasle - Aditya Rikhari", artist="Aditya Rikhari", duration_ms=24000, download_url="https://cdn/s3.mp4"),
        AudioTrack(audio_id="s4", source="ig_audio", title="Kasoor - Prateek Kuhad", artist="Prateek Kuhad", duration_ms=24000, download_url="https://cdn/s4.mp4"),
        AudioTrack(audio_id="s5", source="ig_audio", title="Sahiba - Aditya Rikhari", artist="Aditya Rikhari", duration_ms=24000, download_url="https://cdn/s5.mp4"),
        AudioTrack(audio_id="s6", source="ig_audio", title="Finding Her - Kushagra", artist="Kushagra", duration_ms=24000, download_url="https://cdn/s6.mp4"),
    ]

    def _fake_collect(*args, **kwargs):
        exclude_ids = kwargs.get("exclude_audio_ids") or set()
        exclude_keys = kwargs.get("exclude_song_keys") or set()
        out: list[AudioTrack] = []
        for t in pool:
            if t.audio_id in exclude_ids:
                continue
            skey = audio.extract_song_family_key(t.title, t.artist)
            if audio._matches_song_family(skey, exclude_keys):
                continue
            out.append(t.model_copy())
        return out

    monkeypatch.setattr(audio, "_collect_ig_candidates", _fake_collect)
    monkeypatch.setattr(audio, "_gemini_rank_audio_tracks", lambda settings, tracks, **kwargs: list(tracks))
    monkeypatch.setattr(
        audio,
        "_download_ig_audio",
        lambda url, out_path: (out_path.write_bytes(b"mp4"), out_path)[1],
    )
    monkeypatch.setattr(
        audio,
        "_gemini_analyze_song_segment",
        lambda settings, track, pillar, local_audio, **kwargs: AudioLyricAnalysis(
            has_singing_vocals=True,
            is_spoken_monologue=False,
            is_studio_or_clean_slowed_edit=True,
            is_amateur_cover_or_remix=False,
            subject_match=True,
            mood_fit_score=9.2,
            audio_quality_score=9.0,
            best_start_sec=0.0,
            lyric_snippet="Sample lyrics",
            approved=True,
        ),
    )

    r1 = audio.select_audio_candidates(cfg, db, "relatable", quote_text="Test quote", max_results=3)
    r1_keys = {audio.extract_song_family_key(t.title, t.artist) for t, _ in r1}
    assert len(r1) == 3
    assert len(r1_keys) == 3

    r2 = audio.select_audio_candidates(
        cfg,
        db,
        "relatable",
        quote_text="Test quote",
        max_results=3,
        exclude_audio_ids={t.audio_id for t, _ in r1},
        exclude_song_keys=r1_keys,
    )
    r2_keys = {audio.extract_song_family_key(t.title, t.artist) for t, _ in r2}
    assert len(r2) == 3
    assert len(r2_keys) == 3
    assert len(r1_keys & r2_keys) == 0


def test_extract_ig_audio_id_and_webapp_hmac_url(tmp_path: Path) -> None:
    import hashlib
    import hmac
    from urllib.parse import parse_qs, urlparse

    from insta_agent import notifier
    from insta_agent.audio import extract_ig_audio_id_from_text

    assert extract_ig_audio_id_from_text("https://www.instagram.com/reels/audio/363277449418304/") == "363277449418304"
    assert extract_ig_audio_id_from_text("https://instagram.com/audio/1050745043819751?igsh=abc") == "1050745043819751"
    assert extract_ig_audio_id_from_text("363277449418304") == "363277449418304"
    assert extract_ig_audio_id_from_text("choo lo slowed") is None

    cfg = Settings(
        data_dir=tmp_path,
        output_dir=tmp_path,
        audio_picker_url="https://insta-reel-audio.example.workers.dev",
        audio_picker_secret="supersecret123",
    )
    signed = notifier.build_audio_picker_webapp_url(cfg, quote_text="Sample quote", initial_query="Choo Lo")
    assert signed is not None
    parsed = urlparse(signed)
    qs = parse_qs(parsed.query)
    expected_sig = hmac.new(b"supersecret123", qs["exp"][0].encode("utf-8"), hashlib.sha256).hexdigest()
    assert qs["sig"][0] == expected_sig
    assert qs["q"][0] == "Choo Lo"


def test_telegram_song_picker_webapp_url_paste_and_mp3_upload(monkeypatch, tmp_path: Path) -> None:
    import json

    from insta_agent import notifier

    settings = Settings(
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "out",
        telegram_bot_token="123:fake",
        telegram_chat_id="999",
        audio_picker_url="https://insta-reel-audio.example.workers.dev",
        audio_picker_secret="sec_key",
    )
    options = [
        (
            AudioTrack(audio_id="a1", source="ig_audio", title="Choo Lo", artist="The Local Train", duration_ms=20000),
            AudioLyricAnalysis(
                has_singing_vocals=True,
                is_spoken_monologue=False,
                mood_fit_score=9.0,
                audio_quality_score=9.0,
                approved=True,
            ),
            None,
        )
    ]

    class _Resp:
        def __init__(self, status_code: int, payload: dict | bytes = b"") -> None:
            self.status_code = status_code
            self._payload = payload if isinstance(payload, dict) else {}
            self.content = payload if isinstance(payload, bytes) else b""
            self.text = ""

        def json(self) -> dict:
            return self._payload

    def _run(mode: str):
        saw_webapp_kbd = {"val": False}

        class _FakeClient:
            def __init__(self, *args, **kwargs) -> None:
                pass

            def __enter__(self):
                return self

            def __exit__(self, *args) -> None:
                return None

            def post(self, url: str, json: dict | None = None, data: dict | None = None, files: dict | None = None):
                if url.endswith("/sendMessage") and json and "reply_markup" in json:
                    rm = json["reply_markup"]
                    if "keyboard" in rm and rm["keyboard"][0][0].get("web_app"):
                        saw_webapp_kbd["val"] = True
                    return _Resp(200, {"ok": True, "result": {"message_id": 50}})
                return _Resp(200, {"ok": True})

            def get(self, url: str, params: dict | None = None):
                if (params or {}).get("timeout") == 0:
                    return _Resp(200, {"ok": True, "result": []})
                if url.endswith("/getFile"):
                    return _Resp(200, {"ok": True, "result": {"file_path": "music/custom_song.mp3"}})
                if "api.telegram.org/file/bot" in url:
                    return _Resp(200, b"ID3" + b"\x00" * 3000)
                if mode == "webapp":
                    return _Resp(
                        200,
                        {
                            "ok": True,
                            "result": [
                                {
                                    "update_id": 70,
                                    "message": {
                                        "chat": {"id": 999},
                                        "web_app_data": {
                                            "data": json.dumps({"audio_id": "363277449418304", "title": "Choo Lo (slowed)", "start_sec": 12})
                                        },
                                    },
                                }
                            ],
                        },
                    )
                if mode == "ig_url":
                    return _Resp(
                        200,
                        {
                            "ok": True,
                            "result": [
                                {
                                    "update_id": 71,
                                    "message": {"chat": {"id": 999}, "text": "https://www.instagram.com/reels/audio/363277449418304/"},
                                }
                            ],
                        },
                    )
                return _Resp(
                    200,
                    {
                        "ok": True,
                        "result": [
                            {
                                "update_id": 72,
                                "message": {"chat": {"id": 999}, "audio": {"file_id": "FILE_XYZ"}},
                            }
                        ],
                    },
                )

        monkeypatch.setattr(notifier.httpx, "Client", _FakeClient)
        res = notifier.request_telegram_song_selection(
            settings,
            "Sample quote",
            "relatable",
            options,
            timeout_sec=5,
            download_dir=tmp_path / "dl",
        )
        assert saw_webapp_kbd["val"] is True
        return res

    act_wa, _, payload_wa = _run("webapp")
    assert act_wa == "audio_id"
    assert json.loads(payload_wa)["audio_id"] == "363277449418304"
    assert json.loads(payload_wa)["start_sec"] == 12

    act_url, _, payload_url = _run("ig_url")
    assert act_url == "audio_id"
    assert json.loads(payload_url)["audio_id"] == "363277449418304"

    act_mp3, _, payload_mp3 = _run("mp3")
    assert act_mp3 == "local_audio"
    assert Path(payload_mp3).exists()


def test_word_timing_sanitizer_and_mock_synced_lyrics(tmp_path: Path) -> None:
    from insta_agent.audio import _sanitize_word_timings, extract_synced_lyrics_from_audio
    from insta_agent.models import LyricCue

    settings = Settings(data_dir=tmp_path / "data", output_dir=tmp_path / "out", gemini_api_key="")
    cue = LyricCue(start_sec=1.0, end_sec=4.2, text="Zara si dil mein")
    words = _sanitize_word_timings(cue, 14.0, min_start=0.5)
    assert [w.word for w in words] == ["Zara", "si", "dil", "mein"]
    assert words[0].start_sec >= 1.0
    for a, b in zip(words, words[1:]):
        assert a.end_sec <= b.start_sec

    plan = extract_synced_lyrics_from_audio(
        settings,
        AudioTrack(audio_id="zara", source="ig_audio", title="Zara Sa - KK", duration_ms=20000),
        duration_sec=14.0,
        language="hi",
        mock=True,
    )
    assert len(plan.cues) >= 2
    assert all(len(c.words) >= 1 for c in plan.cues)

    from insta_agent.audio import _extract_matching_lyrics_window

    full_song = (
        "Zara si dil mein de jagah tu\nZara sa apna le bana\n"
        "Main tere kadmon mein rakh doon yeh jahan\nMera ishq deewangi\nHai nahi hai nahi aashiq koi"
    )
    win = _extract_matching_lyrics_window("Main tere kadmon mein mera ishq deewangi", full_song, window_lines=3)
    assert "Main tere kadmon mein" in win
    assert _extract_matching_lyrics_window("completely unrelated song", full_song, window_lines=3) == ""


def test_select_audio_candidates_top5_lyrics_mood_category(monkeypatch, tmp_path: Path) -> None:
    from insta_agent import audio
    from insta_agent.db import Database

    cfg = Settings(
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "out",
        meta_access_token="tok",
        ig_user_id="123",
    )
    db = Database(tmp_path / "data" / "test.db")
    seen_args: dict = {}

    pool = [
        AudioTrack(audio_id="hb1", source="ig_audio", title="Choo Lo - The Local Train", artist="The Local Train", duration_ms=24000, download_url="https://cdn/1.mp4"),
        AudioTrack(audio_id="hb2", source="ig_audio", title="Aaoge Tum Kabhi - The Local Train", artist="The Local Train", duration_ms=24000, download_url="https://cdn/2.mp4"),
        AudioTrack(audio_id="hb3", source="ig_audio", title="Afsos - Anuv Jain", artist="Anuv Jain", duration_ms=24000, download_url="https://cdn/3.mp4"),
        AudioTrack(audio_id="hb4", source="ig_audio", title="Tu Hai Kahan - AUR", artist="AUR", duration_ms=24000, download_url="https://cdn/4.mp4"),
        AudioTrack(audio_id="hb5", source="ig_audio", title="Bikhra - Rovalio", artist="Rovalio", duration_ms=24000, download_url="https://cdn/5.mp4"),
        AudioTrack(audio_id="hb6", source="ig_audio", title="Phir Le Aya Dil - Rekha", artist="Rekha", duration_ms=24000, download_url="https://cdn/6.mp4"),
    ]

    def _fake_collect(*args, **kwargs):
        seen_args["song_mood_pillar"] = kwargs.get("song_mood_pillar")
        seen_args["min_downloadable"] = kwargs.get("min_downloadable")
        return [t.model_copy() for t in pool]

    monkeypatch.setattr(audio, "_collect_ig_candidates", _fake_collect)
    monkeypatch.setattr(audio, "_gemini_rank_audio_tracks", lambda settings, tracks, **kwargs: list(tracks))
    monkeypatch.setattr(audio, "_download_ig_audio", lambda url, out_path: (out_path.write_bytes(b"mp4"), out_path)[1])
    monkeypatch.setattr(
        audio,
        "_gemini_analyze_song_segment",
        lambda settings, track, pillar, local_audio, **kwargs: AudioLyricAnalysis(
            has_singing_vocals=True,
            is_spoken_monologue=False,
            is_studio_or_clean_slowed_edit=True,
            is_amateur_cover_or_remix=False,
            subject_match=True,
            mood_fit_score=9.1,
            audio_quality_score=9.0,
            best_start_sec=0.0,
            lyric_snippet="Clear sung heartbreak lyrics",
            approved=True,
        ),
    )

    picks = audio.select_audio_candidates(
        cfg,
        db,
        "lyrics",
        quote_text="Soulful Hindi heartbreak song",
        language="hi",
        max_results=5,
        song_mood_pillar="heartbreak",
    )
    assert seen_args["song_mood_pillar"] == "heartbreak"
    assert seen_args["min_downloadable"] == 5
    keys = {audio.extract_song_family_key(t.title, t.artist) for t, _ in picks}
    assert len(picks) == 5
    assert len(keys) == 5


def test_clean_song_lookup_and_lyrics_subagents(tmp_path: Path) -> None:
    from insta_agent.audio import _clean_song_lookup_terms
    from insta_agent.lyrics_agents import LyricSyncAgent, run_lyrics_subagents
    from insta_agent.models import LyricCue, WordTiming

    assert _clean_song_lookup_terms("ilahi-Reprise by Mohit Chauhan") == "ilahi Mohit Chauhan"
    assert _clean_song_lookup_terms("Zara Sa (Slowed+Reverb) - KK", "KK") == "Zara Sa KK"

    trimmed = LyricSyncAgent._trim_single_word_humming_overhang(
        [
            LyricCue(start_sec=0.5, end_sec=2.0, text="Mera falsafa", words=[WordTiming(start_sec=0.5, end_sec=1.1, word="Mera"), WordTiming(start_sec=1.2, end_sec=2.0, word="falsafa")]),
            LyricCue(start_sec=10.5, end_sec=13.5, text="Ilahi", words=[WordTiming(start_sec=10.5, end_sec=13.5, word="Ilahi")]),
        ]
    )
    assert trimmed[0].start_sec == 0.5
    assert trimmed[1].start_sec == 12.25
    assert trimmed[1].end_sec == 13.5
    assert trimmed[1].words[0].start_sec == 12.25

    settings = Settings(data_dir=tmp_path / "data", output_dir=tmp_path / "out", gemini_api_key="")
    plan = run_lyrics_subagents(
        settings,
        AudioTrack(audio_id="ilahi", source="ig_audio", title="ilahi-Reprise by Mohit Chauhan", duration_ms=14000),
        duration_sec=13.9,
        language="hi",
        mock=True,
        mood_category="peace",
    )
    assert len(plan.cues) >= 2
    assert all(c.words for c in plan.cues)


def test_hindi_and_english_song_pools_are_strictly_separated() -> None:
    from insta_agent.audio import PILLAR_IG_AUDIO_QUERIES, PILLAR_IG_AUDIO_QUERIES_EN

    english_banned = (
        "coldplay",
        "cigarettes",
        "paper kites",
        "tom odell",
        "conan gray",
        "oneheart",
        "sapientdream",
        "vance joy",
        "night we met",
        "night changes",
        "hall of fame",
        "believer",
        "unstoppable",
        "i met her again",
        "midnight city",
        "je te laisserai",
        "riptide",
    )
    for pillar_name, queries in PILLAR_IG_AUDIO_QUERIES.items():
        joined = " | ".join(queries).lower()
        for bad in english_banned:
            assert bad not in joined, f"Hindi pool {pillar_name!r} leaked English song token {bad!r}"

    hindi_banned = ("shubh", "anuv", "arijit", "mohit", "prateek kuhad", "aditya", "kk")
    for pillar_name, queries in PILLAR_IG_AUDIO_QUERIES_EN.items():
        joined = " | ".join(queries).lower()
        for bad in hindi_banned:
            assert bad not in joined, f"English pool {pillar_name!r} leaked Hindi/Punjabi token {bad!r}"


def test_clean_catalog_query_and_itunes_deezer_parsers(monkeypatch) -> None:
    from insta_agent import audio

    assert audio._clean_catalog_query("Safarnama slowed + reverb") == "Safarnama"
    assert audio._clean_catalog_query("Jo Tum Mere Ho lofi version") == "Jo Tum Mere Ho"
    assert audio._clean_catalog_query("slowed") == "slowed"

    class _Resp:
        def __init__(self, status_code: int, payload: dict) -> None:
            self.status_code = status_code
            self._payload = payload

        def json(self) -> dict:
            return self._payload

    class _FakeClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args) -> None:
            return None

        def get(self, url: str, params: dict | None = None):
            if "itunes.apple.com" in url:
                return _Resp(
                    200,
                    {
                        "results": [
                            {
                                "trackId": 1758669726,
                                "trackName": "Jo Tum Mere Ho",
                                "artistName": "Anuv Jain",
                                "trackTimeMillis": 251000,
                                "previewUrl": "https://audio-ssl.itunes.apple.com/preview.m4a",
                                "trackViewUrl": "https://music.apple.com/in/song/1758669726",
                            }
                        ]
                    },
                )
            return _Resp(
                200,
                {
                    "data": [
                        {
                            "id": 2913200431,
                            "title": "Jo Tum Mere Ho",
                            "artist": {"name": "Anuv Jain"},
                            "preview": "https://cdns-preview.dzcdn.net/stream/preview.mp3",
                            "link": "https://www.deezer.com/track/2913200431",
                        }
                    ]
                },
            )

    monkeypatch.setattr(audio.httpx, "Client", _FakeClient)

    it_tracks = audio.search_itunes_audio("Jo Tum Mere Ho slowed", country="IN", limit=5)
    assert len(it_tracks) == 1
    assert it_tracks[0].audio_id == "itunes_1758669726"
    assert it_tracks[0].source == "itunes"
    assert it_tracks[0].duration_ms == 30000
    assert it_tracks[0].title == "Jo Tum Mere Ho"

    dz_tracks = audio.search_deezer_audio("Jo Tum Mere Ho", limit=5)
    assert len(dz_tracks) == 1
    assert dz_tracks[0].audio_id == "deezer_2913200431"
    assert dz_tracks[0].source == "deezer"
    assert dz_tracks[0].duration_ms == 30000
    assert dz_tracks[0].artist == "Anuv Jain"


def test_hybrid_collect_and_resolve_catalog_tracks(monkeypatch, tmp_path: Path) -> None:
    from insta_agent import audio
    from insta_agent.db import Database

    # No Meta credentials at all — catalog music (iTunes/Deezer) should still return tracks
    cfg = Settings(
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "out",
        meta_access_token="",
        ig_user_id="",
        enable_catalog_music=True,
    )
    db = Database(tmp_path / "data" / "test.db")

    it_track = AudioTrack(
        audio_id="itunes_999111",
        source="itunes",
        title="Kesariya",
        artist="Arijit Singh",
        duration_ms=30000,
        download_url="https://itunes.example/kesariya.m4a",
    )
    dz_track = AudioTrack(
        audio_id="deezer_888222",
        source="deezer",
        title="Kesariya",
        artist="Arijit Singh",
        duration_ms=30000,
        download_url="https://deezer.example/kesariya.mp3",
    )

    monkeypatch.setattr(audio, "search_itunes_audio", lambda *args, **kwargs: [it_track.model_copy()])
    monkeypatch.setattr(audio, "search_deezer_audio", lambda *args, **kwargs: [dz_track.model_copy()])
    monkeypatch.setattr(audio, "_discover_trending_vocal_queries", lambda *args, **kwargs: ["Kesariya Arijit"])

    override_res = audio._collect_ig_candidates(
        cfg,
        db,
        "love",
        quote_text="Sample quote",
        language="hi",
        mood_hint="romantic",
        music_search_query="Kesariya",
        music_query_override="Kesariya",
    )
    assert [t.audio_id for t in override_res[:2]] == ["itunes_999111", "deezer_888222"]

    monkeypatch.setattr(audio, "fetch_itunes_track_by_id", lambda tid, **kw: it_track.model_copy())
    monkeypatch.setattr(audio, "fetch_deezer_track_by_id", lambda tid: dz_track.model_copy())
    monkeypatch.setattr(audio, "_download_ig_audio", lambda url, out_path: (out_path.write_bytes(b"m4a" * 5000), out_path)[1])
    monkeypatch.setattr(audio, "_probe_audio_duration_sec", lambda path, settings=None: 29.8)

    resolved_it = audio.resolve_audio_track_by_id(cfg, db, "itunes_999111", "love", custom_start_sec=5.0)
    assert resolved_it is not None
    assert resolved_it.source == "itunes"
    assert resolved_it.duration_ms == 29800
    assert resolved_it.start_sec == 5.0
    assert Path(resolved_it.local_path).suffix == ".m4a"

    resolved_dz = audio.resolve_audio_track_by_id(cfg, db, "deezer_888222", "love", custom_start_sec=3.0)
    assert resolved_dz is not None
    assert resolved_dz.source == "deezer"
    assert Path(resolved_dz.local_path).suffix == ".mp3"


def test_telegram_song_picker_accepts_itunes_and_deezer_webapp_ids(monkeypatch, tmp_path: Path) -> None:
    import json

    from insta_agent import notifier

    settings = Settings(
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "out",
        telegram_bot_token="123:fake",
        telegram_chat_id="999",
        audio_picker_url="https://insta-reel-audio.example.workers.dev",
        audio_picker_secret="sec_key",
    )
    options = [
        (
            AudioTrack(audio_id="itunes_1758669726", source="itunes", title="Jo Tum Mere Ho", artist="Anuv Jain", duration_ms=30000),
            AudioLyricAnalysis(has_singing_vocals=True, is_spoken_monologue=False, mood_fit_score=9.0, audio_quality_score=9.0, approved=True),
            None,
        )
    ]

    class _Resp:
        def __init__(self, status_code: int, payload: dict) -> None:
            self.status_code = status_code
            self._payload = payload
            self.text = ""

        def json(self) -> dict:
            return self._payload

    class _FakeClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args) -> None:
            return None

        def post(self, url: str, json: dict | None = None, data: dict | None = None, files: dict | None = None):
            return _Resp(200, {"ok": True, "result": {"message_id": 50}})

        def get(self, url: str, params: dict | None = None):
            if (params or {}).get("timeout") == 0:
                return _Resp(200, {"ok": True, "result": []})
            return _Resp(
                200,
                {
                    "ok": True,
                    "result": [
                        {
                            "update_id": 88,
                            "message": {
                                "chat": {"id": 999},
                                "web_app_data": {
                                    "data": json.dumps({"audio_id": "itunes_1758669726", "title": "Jo Tum Mere Ho", "start_sec": 4})
                                },
                            },
                        }
                    ],
                },
            )

    monkeypatch.setattr(notifier.httpx, "Client", _FakeClient)
    act, _, payload = notifier.request_telegram_song_selection(
        settings,
        "Sample quote",
        "love",
        options,
        timeout_sec=5,
        download_dir=tmp_path / "dl",
    )
    assert act == "audio_id"
    assert json.loads(payload)["audio_id"] == "itunes_1758669726"
    assert json.loads(payload)["start_sec"] == 4


def test_resolve_audio_track_by_id_fallback_url_and_catalog_search(monkeypatch, tmp_path: Path) -> None:
    from insta_agent import audio
    from insta_agent.db import Database

    cfg = Settings(
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "out",
        enable_catalog_music=True,
        itunes_country="IN",
    )
    db = Database(tmp_path / "data" / "test.db")

    # 1. Primary lookup returns None -> falls back to safe fallback_download_url
    monkeypatch.setattr(audio, "fetch_itunes_track_by_id", lambda *a, **kw: None)
    monkeypatch.setattr(audio, "_probe_audio_duration_sec", lambda *a, **kw: 29.5)
    monkeypatch.setattr(
        audio,
        "_download_ig_audio",
        lambda url, out_path: (out_path.write_bytes(b"M4A" * 5000), out_path)[1],
    )
    fb_track = audio.resolve_audio_track_by_id(
        cfg,
        db,
        "itunes_123456",
        "love",
        temp_dir=tmp_path / "tmp1",
        custom_start_sec=6.0,
        fallback_download_url="https://audio-ssl.itunes.apple.com/itunes-assets/test.m4a",
        fallback_title="Jo Tum Mere Ho",
        fallback_artist="Anuv Jain",
    )
    assert fb_track is not None
    assert fb_track.audio_id == "itunes_123456"
    assert fb_track.title == "Jo Tum Mere Ho"
    assert fb_track.start_sec == 6.0

    # 2. Unsafe fallback URL is rejected -> falls back to catalog search by title+artist
    dz_match = AudioTrack(
        audio_id="deezer_777888",
        source="deezer",
        title="Jo Tum Mere Ho",
        artist="Anuv Jain",
        duration_ms=30000,
        download_url="https://cdnt-preview.dzcdn.net/api/1/1/test.mp3",
    )
    monkeypatch.setattr(audio, "search_deezer_audio", lambda q, limit=5: [dz_match.model_copy()])
    monkeypatch.setattr(audio, "search_itunes_audio", lambda *a, **kw: [])
    cat_track = audio.resolve_audio_track_by_id(
        cfg,
        db,
        "itunes_123456",
        "love",
        temp_dir=tmp_path / "tmp2",
        custom_start_sec=4.0,
        fallback_download_url="https://evil.example.com/payload.mp3",
        fallback_title="Jo Tum Mere Ho",
        fallback_artist="Anuv Jain",
    )
    assert cat_track is not None
    assert cat_track.audio_id == "deezer_777888"
    assert cat_track.start_sec == 4.0


def test_collect_ig_candidates_override_en_searches_us_and_in_without_random_fallback(monkeypatch, tmp_path: Path) -> None:
    from insta_agent import audio
    from insta_agent.db import Database

    cfg = Settings(
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "out",
        enable_catalog_music=True,
        enable_native_ig_audio=False,
    )
    db = Database(tmp_path / "data" / "test.db")
    itunes_countries: list[str] = []

    def _fake_itunes(query: str, *, country: str = "IN", limit: int = 8):
        itunes_countries.append(country)
        if country == "IN":
            return [
                AudioTrack(
                    audio_id="itunes_555",
                    source="itunes",
                    title="Sahiba",
                    artist="Aditya Rikhari",
                    duration_ms=30000,
                    download_url="https://audio-ssl.itunes.apple.com/sahiba.m4a",
                )
            ]
        return []

    monkeypatch.setattr(audio, "search_itunes_audio", _fake_itunes)
    monkeypatch.setattr(audio, "search_deezer_audio", lambda *a, **kw: [])

    res = audio._collect_ig_candidates(
        cfg,
        db,
        "peace",
        quote_text="",
        language="en",
        mood_hint="calm",
        music_search_query="",
        music_query_override="Sahiba Aditya Rikhari",
    )
    assert itunes_countries == ["US", "IN"]
    assert [t.audio_id for t in res] == ["itunes_555"]

    # When nothing matches an explicit override, return [] instead of random fallback tracks
    itunes_countries.clear()
    monkeypatch.setattr(audio, "search_itunes_audio", lambda *a, **kw: [])
    empty_res = audio._collect_ig_candidates(
        cfg,
        db,
        "peace",
        quote_text="",
        language="en",
        mood_hint="calm",
        music_search_query="",
        music_query_override="NonexistentSongXYZ123",
    )
    assert empty_res == []


def test_telegram_song_picker_preserves_artist_and_preview_url(monkeypatch, tmp_path: Path) -> None:
    import json

    from insta_agent import notifier

    settings = Settings(
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "out",
        telegram_bot_token="123:fake",
        telegram_chat_id="999",
        audio_picker_url="https://insta-reel-audio.example.workers.dev",
        audio_picker_secret="sec_key",
    )
    options = [
        (
            AudioTrack(audio_id="a1", source="ig_audio", title="Choo Lo", artist="The Local Train", duration_ms=20000),
            AudioLyricAnalysis(has_singing_vocals=True, is_spoken_monologue=False, mood_fit_score=9.0, audio_quality_score=9.0, approved=True),
            None,
        )
    ]

    class _Resp:
        def __init__(self, status_code: int, payload: dict) -> None:
            self.status_code = status_code
            self._payload = payload
            self.text = ""

        def json(self) -> dict:
            return self._payload

    class _FakeClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args) -> None:
            return None

        def post(self, url: str, json: dict | None = None, data: dict | None = None, files: dict | None = None):
            return _Resp(200, {"ok": True, "result": {"message_id": 51}})

        def get(self, url: str, params: dict | None = None):
            if (params or {}).get("timeout") == 0:
                return _Resp(200, {"ok": True, "result": []})
            return _Resp(
                200,
                {
                    "ok": True,
                    "result": [
                        {
                            "update_id": 99,
                            "message": {
                                "chat": {"id": 999},
                                "web_app_data": {
                                    "data": json.dumps(
                                        {
                                            "audio_id": "itunes_1758669726",
                                            "title": "Jo Tum Mere Ho",
                                            "artist": "Anuv Jain",
                                            "preview_url": "https://audio-ssl.itunes.apple.com/test.m4a",
                                            "start_sec": 7,
                                        }
                                    )
                                },
                            },
                        }
                    ],
                },
            )

    monkeypatch.setattr(notifier.httpx, "Client", _FakeClient)
    act, _, payload = notifier.request_telegram_song_selection(
        settings,
        "Sample quote",
        "love",
        options,
        timeout_sec=5,
        download_dir=tmp_path / "dl",
    )
    assert act == "audio_id"
    parsed = json.loads(payload)
    assert parsed["audio_id"] == "itunes_1758669726"
    assert parsed["artist"] == "Anuv Jain"
    assert parsed["preview_url"] == "https://audio-ssl.itunes.apple.com/test.m4a"
    assert parsed["start_sec"] == 7


def test_lyric_sync_agent_uses_gemini_fallback_when_onnx_returns_empty(monkeypatch, tmp_path: Path) -> None:
    from insta_agent import audio
    from insta_agent.lyrics_agents import LyricSyncAgent

    settings = Settings(data_dir=tmp_path / "data", output_dir=tmp_path / "out", gemini_api_key="fake-key")
    dummy_mp3 = tmp_path / "clip.mp3"
    dummy_mp3.write_bytes(b"ID3" + b"\x00" * 100)

    monkeypatch.setattr(audio, "_force_align_words_mms_onnx", lambda *args, **kwargs: [])

    called = {"lines": None}

    def _fake_gemini_align(cls_or_self, cfg, abytes, mtype, clean_lines, *, duration_sec):
        called["lines"] = list(clean_lines)
        from insta_agent.models import LyricCue, WordTiming

        return [
            LyricCue(
                start_sec=0.5,
                end_sec=2.1,
                text="Jeet controversy",
                words=[
                    WordTiming(start_sec=0.5, end_sec=1.0, word="Jeet"),
                    WordTiming(start_sec=1.05, end_sec=2.1, word="controversy"),
                ],
            ),
            LyricCue(
                start_sec=2.2,
                end_sec=4.0,
                text="karke milugi",
                words=[
                    WordTiming(start_sec=2.2, end_sec=3.0, word="karke"),
                    WordTiming(start_sec=3.05, end_sec=4.0, word="milugi"),
                ],
            ),
        ]

    monkeypatch.setattr(LyricSyncAgent, "_align_lines_with_gemini_fallback", classmethod(_fake_gemini_align))

    cues = LyricSyncAgent.align_word_by_word(
        settings,
        dummy_mp3,
        ["Jeet controversy", "karke milugi"],
        duration_sec=14.0,
        audio_bytes=b"ID3" + b"\x00" * 100,
        mime_type="audio/mpeg",
    )
    assert called["lines"] == ["Jeet controversy", "karke milugi"]
    assert len(cues) == 2
    assert cues[0].words[0].start_sec == 0.5
    assert cues[1].words[-1].end_sec == 4.0






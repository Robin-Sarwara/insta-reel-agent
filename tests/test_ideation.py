"""Tests for ideation validators, Hinglish script gate, hashtag caps, cliché rejection, and critic gating."""

from __future__ import annotations

from pathlib import Path

from insta_agent.config import Settings
from insta_agent.db import Database
from insta_agent.ideation import (
    DEVANAGARI_RE,
    MAX_HOOK_CHARS,
    MAX_PAYOFF_CHARS,
    generate_winning_quote,
    quote_similarity,
    sanitize_hashtags,
    validate_candidate,
)
from insta_agent.models import AudioTrack, QuoteCandidate, TrendBrief


def _make_candidate(**overrides: object) -> QuoteCandidate:
    base = dict(
        pillar="emotional",
        hook="Nobody talks about how heavy quiet evenings actually feel.",
        payoff="— Anonymous",
        visual_prompt="Dark window with soft rain, clean center space, zero text",
        music_search_query="sad piano",
        audio_mood="melancholic piano",
        caption="Have you felt this lately?",
        hashtags=["emotional", "deepquotes", "healing"],
        style_preset="dark_minimal",
    )
    base.update(overrides)
    return QuoteCandidate(**base)  # type: ignore[arg-type]


def test_length_hinglish_and_cliche_gates() -> None:
    too_long_quote = _make_candidate(hook="x" * (MAX_HOOK_CHARS + 1))
    ok, reason = validate_candidate(too_long_quote, [])
    assert not ok
    assert "Quote too long" in (reason or "")

    too_long_author = _make_candidate(payoff="— " + ("y" * MAX_PAYOFF_CHARS))
    ok, reason = validate_candidate(too_long_author, [])
    assert not ok
    assert "Author attribution too long" in (reason or "")

    # Empty payoff (anonymous quote) is valid when hook is present
    anon = _make_candidate(payoff="")
    ok, reason = validate_candidate(anon, [])
    assert ok, reason

    # Hindi quotes must be Romanized Hinglish (reject Devanagari script)
    devanagari = _make_candidate(
        pillar="heartbreak",
        hook="दिल की बात जुबान पर आ ही जाती है।",
        payoff="— Jaun Elia",
    )
    ok, reason = validate_candidate(devanagari, [], language="hi")
    assert not ok
    assert "Hinglish" in (reason or "")

    cliche = _make_candidate(hook="In a world full of noise, stay calm.")
    ok, reason = validate_candidate(cliche, [])
    assert not ok
    assert "cliché" in (reason or "").lower()


def test_similarity_gate_rejects_duplicates() -> None:
    c = _make_candidate()
    ok, _ = validate_candidate(c, [(c.hook, c.payoff)])
    assert not ok

    near_dup = _make_candidate(
        hook="Nobody talks about how heavy quiet evenings really feel",
        payoff=c.payoff,
    )
    ok, _ = validate_candidate(near_dup, [(c.hook, c.payoff)])
    assert not ok


def test_hashtag_sanitization_caps_at_five() -> None:
    tags = sanitize_hashtags(
        ["#One", "two", "THREE", "two", "four", "five", "six", "seven"],
        pillar="heartbreak",
    )
    assert len(tags) == 5
    assert all(not t.startswith("#") for t in tags)


def test_mock_ideation_returns_approved_candidate(tmp_path: Path) -> None:
    settings = Settings(data_dir=tmp_path / "data", output_dir=tmp_path / "out", gemini_api_key="")
    db = Database(settings.db_path)
    brief = TrendBrief(date="2026-12-06", trending_themes=["Quiet healing"])
    audio = AudioTrack(audio_id="synth:heartbreak", source="synthetic", title="Ambient Pad")

    candidate, score = generate_winning_quote(
        settings,
        db,
        pillar="heartbreak",
        trend_brief=brief,
        audio_track=audio,
        mock=True,
    )
    assert len(candidate.hook) <= MAX_HOOK_CHARS
    assert len(candidate.payoff) <= MAX_PAYOFF_CHARS
    assert 3 <= len(candidate.hashtags) <= 5
    assert score.approved and score.overall_score >= 8.0


def test_hinglish_similarity_and_nostalgia_mock(tmp_path: Path) -> None:
    hi_a = "Kya kaha ishq javedani hai?\nAakhiri baar mil rahi ho kya..."
    hi_b = "kya kaha ishq javedani hai aakhiri baar mil rahi ho kya"
    hi_diff = "Safar mein dhoop toh hogi jo chal sako toh chalo"
    assert quote_similarity(hi_a, hi_b) > 0.90
    assert quote_similarity(hi_a, hi_diff) < 0.45

    settings = Settings(data_dir=tmp_path / "data", output_dir=tmp_path / "out", gemini_api_key="")
    hi_settings = settings.for_account("hi")
    assert hi_settings.db_path.name == "agent_hi.db"
    db = Database(hi_settings.db_path)
    brief = TrendBrief(date="2026-12-06", trending_themes=["Childhood memories"])

    candidate, score = generate_winning_quote(
        hi_settings,
        db,
        pillar="nostalgia",
        trend_brief=brief,
        audio_track=None,
        language="hi",
        mock=True,
    )
    assert candidate.pillar == "nostalgia"
    assert not DEVANAGARI_RE.search(f"{candidate.hook} {candidate.payoff}")
    assert score.approved and score.overall_score >= 8.0


def test_generate_ranked_candidates_mock(tmp_path: Path) -> None:
    from insta_agent.ideation import generate_ranked_candidates

    settings = Settings(data_dir=tmp_path / "data", output_dir=tmp_path / "out", gemini_api_key="")
    hi_settings = settings.for_account("hi")
    db = Database(hi_settings.db_path)
    brief = TrendBrief(date="2026-12-06", trending_themes=["Quiet heartbreak"])

    _ctx, ranked = generate_ranked_candidates(
        hi_settings,
        db,
        pillar="heartbreak",
        trend_brief=brief,
        language="hi",
        mock=True,
        num_candidates=5,
    )
    assert len(ranked) >= 1
    scores = [s.overall_score for _c, s in ranked]
    assert scores == sorted(scores, reverse=True)
    assert all(c.pillar == "heartbreak" for c, _s in ranked)


def test_telegram_picker_button_and_timeout(monkeypatch, tmp_path: Path) -> None:
    from insta_agent import notifier

    settings = Settings(
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "out",
        telegram_bot_token="123:fake",
        telegram_chat_id="999",
    )
    candidates = [
        (_make_candidate(hook=f"Line {i}"), CriticScore_for_test(i, 9.0 - i * 0.2))
        for i in range(5)
    ]

    class _Resp:
        def __init__(self, status_code: int, payload: dict) -> None:
            self.status_code = status_code
            self._payload = payload
            self.text = ""

        def json(self) -> dict:
            return self._payload

    def _run_scenario(mode: str):
        captured_pick_id = {"val": ""}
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

            def post(self, url: str, json: dict | None = None):
                if url.endswith("/sendMessage") and json and "reply_markup" in json:
                    cb_data = json["reply_markup"]["inline_keyboard"][0][0]["callback_data"]
                    captured_pick_id["val"] = cb_data.split(":")[1]
                    return _Resp(200, {"ok": True, "result": {"message_id": 77}})
                return _Resp(200, {"ok": True})

            def get(self, url: str, params: dict | None = None):
                if (params or {}).get("timeout") == 0:
                    return _Resp(200, {"ok": True, "result": []})
                pid = captured_pick_id["val"]
                if mode == "pick":
                    return _Resp(
                        200,
                        {
                            "ok": True,
                            "result": [
                                {
                                    "update_id": 10,
                                    "callback_query": {
                                        "id": "cb1",
                                        "data": f"pick:{pid}:2",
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
                                    "update_id": 11,
                                    "message": {"chat": {"id": 999}, "text": "more"},
                                }
                            ],
                        },
                    )
                return _Resp(200, {"ok": True, "result": []})

        monkeypatch.setattr(notifier.httpx, "Client", _FakeClient)
        monkeypatch.setattr(notifier.time, "monotonic", fake_monotonic)
        return notifier.request_telegram_quote_selection(
            settings, "heartbreak", candidates, round_num=1, max_rounds=3, timeout_sec=1
        )

    assert _run_scenario("pick") == ("pick", 2)
    assert _run_scenario("more") == ("more", 0)
    assert _run_scenario("timeout") == ("timeout", 0)


def test_telegram_category_picker_button_text_and_timeout(monkeypatch, tmp_path: Path) -> None:
    from insta_agent import notifier

    settings = Settings(
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "out",
        telegram_bot_token="123:fake",
        telegram_chat_id="999",
    )

    class _Resp:
        def __init__(self, status_code: int, payload: dict) -> None:
            self.status_code = status_code
            self._payload = payload
            self.text = ""

        def json(self) -> dict:
            return self._payload

    def _run_cat(mode: str):
        captured = {"pick_id": ""}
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

            def post(self, url: str, json: dict | None = None):
                if url.endswith("/sendMessage") and json and "reply_markup" in json:
                    cb_data = json["reply_markup"]["inline_keyboard"][0][0]["callback_data"]
                    captured["pick_id"] = cb_data.split(":")[1]
                    return _Resp(200, {"ok": True, "result": {"message_id": 88}})
                return _Resp(200, {"ok": True})

            def get(self, url: str, params: dict | None = None):
                if (params or {}).get("timeout") == 0:
                    return _Resp(200, {"ok": True, "result": []})
                pid = captured["pick_id"]
                if mode == "relatable":
                    return _Resp(
                        200,
                        {
                            "ok": True,
                            "result": [
                                {
                                    "update_id": 30,
                                    "callback_query": {
                                        "id": "cb1",
                                        "data": f"cat:{pid}:relatable",
                                        "message": {"chat": {"id": 999}},
                                    },
                                }
                            ],
                        },
                    )
                if mode == "mixed":
                    return _Resp(
                        200,
                        {
                            "ok": True,
                            "result": [
                                {
                                    "update_id": 31,
                                    "callback_query": {
                                        "id": "cb2",
                                        "data": f"cat:{pid}:mixed",
                                        "message": {"chat": {"id": 999}},
                                    },
                                }
                            ],
                        },
                    )
                if mode == "friends_text":
                    return _Resp(
                        200,
                        {
                            "ok": True,
                            "result": [
                                {
                                    "update_id": 32,
                                    "message": {"chat": {"id": 999}, "text": "friends"},
                                }
                            ],
                        },
                    )
                return _Resp(200, {"ok": True, "result": []})

        monkeypatch.setattr(notifier.httpx, "Client", _FakeClient)
        monkeypatch.setattr(notifier.time, "monotonic", fake_monotonic)
        return notifier.request_telegram_category_selection(settings, timeout_sec=1)

    assert _run_cat("relatable") == ("pick", "relatable")
    assert _run_cat("mixed") == ("pick", None)
    assert _run_cat("friends_text") == ("pick", "nostalgia")
    assert _run_cat("timeout") == ("timeout", None)


def test_telegram_custom_quote_and_builder(monkeypatch, tmp_path: Path) -> None:
    from insta_agent import notifier
    from insta_agent.ideation import build_custom_quote_candidate

    settings = Settings(
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "out",
        telegram_bot_token="123:fake",
        telegram_chat_id="999",
    )
    db = Database(settings.for_account("hi").db_path)

    class _Resp:
        def __init__(self, status_code: int, payload: dict) -> None:
            self.status_code = status_code
            self._payload = payload
            self.text = ""

        def json(self) -> dict:
            return self._payload

    captured = {"pick_id": ""}
    step = {"poll": 0}

    class _FakeCatCustomClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args) -> None:
            return None

        def post(self, url: str, json: dict | None = None):
            if url.endswith("/sendMessage") and json and "reply_markup" in json:
                cb_data = json["reply_markup"]["inline_keyboard"][-1][0]["callback_data"]
                captured["pick_id"] = cb_data.split(":")[1]
                return _Resp(200, {"ok": True, "result": {"message_id": 91}})
            return _Resp(200, {"ok": True})

        def get(self, url: str, params: dict | None = None):
            if (params or {}).get("timeout") == 0:
                return _Resp(200, {"ok": True, "result": []})
            step["poll"] += 1
            if step["poll"] == 1:
                return _Resp(
                    200,
                    {
                        "ok": True,
                        "result": [
                            {
                                "update_id": 40,
                                "callback_query": {
                                    "id": "cb_cat",
                                    "data": f"catcustom:{captured['pick_id']}",
                                    "message": {"chat": {"id": 999}},
                                },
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
                            "update_id": 41,
                            "message": {
                                "chat": {"id": 999},
                                "text": "Kya plan hai? | Bas kahin door sukoon chahiye.",
                            },
                        }
                    ],
                },
            )

    monkeypatch.setattr(notifier.httpx, "Client", _FakeCatCustomClient)
    action, custom_text = notifier.request_telegram_category_selection(settings, timeout_sec=5)
    assert action == "custom"
    assert custom_text == "Kya plan hai? | Bas kahin door sukoon chahiye."

    cand_two, score_two = build_custom_quote_candidate(settings, db, str(custom_text), language="hi", mock=True)
    assert cand_two.hook == "Kya plan hai?"
    assert cand_two.payoff == "Bas kahin door sukoon chahiye."
    assert score_two.approved is True

    cand_one, _ = build_custom_quote_candidate(settings, db, "Apni kya fikr karein zinda hain wahi kaafi hai.", language="hi", mock=True)
    assert cand_one.hook == "Apni kya fikr karein zinda hain wahi kaafi hai."
    assert cand_one.payoff == ""
    assert cand_one.template not in {"black_drop", "rapid_list"}

    cand_rapid, score_rapid = build_custom_quote_candidate(
        settings,
        db,
        "Mere saath kaun hi khelega? | Zindagi. | Kismat. | Waqt. | Aur mere apne.",
        pillar="sarcasm",
        language="hi",
        mock=True,
    )
    assert cand_rapid.pillar == "sarcasm"
    assert cand_rapid.hook == "Mere saath kaun hi khelega?"
    assert cand_rapid.payoff == "Zindagi. | Kismat. | Waqt. | Aur mere apne."
    assert cand_rapid.template == "rapid_list"
    assert score_rapid.approved is True


def test_language_picker_and_peace_lyrics_categories(tmp_path: Path, monkeypatch) -> None:
    from insta_agent import notifier
    from insta_agent.audio import extract_synced_lyrics_from_audio
    from insta_agent.ideation import MAX_PAYOFF_CHARS, MOCK_CANDIDATES, validate_candidate

    assert MAX_PAYOFF_CHARS >= 140
    assert notifier._CATEGORY_TEXT_ALIASES["peace"] == "peace"
    assert notifier._CATEGORY_TEXT_ALIASES["mind peace"] == "peace"
    assert notifier._CATEGORY_TEXT_ALIASES["lyrics"] == "lyrics"
    assert notifier._CATEGORY_TEXT_ALIASES["song lyrics"] == "lyrics"

    settings = Settings(
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "out",
        gemini_api_key="",
        telegram_bot_token="fake-bot",
        telegram_chat_id="999",
    )

    class _Resp:
        def __init__(self, code: int, payload: dict):
            self.status_code = code
            self._payload = payload
            self.text = str(payload)

        def json(self):
            return self._payload

    class _FakeLangClient:
        def __init__(self, timeout=30.0):
            self.calls = 0

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def get(self, url, params=None):
            if self.calls == 0:
                self.calls += 1
                return _Resp(200, {"ok": True, "result": []})
            return _Resp(
                200,
                {
                    "ok": True,
                    "result": [
                        {
                            "update_id": 51,
                            "message": {"chat": {"id": 999}, "text": "english"},
                        }
                    ],
                },
            )

        def post(self, url, json=None):
            return _Resp(200, {"ok": True, "result": {"message_id": 88}})

    monkeypatch.setattr(notifier.httpx, "Client", _FakeLangClient)
    act, lang = notifier.request_telegram_language_selection(settings, default_language="hi", timeout_sec=5)
    assert act == "pick"
    assert lang == "en"

    en_peace = MOCK_CANDIDATES["peace"][0]
    ok_peace, reason = validate_candidate(en_peace, [], language="en")
    assert ok_peace, reason

    plan = extract_synced_lyrics_from_audio(
        settings,
        AudioTrack(audio_id="a1", source="ig_audio", title="Sparks - Coldplay", duration_ms=18000),
        duration_sec=14.0,
        language="en",
        mock=True,
    )
    assert len(plan.cues) >= 2
    assert len(plan.video_search_queries) >= 2


def test_telegram_reel_type_and_lyrics_category_pickers(monkeypatch, tmp_path: Path) -> None:
    from insta_agent import notifier

    settings = Settings(
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "out",
        telegram_bot_token="123:fake",
        telegram_chat_id="999",
    )

    class _Resp:
        def __init__(self, status_code: int, payload: dict) -> None:
            self.status_code = status_code
            self._payload = payload
            self.text = ""

        def json(self) -> dict:
            return self._payload

    def _run_rtype(mode: str):
        captured = {"pick_id": ""}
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

            def post(self, url: str, json: dict | None = None):
                if url.endswith("/sendMessage") and json and "reply_markup" in json:
                    cb_data = json["reply_markup"]["inline_keyboard"][0][0]["callback_data"]
                    captured["pick_id"] = cb_data.split(":")[1]
                    return _Resp(200, {"ok": True, "result": {"message_id": 60}})
                return _Resp(200, {"ok": True})

            def get(self, url: str, params: dict | None = None):
                if (params or {}).get("timeout") == 0:
                    return _Resp(200, {"ok": True, "result": []})
                if mode == "lyrics_btn":
                    return _Resp(
                        200,
                        {
                            "ok": True,
                            "result": [
                                {
                                    "update_id": 10,
                                    "callback_query": {
                                        "id": "cb1",
                                        "data": f"rtype:{captured['pick_id']}:lyrics",
                                        "message": {"chat": {"id": 999}},
                                    },
                                }
                            ],
                        },
                    )
                if mode == "quotes_text":
                    return _Resp(
                        200,
                        {"ok": True, "result": [{"update_id": 11, "message": {"chat": {"id": 999}, "text": "quotes"}}]},
                    )
                return _Resp(200, {"ok": True, "result": []})

        monkeypatch.setattr(notifier.httpx, "Client", _FakeClient)
        monkeypatch.setattr(notifier.time, "monotonic", fake_monotonic)
        return notifier.request_telegram_reel_type_selection(settings, language="hi", timeout_sec=1)

    assert _run_rtype("lyrics_btn") == ("pick", "lyrics")
    assert _run_rtype("quotes_text") == ("pick", "quotes")
    assert _run_rtype("timeout") == ("timeout", "quotes")

    def _run_lcat(mode: str):
        captured = {"pick_id": ""}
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

            def post(self, url: str, json: dict | None = None):
                if url.endswith("/sendMessage") and json and "reply_markup" in json:
                    cb_data = json["reply_markup"]["inline_keyboard"][0][0]["callback_data"]
                    captured["pick_id"] = cb_data.split(":")[1]
                    return _Resp(200, {"ok": True, "result": {"message_id": 61}})
                return _Resp(200, {"ok": True})

            def get(self, url: str, params: dict | None = None):
                if (params or {}).get("timeout") == 0:
                    return _Resp(200, {"ok": True, "result": []})
                if mode == "heartbreak_btn":
                    return _Resp(
                        200,
                        {
                            "ok": True,
                            "result": [
                                {
                                    "update_id": 20,
                                    "callback_query": {
                                        "id": "cb2",
                                        "data": f"lcat:{captured['pick_id']}:heartbreak",
                                        "message": {"chat": {"id": 999}},
                                    },
                                }
                            ],
                        },
                    )
                if mode == "peace_text":
                    return _Resp(
                        200,
                        {"ok": True, "result": [{"update_id": 21, "message": {"chat": {"id": 999}, "text": "peace"}}]},
                    )
                if mode == "motivation_text":
                    return _Resp(
                        200,
                        {"ok": True, "result": [{"update_id": 22, "message": {"chat": {"id": 999}, "text": "motivation"}}]},
                    )
                return _Resp(200, {"ok": True, "result": []})

        monkeypatch.setattr(notifier.httpx, "Client", _FakeClient)
        monkeypatch.setattr(notifier.time, "monotonic", fake_monotonic)
        return notifier.request_telegram_lyrics_category_selection(settings, language="en", timeout_sec=1)

    assert _run_lcat("heartbreak_btn") == ("pick", "heartbreak")
    assert _run_lcat("peace_text") == ("pick", "peace")
    assert _run_lcat("motivation_text") == ("pick", "motivational")
    assert _run_lcat("timeout") == ("timeout", None)


def test_telegram_polling_session_pauses_and_restores_webhook(monkeypatch, tmp_path: Path) -> None:
    import pytest

    from insta_agent import notifier

    settings = Settings(
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "out",
        telegram_bot_token="123:fake",
        telegram_chat_id="999",
        telegram_webhook_url="https://cron.example.workers.dev/telegram-webhook",
        telegram_webhook_secret="sec_tok",
    )
    events: list[tuple[str, dict | None]] = []

    monkeypatch.setattr(notifier, "get_telegram_webhook_info", lambda cfg: {"url": cfg.telegram_webhook_url})
    monkeypatch.setattr(
        notifier,
        "delete_telegram_webhook",
        lambda cfg, drop_pending_updates=False: events.append(("delete", {"drop": drop_pending_updates})) or True,
    )
    monkeypatch.setattr(
        notifier,
        "set_telegram_webhook",
        lambda cfg, url="", secret_token="": events.append(("set", {"url": url, "secret": secret_token})) or True,
    )

    with pytest.raises(RuntimeError, match="boom"):
        with notifier.telegram_polling_session(settings):
            events.append(("inside", None))
            raise RuntimeError("boom")

    assert events == [
        ("delete", {"drop": False}),
        ("inside", None),
        ("set", {"url": "https://cron.example.workers.dev/telegram-webhook", "secret": "sec_tok"}),
    ]

    events.clear()
    settings_no_hook = Settings(
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "out",
        telegram_bot_token="123:fake",
        telegram_chat_id="999",
        telegram_webhook_url="",
        telegram_webhook_secret="",
    )
    monkeypatch.setattr(notifier, "get_telegram_webhook_info", lambda cfg: {})
    with notifier.telegram_polling_session(settings_no_hook):
        events.append(("inside_noop", None))
    assert events == [("inside_noop", None)]


def test_pipeline_interactive_lyrics_flow_order(monkeypatch, tmp_path: Path) -> None:
    from contextlib import contextmanager

    from insta_agent import pipeline
    from insta_agent.ideation import MOCK_CANDIDATES
    from insta_agent.models import AudioLyricAnalysis, AudioTrack, LyricCue, SyncedLyricsPlan, WordTiming
    from insta_agent.visuals import VisualAsset

    settings = Settings(
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "out",
        telegram_bot_token="123:fake",
        telegram_chat_id="999",
        meta_access_token="meta_tok",
        meta_auth_mode="facebook_login",
        ig_user_id="17841",
        enable_native_ig_audio=True,
        require_telegram_approval=True,
    )
    db = Database(settings.for_account("hi").db_path)
    calls: list[tuple[str, dict]] = []

    @contextmanager
    def _fake_poll_session(cfg):
        calls.append(("poll_enter", {}))
        try:
            yield
        finally:
            calls.append(("poll_exit", {}))

    monkeypatch.setattr(pipeline, "telegram_polling_session", _fake_poll_session)
    from insta_agent.trends import build_daily_trend_brief as _real_trend_brief
    monkeypatch.setattr(
        pipeline,
        "build_daily_trend_brief",
        lambda cfg, _db, mock=False: _real_trend_brief(cfg, _db, mock=True),
    )
    monkeypatch.setattr(
        pipeline,
        "request_telegram_language_selection",
        lambda cfg, **kw: (calls.append(("lang", kw)) or ("pick", "en")),
    )
    monkeypatch.setattr(
        pipeline,
        "request_telegram_reel_type_selection",
        lambda cfg, **kw: (calls.append(("type", kw)) or ("pick", "lyrics")),
    )
    monkeypatch.setattr(
        pipeline,
        "request_telegram_lyrics_category_selection",
        lambda cfg, **kw: (calls.append(("lyrics_cat", kw)) or ("pick", "love")),
    )
    monkeypatch.setattr(pipeline, "request_telegram_bg_type_selection", lambda *a, **kw: ("pick", "video"))
    monkeypatch.setattr(pipeline, "request_telegram_bg_count_selection", lambda *a, **kw: ("pick", 4))
    monkeypatch.setattr(pipeline, "request_telegram_duration_selection", lambda *a, **kw: ("pick", None))

    dummy_mp3 = tmp_path / "dummy.mp4"
    dummy_mp3.write_bytes(b"\x00" * 1024)

    def _fake_select_cands(cfg, _db, chosen_pillar, **kw):
        calls.append(("select_cands", {"pillar": chosen_pillar, "max_results": kw.get("max_results"), "song_mood_pillar": kw.get("song_mood_pillar")}))
        return [
            (
                AudioTrack(audio_id=f"song_{i}", source="ig_audio", title=f"Love Song {i}", artist="Artist", duration_ms=25000, local_path=str(dummy_mp3)),
                AudioLyricAnalysis(has_singing_vocals=True, is_spoken_monologue=False, mood_fit_score=9.2, audio_quality_score=9.0, approved=True),
            )
            for i in range(5)
        ]

    monkeypatch.setattr(pipeline, "select_audio_candidates", _fake_select_cands)
    monkeypatch.setattr(pipeline, "slice_audio_preview_clip", lambda *a, **kw: None)
    monkeypatch.setattr(
        pipeline,
        "request_telegram_song_selection",
        lambda cfg, quote, pillar, opts, **kw: (calls.append(("song_pick", {"count": len(opts), "pillar": pillar})) or ("pick", 1, "")),
    )
    monkeypatch.setattr(pipeline, "send_telegram_message", lambda *a, **kw: True)
    monkeypatch.setattr(pipeline, "send_telegram_video", lambda *a, **kw: True)
    monkeypatch.setattr(
        pipeline,
        "extract_synced_lyrics_from_audio",
        lambda cfg, tr, **kw: (
            calls.append(("extract_lyrics", {"mood_category": kw.get("mood_category")}))
            or SyncedLyricsPlan(
                cues=[LyricCue(start_sec=0.5, end_sec=2.0, text="Love line one", words=[WordTiming(start_sec=0.5, end_sec=1.1, word="Love")])],
                visual_mood="warm sunset sky",
                video_search_queries=["golden hour sunset sky"],
                caption="Sunset vibes",
                hashtags=["lyrics", "love"],
            )
        ),
    )

    bg_img = tmp_path / "bg.png"
    bg_img.write_bytes(b"PNG")
    monkeypatch.setattr(
        pipeline,
        "acquire_visual_asset",
        lambda cfg, **kw: (calls.append(("visual", {"pillar": kw.get("pillar")})) or VisualAsset(kind="image", path=bg_img, source="mock")),
    )
    monkeypatch.setattr(
        pipeline,
        "render_reel_video",
        lambda cfg, **kw: Path(kw["output_video_path"]).write_bytes(b"MP4") and Path(kw["output_cover_path"]).write_bytes(b"PNG"),
    )
    monkeypatch.setattr(pipeline, "verify_mp4", lambda p, cfg: {"duration_sec": 14.0})

    res = pipeline.run_reel_pipeline(settings, db, dry_run=True, mock=False, interactive_telegram=True)
    assert res["pillar"] == "lyrics"
    assert res["language"] == "en"
    assert res["audio_id"] == "song_1"

    step_names = [c[0] for c in calls]
    assert step_names == [
        "poll_enter",
        "lang",
        "type",
        "lyrics_cat",
        "select_cands",
        "song_pick",
        "poll_exit",
        "extract_lyrics",
        "visual",
    ]
    assert dict(calls)["select_cands"] == {"pillar": "lyrics", "max_results": 5, "song_mood_pillar": "love"}
    assert dict(calls)["song_pick"] == {"count": 5, "pillar": "lyrics"}
    assert dict(calls)["extract_lyrics"] == {"mood_category": "love"}
    assert dict(calls)["visual"] == {"pillar": "love"}


def test_telegram_pickers_cancel_and_lyrics_song_search(monkeypatch, tmp_path: Path) -> None:
    from insta_agent import notifier
    from insta_agent.ideation import MOCK_CANDIDATES
    from insta_agent.models import AudioLyricAnalysis, AudioTrack

    settings = Settings(
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "out",
        telegram_bot_token="123:fake",
        telegram_chat_id="999",
    )

    class _Resp:
        def __init__(self, status_code: int, payload: dict) -> None:
            self.status_code = status_code
            self._payload = payload
            self.text = ""

        def json(self) -> dict:
            return self._payload

    def _mock_updates(monkeypatch_obj, updates_seq):
        state = {"pick_id": "", "idx": 0}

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
                    if "inline_keyboard" in rm and rm["inline_keyboard"]:
                        cb_data = rm["inline_keyboard"][-1][0]["callback_data"]
                        parts = cb_data.split(":")
                        if len(parts) >= 2:
                            state["pick_id"] = parts[1]
                    return _Resp(200, {"ok": True, "result": {"message_id": 77}})
                return _Resp(200, {"ok": True})

            def get(self, url: str, params: dict | None = None):
                if (params or {}).get("timeout") == 0:
                    return _Resp(200, {"ok": True, "result": []})
                idx = state["idx"]
                state["idx"] += 1
                item = updates_seq[min(idx, len(updates_seq) - 1)](state["pick_id"])
                return _Resp(200, {"ok": True, "result": item})

        monkeypatch_obj.setattr(notifier.httpx, "Client", _FakeClient)

    # 1. Cancel on language, reel type, quote category, quote list, and song picker
    _mock_updates(monkeypatch, [lambda pid: [{"update_id": 1, "callback_query": {"id": "c1", "data": f"langcancel:{pid}", "message": {"chat": {"id": 999}}}}]])
    assert notifier.request_telegram_language_selection(settings, timeout_sec=5)[0] == "cancel"

    _mock_updates(monkeypatch, [lambda pid: [{"update_id": 2, "message": {"chat": {"id": 999}, "text": "/cancel"}}]])
    assert notifier.request_telegram_reel_type_selection(settings, timeout_sec=5)[0] == "cancel"

    _mock_updates(monkeypatch, [lambda pid: [{"update_id": 3, "callback_query": {"id": "c2", "data": f"catcancel:{pid}", "message": {"chat": {"id": 999}}}}]])
    assert notifier.request_telegram_category_selection(settings, timeout_sec=5) == ("cancel", None)

    sample_cands = [(MOCK_CANDIDATES["peace"][0], CriticScore_for_test(0, 9.0))]
    _mock_updates(monkeypatch, [lambda pid: [{"update_id": 4, "message": {"chat": {"id": 999}, "text": "stop"}}]])
    assert notifier.request_telegram_quote_selection(settings, "peace", sample_cands, timeout_sec=5)[0] == "cancel"

    sample_songs = [(AudioTrack(audio_id="a1", source="ig_audio", title="Zara Sa", artist="KK", duration_ms=20000), AudioLyricAnalysis(has_singing_vocals=True, is_spoken_monologue=False, mood_fit_score=9.0, audio_quality_score=9.0, approved=True), None)]
    _mock_updates(monkeypatch, [lambda pid: [{"update_id": 5, "message": {"chat": {"id": 999}, "text": "cancel"}}]])
    assert notifier.request_telegram_song_selection(settings, "Zara Sa", "lyrics", sample_songs, timeout_sec=5)[0] == "cancel"

    # 2. Lyrics Category: Search / Type Song Name button -> typing song name -> ("search", "Zara Sa KK")
    _mock_updates(
        monkeypatch,
        [
            lambda pid: [{"update_id": 6, "callback_query": {"id": "c3", "data": f"lcatsearch:{pid}", "message": {"chat": {"id": 999}}}}],
            lambda pid: [{"update_id": 7, "message": {"chat": {"id": 999}, "text": "Zara Sa KK"}}],
        ],
    )
    assert notifier.request_telegram_lyrics_category_selection(settings, language="hi", timeout_sec=5) == ("search", "Zara Sa KK")

    # 3. Cancelling while awaiting song query returns ("cancel", None) instead of searching "cancel"
    _mock_updates(
        monkeypatch,
        [
            lambda pid: [{"update_id": 8, "callback_query": {"id": "c4", "data": f"lcatsearch:{pid}", "message": {"chat": {"id": 999}}}}],
            lambda pid: [{"update_id": 9, "message": {"chat": {"id": 999}, "text": "cancel"}}],
        ],
    )
    assert notifier.request_telegram_lyrics_category_selection(settings, language="hi", timeout_sec=5) == ("cancel", None)


def test_pipeline_cancel_exits_cleanly_and_lyrics_search_override(monkeypatch, tmp_path: Path) -> None:
    from contextlib import contextmanager

    from insta_agent import pipeline
    from insta_agent.ideation import MOCK_CANDIDATES
    from insta_agent.models import AudioLyricAnalysis, AudioTrack, LyricCue, SyncedLyricsPlan, WordTiming
    from insta_agent.trends import build_daily_trend_brief as _real_trend_brief
    from insta_agent.visuals import VisualAsset

    settings = Settings(
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "out",
        telegram_bot_token="123:fake",
        telegram_chat_id="999",
        meta_access_token="meta_tok",
        meta_auth_mode="facebook_login",
        ig_user_id="17841",
        enable_native_ig_audio=True,
        require_telegram_approval=True,
    )
    db = Database(settings.for_account("hi").db_path)
    poll_events: list[str] = []

    @contextmanager
    def _fake_poll_session(cfg):
        poll_events.append("enter")
        try:
            yield
        finally:
            poll_events.append("exit")

    monkeypatch.setattr(pipeline, "telegram_polling_session", _fake_poll_session)
    monkeypatch.setattr(pipeline, "build_daily_trend_brief", lambda cfg, _db, mock=False: _real_trend_brief(cfg, _db, mock=True))
    monkeypatch.setattr(pipeline, "request_telegram_language_selection", lambda *a, **kw: ("pick", "hi"))
    monkeypatch.setattr(pipeline, "request_telegram_reel_type_selection", lambda *a, **kw: ("pick", "lyrics"))
    monkeypatch.setattr(pipeline, "request_telegram_lyrics_category_selection", lambda *a, **kw: ("search", "Zara Sa KK"))
    monkeypatch.setattr(pipeline, "request_telegram_bg_type_selection", lambda *a, **kw: ("pick", "video"))
    monkeypatch.setattr(pipeline, "request_telegram_bg_count_selection", lambda *a, **kw: ("pick", 4))
    monkeypatch.setattr(pipeline, "request_telegram_duration_selection", lambda *a, **kw: ("pick", None))
    monkeypatch.setattr(pipeline, "slice_audio_preview_clip", lambda *a, **kw: None)
    monkeypatch.setattr(pipeline, "send_telegram_message", lambda *a, **kw: True)
    monkeypatch.setattr(pipeline, "send_telegram_video", lambda *a, **kw: True)

    dummy_mp3 = tmp_path / "dummy.mp4"
    dummy_mp3.write_bytes(b"\x00" * 1024)
    seen_override = {"val": None}

    def _fake_select_cands(cfg, _db, chosen_pillar, **kw):
        seen_override["val"] = kw.get("music_query_override")
        return [
            (
                AudioTrack(audio_id="zara_1", source="ig_audio", title="Zara Sa - KK", artist="KK", duration_ms=25000, local_path=str(dummy_mp3)),
                AudioLyricAnalysis(has_singing_vocals=True, is_spoken_monologue=False, mood_fit_score=9.2, audio_quality_score=9.0, approved=True),
            )
        ]

    monkeypatch.setattr(pipeline, "select_audio_candidates", _fake_select_cands)

    # Case 1: Cancel at song step aborts before acquire_visual_asset / render and exits polling cleanly
    monkeypatch.setattr(pipeline, "request_telegram_song_selection", lambda *a, **kw: ("cancel", 0, ""))
    monkeypatch.setattr(pipeline, "acquire_visual_asset", lambda *a, **kw: (_ for _ in ()).throw(AssertionError("should not acquire visuals after cancel")))
    monkeypatch.setattr(pipeline, "render_reel_video", lambda *a, **kw: (_ for _ in ()).throw(AssertionError("should not render after cancel")))

    cancelled_res = pipeline.run_reel_pipeline(settings, db, dry_run=True, mock=False, interactive_telegram=True)
    assert cancelled_res == {
        "reel_id": None,
        "account": "en",
        "language": "hi",
        "status": "CANCELLED",
        "cancelled": True,
        "stage": "song",
    }
    assert seen_override["val"] == "Zara Sa KK"
    assert poll_events == ["enter", "exit"]

    # Case 2: Picking song completes the custom-searched Lyrics Reel
    poll_events.clear()
    monkeypatch.setattr(pipeline, "request_telegram_song_selection", lambda *a, **kw: ("pick", 0, ""))
    monkeypatch.setattr(
        pipeline,
        "extract_synced_lyrics_from_audio",
        lambda *a, **kw: SyncedLyricsPlan(
            cues=[LyricCue(start_sec=0.5, end_sec=2.0, text="Zara si dil mein", words=[WordTiming(start_sec=0.5, end_sec=1.0, word="Zara")])],
            visual_mood="serene twilight mountain",
            video_search_queries=["misty mountain waterfall"],
            caption="Zara Sa",
            hashtags=["lyrics"],
        ),
    )
    bg_img = tmp_path / "bg.png"
    bg_img.write_bytes(b"PNG")
    monkeypatch.setattr(pipeline, "acquire_visual_asset", lambda *a, **kw: VisualAsset(kind="image", path=bg_img, source="mock"))
    monkeypatch.setattr(pipeline, "render_reel_video", lambda cfg, **kw: Path(kw["output_video_path"]).write_bytes(b"MP4") and Path(kw["output_cover_path"]).write_bytes(b"PNG"))
    monkeypatch.setattr(pipeline, "verify_mp4", lambda p, cfg: {"duration_sec": 14.0})

    ok_res = pipeline.run_reel_pipeline(settings, db, dry_run=True, mock=False, interactive_telegram=True)
    assert ok_res["status"] == "DRY_RUN"
    assert ok_res["audio_id"] == "zara_1"
    assert poll_events == ["enter", "exit"]


def test_telegram_music_mode_picker(monkeypatch, tmp_path: Path) -> None:
    import httpx
    from insta_agent import notifier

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
        state = {"pick_id": "abc", "idx": 0}

        class _Resp:
            def __init__(self, status_code: int, payload: dict):
                self.status_code = status_code
                self._payload = payload
                self.text = str(payload)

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
                if url.endswith("/sendMessage") and json and "reply_markup" in json:
                    rm = json["reply_markup"]
                    if "inline_keyboard" in rm and rm["inline_keyboard"]:
                        cb_data = rm["inline_keyboard"][0][0]["callback_data"]
                        parts = cb_data.split(":")
                        if len(parts) >= 2:
                            state["pick_id"] = parts[1]
                    return _Resp(200, {"ok": True, "result": {"message_id": 88}})
                return _Resp(200, {"ok": True})

            def get(self, url: str, params: dict | None = None):
                if (params or {}).get("timeout") == 0:
                    return _Resp(200, {"ok": True, "result": []})
                idx = state["idx"]
                state["idx"] += 1
                if idx >= len(updates_seq):
                    return _Resp(200, {"ok": True, "result": []})
                return _Resp(200, {"ok": True, "result": updates_seq[idx](state["pick_id"])})

        monkeypatch.setattr(httpx, "Client", _FakeClient)

    # 1. Inline button "No Music"
    _mock_updates([lambda pid: [{"update_id": 1, "callback_query": {"id": "m1", "data": f"musmode:{pid}:none", "message": {"chat": {"id": 999}}}}]])
    assert notifier.request_telegram_music_mode_selection(settings, timeout_sec=5) == ("pick", "none")

    # 2. Text reply "add music"
    _mock_updates([lambda pid: [{"update_id": 2, "message": {"chat": {"id": 999}, "text": "add music"}}]])
    assert notifier.request_telegram_music_mode_selection(settings, timeout_sec=5) == ("pick", "add")

    # 3. Cancel inline button and cancel text reply
    _mock_updates([lambda pid: [{"update_id": 3, "callback_query": {"id": "m2", "data": f"muscancel:{pid}", "message": {"chat": {"id": 999}}}}]])
    assert notifier.request_telegram_music_mode_selection(settings, timeout_sec=5) == ("cancel", "none")

    _mock_updates([lambda pid: [{"update_id": 4, "message": {"chat": {"id": 999}, "text": "cancel"}}]])
    assert notifier.request_telegram_music_mode_selection(settings, timeout_sec=5) == ("cancel", "none")

    # 4. Timeout defaults to "none"
    _mock_updates([])
    assert notifier.request_telegram_music_mode_selection(settings, timeout_sec=1) == ("timeout", "none")


def test_pipeline_telegram_only_skips_music_by_default_and_adds_when_asked(monkeypatch, tmp_path: Path) -> None:
    from contextlib import contextmanager

    from insta_agent import pipeline
    from insta_agent.ideation import MOCK_CANDIDATES
    from insta_agent.models import AudioLyricAnalysis, AudioTrack
    from insta_agent.trends import build_daily_trend_brief as _real_trend_brief
    from insta_agent.visuals import VisualAsset

    settings = Settings(
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "out",
        telegram_bot_token="123:fake",
        telegram_chat_id="999",
        telegram_webhook_url="",
        telegram_webhook_secret="",
        meta_access_token="meta_tok",
        meta_auth_mode="facebook_login",
        ig_user_id="17841",
        enable_native_ig_audio=True,
        enable_catalog_music=True,
        require_telegram_approval=True,
    )
    db = Database(settings.for_account("hi").db_path)

    @contextmanager
    def _fake_poll_session(cfg):
        yield

    sample_cand = MOCK_CANDIDATES["peace"][0]
    sample_score = CriticScore_for_test(0, 9.1)

    monkeypatch.setattr(pipeline, "telegram_polling_session", _fake_poll_session)
    monkeypatch.setattr(pipeline, "build_daily_trend_brief", lambda cfg, _db, mock=False: _real_trend_brief(cfg, _db, mock=True))
    monkeypatch.setattr(pipeline, "request_telegram_language_selection", lambda *a, **kw: ("pick", "hi"))
    monkeypatch.setattr(pipeline, "request_telegram_reel_type_selection", lambda *a, **kw: ("pick", "quotes"))
    monkeypatch.setattr(pipeline, "request_telegram_category_selection", lambda *a, **kw: ("pick", "peace"))
    monkeypatch.setattr(pipeline, "generate_ranked_candidates", lambda *a, **kw: (None, [(sample_cand, sample_score)]))
    monkeypatch.setattr(pipeline, "generate_winning_quote", lambda *a, **kw: (sample_cand, sample_score))
    monkeypatch.setattr(pipeline, "request_telegram_quote_selection", lambda *a, **kw: ("pick", 0))
    monkeypatch.setattr(pipeline, "request_telegram_bg_type_selection", lambda *a, **kw: ("pick", "video"))
    monkeypatch.setattr(pipeline, "request_telegram_bg_count_selection", lambda *a, **kw: ("pick", 3))
    monkeypatch.setattr(pipeline, "request_telegram_duration_selection", lambda *a, **kw: ("pick", None))
    monkeypatch.setattr(pipeline, "slice_audio_preview_clip", lambda *a, **kw: None)
    monkeypatch.setattr(pipeline, "send_telegram_message", lambda *a, **kw: True)
    monkeypatch.setattr(pipeline, "verify_mp4", lambda p, cfg: {"duration_sec": 10.5})

    bg_img = tmp_path / "bg.png"
    bg_img.write_bytes(b"PNG")
    monkeypatch.setattr(pipeline, "acquire_visual_asset", lambda *a, **kw: VisualAsset(kind="image", path=bg_img, source="mock"))

    dummy_mp3 = tmp_path / "song.mp3"
    dummy_mp3.write_bytes(b"\x00" * 1024)

    render_calls: list[dict] = []
    video_captions: list[str] = []
    music_picker_calls: list[dict] = []
    cand_calls: list[dict] = []
    fallback_audio_calls: list[dict] = []

    def _fake_render(cfg, **kw):
        render_calls.append({"audio_path": kw.get("audio_path"), "use_silent_audio": kw.get("use_silent_audio")})
        Path(kw["output_video_path"]).write_bytes(b"MP4")
        Path(kw["output_cover_path"]).write_bytes(b"PNG")
        return Path(kw["output_video_path"])

    def _fake_send_video(cfg, path, caption="", **kw):
        video_captions.append(caption)
        return True

    def _fake_select_cands(cfg, _db, chosen_pillar, **kw):
        cand_calls.append({"pillar": chosen_pillar})
        return [
            (
                AudioTrack(audio_id="song_1", source="deezer", title="Kun Faya Kun", artist="AR Rahman", duration_ms=25000, local_path=str(dummy_mp3)),
                AudioLyricAnalysis(has_singing_vocals=True, is_spoken_monologue=False, mood_fit_score=9.2, audio_quality_score=9.0, approved=True),
            )
        ]

    def _fake_fallback_audio(cfg, _db, chosen_pillar, **kw):
        fallback_audio_calls.append({"pillar": chosen_pillar})
        return AudioTrack(audio_id="fb_1", source="synthetic", title="Fallback Song", artist="", duration_ms=10500, local_path=str(dummy_mp3))

    monkeypatch.setattr(pipeline, "render_reel_video", _fake_render)
    monkeypatch.setattr(pipeline, "send_telegram_video", _fake_send_video)
    monkeypatch.setattr(pipeline, "select_audio_candidates", _fake_select_cands)
    monkeypatch.setattr(pipeline, "select_audio_track", _fake_fallback_audio)
    monkeypatch.setattr(pipeline, "request_telegram_song_selection", lambda *a, **kw: ("pick", 0, ""))
    monkeypatch.setattr(pipeline, "_upload_and_publish_reel", lambda *a, **kw: ("ig_1", "cont_1", True, "https://instagram.com/reel/1"))

    # Case A: dry_run=True + music mode returns "none" -> skips song search, renders silent MP4
    render_calls.clear()
    video_captions.clear()
    cand_calls.clear()
    fallback_audio_calls.clear()
    monkeypatch.setattr(pipeline, "request_telegram_music_mode_selection", lambda *a, **kw: ("pick", "none"))
    res_a = pipeline.run_reel_pipeline(settings, db, dry_run=True, mock=False, interactive_telegram=True)
    assert res_a["status"] == "DRY_RUN"
    assert res_a["no_music"] is True
    assert res_a["audio_id"] == "silent:none"
    assert cand_calls == []
    assert fallback_audio_calls == []
    assert render_calls[-1] == {"audio_path": None, "use_silent_audio": True}
    assert "Silent Reel" in video_captions[-1] and "Instagram" in video_captions[-1]

    # Case B: dry_run=True + music mode returns "add" -> runs normal song picker & bakes music
    render_calls.clear()
    video_captions.clear()
    cand_calls.clear()
    monkeypatch.setattr(pipeline, "request_telegram_music_mode_selection", lambda *a, **kw: ("pick", "add"))
    res_b = pipeline.run_reel_pipeline(settings, db, dry_run=True, mock=False, interactive_telegram=True)
    assert res_b["status"] == "DRY_RUN"
    assert res_b["no_music"] is False
    assert res_b["audio_id"] == "song_1"
    assert len(cand_calls) == 1
    assert render_calls[-1] == {"audio_path": dummy_mp3, "use_silent_audio": False}

    # Case C: dry_run=False (Direct Upload to Instagram) -> NEVER asks music mode question, adds music normally
    music_picker_calls.clear()
    cand_calls.clear()
    monkeypatch.setattr(
        pipeline,
        "request_telegram_music_mode_selection",
        lambda *a, **kw: music_picker_calls.append({}) or ("pick", "none"),
    )
    res_c = pipeline.run_reel_pipeline(settings, db, dry_run=False, mock=False, interactive_telegram=True)
    assert res_c["status"] == "PUBLISHED"
    assert music_picker_calls == []
    assert len(cand_calls) == 1

    # Case D: Cancel at music_mode prompt -> early clean exit
    monkeypatch.setattr(pipeline, "request_telegram_music_mode_selection", lambda *a, **kw: ("cancel", "none"))
    res_d = pipeline.run_reel_pipeline(settings, db, dry_run=True, mock=False, interactive_telegram=True)
    assert res_d["status"] == "CANCELLED"
    assert res_d["stage"] == "music_mode"

    # Case E: CLI --no-music (dry_run=True, interactive_telegram=False, no_music=True) -> silent without prompts
    music_picker_calls.clear()
    render_calls.clear()
    fallback_audio_calls.clear()
    monkeypatch.setattr(
        pipeline,
        "request_telegram_music_mode_selection",
        lambda *a, **kw: music_picker_calls.append({}) or ("pick", "add"),
    )
    res_e = pipeline.run_reel_pipeline(
        settings,
        db,
        pillar="peace",
        dry_run=True,
        mock=False,
        interactive_telegram=False,
        no_music=True,
    )
    assert res_e["status"] == "DRY_RUN"
    assert res_e["no_music"] is True
    assert res_e["audio_id"] == "silent:none"
    assert music_picker_calls == []
    assert fallback_audio_calls == []
    assert render_calls[-1] == {"audio_path": None, "use_silent_audio": True}


def test_cli_dispatch_publish_dry_run_and_run_slot(monkeypatch, tmp_path: Path) -> None:
    from insta_agent import cli

    settings = Settings(
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "out",
        telegram_webhook_url="",
        telegram_webhook_secret="",
    )
    calls: list[dict[str, object]] = []

    monkeypatch.setattr(cli, "get_settings", lambda: settings)
    monkeypatch.setattr(cli, "Database", lambda db_path: Database(db_path))

    def _fake_pipeline(cfg, db, **kw):
        calls.append(dict(kw))
        return {"status": "OK"}

    monkeypatch.setattr(cli, "run_reel_pipeline", _fake_pipeline)

    assert cli.main(["publish", "--account", "hi", "--no-trial"]) == 0
    assert calls[-1]["dry_run"] is False
    assert "no_music" not in calls[-1]

    assert cli.main(["dry-run", "--account", "hi", "--no-music"]) == 0
    assert calls[-1]["dry_run"] is True
    assert calls[-1]["no_music"] is True

    assert cli.main(["dry-run", "--account", "hi"]) == 0
    assert calls[-1]["dry_run"] is True
    assert calls[-1]["no_music"] is None

    assert cli.main(["run-slot", "--account", "hi", "--slot", "morning", "--no-trial"]) == 0
    assert calls[-1]["dry_run"] is False
    assert "no_music" not in calls[-1]


def test_english_language_gate_and_reroll_isolation(monkeypatch, tmp_path: Path) -> None:
    from contextlib import contextmanager
    from types import SimpleNamespace

    from insta_agent import ideation, pipeline
    from insta_agent.models import CandidateBatch, CriticEvaluation, TrendBrief
    from insta_agent.trends import build_daily_trend_brief as _real_trend_brief

    # 1. Hinglish detection distinguishes Hinglish vs pure English
    assert ideation.is_hinglish_text("Jab tum faltu ki baaton pe dhyan dena chhod dete ho") is True
    assert ideation.is_hinglish_text("Mera sabr ab notice period pe hai.") is True
    assert ideation.is_hinglish_text("Dil ki baat.") is True
    assert ideation.is_hinglish_text("Quietly outgrowing the things that used to drain you.") is False
    assert ideation.is_hinglish_text("Evening chai and quiet skies.") is False
    assert ideation.is_hinglish_text("Not sad per se, just protecting my peace.") is False

    # 2. validate_candidate rejects Hinglish & Devanagari when language='en'
    hi_cand = _make_candidate(
        pillar="peace",
        hook="Sab kuch chhod ke sukoon dhoondhne nikle hain.",
        payoff="",
    )
    ok_hi_on_en, reason_hi = validate_candidate(hi_cand, [], language="en")
    assert ok_hi_on_en is False and reason_hi and "pure English" in reason_hi

    dev_cand = _make_candidate(pillar="peace", hook="मन की शांति सबसे जरूरी है।", payoff="")
    ok_dev, _ = validate_candidate(dev_cand, [], language="en")
    assert ok_dev is False

    en_cand = _make_candidate(
        pillar="peace",
        hook="Peace begins the moment you stop rehearsing old arguments.",
        payoff="",
    )
    assert validate_candidate(en_cand, [], language="en") == (True, None)

    # 3. DB seeded with Hinglish winners/likes/history must NOT leak into English Round-2 prompt,
    #    and any Hinglish drafts returned by Gemini are deterministically filtered out.
    settings = Settings(
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "out",
        gemini_api_key="fake_gem_key",
        enable_google_search_quotes=False,
        telegram_bot_token="123:fake",
        telegram_chat_id="999",
        telegram_webhook_url="",
        telegram_webhook_secret="",
    )
    db = Database(settings.for_account("hi").db_path)
    db.record_taste_feedback("peace", "Shaam ki hawa aur zero drama.", "Dil khush hai.", liked=True)
    db.record_taste_feedback("relatable", "Protecting my peace quietly.", "", liked=False)

    brief = TrendBrief(
        date="2026-12-16",
        trending_themes=["slow living"],
        winning_hook_patterns=["quiet contrast"],
        recommended_visual_vibes=["sunlit lake"],
        audio_picks=[],
    )

    captured_prompts: list[str] = []

    class _FakeModels:
        def generate_content(self, *, model: str, contents: str, config=None):
            captured_prompts.append(contents)
            if config is not None and getattr(config, "response_schema", None) is CandidateBatch:
                batch = CandidateBatch(
                    candidates=[
                        _make_candidate(
                            pillar="peace",
                            hook="Aajkal asli khushi sirf shaanti mein milti hai.",
                            payoff="Dil ko sukoon milta hai.",
                        ),
                        _make_candidate(
                            pillar="peace",
                            hook="Slow mornings beat rushed success every single time.",
                            payoff="",
                        ),
                        _make_candidate(
                            pillar="relatable",
                            hook="Half of healing is enjoying your own quiet company.",
                            payoff="",
                        ),
                    ]
                )
                return SimpleNamespace(text=batch.model_dump_json())
            ev = CriticEvaluation(
                scores=[
                    CriticScore_for_test(0, 9.0),
                    CriticScore_for_test(1, 8.9),
                ],
                best_index=0,
                passed=True,
            )
            return SimpleNamespace(text=ev.model_dump_json())

    monkeypatch.setattr(ideation.genai, "Client", lambda api_key="": SimpleNamespace(models=_FakeModels()))

    _ctx, ranked = ideation.generate_ranked_candidates(
        settings,
        db,
        pillar=None,
        trend_brief=brief,
        language="en",
        mock=False,
        num_candidates=10,
        extra_excluded_quotes=[("Old English hook", "")],
    )
    assert captured_prompts, "expected Gemini ideation call"
    ideation_prompt = captured_prompts[0]
    assert "everyday Hinglish" not in ideation_prompt
    assert "Shaam ki hawa" not in ideation_prompt
    assert "100% PURE ENGLISH ONLY" in ideation_prompt
    assert len(ranked) == 2
    assert all(not ideation.is_hinglish_text(c.hook) for c, _ in ranked)

    # 4. Pipeline reroll ("more") resets google_quotes_context to None & keeps language='en'
    seen_calls: list[tuple[str, str | None]] = []

    @contextmanager
    def _fake_poll_session(cfg):
        yield

    monkeypatch.setattr(pipeline, "telegram_polling_session", _fake_poll_session)
    monkeypatch.setattr(pipeline, "build_daily_trend_brief", lambda cfg, _db, mock=False: _real_trend_brief(cfg, _db, mock=True))
    monkeypatch.setattr(pipeline, "request_telegram_language_selection", lambda *a, **kw: ("pick", "en"))
    monkeypatch.setattr(pipeline, "request_telegram_reel_type_selection", lambda *a, **kw: ("pick", "quotes"))
    monkeypatch.setattr(pipeline, "request_telegram_category_selection", lambda *a, **kw: ("pick", "peace"))

    def _fake_ranked(cfg, _db, **kw):
        seen_calls.append((kw["language"], kw.get("google_quotes_context")))
        c = _make_candidate(pillar="peace", hook=f"English peace round {len(seen_calls)}", payoff="")
        return f"ctx_round_{len(seen_calls)}", [(c, CriticScore_for_test(0, 9.1))]

    monkeypatch.setattr(pipeline, "generate_ranked_candidates", _fake_ranked)
    actions = iter([("more", 0), ("cancel", 0)])
    monkeypatch.setattr(pipeline, "request_telegram_quote_selection", lambda *a, **kw: next(actions))
    monkeypatch.setattr(pipeline, "send_telegram_message", lambda *a, **kw: True)

    res = pipeline.run_reel_pipeline(settings, db, dry_run=True, mock=False, interactive_telegram=True)
    assert res["status"] == "CANCELLED"
    assert res["language"] == "en"
    assert seen_calls == [("en", None), ("en", None)]


def test_telegram_bg_type_count_and_duration_pickers(monkeypatch, tmp_path: Path) -> None:
    import httpx
    from insta_agent import notifier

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
        state = {"pick_id": "abc", "idx": 0}

        class _Resp:
            def __init__(self, status_code: int, payload: dict):
                self.status_code = status_code
                self._payload = payload
                self.text = str(payload)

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
                if url.endswith("/sendMessage") and json and "reply_markup" in json:
                    rm = json["reply_markup"]
                    if "inline_keyboard" in rm and rm["inline_keyboard"]:
                        cb_data = rm["inline_keyboard"][0][0]["callback_data"]
                        parts = cb_data.split(":")
                        if len(parts) >= 2:
                            state["pick_id"] = parts[1]
                    return _Resp(200, {"ok": True, "result": {"message_id": 89}})
                return _Resp(200, {"ok": True})

            def get(self, url: str, params: dict | None = None):
                if (params or {}).get("timeout") == 0:
                    return _Resp(200, {"ok": True, "result": []})
                idx = state["idx"]
                state["idx"] += 1
                if idx >= len(updates_seq):
                    return _Resp(200, {"ok": True, "result": []})
                return _Resp(200, {"ok": True, "result": updates_seq[idx](state["pick_id"])})

        monkeypatch.setattr(httpx, "Client", _FakeClient)

    # Background Type picker: button, text, cancel, timeout
    _mock_updates([lambda pid: [{"update_id": 1, "callback_query": {"id": "b1", "data": f"bgtype:{pid}:image", "message": {"chat": {"id": 999}}}}]])
    assert notifier.request_telegram_bg_type_selection(settings, timeout_sec=5) == ("pick", "image")

    _mock_updates([lambda pid: [{"update_id": 2, "message": {"chat": {"id": 999}, "text": "mix"}}]])
    assert notifier.request_telegram_bg_type_selection(settings, timeout_sec=5) == ("pick", "mix")

    _mock_updates([lambda pid: [{"update_id": 3, "callback_query": {"id": "b2", "data": f"bgtypecancel:{pid}", "message": {"chat": {"id": 999}}}}]])
    assert notifier.request_telegram_bg_type_selection(settings, timeout_sec=5) == ("cancel", "video")

    _mock_updates([])
    assert notifier.request_telegram_bg_type_selection(settings, default_mode="video", timeout_sec=1) == ("timeout", "video")

    # Background Count picker: button, text, cancel, timeout
    _mock_updates([lambda pid: [{"update_id": 4, "callback_query": {"id": "c1", "data": f"bgcnt:{pid}:1", "message": {"chat": {"id": 999}}}}]])
    assert notifier.request_telegram_bg_count_selection(settings, bg_mode="image", timeout_sec=5) == ("pick", 1)

    _mock_updates([lambda pid: [{"update_id": 5, "message": {"chat": {"id": 999}, "text": "4"}}]])
    assert notifier.request_telegram_bg_count_selection(settings, bg_mode="mix", timeout_sec=5) == ("pick", 4)

    _mock_updates([lambda pid: [{"update_id": 6, "message": {"chat": {"id": 999}, "text": "cancel"}}]])
    assert notifier.request_telegram_bg_count_selection(settings, default_count=3, timeout_sec=5) == ("cancel", 3)

    _mock_updates([])
    assert notifier.request_telegram_bg_count_selection(settings, default_count=3, timeout_sec=1) == ("timeout", 3)

    # Duration picker: button, custom text, "auto", cancel, timeout
    _mock_updates([lambda pid: [{"update_id": 7, "callback_query": {"id": "d1", "data": f"rdur:{pid}:15", "message": {"chat": {"id": 999}}}}]])
    assert notifier.request_telegram_duration_selection(settings, timeout_sec=5) == ("pick", 15.0)

    _mock_updates([lambda pid: [{"update_id": 8, "message": {"chat": {"id": 999}, "text": "18s"}}]])
    assert notifier.request_telegram_duration_selection(settings, timeout_sec=5) == ("pick", 18.0)

    _mock_updates([lambda pid: [{"update_id": 9, "message": {"chat": {"id": 999}, "text": "auto"}}]])
    assert notifier.request_telegram_duration_selection(settings, timeout_sec=5) == ("pick", None)

    _mock_updates([lambda pid: [{"update_id": 10, "callback_query": {"id": "d2", "data": f"rdurcancel:{pid}", "message": {"chat": {"id": 999}}}}]])
    assert notifier.request_telegram_duration_selection(settings, timeout_sec=5) == ("cancel", None)

    _mock_updates([])
    assert notifier.request_telegram_duration_selection(settings, timeout_sec=1) == ("timeout", None)


def test_pipeline_bg_customization_and_inactivity_defaults(monkeypatch, tmp_path: Path) -> None:
    from contextlib import contextmanager

    from insta_agent import pipeline
    from insta_agent.ideation import MOCK_CANDIDATES
    from insta_agent.models import AudioTrack
    from insta_agent.trends import build_daily_trend_brief as _real_trend_brief
    from insta_agent.visuals import VisualAsset

    settings = Settings(
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "out",
        telegram_bot_token="123:fake",
        telegram_chat_id="999",
        telegram_webhook_url="",
        telegram_webhook_secret="",
        enable_native_ig_audio=True,
        enable_catalog_music=True,
        require_telegram_approval=True,
    )
    db = Database(settings.for_account("hi").db_path)
    sample_cand = MOCK_CANDIDATES["peace"][0]
    sample_score = CriticScore_for_test(0, 9.2)

    @contextmanager
    def _fake_poll_session(cfg):
        yield

    monkeypatch.setattr(pipeline, "telegram_polling_session", _fake_poll_session)
    monkeypatch.setattr(pipeline, "build_daily_trend_brief", lambda cfg, _db, mock=False: _real_trend_brief(cfg, _db, mock=True))
    monkeypatch.setattr(pipeline, "generate_ranked_candidates", lambda *a, **kw: (None, [(sample_cand, sample_score)]))
    monkeypatch.setattr(pipeline, "generate_winning_quote", lambda *a, **kw: (sample_cand, sample_score))
    monkeypatch.setattr(pipeline, "send_telegram_message", lambda *a, **kw: True)
    monkeypatch.setattr(pipeline, "send_telegram_video", lambda *a, **kw: True)
    monkeypatch.setattr(pipeline, "verify_mp4", lambda p, cfg: {"duration_sec": 16.0})

    # Case 1: Active user selects mix (4 backgrounds) + 16s + No Music
    seen_visual: list[dict] = []
    seen_render: list[dict] = []
    img_paths = []
    for idx in range(4):
        p = tmp_path / f"mix_{idx}.png"
        p.write_bytes(b"PNG")
        img_paths.append(p)

    monkeypatch.setattr(pipeline, "request_telegram_language_selection", lambda *a, **kw: ("pick", "en"))
    monkeypatch.setattr(pipeline, "request_telegram_reel_type_selection", lambda *a, **kw: ("pick", "quotes"))
    monkeypatch.setattr(pipeline, "request_telegram_category_selection", lambda *a, **kw: ("pick", "peace"))
    monkeypatch.setattr(pipeline, "request_telegram_quote_selection", lambda *a, **kw: ("pick", 0))
    monkeypatch.setattr(pipeline, "request_telegram_bg_type_selection", lambda *a, **kw: ("pick", "mix"))
    monkeypatch.setattr(pipeline, "request_telegram_bg_count_selection", lambda *a, **kw: ("pick", 4))
    monkeypatch.setattr(pipeline, "request_telegram_duration_selection", lambda *a, **kw: ("pick", 16.0))
    monkeypatch.setattr(pipeline, "request_telegram_music_mode_selection", lambda *a, **kw: ("pick", "none"))
    monkeypatch.setattr(
        pipeline,
        "acquire_visual_asset",
        lambda *a, **kw: (
            seen_visual.append({"bg_mode": kw.get("bg_mode"), "clip_count": kw.get("clip_count")})
            or VisualAsset(kind="mix", path=img_paths[0], source="pixabay_video+cloudflare_flux", clip_paths=tuple(img_paths))
        ),
    )
    monkeypatch.setattr(
        pipeline,
        "render_reel_video",
        lambda cfg, **kw: (
            seen_render.append(
                {
                    "duration_sec": kw.get("duration_sec"),
                    "background_video_paths": kw.get("background_video_paths"),
                    "use_silent_audio": kw.get("use_silent_audio"),
                }
            )
            or (Path(kw["output_video_path"]).write_bytes(b"MP4") and Path(kw["output_cover_path"]).write_bytes(b"PNG"))
        ),
    )

    res1 = pipeline.run_reel_pipeline(settings, db, dry_run=True, mock=False, interactive_telegram=True)
    assert res1["status"] == "DRY_RUN"
    assert res1["bg_mode"] == "mix"
    assert res1["bg_count"] == 4
    assert res1["duration_sec"] == 16.0
    assert seen_visual == [{"bg_mode": "mix", "clip_count": 4}]
    assert seen_render[0]["duration_sec"] == 16.0
    assert len(seen_render[0]["background_video_paths"]) == 4
    assert seen_render[0]["use_silent_audio"] is True

    # Case 2: Cancel at bg_type returns clean early exit
    monkeypatch.setattr(pipeline, "request_telegram_bg_type_selection", lambda *a, **kw: ("cancel", "video"))
    res2 = pipeline.run_reel_pipeline(settings, db, dry_run=True, mock=False, interactive_telegram=True)
    assert res2["status"] == "CANCELLED"
    assert res2["stage"] == "bg_type"

    # Case 3: Inactivity fallback after 2 timeouts skips remaining interactive pickers
    called_after_timeout: list[str] = []
    monkeypatch.setattr(pipeline, "request_telegram_language_selection", lambda *a, **kw: ("timeout", "hi"))
    monkeypatch.setattr(pipeline, "request_telegram_reel_type_selection", lambda *a, **kw: ("timeout", "quotes"))
    monkeypatch.setattr(
        pipeline,
        "request_telegram_category_selection",
        lambda *a, **kw: called_after_timeout.append("category") or ("pick", "peace"),
    )
    monkeypatch.setattr(
        pipeline,
        "request_telegram_quote_selection",
        lambda *a, **kw: called_after_timeout.append("quote") or ("pick", 0),
    )
    monkeypatch.setattr(
        pipeline,
        "request_telegram_bg_type_selection",
        lambda *a, **kw: called_after_timeout.append("bg_type") or ("pick", "video"),
    )
    monkeypatch.setattr(
        pipeline,
        "request_telegram_bg_count_selection",
        lambda *a, **kw: called_after_timeout.append("bg_count") or ("pick", 3),
    )
    monkeypatch.setattr(
        pipeline,
        "request_telegram_duration_selection",
        lambda *a, **kw: called_after_timeout.append("duration") or ("pick", None),
    )
    monkeypatch.setattr(
        pipeline,
        "request_telegram_music_mode_selection",
        lambda *a, **kw: called_after_timeout.append("music_mode") or ("pick", "none"),
    )
    monkeypatch.setattr(
        pipeline,
        "select_audio_track",
        lambda *a, **kw: called_after_timeout.append("fallback_audio") or AudioTrack(audio_id="a1", source="synthetic", title="t", duration_ms=10000),
    )

    res3 = pipeline.run_reel_pipeline(settings, db, dry_run=True, mock=False, interactive_telegram=True)
    assert res3["status"] == "DRY_RUN"
    assert res3["no_music"] is True
    assert called_after_timeout == []



def CriticScore_for_test(idx: int, score: float):
    from insta_agent.models import CriticScore

    return CriticScore(
        candidate_index=idx,
        scroll_stop=score,
        anti_cliche=score,
        shareability=score,
        audio_visual_fit=score,
        overall_score=score,
        reasoning="ok",
        approved=True,
    )

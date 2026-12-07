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
    assert cand_one.template != "black_drop"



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

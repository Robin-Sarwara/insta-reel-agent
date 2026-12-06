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

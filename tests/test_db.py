"""Tests for SQLite state machine, rolling hashtag quota, and pillar weight updates."""

from __future__ import annotations

from pathlib import Path

from insta_agent.db import ALL_PILLARS, Database
from insta_agent.models import AudioTrack, QuoteCandidate, ReelInsights, TrendBrief


def _sample_candidate(hook: str = "Stop explaining your peace.", payoff: str = "Let silence speak.") -> QuoteCandidate:
    return QuoteCandidate(
        pillar="motivational",
        hook=hook,
        payoff=payoff,
        visual_prompt="Dark misty mountain ridge, zero text",
        audio_mood="ambient piano",
        caption="Do you agree?",
        hashtags=["motivation", "mindset", "discipline"],
        style_preset="dark_minimal",
    )


def _sample_audio() -> AudioTrack:
    return AudioTrack(
        audio_id="synth:motivational",
        source="synthetic",
        title="Ambient Pad",
        duration_ms=8500,
    )


def test_db_state_transitions_and_last_quotes(tmp_path: Path) -> None:
    db = Database(tmp_path / "test.db")
    brief_id = db.save_trend_brief(TrendBrief(date="2026-12-05"))

    r1 = db.create_reel(
        _sample_candidate("First hook", "First payoff"),
        _sample_audio(),
        critic_score=8.5,
        trend_brief_id=brief_id,
    )
    r2 = db.create_reel(
        _sample_candidate("Failed hook", "Failed payoff"),
        _sample_audio(),
        critic_score=8.1,
    )
    db.update_reel(r1, status="PUBLISHED", ig_media_id="media_123")
    db.update_reel(r2, status="FAILED", error_message="boom")

    row = db.get_reel(r1)
    assert row is not None
    assert row["status"] == "PUBLISHED"
    assert row["ig_media_id"] == "media_123"

    # Failed reels are excluded from anti-repetition history
    last = db.get_last_quotes(limit=50)
    assert ("First hook", "First payoff") in last
    assert ("Failed hook", "Failed payoff") not in last


def test_hashtag_30_rolling_cap(tmp_path: Path) -> None:
    db = Database(tmp_path / "test.db")
    for i in range(30):
        tag = f"tag{i}"
        assert db.can_query_hashtag(tag) is True
        db.record_hashtag_query(tag, ig_hashtag_id=str(1000 + i))

    # Existing tag in current window is still allowed
    assert db.can_query_hashtag("tag0") is True
    # 31st unique tag is blocked
    assert db.can_query_hashtag("tag_extra") is False


def test_pillar_weights_floor_and_winning_quotes(tmp_path: Path) -> None:
    db = Database(tmp_path / "test.db")
    assert "nostalgia" in ALL_PILLARS
    assert "love" in ALL_PILLARS
    assert "travel" in ALL_PILLARS
    assert "relatable" in ALL_PILLARS
    assert "sarcasm" in ALL_PILLARS
    assert "peace" in ALL_PILLARS
    assert "lyrics" in ALL_PILLARS
    initial_weights = db.get_pillar_weights()
    assert len(initial_weights) == 11
    weights = db.update_pillar_weights(
        {
            "motivational": 100.0,
            "emotional": 0.0,
            "heartbreak": 0.0,
            "nostalgia": 0.0,
            "love": 0.0,
            "travel": 0.0,
            "betrayal": 0.0,
            "relatable": 0.0,
            "sarcasm": 0.0,
            "peace": 0.0,
            "lyrics": 0.0,
        },
        min_floor=0.05,
    )
    for p in ALL_PILLARS:
        assert weights[p] >= 0.05
    assert abs(sum(weights.values()) - 1.0) < 0.01

    r_low = db.create_reel(_sample_candidate("Low reach", "Ignored"), _sample_audio(), 8.2)
    r_high = db.create_reel(_sample_candidate("High reach", "Winner"), _sample_audio(), 9.1)
    db.save_reel_insights(
        r_low,
        ReelInsights(media_id="m1", views=100, reach=50, shares=5, saved=2, engagement_score=0.9),
    )
    db.save_reel_insights(
        r_high,
        ReelInsights(media_id="m2", views=3000, reach=2000, shares=90, saved=120, engagement_score=0.22),
    )

    winners = db.get_top_winning_quotes(min_reach=500, limit=5)
    assert len(winners) == 1
    assert winners[0]["hook"] == "High reach"


def test_daily_usage_quota_guard(tmp_path: Path) -> None:
    from insta_agent.config import Settings
    from insta_agent.visuals import generate_cloudflare_flux_image

    db = Database(tmp_path / "quota.db")
    assert db.get_daily_usage("cloudflare_flux") == 0
    assert db.increment_daily_usage("cloudflare_flux") == 1
    assert db.increment_daily_usage("cloudflare_flux") == 2
    assert db.get_daily_usage("cloudflare_flux") == 2

    # When daily usage >= cap, generate_cloudflare_flux_image short-circuits without network calls
    cfg = Settings(
        data_dir=tmp_path,
        output_dir=tmp_path,
        cloudflare_account_id="acct",
        cloudflare_api_token="tok",
        cloudflare_max_images_per_day=2,
    )
    res = generate_cloudflare_flux_image(cfg, "dark rain", tmp_path / "out.png", db=db)
    assert res is None


def test_mood_subset_weighted_pillar_and_peak_schedule(tmp_path: Path) -> None:
    import random

    from insta_agent.scheduler import DAILY_SLOT_SCHEDULE

    db = Database(tmp_path / "mood.db")
    rng = random.Random(42)
    for _ in range(30):
        picked = db.pick_weighted_pillar(rng=rng, allowed_pillars=("love", "nostalgia"))
        assert picked in ("love", "nostalgia")

    hours = [slot[0] for slot in DAILY_SLOT_SCHEDULE]
    assert hours == [12, 20]
    covered_pillars = {p for _, _, _, subset in DAILY_SLOT_SCHEDULE for p in subset}
    assert covered_pillars == set(ALL_PILLARS)


def test_taste_feedback_memory_cap_and_profile(tmp_path: Path) -> None:
    db = Database(tmp_path / "taste.db")
    for i in range(55):
        db.record_taste_feedback("love", f"Liked hook {i}", liked=True, max_per_bucket=50)
    db.record_taste_feedback(
        "heartbreak",
        "Usse lagta hai mujhe uski yaad nahi aati...",
        "Kaise bataun ki har minute woh dimaag mein hai.",
        liked=True,
    )
    db.record_taste_feedback("love", "Boring cliché line", liked=False)

    prof = db.get_taste_profile(pillar="heartbreak", liked_limit=8, disliked_limit=5)
    assert len(prof["liked"]) == 8
    assert prof["liked"][0].startswith("[heartbreak] Usse lagta hai")
    assert "->" in prof["liked"][0]
    assert prof["disliked"] == ["[love] Boring cliché line"]


def test_song_taste_feedback_cap_and_top_performing_songs(tmp_path: Path) -> None:
    db = Database(tmp_path / "song_taste.db")
    for i in range(55):
        db.record_song_taste_feedback(
            "love",
            f"aud_{i}",
            f"Song {i}",
            "Artist",
            f"query {i}",
            liked=True,
            max_per_bucket=50,
        )
    db.record_song_taste_feedback(
        "emotional",
        "kab_1",
        "Kabira ( slowed )",
        "Rekha Bhardwaj",
        "Kabira slowed",
        liked=True,
    )
    db.record_song_taste_feedback(
        "emotional",
        "kab_2",
        "Kabira ( slowed )",
        "Rekha Bhardwaj",
        "Kabira slowed",
        liked=True,
    )
    db.record_song_taste_feedback("emotional", "skip_1", "Bad Track", liked=False)

    prof = db.get_song_taste_profile(pillar="emotional", liked_limit=8, disliked_limit=5)
    assert len(prof["liked"]) == 8
    assert prof["liked"][0].startswith("[emotional] Kabira ( slowed )")
    assert prof["favorite_queries"][0] == "Kabira slowed"
    assert prof["disliked"] == ["[emotional] Bad Track"]

    with db._connect() as conn:
        cnt = conn.execute("SELECT COUNT(*) AS c FROM song_taste_feedback WHERE liked = 1").fetchone()["c"]
        assert cnt == 50

    r1 = db.create_reel(
        _sample_candidate("Low views", ""),
        AudioTrack(audio_id="a1", source="ig_audio", title="Song A", duration_ms=15000),
        critic_score=8.0,
    )
    r2 = db.create_reel(
        _sample_candidate("Top views", ""),
        AudioTrack(audio_id="a2", source="ig_audio", title="I met her again!", duration_ms=28000),
        critic_score=9.0,
    )
    db.save_reel_insights(
        r1,
        ReelInsights(media_id="m1", views=90, reach=70, likes=3, shares=0, saved=0, engagement_score=0.05),
    )
    db.save_reel_insights(
        r2,
        ReelInsights(media_id="m2", views=1200, reach=850, likes=95, shares=40, saved=30, engagement_score=0.35),
    )

    top_songs = db.get_top_performing_songs(min_reach=50, limit=5)
    assert len(top_songs) == 2
    assert top_songs[0]["audio_title"] == "I met her again!"
    assert top_songs[0]["likes"] == 95


def test_recent_video_ids_last_20_reels_window(tmp_path: Path) -> None:
    db = Database(tmp_path / "video_hist.db")
    reel_ids: list[int] = []
    for i in range(1, 26):
        rid = db.create_reel(
            _sample_candidate(f"Quote {i}", ""),
            _sample_audio(),
            critic_score=8.5,
            status="PUBLISHED",
        )
        db.record_reel_visual_clips(rid, [f"pixabay:{i}"])
        reel_ids.append(rid)

    # Mark reel #23 as FAILED -> should be excluded from the last 20 non-failed window
    db.update_reel(reel_ids[22], status="FAILED", error_message="render failed")

    recent = db.get_recent_video_ids(last_n_reels=20)
    # Non-failed reels are 1..22, 24, 25 (24 total). Last 20 non-failed are 5..22, 24, 25.
    assert "pixabay:23" not in recent
    assert "pixabay:25" in recent
    assert "pixabay:24" in recent
    assert "pixabay:5" in recent
    # Older reels (1..4) naturally recycle once outside the 20-Reel window
    assert "pixabay:1" not in recent
    assert "pixabay:4" not in recent
    assert len(recent) == 20


def test_edit_pattern_history_roundtrip(tmp_path: Path) -> None:
    db = Database(tmp_path / "machines.db")
    pid = db.record_edit_pattern(
        category_name="Cars",
        subject_name="Bugatti Chiron",
        base_engine="viral_vfx",
        base_style="soft_cinema_slowmo",
        timeline_pattern="slow_burn",
        hero_skill="light-simulation-halation-leaks",
        polish_skill="music-remix-natural-ending",
        skills=["light-simulation-halation-leaks", "music-remix-natural-ending", "final-polish-qc-pass"],
        ig_media_id="17999999999",
        video_path="out/bugatti.mp4",
    )
    assert pid >= 1
    rows = db.get_recent_edit_patterns(limit=10)
    assert len(rows) == 1
    assert rows[0]["timeline_pattern"] == "slow_burn"
    assert rows[0]["skills"] == ["light-simulation-halation-leaks", "music-remix-natural-ending", "final-polish-qc-pass"]
    sigs = db.get_recent_pattern_signatures(limit=10)
    assert "soft_cinema_slowmo|slow_burn|light-simulation-halation-leaks|music-remix-natural-ending" in sigs



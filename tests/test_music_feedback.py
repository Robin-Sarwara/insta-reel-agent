"""Unit tests for RealSarcastic BG music feedback trainer, mood vs global blocks, and 1-reel anti-repeat."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from insta_agent.audio import _collect_ig_candidates
from insta_agent.config import Settings
from insta_agent.db import Database
from insta_agent.models import AudioTrack, QuoteCandidate
from insta_agent.music_feedback import format_music_learning_prompt_block, process_music_feedback
from insta_agent.notifier import send_telegram_music_rating_prompt
from insta_agent.realsarcastic_drive import infer_music_mood_for_reel


def _record_dummy_reel(db: Database, *, audio_id: str, title: str, pillar: str = "sarcasm") -> int:
    cand = QuoteCandidate(
        pillar=pillar,  # type: ignore[arg-type]
        hook="Test hook",
        payoff="",
        visual_prompt="test",
        audio_mood="cheeky",
        mood=pillar,
        caption="Test caption",
        hashtags=["realsarcastic"],
    )
    track = AudioTrack(
        audio_id=audio_id,
        source="itunes",
        title=title,
        artist="Artist",
        duration_ms=30000,
    )
    return db.create_reel(candidate=cand, audio=track, critic_score=9.0, status="PUBLISHED")


def test_music_rating_mood_block_vs_global_block_and_override(tmp_path: Path) -> None:
    settings = Settings(gemini_api_key="")
    db = Database(tmp_path / "hi.db")

    fb_sad = db.record_music_selection(
        reel_id=1,
        pillar="sarcasm",
        quote="Paisa sab kuch nahi hota",
        audio_id="a_sad",
        audio_title="Choo Lo",
        audio_artist="The Local Train",
    )
    res_sad = process_music_feedback(
        settings,
        db,
        feedback_id=fb_sad,
        rating="worst",
        review_text="Too sad for a funny sarcasm meme",
        suggested_song="Softly Karan Aujla — groovy cheeky vibe",
        mock=True,
        notify_telegram=False,
    )
    assert res_sad["status"] == "RECORDED"
    assert res_sad["rating"] == "worst"
    assert res_sad["suggested_song"] == "Softly Karan Aujla"
    assert "Too sad" in res_sad["review_text"]
    assert "groovy cheeky vibe" in res_sad["review_text"]
    assert "sarcasm" in res_sad["distilled_rule"].lower()

    # Blocked on sarcasm, NOT blocked on emotional!
    blocked_sarcasm = {b["audio_title"] for b in db.get_blocked_music_entries(pillar="sarcasm")}
    blocked_emotional = {b["audio_title"] for b in db.get_blocked_music_entries(pillar="emotional")}
    assert "Choo Lo" in blocked_sarcasm
    assert "Choo Lo" not in blocked_emotional

    # Global block bans a song on EVERY mood
    fb_global = db.record_music_selection(
        reel_id=2,
        pillar="sarcasm",
        quote="Random joke",
        audio_id="a_ban",
        audio_title="Overplayed Track",
        audio_artist="DJ X",
    )
    res_global = process_music_feedback(
        settings,
        db,
        feedback_id=fb_global,
        rating="block_all",
        mock=True,
        notify_telegram=False,
    )
    assert res_global["status"] == "RECORDED"
    assert "Overplayed Track" in {b["audio_title"] for b in db.get_blocked_music_entries(pillar="sarcasm")}
    assert "Overplayed Track" in {b["audio_title"] for b in db.get_blocked_music_entries(pillar="emotional")}
    assert "Overplayed Track" in {b["audio_title"] for b in db.get_blocked_music_entries(pillar="nostalgia")}

    # Newer positive rating on same mood supersedes older 'worst'
    fb_sad_2 = db.record_music_selection(
        reel_id=3,
        pillar="sarcasm",
        quote="Late night tired joke",
        audio_id="a_sad",
        audio_title="Choo Lo",
        audio_artist="The Local Train",
    )
    process_music_feedback(
        settings,
        db,
        feedback_id=fb_sad_2,
        rating="good",
        mock=True,
        notify_telegram=False,
    )
    assert "Choo Lo" not in {b["audio_title"] for b in db.get_blocked_music_entries(pillar="sarcasm")}

    # Prompt block surfaces global block, suggested song, and distilled lessons
    ctx = db.get_music_learning_context(pillar="sarcasm")
    block = format_music_learning_prompt_block(ctx)
    assert "GLOBALLY BLOCKED SONGS" in block
    assert "Overplayed Track" in block
    assert "Softly Karan Aujla" in block
    assert "LEARNED MUSIC TASTE RULES" in block

    # song_taste_feedback also got synced with user_suggested song
    profile = db.get_song_taste_profile(pillar="sarcasm")
    assert any("Softly Karan Aujla" in s for s in profile["liked"])


def test_collect_ig_candidates_previous_reel_only_repeat_and_blocks(tmp_path: Path) -> None:
    db = Database(tmp_path / "hi.db")
    settings = Settings(
        gemini_api_key="",
        enable_native_ig_audio=False,
        enable_catalog_music=True,
    )

    # Catalog tracks pool
    t_a = AudioTrack(audio_id="itunes_a", source="itunes", title="Softly", artist="Karan Aujla", duration_ms=30000, download_url="https://example.com/a.m4a")
    t_b = AudioTrack(audio_id="itunes_b", source="itunes", title="With You", artist="AP Dhillon", duration_ms=30000, download_url="https://example.com/b.m4a")
    t_c = AudioTrack(audio_id="itunes_c", source="itunes", title="Choo Lo", artist="The Local Train", duration_ms=30000, download_url="https://example.com/c.m4a")
    t_d = AudioTrack(audio_id="itunes_d", source="itunes", title="Banned Song", artist="Spam", duration_ms=30000, download_url="https://example.com/d.m4a")
    t_e = AudioTrack(audio_id="itunes_e", source="itunes", title="Matargashti", artist="Mohit Chauhan", duration_ms=30000, download_url="https://example.com/e.m4a")
    t_f = AudioTrack(audio_id="itunes_f", source="itunes", title="Ilahi", artist="Mohit Chauhan", duration_ms=30000, download_url="https://example.com/f.m4a")

    # Rate C as worst on sarcasm (mood-only) and D as block_all (global)
    fb_c = db.record_music_selection(pillar="sarcasm", audio_id="itunes_c", audio_title="Choo Lo", audio_artist="The Local Train")
    db.save_music_rating(fb_c, rating="worst")
    fb_d = db.record_music_selection(pillar="sarcasm", audio_id="itunes_d", audio_title="Banned Song", audio_artist="Spam")
    db.save_music_rating(fb_d, rating="block_all")

    # Reel 1 used A; Reel 2 used B -> with recent_repeat_window=1, ONLY B is blocked! A is reusable again!
    _record_dummy_reel(db, audio_id="itunes_a", title="Softly", pillar="sarcasm")
    _record_dummy_reel(db, audio_id="itunes_b", title="With You", pillar="sarcasm")

    def _fake_itunes(q: str, country: str = "IN", limit: int = 3):
        return [t_a, t_b, t_c, t_d, t_e, t_f]

    with (
        patch("insta_agent.audio.search_itunes_audio", side_effect=_fake_itunes),
        patch("insta_agent.audio.search_deezer_audio", return_value=[]),
    ):
        sarcasm_tracks = _collect_ig_candidates(
            settings,
            db,
            "sarcasm",
            quote_text="funny joke",
            language="hi",
            mood_hint="cheeky",
            music_search_query="Softly Karan Aujla",
            recent_repeat_window=1,
            min_queries=6,
            min_downloadable=3,
        )
        sarcasm_ids = {t.audio_id for t in sarcasm_tracks}
        assert "itunes_a" in sarcasm_ids  # Reusable from 2 reels ago!
        assert "itunes_b" not in sarcasm_ids  # Immediately previous reel -> blocked!
        assert "itunes_c" not in sarcasm_ids  # Worst on sarcasm -> blocked!
        assert "itunes_d" not in sarcasm_ids  # block_all -> blocked!

        emotional_tracks = _collect_ig_candidates(
            settings,
            db,
            "emotional",
            quote_text="deep late night",
            language="hi",
            mood_hint="soulful",
            music_search_query="Choo Lo",
            recent_repeat_window=1,
            min_queries=6,
            min_downloadable=3,
        )
        emotional_ids = {t.audio_id for t in emotional_tracks}
        assert "itunes_c" in emotional_ids  # Allowed on emotional (only blocked on sarcasm)!
        assert "itunes_d" not in emotional_ids  # Globally blocked on emotional too!


def test_infer_music_mood_fallback_avoids_immediate_previous_song(tmp_path: Path) -> None:
    db = Database(tmp_path / "hi.db")
    settings = Settings(gemini_api_key="")
    _record_dummy_reel(db, audio_id="prev_1", title="Softly Karan Aujla", pillar="sarcasm")
    pillar, _hint, query = infer_music_mood_for_reel(
        settings,
        quote="Sardi mein nahana khatron ke khiladi hai",
        caption="Winter humor",
        db=db,
        mock=True,
    )
    assert pillar == "sarcasm"
    assert "softly" not in query.lower()


def test_send_telegram_music_rating_prompt_keyboard_has_both_block_options() -> None:
    settings = Settings(telegram_bot_token="fake_token", telegram_chat_id="12345")
    captured: dict = {}

    class _FakeResp:
        status_code = 200
        text = "{}"

    class _FakeClient:
        def __init__(self, **kw):
            pass
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def post(self, url, json=None):
            captured["json"] = json
            return _FakeResp()

    with patch("insta_agent.notifier.httpx.Client", _FakeClient):
        ok = send_telegram_music_rating_prompt(
            settings,
            account="hi",
            feedback_id=42,
            file_name="reel-2.mp4",
            pillar="sarcasm",
            mood_hint="cheeky groove",
            quote="Paisa sab kuch nahi hota",
            song_title="Badtameez Dil",
            song_artist="Pritam",
        )
    assert ok is True
    rows = captured["json"]["reply_markup"]["inline_keyboard"]
    all_cbs = [btn["callback_data"] for row in rows for btn in row]
    assert "musicrate:hi:42:excellent" in all_cbs
    assert "musicrate:hi:42:good" in all_cbs
    assert "musicrate:hi:42:average" in all_cbs
    assert "musicrate:hi:42:worst" in all_cbs
    assert "musicrate:hi:42:block_all" in all_cbs
    assert "musicrate:hi:42:suggest" in all_cbs
    assert "musicrate:hi:42:review" in all_cbs
    assert all(len(cb.encode("utf-8")) <= 64 for cb in all_cbs)

"""Daily Trend Radar: Meta /ig_audio, Business Discovery outliers, Hashtag top_media & Reddit."""

from __future__ import annotations

import logging
import statistics
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx
from google import genai
from google.genai import types

from insta_agent.config import Settings
from insta_agent.db import Database
from insta_agent.instagram import InstagramClient
from insta_agent.models import TrendBrief

logger = logging.getLogger(__name__)

REDDIT_SUBREDDITS = ("stoicism", "psychology", "UnsentLetters", "getdisciplined")


def _mock_trend_brief() -> TrendBrief:
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    return TrendBrief(
        date=today,
        trending_themes=[
            "Quietly outgrowing people you used to beg for attention",
            "Protecting your peace in silence instead of proving a point",
            "Late-night realization that exhaustion wasn't laziness, it was carrying too much alone",
            "Returning to your own goals after heartbreak without announcing it",
        ],
        winning_hook_patterns=[
            "The hardest pill to swallow is...",
            "You didn't lose them, you just stopped...",
            "Nobody talks about the version of you that...",
            "At some point you stop explaining and just...",
        ],
        recommended_visual_vibes=[
            "Rain-streaked midnight car window with distant amber city lights",
            "Lone silhouette overlooking misty dawn cliffs in deep slate blue",
            "Warm streetlamp reflection on dark wet asphalt at 2 AM",
        ],
        trending_audio_ids=[],
        raw_sources_summary="Mock daily trend brief covering motivational, emotional, and heartbreak pillars.",
    )


def _fetch_reddit_pulse() -> list[dict[str, str]]:
    """Fetch top daily titles from cultural-pulse subreddits (best-effort)."""
    posts: list[dict[str, str]] = []
    headers = {"User-Agent": "insta-quote-reel-agent/0.1 (trend-research)"}
    with httpx.Client(timeout=10.0, headers=headers) as client:
        for sub in REDDIT_SUBREDDITS:
            try:
                resp = client.get(
                    f"https://www.reddit.com/r/{sub}/top.json",
                    params={"t": "day", "limit": 5},
                )
                if resp.status_code != 200:
                    continue
                children = resp.json().get("data", {}).get("children", [])
                for child in children[:3]:
                    title = str(child.get("data", {}).get("title") or "").strip()
                    if title:
                        posts.append({"subreddit": sub, "title": title[:160]})
            except Exception as exc:
                logger.debug("Reddit pulse skipped for r/%s: %s", sub, exc)
    return posts


def _extract_competitor_outliers(
    ig_client: InstagramClient, usernames: list[str]
) -> list[dict[str, Any]]:
    """Detect viral outlier Reels (>= 2.5x page median engagement) from last 72h."""
    outliers: list[dict[str, Any]] = []
    cutoff = datetime.now(timezone.utc) - timedelta(hours=72)
    for username in usernames:
        try:
            bd = ig_client.fetch_competitor_media(username, limit=20)
            media_items = (bd.get("media") or {}).get("data") or []
            engagements = [
                int(m.get("like_count") or 0) + int(m.get("comments_count") or 0) * 3
                for m in media_items
            ]
            if not engagements:
                continue
            median_eng = max(statistics.median(engagements), 1.0)
            for m, eng in zip(media_items, engagements):
                ts_raw = m.get("timestamp")
                if ts_raw:
                    try:
                        ts = datetime.fromisoformat(str(ts_raw).replace("Z", "+00:00"))
                        if ts < cutoff:
                            continue
                    except ValueError:
                        pass
                ratio = eng / median_eng
                if ratio >= 2.5:
                    outliers.append(
                        {
                            "username": username,
                            "outlier_ratio": round(ratio, 2),
                            "caption_snippet": str(m.get("caption") or "")[:220],
                            "likes": int(m.get("like_count") or 0),
                            "comments": int(m.get("comments_count") or 0),
                        }
                    )
        except Exception as exc:
            logger.warning("Competitor discovery skipped for @%s: %s", username, exc)
    outliers.sort(key=lambda x: x["outlier_ratio"], reverse=True)
    return outliers[:10]


def _extract_hashtag_pulse(ig_client: InstagramClient, hashtags: list[str]) -> list[str]:
    snippets: list[str] = []
    for tag in hashtags[:8]:
        try:
            items = ig_client.search_hashtag_top_media(tag, limit=8)
            for item in items[:3]:
                cap = str(item.get("caption") or "").strip()
                if cap:
                    snippets.append(f"#{tag}: {cap[:160]}")
        except Exception as exc:
            logger.warning("Hashtag pulse skipped for #%s: %s", tag, exc)
    return snippets[:15]


def build_daily_trend_brief(
    settings: Settings,
    db: Database,
    *,
    mock: bool = False,
) -> tuple[int, TrendBrief]:
    """Gather Meta + Reddit signals and synthesize a structured TrendBrief saved in DB."""
    if mock or not settings.has_gemini:
        brief = _mock_trend_brief()
        brief_id = db.save_trend_brief(brief)
        return brief_id, brief

    trending_audio_ids: list[str] = []
    audio_summaries: list[str] = []
    outliers: list[dict[str, Any]] = []
    hashtag_snippets: list[str] = []

    if settings.has_meta:
        ig_client = InstagramClient(settings, db=db)
        try:
            for audio_type in ("music", "original_sound"):
                try:
                    tracks = ig_client.fetch_trending_audio(audio_type=audio_type)
                    if tracks:
                        db.upsert_audio_tracks(tracks)
                        for t in tracks[:8]:
                            if t.duration_ms >= 8000:
                                trending_audio_ids.append(t.audio_id)
                                audio_summaries.append(f"{t.title} — {t.artist} ({t.audio_id})")
                except Exception as exc:
                    logger.warning("Audio scout (%s) failed: %s", audio_type, exc)

            if settings.watchlist_usernames:
                outliers = _extract_competitor_outliers(ig_client, settings.watchlist_usernames)
            if settings.hashtag_list:
                hashtag_snippets = _extract_hashtag_pulse(ig_client, settings.hashtag_list)
        finally:
            ig_client.close()

    reddit_posts = _fetch_reddit_pulse()

    raw_summary = (
        f"Audio tracks: {len(audio_summaries)} | "
        f"Competitor outliers: {len(outliers)} | "
        f"Hashtag samples: {len(hashtag_snippets)} | "
        f"Reddit topics: {len(reddit_posts)}"
    )

    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    prompt = f"""
You are the trend strategist for a viral Instagram Quote-Reels page covering three connected emotional pillars:
1. motivational (quiet discipline, self-respect, comeback)
2. emotional (relatable overthinking, deep life truths)
3. heartbreak (letting go, silent healing, outgrowing someone)

Synthesize today's ({today}) raw signals into a concise, actionable TrendBrief.
Extract *structural hook patterns* and *emotional themes* (never copy any competitor caption verbatim).

Trending IG Audio:
{audio_summaries[:12]}

Competitor Outlier Reels (3x+ engagement spikes):
{outliers}

Niche Hashtag Top Media Snippets:
{hashtag_snippets}

Cultural Pulse (Reddit Top Daily Titles):
{reddit_posts}

Return valid JSON matching the TrendBrief schema. Keep trending_audio_ids to {trending_audio_ids[:10]}.
"""
    try:
        client = genai.Client(api_key=settings.gemini_api_key)
        response = client.models.generate_content(
            model=settings.gemini_utility_model,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=TrendBrief,
                temperature=0.6,
            ),
        )
        brief = TrendBrief.model_validate_json(response.text)
        if not brief.trending_audio_ids and trending_audio_ids:
            brief.trending_audio_ids = trending_audio_ids[:10]
        if not brief.raw_sources_summary:
            brief.raw_sources_summary = raw_summary
    except Exception as exc:
        logger.warning("Gemini trend synthesis failed, falling back to heuristic brief: %s", exc)
        brief = _mock_trend_brief()
        brief.trending_audio_ids = trending_audio_ids[:10]
        brief.raw_sources_summary = f"{raw_summary} (fallback due to synthesis error: {exc})"

    brief_id = db.save_trend_brief(brief)
    return brief_id, brief

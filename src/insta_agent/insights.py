"""Weekly Insights optimization loop: fetches v22+ Reel metrics and tunes pillar weights."""

from __future__ import annotations

import logging
from collections import defaultdict

from insta_agent.config import Settings
from insta_agent.db import ALL_PILLARS, Database
from insta_agent.instagram import InstagramClient
from insta_agent.models import Pillar

logger = logging.getLogger(__name__)


def run_insights_sync(
    settings: Settings,
    db: Database,
    *,
    days: int = 14,
    min_reach: int = 50,
) -> dict[str, object]:
    """Fetch Insights for recent published Reels and rebalance pillar weights with 0.10 floor."""
    published = db.get_published_reels_since(days=days)
    if not published:
        return {
            "processed": 0,
            "weights": db.get_pillar_weights(),
            "winners": [],
            "top_songs": [],
        }

    ig_client = InstagramClient(settings, db=db)
    pillar_scores: dict[Pillar, list[float]] = defaultdict(list)
    processed = 0

    try:
        for reel in published:
            media_id = reel.get("ig_media_id")
            if not media_id:
                continue
            try:
                metrics = ig_client.get_media_insights(str(media_id))
                db.save_reel_insights(int(reel["id"]), metrics)
                processed += 1
                if metrics.reach >= min_reach:
                    pillar = str(reel["pillar"])
                    if pillar in ALL_PILLARS:
                        perf_signal = max(metrics.engagement_score, metrics.views / 1000.0)
                        pillar_scores[pillar].append(perf_signal)  # type: ignore[index]
            except Exception as exc:
                logger.warning("Insights fetch failed for media %s: %s", media_id, exc)
    finally:
        ig_client.close()

    current_weights = db.get_pillar_weights()
    if any(pillar_scores.values()):
        avg_scores: dict[Pillar, float] = {
            p: (sum(pillar_scores[p]) / len(pillar_scores[p]) if pillar_scores[p] else current_weights[p])
            for p in ALL_PILLARS
        }
        updated_weights = db.update_pillar_weights(avg_scores, min_floor=0.10)
    else:
        updated_weights = current_weights

    winners = db.get_top_winning_quotes(min_reach=min_reach, limit=5)
    top_songs = db.get_top_performing_songs(min_reach=min_reach, limit=5)
    return {
        "processed": processed,
        "weights": updated_weights,
        "winners": winners,
        "top_songs": top_songs,
    }

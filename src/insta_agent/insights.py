"""Weekly Insights optimization loop: fetches v22+ Reel metrics and tunes pillar weights."""

from __future__ import annotations

import logging
from collections import defaultdict

from insta_agent.config import Settings
from insta_agent.db import ALL_PILLARS, Database
from insta_agent.instagram import InstagramClient
from insta_agent.models import Pillar

logger = logging.getLogger(__name__)


def run_insights_sync(settings: Settings, db: Database, *, days: int = 14) -> dict[str, object]:
    """Fetch Insights for recent published Reels and rebalance pillar weights with 0.20 floor."""
    published = db.get_published_reels_since(days=days)
    if not published:
        return {"processed": 0, "weights": db.get_pillar_weights(), "winners": []}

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
                if metrics.reach >= 500:
                    pillar = str(reel["pillar"])
                    if pillar in ALL_PILLARS:
                        pillar_scores[pillar].append(metrics.engagement_score)  # type: ignore[index]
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

    winners = db.get_top_winning_quotes(min_reach=500, limit=5)
    return {
        "processed": processed,
        "weights": updated_weights,
        "winners": winners,
    }

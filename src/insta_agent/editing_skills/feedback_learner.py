"""Self-improving edit feedback learner: turns human Telegram ratings & written reviews into durable taste rules."""

from __future__ import annotations

import logging
from typing import Any

from google import genai
from google.genai import types
from pydantic import BaseModel, Field

from insta_agent.config import Settings
from insta_agent.db import Database
from insta_agent.notifier import send_telegram_message

logger = logging.getLogger(__name__)

VALID_RATINGS: tuple[str, ...] = ("excellent", "good", "average", "worst")
RATING_SCORE_MAP: dict[str, float] = {
    "excellent": 1.85,
    "good": 1.35,
    "average": 0.55,
    "worst": 0.05,
}
RATING_LABELS: dict[str, str] = {
    "excellent": "🌟 EXCELLENT (Promoted to Champion Recipe)",
    "good": "👍 GOOD (Boosted in Vector Index)",
    "average": "😐 AVERAGE (20-Reel Rare Cooldown)",
    "worst": "👎 WORST (PERMANENTLY BLOCKED)",
}


class _DistilledRuleSchema(BaseModel):
    distilled_rule: str = Field(
        description="One concise, actionable DO/DO-NOT editing rule (max 180 chars) derived from the user's feedback."
    )


def _fallback_distilled_rule(
    *,
    pattern_row: dict[str, Any],
    rating: str,
    review_text: str,
) -> str:
    cat = str(pattern_row.get("category_name") or "vehicles")
    subj = str(pattern_row.get("subject_name") or cat)
    bs = str(pattern_row.get("base_style") or "")
    tp = str(pattern_row.get("timeline_pattern") or "")
    hs = str(pattern_row.get("hero_skill") or "")
    ps = str(pattern_row.get("polish_skill") or "")
    combo = f"{bs} + {hs}" + (f" + {ps}" if ps else "")
    rev = (review_text or "").strip()

    if rev:
        prefix = "AVOID" if rating == "worst" else ("PREFER" if rating in {"good", "excellent"} else "NOTE")
        return f"{prefix} on {cat} ({combo}): {rev}"[:195]
    if rating == "worst":
        return f"AVOID combining {combo} ({tp}) on {cat} (e.g. {subj}) — rated WORST by owner."[:195]
    if rating == "average":
        return f"USE RARELY: {combo} ({tp}) on {cat} — rated AVERAGE by owner."[:195]
    if rating == "excellent":
        return f"PREFER {combo} ({tp}) on {cat} (e.g. {subj}) — rated EXCELLENT by owner."[:195]
    if rating == "good":
        return f"GOOD FIT: {combo} ({tp}) on {cat} — rated GOOD by owner."[:195]
    return f"Feedback recorded for {combo} on {cat}."[:195]


def distill_review_into_rule(
    settings: Settings,
    *,
    pattern_row: dict[str, Any],
    rating: str,
    review_text: str,
    mock: bool = False,
) -> str:
    """Convert raw human rating + written critique into a reusable 1-sentence editing directive."""
    fb = _fallback_distilled_rule(pattern_row=pattern_row, rating=rating, review_text=review_text)
    if mock or not settings.has_gemini or not (review_text or "").strip():
        return fb

    prompt = f"""
You are distilling a human video editor's critique into ONE concrete, reusable editing directive for future Instagram Reels.

Edit metadata:
- Category: {pattern_row.get('category_name') or 'unknown'}
- Subject: {pattern_row.get('subject_name') or 'unknown'}
- Base engine: {pattern_row.get('base_engine') or 'viral_vfx'}
- Base style: {pattern_row.get('base_style') or ''}
- Timeline pattern: {pattern_row.get('timeline_pattern') or ''}
- Hero VFX skill: {pattern_row.get('hero_skill') or ''}
- Polish/Grade skill: {pattern_row.get('polish_skill') or ''}
- Rating: {(rating or 'unrated').upper()}

Owner's written review:
\"\"\"{review_text.strip()[:600]}\"\"\"

Write ONE sharp DO or DO-NOT rule (max 180 chars) naming the exact relevant style/skill/behavior so Gemini obeys it on future edits.
"""
    client = genai.Client(api_key=settings.gemini_api_key)
    for model_name in dict.fromkeys([settings.gemini_utility_model, "gemini-2.5-flash", settings.gemini_text_model]):
        if not model_name:
            continue
        try:
            res = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=_DistilledRuleSchema,
                    temperature=0.1,
                ),
            )
            parsed = _DistilledRuleSchema.model_validate_json(res.text)
            clean = parsed.distilled_rule.strip()
            if clean:
                return clean[:220]
        except Exception as exc:
            logger.warning("Review distillation failed on %s: %s", model_name, exc)
    return fb


def process_edit_feedback(
    settings: Settings,
    db: Database,
    *,
    pattern_id: int,
    rating: str = "",
    review_text: str = "",
    mock: bool = False,
    notify_telegram: bool = True,
) -> dict[str, Any]:
    """Save rating/review, distill a Gemini taste lesson, update learned Vector recipes, and confirm via Telegram."""
    clean_rating = (rating or "").strip().lower()
    if clean_rating and clean_rating not in VALID_RATINGS:
        raise ValueError(f"Invalid rating {rating!r}; expected one of {VALID_RATINGS}.")
    clean_review = (review_text or "").strip()

    existing = db.get_edit_pattern(pattern_id)
    if existing is None:
        return {"status": "NOT_FOUND", "pattern_id": pattern_id}

    updated = db.save_edit_rating(pattern_id, rating=clean_rating, review_text=clean_review)
    assert updated is not None
    eff_rating = clean_rating or str(updated.get("user_rating") or "").strip().lower()
    eff_review = clean_review or str(updated.get("user_review") or "").strip()

    rule = distill_review_into_rule(
        settings,
        pattern_row=updated,
        rating=eff_rating,
        review_text=eff_review,
        mock=mock,
    )
    lesson_id = db.add_edit_taste_lesson(
        pattern_id=pattern_id,
        rating=eff_rating,
        category_name=str(updated.get("category_name") or ""),
        base_style=str(updated.get("base_style") or ""),
        hero_skill=str(updated.get("hero_skill") or ""),
        polish_skill=str(updated.get("polish_skill") or ""),
        timeline_pattern=str(updated.get("timeline_pattern") or ""),
        raw_review=clean_review,
        distilled_rule=rule,
    )

    cat_low = str(updated.get("category_name") or "").strip().lower()
    subj_type = "bike" if "bike" in cat_low else ("car" if "car" in cat_low else "general")
    media_mode = "videos" if str(updated.get("base_engine") or "") == "video_crazy_edit" else "photos"
    bs = str(updated.get("base_style") or "viral_mashup")
    hs = str(updated.get("hero_skill") or "")
    ps = str(updated.get("polish_skill") or "")
    subj_label = str(updated.get("subject_name") or updated.get("category_name") or "Vehicle")
    perf_score = RATING_SCORE_MAP.get(eff_rating, 1.0)
    desc = (
        f"{subj_label} {updated.get('category_name') or ''} {bs} {hs} {ps} "
        f"{updated.get('timeline_pattern') or ''} | rating={eff_rating or 'reviewed'} | {rule}"
    )
    db.upsert_learned_edit_recipe(
        recipe_id=f"learned_{pattern_id}",
        title=f"User-Rated: {subj_label} ({bs})",
        description=desc,
        media_mode=media_mode,
        subject_types=(subj_type,),
        energy_level="luxury_smooth" if "slowmo" in bs else "hype_aggressive",
        base_engine=str(updated.get("base_engine") or "viral_vfx"),
        base_style=bs,
        grade_mode="warm_gold" if "slowmo" in bs else "dark_cinema",
        flutter_intensity="low" if "slowmo" in bs else "medium",
        preferred_hero_skills=([hs] if hs else ()),
        preferred_polish_skills=([ps] if ps else ()),
        performance_score=perf_score,
    )

    if notify_telegram and settings.has_telegram and not mock:
        r_badge = RATING_LABELS.get(eff_rating, "✍️ Review Saved")
        msg = (
            f"🧠 Edit #{pattern_id} Feedback Learned!\n"
            f"• Status: {r_badge}\n"
            f"• Combo: `{updated.get('pattern_signature')}`\n"
            f"• Rule learned: {rule}"
        )
        send_telegram_message(settings, msg)

    return {
        "status": "RECORDED",
        "pattern_id": pattern_id,
        "lesson_id": lesson_id,
        "rating": eff_rating,
        "review": eff_review,
        "distilled_rule": rule,
        "pattern_signature": str(updated.get("pattern_signature") or ""),
        "performance_score": perf_score,
        "blocked": eff_rating == "worst",
    }

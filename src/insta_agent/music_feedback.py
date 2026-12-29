"""Self-improving BG music feedback learner for RealSarcastic (`hindiquotes`) Reels.

Supports 5 human ratings + written critique + ideal-song suggestion:
- `excellent` / `good`: boosts song & similar vibes for future Reels.
- `average`: marks song as rare / soft-avoided unless few alternatives fit.
- `worst`: hard-blocks the song ONLY for that Reel's mood/pillar (e.g., blocked on `sarcasm`, still allowed on `emotional`).
- `block_all`: hard-blocks the song globally across ALL RealSarcastic Reels.
- `suggested_song`: teaches Gemini golden "Quote -> Ideal Song" correction pairs.
"""

from __future__ import annotations

import logging
import re
from typing import Any

from google import genai
from google.genai import types
from pydantic import BaseModel, Field

from insta_agent.config import Settings
from insta_agent.db import Database
from insta_agent.models import Pillar
from insta_agent.notifier import send_telegram_message

logger = logging.getLogger(__name__)

VALID_MUSIC_RATINGS: tuple[str, ...] = ("excellent", "good", "average", "worst", "block_all")

_RATING_LABELS = {
    "excellent": "🌟 Excellent",
    "good": "👍 Good",
    "average": "😐 Average (Rare)",
    "worst": "👎 Worst (Blocked for Mood)",
    "block_all": "🚫 Blocked (All Reels)",
}


class _DistilledMusicRule(BaseModel):
    rule: str = Field(
        description="One concise, actionable music selection rule (<= 220 chars) for future Indian Reels."
    )


def _split_suggested_song_and_note(raw: str) -> tuple[str, str]:
    """Extract clean song title/artist when user writes e.g. 'Softly Karan Aujla — upbeat vibe'."""
    text = (raw or "").strip()
    if not text:
        return "", ""
    parts = re.split(r"\s+(?:—|–|-|\||because)\s+|\n+", text, maxsplit=1, flags=re.IGNORECASE)
    song = parts[0].strip().strip('"').strip("'")
    note = parts[1].strip() if len(parts) > 1 else ""
    if len(song) > 90:
        return "", text
    return song, note


def _slugify_song(song: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", (song or "").strip().lower()).strip("_")[:48] or "song"


def distill_music_taste_rule(
    settings: Settings,
    *,
    row: dict[str, Any],
    rating: str = "",
    review_text: str = "",
    suggested_song: str = "",
    mock: bool = False,
) -> str:
    """Distill one short, reusable music-selection rule from user feedback via Gemini (or offline fallback)."""
    pillar = str(row.get("pillar") or "relatable").strip()
    chosen_title = str(row.get("audio_title") or "Unknown").strip()
    chosen_artist = str(row.get("audio_artist") or "").strip()
    chosen = f"{chosen_title} — {chosen_artist}".strip(" —") if chosen_artist else chosen_title
    quote_excerpt = str(row.get("quote") or row.get("caption") or "").replace("\n", " ").strip()[:160]
    clean_rating = (rating or str(row.get("user_rating") or "")).strip().lower()
    clean_review = (review_text or "").strip()
    clean_song = (suggested_song or "").strip()

    def _fallback_rule() -> str:
        if clean_song and clean_rating == "block_all":
            return f"Never use '{chosen_title}' on any Reel; for '{pillar}' quotes like this prefer '{clean_song}'."
        if clean_song and clean_rating == "worst":
            return f"Avoid '{chosen_title}' on '{pillar}' Reels; prefer '{clean_song}' instead."
        if clean_song:
            return f"For '{pillar}' Reels with this vibe, prefer songs like '{clean_song}'" + (
                f" (note: {clean_review[:90]})." if clean_review else "."
            )
        if clean_rating == "block_all":
            return f"Permanently avoid '{chosen_title}' across ALL RealSarcastic Reels." + (
                f" Reason: {clean_review[:110]}" if clean_review else ""
            )
        if clean_rating == "worst":
            return f"Never use '{chosen_title}' on '{pillar}' Reels (wrong vibe for this mood)." + (
                f" Note: {clean_review[:110]}" if clean_review else ""
            )
        if clean_rating == "average":
            return f"Use '{chosen_title}' sparingly on '{pillar}' Reels." + (
                f" Note: {clean_review[:110]}" if clean_review else ""
            )
        if clean_rating == "excellent":
            return f"Strong match: '{chosen_title}' fits '{pillar}' Reels well" + (
                f" ({clean_review[:110]})." if clean_review else "."
            )
        if clean_review:
            return f"For '{pillar}' Reels: {clean_review[:180]}"
        return f"Prefer mood-accurate songs for '{pillar}' Reels."

    if mock or not settings.has_gemini:
        return _fallback_rule()[:220]

    scope_note = (
        "GLOBAL BLOCK — user banned this song across ALL Reels/moods."
        if clean_rating == "block_all"
        else "MOOD-SPECIFIC BLOCK — avoid this song ONLY for this Reel's mood/pillar."
        if clean_rating == "worst"
        else "Use rarely / soft penalty."
        if clean_rating == "average"
        else "Strong positive match."
        if clean_rating in {"excellent", "good"}
        else "General feedback."
    )
    prompt = f"""
You train an autonomous Indian Instagram Reels BG music selector (RealSarcastic).
Distill ONE concise, reusable rule (<= 220 characters) from the owner's feedback.

Reel mood/pillar: {pillar}
Quote excerpt: "{quote_excerpt}"
AI chosen song: {chosen}
Owner rating: {clean_rating or "(none)"} ({scope_note})
Owner suggested better song: {clean_song or "(none)"}
Owner written review: {clean_review or "(none)"}

Guidelines:
- Make the rule general enough to guide future similar Reels (mention vibe/energy/genre/language AND specific song name if helpful).
- If rating is 'worst', clarify it applies to '{pillar}' Reels (not all moods).
- If rating is 'block_all', state clearly to never use that song on any Reel.
- Return ONLY JSON matching the schema.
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
                    response_schema=_DistilledMusicRule,
                    temperature=0.2,
                ),
            )
            parsed = _DistilledMusicRule.model_validate_json(res.text)
            rule = re.sub(r"\s+", " ", parsed.rule).strip()
            if rule:
                return rule[:220]
        except Exception as exc:
            logger.warning("Music taste rule distillation failed on %s: %s", model_name, exc)
    return _fallback_rule()[:220]


def process_music_feedback(
    settings: Settings,
    db: Database,
    *,
    feedback_id: int,
    rating: str = "",
    review_text: str = "",
    suggested_song: str = "",
    mock: bool = False,
    notify_telegram: bool = True,
) -> dict[str, Any]:
    """Save music rating/review/suggested song, sync song_taste_feedback, distill rule, and notify."""
    existing = db.get_music_feedback(feedback_id)
    if existing is None:
        return {"status": "NOT_FOUND", "feedback_id": feedback_id}

    clean_rating = (rating or "").strip().lower()
    if clean_rating and clean_rating not in VALID_MUSIC_RATINGS:
        return {"status": "INVALID_RATING", "feedback_id": feedback_id, "rating": clean_rating}

    clean_song, song_extra_note = _split_suggested_song_and_note(suggested_song)
    merged_review = (review_text or "").strip()
    if song_extra_note and song_extra_note not in merged_review:
        merged_review = f"{merged_review} | {song_extra_note}".strip(" |") if merged_review else song_extra_note

    updated = db.save_music_rating(
        feedback_id,
        rating=clean_rating,
        review_text=merged_review,
        suggested_song=clean_song,
    )
    if updated is None:
        return {"status": "NOT_FOUND", "feedback_id": feedback_id}

    pillar_raw = str(updated.get("pillar") or "sarcasm").strip().lower()
    pillar: Pillar = pillar_raw  # type: ignore[assignment]
    audio_id = str(updated.get("audio_id") or "").strip() or f"fb:{feedback_id}"
    audio_title = str(updated.get("audio_title") or "").strip()
    audio_artist = str(updated.get("audio_artist") or "").strip()
    search_query = str(updated.get("search_query") or "").strip()

    # Sync structured preference signals into existing song_taste_feedback table
    if clean_rating in {"excellent", "good"} and audio_title:
        db.record_song_taste_feedback(
            pillar,
            audio_id,
            audio_title,
            audio_artist,
            search_query,
            liked=True,
        )
    elif clean_rating in {"worst", "block_all"} and audio_title:
        db.record_song_taste_feedback(
            pillar,
            audio_id,
            audio_title,
            audio_artist,
            search_query,
            liked=False,
        )

    if clean_song:
        db.record_song_taste_feedback(
            pillar,
            f"user_suggested:{_slugify_song(clean_song)}",
            clean_song,
            "",
            clean_song,
            liked=True,
        )

    distilled_rule = ""
    effective_rating = clean_rating or str(updated.get("user_rating") or "").strip().lower()
    should_distill = bool(merged_review or clean_song or clean_rating in {"excellent", "worst", "block_all"})
    if should_distill:
        distilled_rule = distill_music_taste_rule(
            settings,
            row=updated,
            rating=effective_rating,
            review_text=merged_review,
            suggested_song=clean_song,
            mock=mock,
        )
        db.add_music_taste_lesson(
            feedback_id=feedback_id,
            rating=effective_rating,
            pillar=pillar,
            quote_excerpt=str(updated.get("quote") or updated.get("caption") or "")[:180],
            chosen_song=audio_title,
            suggested_song=clean_song,
            raw_review=merged_review,
            distilled_rule=distilled_rule,
        )

    if notify_telegram and settings.has_telegram and not mock:
        badge = _RATING_LABELS.get(clean_rating, "📝 Feedback Saved")
        lines = [f"🧠 Music Feedback Saved (#{feedback_id}) — {badge}"]
        if audio_title:
            lines.append(f"• Song: {audio_title}" + (f" ({pillar})" if clean_rating == "worst" else ""))
        if clean_song:
            lines.append(f"• Learned Better Song: {clean_song}")
        if distilled_rule:
            lines.append(f"• Rule: {distilled_rule}")
        send_telegram_message(settings, "\n".join(lines))

    return {
        "status": "RECORDED",
        "feedback_id": feedback_id,
        "rating": effective_rating,
        "pillar": pillar,
        "audio_title": audio_title,
        "suggested_song": clean_song,
        "review_text": merged_review,
        "distilled_rule": distilled_rule,
    }


def format_music_learning_prompt_block(ctx: dict[str, Any] | None) -> str:
    """Render learned music rules, corrections, blocks, and previous-reel guard into a compact prompt section."""
    if not ctx:
        return ""
    parts: list[str] = []

    last_song = str(ctx.get("last_reel_song") or "").strip()
    if last_song:
        parts.append(
            f"PREVIOUS REEL SONG (pick a DIFFERENT song than this one — reusing older songs from earlier Reels is totally fine!):\n- {last_song}"
        )

    blocked_all = list(ctx.get("blocked_all") or [])
    if blocked_all:
        parts.append(
            "GLOBALLY BLOCKED SONGS (NEVER pick these on ANY Reel):\n"
            + "\n".join(f"- {s}" for s in blocked_all[:12])
        )

    blocked_mood = list(ctx.get("blocked_for_mood") or [])
    if blocked_mood:
        parts.append(
            "BLOCKED FOR SPECIFIC MOODS (NEVER use these songs on the listed mood/pillar; allowed on other moods):\n"
            + "\n".join(f"- {s}" for s in blocked_mood[:12])
        )

    corrections = list(ctx.get("correction_examples") or [])
    if corrections:
        corr_lines: list[str] = []
        for ex in corrections[:6]:
            q = str(ex.get("quote") or "").replace("\n", " ").strip()[:80]
            wrong = str(ex.get("audio_title") or "").strip()
            better = str(ex.get("suggested_song") or "").strip()
            rev = str(ex.get("user_review") or "").strip()[:80]
            line = f"- [{ex.get('pillar')}] \"{q}\" -> avoided '{wrong}'"
            if better:
                line += f" | OWNER PREFERRED: '{better}'"
            if rev:
                line += f" | note: {rev}"
            corr_lines.append(line)
        parts.append("OWNER CORRECTION EXAMPLES (learn this exact taste!):\n" + "\n".join(corr_lines))

    lessons = list(ctx.get("lessons") or [])
    if lessons:
        parts.append("LEARNED MUSIC TASTE RULES:\n" + "\n".join(f"- {ls}" for ls in lessons[:10]))

    loved = list(ctx.get("loved_songs") or [])
    if loved:
        parts.append(
            "LOVED & USER-SUGGESTED SONGS (reusing great songs on matching vibes is encouraged, just not back-to-back):\n"
            + "\n".join(f"- {s}" for s in loved[:10])
        )

    rare = list(ctx.get("rare_songs") or [])
    if rare:
        parts.append(
            "RATED AVERAGE (use rarely / prefer fresher matches):\n"
            + "\n".join(f"- {s}" for s in rare[:6])
        )

    return ("\n" + "\n\n".join(parts) + "\n") if parts else ""

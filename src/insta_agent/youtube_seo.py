"""YouTube SEO & Related-Video Tag Intelligence Agent.

Researches top-performing related YouTube videos via YouTube Data API v3 (`search.list` +
`videos.list`), combines real high-discovery hashtags/tags with the video's subject &
`youtube_info.md`, and upgrades the Title (adding high-reach topic hashtags + `#shorts`
within YouTube's 100-char limit), Description hashtags, and Backend Tags (`<= 480 chars`).
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any, Sequence

from insta_agent.config import Settings
from insta_agent.youtube import fetch_related_youtube_video_tags, sanitize_youtube_tags

logger = logging.getLogger(__name__)

_GENERIC_STOPWORDS = {
    "the", "and", "for", "with", "from", "into", "that", "this", "story", "stories",
    "real", "biography", "biopic", "reel", "reels", "video", "short", "shorts",
    "v2", "v3", "v4", "part", "new", "best", "top", "official", "full", "hindi",
    "friendship", "dosti", "struggle", "success", "untold", "viral", "trending",
    "viralshorts", "trendingshorts", "youtubeshorts", "ytshorts", "fyp", "explore",
    "status", "whatsappstatus", "whatsapp", "relationshipgoals", "networth",
    "networthcomparison",
}

_BROAD_NICHE_TOKENS = {
    "bgmi", "pubg", "gaming", "esports", "cricket", "ipl", "bollywood", "cinema",
    "startup", "business", "history", "physics", "education", "motivation", "football",
    "boxing", "sports", "tech", "ai", "cars", "bikes", "supercars", "podcast",
    "biggboss", "sikh", "india", "army",
}


def _strip_date_and_version(folder_name: str) -> str:
    txt = (folder_name or "").strip()
    txt = re.sub(r"^\d{4}-\d{2}-\d{2}[_\-\s]*", "", txt)
    txt = re.sub(r"\(\d{4}-\d{2}-\d{2}\)", "", txt)
    txt = re.sub(r"(?i)[_\-\s]+v\d+$", "", txt)
    txt = re.sub(r"(?i)\b(?:biopic|biography|reel|short|video)\b", " ", txt)
    txt = re.sub(r"[_\-/]+", " ", txt)
    return re.sub(r"\s+", " ", txt).strip()


def _extract_subject_tokens(folder_name: str, title: str, tags: Sequence[str], description: str = "") -> list[str]:
    """Extract clean, high-signal single-word & entity keywords representing the video's subject."""
    out: list[str] = []
    seen: set[str] = set()

    def _add(tok: str) -> None:
        clean = re.sub(r"[^a-z0-9]", "", tok.lower())
        if len(clean) < 2 or clean in _GENERIC_STOPWORDS or clean.isdigit():
            return
        if clean not in seen:
            seen.add(clean)
            out.append(clean)

    # 1) Folder name carries the cleanest subject entity (e.g. `2026-12-26_Jonathan-Scout-Friendship`)
    subject_phrase = _strip_date_and_version(folder_name)
    for w in re.findall(r"[A-Za-z0-9]+", subject_phrase):
        _add(w)

    # 2) Short high-signal topic tags from existing metadata (e.g. `bgmi`, `scoutop`, `gaming`, `cricket`)
    for raw_t in tags:
        words = re.findall(r"[A-Za-z0-9]+", str(raw_t or "").lower())
        if len(words) == 1:
            _add(words[0])
        else:
            for w in words:
                if w in _BROAD_NICHE_TOKENS:
                    _add(w)
                elif any(w == e or e in w for e in list(out)[:4]):
                    _add(w)

    # 3) Check description & title for broad niche terms (`bgmi`, `gaming`, `cricket`, `biggboss`, etc.)
    blob = f"{title} {description}".lower()
    for niche in _BROAD_NICHE_TOKENS:
        if re.search(rf"\b{re.escape(niche)}\b", blob):
            _add(niche)

    return out


def build_seo_search_query(
    folder_name: str,
    title: str,
    tags: Sequence[str],
    description: str = "",
) -> str:
    """Build a focused 3-5 word YouTube search query to find top-performing related videos."""
    subject = _strip_date_and_version(folder_name)
    niche_hits: list[str] = []
    blob = f"{subject} {title} {' '.join(tags)} {description}".lower()
    for niche in ("bgmi", "pubg", "gaming", "cricket", "ipl", "biggboss", "physics wallah", "startup", "history", "biography"):
        if niche in blob and niche not in subject.lower():
            niche_hits.append(niche)
        if len(niche_hits) >= 2:
            break

    if subject:
        parts = [subject] + niche_hits[:1]
        return " ".join(parts).strip()[:80]
    # Fallback to top tags or title
    base = " ".join(str(t).strip() for t in tags[:3] if str(t).strip())
    return (base or title or "").strip()[:80]


def _is_relevant_mined_term(term: str, *, subject_tokens: Sequence[str], context_blob: str) -> bool:
    """Allow mined related-video tags ONLY if they match the subject or broad niche (no random creator spam)."""
    low = re.sub(r"^#+", "", (term or "").strip().lower())
    if not low or len(low) < 2 or len(low) > 35:
        return False
    compact = re.sub(r"[^a-z0-9]", "", low)
    if compact in {"viral", "viralshorts", "trendingshorts", "fyp", "explore", "whatsappstatus", "relationshipgoals"}:
        return False
    # Exact match or contains one of our core subject tokens (e.g. `scout`, `scoutop`, `jonathan`, `jonathangaming`)
    for st in subject_tokens:
        if len(st) >= 3 and (st == compact or st in compact or compact in st):
            return True
    # Match broad niche words explicitly relevant to this video's context
    words = re.findall(r"[a-z0-9]+", low)
    if words and any(w in _BROAD_NICHE_TOKENS and w in context_blob for w in words):
        # Reject multi-word tags containing unrelated people's names (e.g. "clutchgod pubg gameplay", "kaashvi bgmi")
        if len(words) == 1:
            return True
        if any(st in compact for st in subject_tokens if len(st) >= 3):
            return True
        if all(
            w in _BROAD_NICHE_TOKENS
            or w in {"india", "indian", "mobile", "shorts", "short", "story", "stories", "highlights", "esports", "pro", "live", "hindi"}
            for w in words
        ):
            return True
    return False


def _ask_gemini_seo_selection(
    settings: Settings,
    *,
    title: str,
    folder_name: str,
    description: str,
    existing_tags: Sequence[str],
    mined_hashtags: Sequence[tuple[str, int]],
    mined_tags: Sequence[tuple[str, int]],
    is_short: bool,
) -> dict[str, Any] | None:
    """Use Gemini to pick the sharpest title hashtags and backend tags from real YouTube data."""
    if not settings.has_gemini:
        return None
    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=settings.gemini_api_key.strip())
        prompt = (
            "You are a YouTube Shorts & Documentary SEO specialist for an Indian/Hindi Real Stories channel.\n"
            "Given this video's metadata AND real hashtags/tags mined from top-viewed related YouTube videos, "
            "pick the highest-discovery, 100% topic-accurate hashtags and tags.\n\n"
            f"Folder/Subject: {folder_name}\n"
            f"Current Title: {title}\n"
            f"Is Short: {is_short}\n"
            f"Description snippet: {description[:500]}\n"
            f"Existing tags: {list(existing_tags)[:20]}\n"
            f"Top related YouTube hashtags (hashtag, frequency): {list(mined_hashtags)[:20]}\n"
            f"Top related YouTube tags (tag, frequency): {list(mined_tags)[:25]}\n\n"
            "RULES:\n"
            "1. `title_hashtags`: Pick 3 to 4 SHORT, punchy, single-word hashtags (without `#`) that directly name the people/subject and core niche (e.g., for Jonathan & Scout -> ['jonathan', 'scout', 'bgmi', 'gaming']). NEVER include unrelated creators or people not in this video!\n"
            "2. `description_hashtags`: Pick 6 to 9 high-reach hashtags (without `#`) combining the exact subject, niche, 'realstories', and 'shorts' (if Short).\n"
            "3. `tags`: Pick 16 to 22 backend YouTube tags in priority order: short head keywords FIRST (person names, niche like 'bgmi', 'gaming', 'cricket'), then high-value 2-3 word search phrases ('jonathan gaming', 'scoutop', 'esports india', etc.). NO unrelated creators or spam.\n"
            "Return strict JSON only: {\"title_hashtags\": [...], \"description_hashtags\": [...], \"tags\": [...]}"
        )
        resp = client.models.generate_content(
            model=settings.gemini_text_model,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.2,
            ),
        )
        raw = (resp.text or "").strip()
        data = json.loads(raw)
        if isinstance(data, dict):
            return data
    except Exception as exc:
        logger.warning("Gemini YouTube SEO refinement skipped: %s", exc)
    return None


def _compose_title_with_hashtags(base_title: str, hashtags: Sequence[str], *, is_short: bool, max_len: int = 100) -> str:
    """Append high-discovery topic hashtags (+ #shorts for Shorts) cleanly inside YouTube's 100-char limit."""
    clean_base = re.sub(r"(?:\s+#[A-Za-z0-9_]+)+\s*$", "", (base_title or "").strip()).strip()
    if not clean_base:
        clean_base = (base_title or "Untitled Video").strip()

    ordered: list[str] = []
    seen: set[str] = set()
    for raw_h in hashtags:
        tok = re.sub(r"[^a-zA-Z0-9_]", "", str(raw_h or "").strip().lstrip("#")).lower()
        if not tok or tok in seen or tok in {"shorts", "short"}:
            continue
        seen.add(tok)
        ordered.append(tok)

    suffix_short = " #shorts" if is_short else ""
    budget = max_len - len(suffix_short)
    if len(clean_base) > budget:
        clean_base = clean_base[:budget].rstrip(" -|—:.,")

    title_out = clean_base
    added = 0
    for tok in ordered:
        candidate = f"{title_out} #{tok}"
        if len(candidate) <= budget and added < 4:
            title_out = candidate
            added += 1
    if is_short and "#shorts" not in title_out.lower() and len(title_out) + len(suffix_short) <= max_len:
        title_out = f"{title_out}{suffix_short}"
    return title_out[:max_len].strip()


def _merge_description_hashtags(description: str, hashtags: Sequence[str], *, is_short: bool) -> str:
    """Ensure the description ends with rich, audience-targeted hashtags without losing original copy."""
    desc = (description or "").strip()
    existing_lower = {h.lower() for h in re.findall(r"#([A-Za-z0-9_]+)", desc)}
    to_add: list[str] = []
    for raw_h in list(hashtags) + (["shorts"] if is_short else []):
        tok = re.sub(r"[^a-zA-Z0-9_]", "", str(raw_h or "").strip().lstrip("#")).lower()
        if tok and tok not in existing_lower and f"#{tok}" not in to_add:
            existing_lower.add(tok)
            to_add.append(f"#{tok}")
    if not to_add:
        return desc[:5000]
    joined = " ".join(to_add[:10])
    combined = f"{desc}\n\n{joined}".strip() if desc else joined
    return combined[:5000]


def optimize_youtube_seo_metadata(
    settings: Settings,
    *,
    title: str,
    description: str,
    tags: Sequence[str],
    folder_name: str = "",
    is_short: bool = True,
    use_youtube_search: bool = True,
    use_gemini: bool = True,
) -> dict[str, Any]:
    """Upgrade YouTube title, description hashtags, and backend tags using real related-video tag mining."""
    query = build_seo_search_query(folder_name, title, tags, description)
    related = (
        fetch_related_youtube_video_tags(settings, query, max_results=10, region_code="IN")
        if (use_youtube_search and settings.has_youtube and query)
        else {"query": query, "sample_count": 0, "top_tags": [], "top_hashtags": [], "top_titles": []}
    )
    mined_tags_raw: list[tuple[str, int]] = list(related.get("top_tags") or [])
    mined_hts_raw: list[tuple[str, int]] = list(related.get("top_hashtags") or [])

    subject_tokens = _extract_subject_tokens(folder_name, title, tags, description)
    context_blob = f"{folder_name} {title} {' '.join(tags)} {description}".lower()

    relevant_mined_hts = [
        (h, c) for h, c in mined_hts_raw if _is_relevant_mined_term(h, subject_tokens=subject_tokens, context_blob=context_blob)
    ]
    relevant_mined_tags = [
        (t, c) for t, c in mined_tags_raw if _is_relevant_mined_term(t, subject_tokens=subject_tokens, context_blob=context_blob)
    ]

    gemini_pick = (
        _ask_gemini_seo_selection(
            settings,
            title=title,
            folder_name=folder_name,
            description=description,
            existing_tags=tags,
            mined_hashtags=relevant_mined_hts or mined_hts_raw[:12],
            mined_tags=relevant_mined_tags or mined_tags_raw[:15],
            is_short=is_short,
        )
        if use_gemini
        else None
    )

    title_ht_candidates: list[str] = []
    if gemini_pick and isinstance(gemini_pick.get("title_hashtags"), list):
        for h in gemini_pick["title_hashtags"]:
            clean_h = re.sub(r"[^a-zA-Z0-9_]", "", str(h or "").strip().lstrip("#")).lower()
            if clean_h and clean_h not in {"shorts", "short"} and _is_relevant_mined_term(
                clean_h, subject_tokens=subject_tokens, context_blob=context_blob
            ):
                title_ht_candidates.append(clean_h)
    for tok in subject_tokens:
        if tok not in title_ht_candidates:
            title_ht_candidates.append(tok)
    for h, _cnt in relevant_mined_hts:
        clean_h = re.sub(r"[^a-zA-Z0-9_]", "", h).lower()
        if clean_h and clean_h not in title_ht_candidates and clean_h not in {"shorts", "short"}:
            title_ht_candidates.append(clean_h)

    final_title = _compose_title_with_hashtags(title, title_ht_candidates, is_short=is_short, max_len=100)
    applied_title_hts = [f"#{h.lower()}" for h in re.findall(r"#([A-Za-z0-9_]+)", final_title)]

    desc_ht_candidates: list[str] = list(title_ht_candidates[:5])
    if gemini_pick and isinstance(gemini_pick.get("description_hashtags"), list):
        for h in gemini_pick["description_hashtags"]:
            clean_h = re.sub(r"[^a-zA-Z0-9_]", "", str(h or "").strip().lstrip("#")).lower()
            if clean_h and clean_h not in desc_ht_candidates:
                desc_ht_candidates.append(clean_h)
    for h, _cnt in relevant_mined_hts[:8]:
        if h not in desc_ht_candidates:
            desc_ht_candidates.append(h)
    for extra in ("realstories", "biography"):
        if extra not in desc_ht_candidates:
            desc_ht_candidates.append(extra)
    final_desc = _merge_description_hashtags(description, desc_ht_candidates[:9], is_short=is_short)

    merged_tags: list[str] = []
    merged_tags.extend(subject_tokens[:6])
    for h, _cnt in relevant_mined_hts[:8]:
        merged_tags.append(h)
    for t, _cnt in relevant_mined_tags[:10]:
        merged_tags.append(t)
    if gemini_pick and isinstance(gemini_pick.get("tags"), list):
        for t in gemini_pick["tags"]:
            t_str = str(t or "").strip()
            if t_str:
                merged_tags.append(t_str)
    merged_tags.extend(list(tags))
    if is_short:
        merged_tags.extend(["shorts", "ytshorts", "youtubeshorts"])

    final_tags = sanitize_youtube_tags(merged_tags, max_total_chars=480)
    return {
        "title": final_title,
        "description": final_desc,
        "tags": final_tags,
        "title_hashtags": applied_title_hts,
        "search_query": query,
        "related_videos_analyzed": int(related.get("sample_count") or 0),
        "mined_tags_count": len(relevant_mined_tags) + len(relevant_mined_hts),
        "used_gemini": gemini_pick is not None,
    }

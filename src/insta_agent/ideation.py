"""Content ideation via Google Search grounding, anti-repetition gates, and Ruthless Critic Gate."""

from __future__ import annotations

import difflib
import logging
import re
from typing import Iterable

from google import genai
from google.genai import types

from insta_agent.config import PILLAR_CONFIG, STYLE_PRESETS, Settings
from insta_agent.db import ALL_PILLARS, Database
from insta_agent.models import (
    AudioTrack,
    CandidateBatch,
    CriticEvaluation,
    CriticScore,
    Language,
    Pillar,
    QuoteCandidate,
    StylePreset,
    TrendBrief,
)

logger = logging.getLogger(__name__)

MAX_HOOK_CHARS = 220
MAX_PAYOFF_CHARS = 60
MAX_HOOK_CHARS_HI = 220
MAX_PAYOFF_CHARS_HI = 140
MIN_CRITIC_SCORE = 8.0
SIMILARITY_THRESHOLD = 0.60

BANNED_CLICHES = (
    "in a world full of",
    "silence is power",
    "remember your worth",
    "never give up on your dreams",
    "everything happens for a reason",
    "protect your energy at all costs",
    "be the reason someone smiles",
    "work hard in silence",
    "subah ka pehla message",
    "last seen check",
    "haste haste hasa deta",
    "logon ka kaam hai",
)

ARCHAIC_URDU_WORDS = (
    "ibaadat",
    "khalal",
    "javedani",
    "ghaliban",
    "visaal",
    "hijr",
    "mukammal",
    "ranjish",
    "taqdeer",
    "muqaddar",
    "daastaan",
    "nigaahein",
    "shaakh",
    "kaafir",
    "aashiyana",
    "shab",
)

DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")

MOCK_CANDIDATES: dict[Pillar, list[QuoteCandidate]] = {
    "motivational": [
        QuoteCandidate(
            pillar="motivational",
            hook="The soul becomes dyed with the color of its thoughts.",
            payoff="— Marcus Aurelius",
            visual_prompt=(
                "Minimalist lone silhouette standing before a tall concrete archway at misty dawn, "
                "deep slate shadows in center negative space, soft amber rim light, zero text"
            ),
            video_search_query="misty mountain dawn",
            music_search_query="cinematic piano",
            audio_mood="cinematic inspiring piano",
            caption="What thought are you choosing to carry into tomorrow?",
            hashtags=["marcusaurelius", "stoicism", "mindset", "deepquotes", "selfrespect"],
            style_preset="dark_minimal",
        ),
        QuoteCandidate(
            pillar="motivational",
            hook="No tree can grow to heaven unless its roots reach down to hell.",
            payoff="— Carl Jung",
            visual_prompt=(
                "Dark misty mountain ridge just before sunrise, vast moody negative space in center, "
                "subtle gold horizon line, atmospheric photography, zero text"
            ),
            video_search_query="mountain mist sunrise",
            music_search_query="ambient",
            audio_mood="deep ambient determination",
            caption="Save this for the days growth feels heavier than staying the same.",
            hashtags=["carljung", "growth", "psychology", "mindset", "quotes"],
            style_preset="midnight_glow",
        ),
    ],
    "emotional": [
        QuoteCandidate(
            pillar="emotional",
            hook="Nothing hurts the human soul more than having to shrink yourself\njust to make people comfortable around you.",
            payoff="",
            visual_prompt=(
                "Raindrops streaming down a dark train window at dusk with distant blurred streetlights, "
                "clean dark center space, melancholic cinematic atmosphere, zero text"
            ),
            video_search_query="rain night window",
            music_search_query="sad piano",
            audio_mood="melancholic lofi piano",
            caption="Have you ever made yourself smaller just to keep peace?",
            hashtags=["emotional", "deepquotes", "selfworth", "relatable", "mindfulness"],
            style_preset="cinematic_film",
        ),
        QuoteCandidate(
            pillar="emotional",
            hook="The saddest thing about betrayal is that it never comes from your enemies.",
            payoff="— Friedrich Nietzsche",
            visual_prompt=(
                "Moody dark ocean waves under faint moonlight fog, deep shadowed middle frame, "
                "film photography grain aesthetic, zero text"
            ),
            video_search_query="dark ocean waves",
            music_search_query="lofi",
            audio_mood="soft nocturnal ambient",
            caption="Send this to someone who finally stopped explaining themselves.",
            hashtags=["nietzsche", "deepthoughts", "emotional", "quotes", "healing"],
            style_preset="dark_minimal",
        ),
    ],
    "heartbreak": [
        QuoteCandidate(
            pillar="heartbreak",
            hook="Ever loved someone so much you would do anything for them?\nYeah, well, make that someone yourself and do whatever the hell you want.",
            payoff="— Harvey Specter",
            visual_prompt=(
                "Lonely yellow streetlamp glowing through thick midnight fog on an empty wet road, "
                "deep dark upper-center negative space, moody 9:16 photo, zero text"
            ),
            video_search_query="lonely road fog night",
            music_search_query="sad piano",
            audio_mood="sad slow strings",
            caption="Read that again twice tonight.",
            hashtags=["heartbreak", "selfrespect", "lettinggo", "quotes", "healing"],
            style_preset="midnight_glow",
        ),
        QuoteCandidate(
            pillar="heartbreak",
            hook="The beauty of being alone is knowing nobody left because they had to—\nyou chose peace over begging to be understood.",
            payoff="",
            visual_prompt=(
                "Quiet dark shoreline just before first blue twilight, calm misty horizon, "
                "clean dark middle space, atmospheric photography, zero text"
            ),
            video_search_query="dark ocean twilight",
            music_search_query="lofi",
            audio_mood="emotional ambient piano",
            caption="Would you choose peaceful solitude or half-hearted company?",
            hashtags=["healing", "heartbreak", "quotes", "movingon", "peace"],
            style_preset="dark_minimal",
        ),
    ],
    "nostalgia": [
        QuoteCandidate(
            pillar="nostalgia",
            hook="We didn't realize we were making memories,\nwe just knew we were having fun.",
            payoff="— A.A. Milne",
            visual_prompt=(
                "Warm golden hour sunset sky over quiet neighborhood silhouettes, "
                "soft nostalgic 35mm film grain, clean dark negative space in center, zero text"
            ),
            video_search_query="golden hour sunset",
            music_search_query="acoustic",
            audio_mood="warm nostalgic ambient",
            caption="Tag the friend from those evenings you wish you could replay once.",
            hashtags=["nostalgia", "childhoodmemories", "growingup", "eveningvibes"],
            style_preset="cinematic_film",
        ),
    ],
    "travel": [
        QuoteCandidate(
            pillar="travel",
            hook="Not all those who wander are lost;\nsome are just returning to themselves far away from noise.",
            payoff="— Inspired by J.R.R. Tolkien",
            visual_prompt=(
                "Winding misty mountain highway overlooking deep valleys at golden hour, "
                "warm-teal cinematic contrast, dark negative space in center, zero text"
            ),
            video_search_query="mountain road sunset",
            music_search_query="acoustic",
            audio_mood="uplifting cinematic wanderlust acoustic piano",
            caption="Which trip changed how you look at life?",
            hashtags=["travel", "wanderlust", "solotravel", "mountains", "roadtrip"],
            style_preset="cinematic_film",
        ),
    ],
    "love": [
        QuoteCandidate(
            pillar="love",
            hook="Yours is the light by which my spirit's born:\nyou are my sun, my moon, and all my stars.",
            payoff="— E.E. Cummings",
            visual_prompt=(
                "Warm golden hour sunset couple silhouette beside calm ocean waves, "
                "dreamy 35mm film grain, dark uncluttered center negative space, zero text"
            ),
            video_search_query="romantic sunset silhouette",
            music_search_query="romantic acoustic",
            audio_mood="soulful romantic guitar",
            caption="Send this to the person who feels like home.",
            hashtags=["love", "lovequotes", "romance", "soulmate", "deepquotes"],
            style_preset="cinematic_film",
        ),
    ],
    "betrayal": [
        QuoteCandidate(
            pillar="betrayal",
            hook="The saddest part of growing up is realizing some people you defended never cared at all.",
            payoff="",
            visual_prompt="Dark rainy city intersection at midnight with cold neon bokeh, dark center space, zero text",
            video_search_query="dark rain night street",
            music_search_query="another love slowed",
            audio_mood="dark betrayal lofi",
            caption="Silent realization hits harder than an argument.",
            hashtags=["betrayal", "fakelove", "realization", "deepquotes"],
            style_preset="dark_minimal",
        ),
    ],
}

MOCK_CANDIDATES_HI: dict[Pillar, list[QuoteCandidate]] = {
    "motivational": [
        QuoteCandidate(
            pillar="motivational",
            hook="Log tab tak tum par yakeen nahi karenge, jab tak tum karke na dikha do,\nisliye bolna kam karo aur kaam zyada.",
            payoff="",
            visual_prompt="Lone silhouette facing misty mountain sunrise, warm amber rim light, dark center negative space, zero text",
            video_search_query="misty mountain dawn",
            music_search_query="punjabi slowed",
            audio_mood="cinematic inspiring piano",
            caption="Kya aap bhi chupchaap khud par kaam kar rahe ho? Save karke rakho.",
            hashtags=["hindiquotes", "motivationhindi", "selfrespect", "hardwork"],
            style_preset="dark_minimal",
        ),
    ],
    "emotional": [
        QuoteCandidate(
            pillar="emotional",
            hook="Sabse zyada thakaan kaam karne se nahi hoti,\nbalki har waqt 'main theek hoon' dikhane se hoti hai.",
            payoff="",
            visual_prompt="Raindrops on dark train window at dusk with distant warm lights, dark center space, zero text",
            video_search_query="rain night window",
            music_search_query="lofi hindi song",
            audio_mood="melancholic lofi piano",
            caption="Apne us dost ko bhejo jo hamesha sabko sambhalta hai par khud thak jaata hai.",
            hashtags=["hindiquotes", "relatable", "dilkibaat", "deepfeelings"],
            style_preset="cinematic_film",
        ),
    ],
    "heartbreak": [
        QuoteCandidate(
            pillar="heartbreak",
            hook="Kuch rishte toot'te nahi hain,\nbas ek insaan koshish karna chhod deta hai aur doosra thak jaata hai.",
            payoff="",
            visual_prompt="Empty wet street under warm night streetlamp after rain, dark center space, zero text",
            video_search_query="rain night street",
            music_search_query="lofi hindi song",
            audio_mood="sad slow vocal",
            caption="Kabhi aisa laga hai ki sirf aap hi rishte ko bacha rahe the?",
            hashtags=["hindiquotes", "heartbreak", "relatablequotes", "movingon"],
            style_preset="cinematic_film",
        ),
    ],
    "nostalgia": [
        QuoteCandidate(
            pillar="nostalgia",
            hook="Purani photos dekh kar samajh aata hai,\nhum sirf bade nahi hue, bahut saari befikar hasi bhi peeche chhod aaye.",
            payoff="",
            visual_prompt="Golden hour sunset silhouette behind trees, warm nostalgic 35mm film aesthetic, dark center space, zero text",
            video_search_query="sunset evening park",
            music_search_query="safarnama",
            audio_mood="warm nostalgic acoustic",
            caption="Bachpan ka kaunsa pal aapko sabse zyada yaad aata hai?",
            hashtags=["bachpan", "yaadein", "nostalgia", "hindiquotes"],
            style_preset="cinematic_film",
        ),
    ],
    "travel": [
        QuoteCandidate(
            pillar="travel",
            hook="Paise toh waapas aa jaayenge,\npar yeh waqt aur doston ke saath ki trips kabhi waapas nahi aayengi.",
            payoff="",
            visual_prompt=(
                "Misty mountain road overlooking green valleys at sunrise, "
                "dark shadowed center negative space, cinematic travel film look, zero text"
            ),
            video_search_query="mountain road sunset",
            music_search_query="ilahi",
            audio_mood="uplifting wanderlust vocal",
            caption="Us dost ko tag ya share karo jiske saath agli trip plan karni hai.",
            hashtags=["travelindia", "safar", "dosti", "pahad", "wanderlust"],
            style_preset="cinematic_film",
        ),
    ],
    "love": [
        QuoteCandidate(
            pillar="love",
            hook="Zindagi mein hazaaron log milenge,\npar sukoon sirf us ek insaan ke saath milta hai jiske saamne kuch prove na karna pade.",
            payoff="",
            visual_prompt=(
                "Warm candlelit rain window overlooking soft city twilight bokeh, "
                "romantic 35mm cinema atmosphere, dark uncluttered center space, zero text"
            ),
            video_search_query="rain window warm lights",
            music_search_query="punjabi love",
            audio_mood="soulful romantic vocal",
            caption="Yeh reel us ek insaan ko bhejo jiske saath aapko asli sukoon milta hai.",
            hashtags=["lovequotes", "hindiquotes", "sukoon", "pyaar", "relatable"],
            style_preset="cinematic_film",
        ),
    ],
    "betrayal": [
        QuoteCandidate(
            pillar="betrayal",
            hook="Aaj samajh aaya,\nJise apna maana woh kabhi hamare the hi nahi.",
            payoff="",
            visual_prompt="Dark rainy city street at midnight with blurred taillights, moody shadowed center space, zero text",
            video_search_query="dark rain street night",
            music_search_query="afsos",
            audio_mood="dark betrayal realization lofi",
            caption="Kuch logon ki asliyat samajh aane mein waqt lagta hai.\nAgar aapne bhi yeh face kiya hai toh 🖤 drop karo.",
            hashtags=["betrayal", "hindiquotes", "dilkibaat", "fakelog", "relatablequotes"],
            style_preset="dark_minimal",
        ),
    ],
}


def _normalize_text(text: str) -> str:
    return re.sub(r"[^\w\s]", "", text.lower(), flags=re.UNICODE).strip()


def quote_similarity(a: str, b: str) -> float:
    """Compute max of sequence ratio and token Jaccard similarity."""
    na, nb = _normalize_text(a), _normalize_text(b)
    if not na or not nb:
        return 0.0
    seq_ratio = difflib.SequenceMatcher(None, na, nb).ratio()
    tokens_a = set(na.split())
    tokens_b = set(nb.split())
    jaccard = len(tokens_a & tokens_b) / max(len(tokens_a | tokens_b), 1)
    return max(seq_ratio, jaccard)


def contains_banned_cliche(text: str) -> str | None:
    lowered = text.lower()
    for phrase in BANNED_CLICHES:
        if phrase in lowered:
            return phrase
    return None


def sanitize_hashtags(tags: Iterable[str], pillar: Pillar, language: Language = "en") -> list[str]:
    """Enforce Instagram's 3-5 hashtag cap and strip leading '#'."""
    cleaned: list[str] = []
    seen: set[str] = set()
    for raw in tags:
        tag = re.sub(r"[^a-z0-9_]", "", str(raw).lower().lstrip("#"))
        if tag and tag not in seen:
            seen.add(tag)
            cleaned.append(tag)
        if len(cleaned) >= 5:
            break
    defaults_map: dict[Language, dict[Pillar, list[str]]] = {
        "en": {
            "motivational": ["motivation", "mindset", "discipline"],
            "emotional": ["emotional", "deepquotes", "relatable"],
            "heartbreak": ["heartbreak", "healing", "lettinggo"],
            "nostalgia": ["nostalgia", "childhoodmemories", "growingup"],
            "travel": ["travel", "wanderlust", "solotravel"],
            "love": ["love", "lovequotes", "romance"],
            "betrayal": ["betrayal", "realization", "deepquotes"],
        },
        "hi": {
            "motivational": ["hindiquotes", "relatablequotes", "mindset", "lifequotes", "selfgrowth"],
            "emotional": ["hindiquotes", "dilkibaat", "relatablequotes", "deepthoughts", "zindagi"],
            "heartbreak": ["hindiquotes", "relatablequotes", "dilkibaat", "deepthoughts", "realization"],
            "nostalgia": ["hindiquotes", "bachpan", "yaadein", "oldmemories", "relatablequotes"],
            "travel": ["hindiquotes", "safar", "dost", "travelindia", "relatablequotes"],
            "love": ["hindiquotes", "dilkibaat", "lovequotes", "relatablequotes", "sukoon"],
            "betrayal": ["hindiquotes", "betrayal", "dilkibaat", "fakelog", "relatablequotes"],
        },
    }
    defaults = defaults_map[language][pillar]
    for fallback in defaults:
        if len(cleaned) >= 3:
            break
        if fallback not in seen:
            seen.add(fallback)
            cleaned.append(fallback)
    return cleaned[:5]


def validate_candidate(
    candidate: QuoteCandidate,
    past_quotes: list[tuple[str, str]],
    language: Language = "en",
) -> tuple[bool, str | None]:
    """Deterministic quality, length, Hinglish script, cliché, and anti-repetition gate."""
    hook = candidate.hook.strip()
    payoff = candidate.payoff.strip()

    max_hook = MAX_HOOK_CHARS_HI if language == "hi" else MAX_HOOK_CHARS
    max_payoff = MAX_PAYOFF_CHARS_HI if language == "hi" else MAX_PAYOFF_CHARS

    if not hook:
        return False, "Quote text is empty."
    if len(hook) > max_hook:
        return False, f"Quote too long ({len(hook)} > {max_hook} chars)."
    if payoff and len(payoff) > max_payoff:
        return False, f"Author attribution too long ({len(payoff)} > {max_payoff} chars)."
    if language == "hi":
        if DEVANAGARI_RE.search(f"{hook} {payoff}"):
            return False, "Hindi quotes must be written in English letters (Hinglish), not Devanagari."
        lower_tokens = set(re.findall(r"[a-z]+", f"{hook} {payoff}".lower()))
        archaic = [w for w in ARCHAIC_URDU_WORDS if w in lower_tokens]
        if archaic:
            return False, f"Contains stiff archaic word(s) {archaic}; use simple everyday Hinglish."

    combined = f"{hook} {payoff}".strip()
    cliche = contains_banned_cliche(combined)
    if cliche:
        return False, f"Contains banned cliché: '{cliche}'."

    for prev_hook, prev_payoff in past_quotes:
        prev_combined = f"{prev_hook} {prev_payoff}".strip()
        if (
            quote_similarity(hook, prev_hook) >= SIMILARITY_THRESHOLD
            or quote_similarity(combined, prev_combined) >= SIMILARITY_THRESHOLD
        ):
            return False, "Too similar to a recently published quote."

    return True, None


def format_caption(candidate: QuoteCandidate) -> str:
    tags = " ".join(f"#{t}" for t in candidate.hashtags[:5])
    return f"{candidate.caption.strip()}\n\n{tags}".strip()


def _critic_evaluate_mock(valid_candidates: list[QuoteCandidate]) -> CriticEvaluation:
    scores = [
        CriticScore(
            candidate_index=i,
            scroll_stop=8.7,
            anti_cliche=8.5,
            shareability=8.8,
            audio_visual_fit=8.6,
            overall_score=8.65,
            reasoning="Famous emotionally resonant lines that viewers feel deeply and share.",
            approved=True,
        )
        for i in range(len(valid_candidates))
    ]
    return CriticEvaluation(scores=scores, best_index=0, passed=True)


def _search_google_quotes(
    *,
    settings: Settings,
    pillar: Pillar | None,
    language: Language,
    trend_brief: TrendBrief,
    past_quotes: list[tuple[str, str]],
    prior_feedback: str = "",
) -> str:
    """Use Gemini Google Search Grounding to fetch famous, relatable real-world quotes."""
    client = genai.Client(api_key=settings.gemini_api_key)
    recent_list = [h.replace("\n", " ") for h, _ in past_quotes[:20]]

    if language == "hi":
        pillar_focus_map = {
            "love": "short DM-shareable love lines ('tera dikh jana hi kaafi hai', feeling safe & forgetting all stress with one person)",
            "heartbreak": "sharp quiet heartbreak, one-sided effort, realizing someone stopped caring or doesn't miss you",
            "betrayal": "quiet betrayal & fake loyalty ('jise apna maana woh kabhi hamare the hi nahi', two-faced friends/people, bitter realization)",
            "emotional": "raw overthinking & quiet heaviness ('sab theek hai lekin achha kuch nahi lag raha', pretending to be okay)",
            "motivational": "quiet self-respect, moving in silence, letting results answer doubters",
            "nostalgia": "old friends drifting apart, missing carefree evening talks, school/college memories",
            "travel": "spontaneous road trips with close friends, escaping to mountains for peace",
        }
        theme_line = (
            "a balanced MIX of viral everyday Hinglish categories (love, heartbreak, betrayal, emotional, nostalgia, motivational, travel)"
            if pillar is None
            else f"'{pillar}' ({pillar_focus_map.get(pillar, PILLAR_CONFIG[pillar]['description'])})"
        )
        search_prompt = (
            f"Search Google (viral Hindi/Hinglish Instagram Reels quotes, short relatable two-line feelings) "
            f"for 8 to 10 short, punchy, deeply relatable Hinglish feelings for {theme_line}.\n"
            f"STRICT STYLE RULES:\n"
            f"- Ultra-short, conversational everyday Hinglish written in ENGLISH LETTERS ONLY (zero Devanagari).\n"
            f"- Mix 1-line/2-line gut-punch truths AND 2-part suspense-to-reveal feelings people immediately Like or DM to someone.\n"
            f"- DO NOT fetch classical ghazal couplets, Rekhta Urdu poetry, or difficult words like ibaadat, khalal, javedani, visaal, hijr, taqdeer, muqaddar.\n"
            f"Trending themes today: {trend_brief.trending_themes}\n"
            f"Avoid anything similar to: {recent_list}\n"
            f"{'Previous critique to improve on: ' + prior_feedback if prior_feedback else ''}"
        )
    else:
        resolved_pillar: Pillar = pillar or "emotional"
        pillar_info = PILLAR_CONFIG[resolved_pillar]
        search_prompt = (
            f"Search Google (Goodreads, iconic books, poetry, famous speeches) for 6 to 8 famous, deeply relatable, "
            f"emotionally resonant English quotes for the '{resolved_pillar}' theme ({pillar_info['description']}). "
            f"Prioritize timeless voices (e.g., Dostoevsky, Rumi, Marcus Aurelius, Charles Bukowski, Ocean Vuong, Franz Kafka, Maya Angelou) "
            f"or beloved real literary/viral quotes that make readers feel genuinely understood—NO cheesy hustle clichés.\n"
            f"Trending themes today: {trend_brief.trending_themes}\n"
            f"Avoid anything similar to: {recent_list}\n"
            f"{'Previous critique to improve on: ' + prior_feedback if prior_feedback else ''}"
        )

    try:
        response = client.models.generate_content(
            model=settings.gemini_text_model,
            contents=search_prompt,
            config=types.GenerateContentConfig(
                tools=[types.Tool(google_search=types.GoogleSearch())],
                temperature=0.7,
            ),
        )
        gm = response.candidates[0].grounding_metadata if response.candidates else None
        queries = getattr(gm, "web_search_queries", None) if gm else None
        logger.info("Google Search Grounding queries (%s/%s): %s", language, pillar or "mixed", queries)
        return (response.text or "").strip()
    except Exception as exc:
        logger.warning("Google Search Grounding failed, continuing without search context: %s", exc)
        return ""


def _collect_valid_candidates(
    raw_candidates: list[QuoteCandidate],
    *,
    pillar: Pillar | None,
    past_quotes: list[tuple[str, str]],
    language: Language,
    forced_style: StylePreset | None,
) -> tuple[list[QuoteCandidate], list[str]]:
    """Sanitize, validate, and intra-batch deduplicate a list of draft candidates."""
    valid_candidates: list[QuoteCandidate] = []
    rejection_reasons: list[str] = []
    seen_quotes = list(past_quotes)
    for c in raw_candidates:
        if pillar is not None:
            c.pillar = pillar
        elif c.pillar not in ALL_PILLARS:
            c.pillar = "emotional"
        c.hashtags = sanitize_hashtags(c.hashtags, c.pillar, language=language)
        if forced_style:
            c.style_preset = forced_style
        elif c.style_preset not in STYLE_PRESETS:
            c.style_preset = "dark_minimal"

        ok, reason = validate_candidate(c, seen_quotes, language=language)
        if ok:
            valid_candidates.append(c)
            seen_quotes.append((c.hook, c.payoff))
        elif reason:
            rejection_reasons.append(reason)
    return valid_candidates, rejection_reasons


def generate_ranked_candidates(
    settings: Settings,
    db: Database,
    *,
    pillar: Pillar | None = None,
    trend_brief: TrendBrief,
    audio_track: AudioTrack | None = None,
    language: Language = "en",
    forced_style: StylePreset | None = None,
    mock: bool = False,
    num_candidates: int = 10,
    extra_excluded_quotes: list[tuple[str, str]] | None = None,
    google_quotes_context: str | None = None,
    max_attempts: int = 2,
) -> tuple[str, list[tuple[QuoteCandidate, CriticScore]]]:
    """Generate and Critic-rank up to `num_candidates` unique quotes (mixed or single pillar)."""
    past_quotes = db.get_last_quotes(limit=50)
    if extra_excluded_quotes:
        past_quotes = [*extra_excluded_quotes, *past_quotes]
    top_winners = db.get_top_winning_quotes(min_reach=50, limit=5)
    taste_profile = db.get_taste_profile(pillar=pillar, liked_limit=8, disliked_limit=5)
    pillar_weights = db.get_pillar_weights()

    ctx = google_quotes_context or ""
    prior_feedback = ""
    best_ranked: list[tuple[QuoteCandidate, CriticScore]] = []

    for attempt in range(1, max_attempts + 1):
        if mock or not settings.has_gemini:
            pool = MOCK_CANDIDATES_HI if language == "hi" else MOCK_CANDIDATES
            if pillar is not None:
                raw_candidates = [c.model_copy(deep=True) for c in pool[pillar]]
            else:
                raw_candidates = [c.model_copy(deep=True) for p in ALL_PILLARS for c in pool[p]][:num_candidates]
        else:
            if not ctx and settings.enable_google_search_quotes:
                ctx = _search_google_quotes(
                    settings=settings,
                    pillar=pillar,
                    language=language,
                    trend_brief=trend_brief,
                    past_quotes=past_quotes,
                    prior_feedback=prior_feedback,
                )
            raw_candidates = _call_gemini_ideation(
                settings=settings,
                pillar=pillar,
                trend_brief=trend_brief,
                audio_track=audio_track,
                past_quotes=past_quotes,
                top_winners=top_winners,
                attempt=attempt,
                language=language,
                prior_feedback=prior_feedback,
                google_quotes_context=ctx,
                num_candidates=num_candidates,
                taste_profile=taste_profile,
                pillar_weights=pillar_weights,
            )

        valid_candidates, rejection_reasons = _collect_valid_candidates(
            raw_candidates,
            pillar=pillar,
            past_quotes=past_quotes,
            language=language,
            forced_style=forced_style,
        )

        if not valid_candidates and (mock or not settings.has_gemini):
            pool = MOCK_CANDIDATES_HI if language == "hi" else MOCK_CANDIDATES
            fallback_pillar: Pillar = pillar or "emotional"
            base = pool[fallback_pillar][0].model_copy(deep=True)
            suffix_num = len(past_quotes) + attempt
            if language == "hi":
                base.hook = (
                    f"Din {suffix_num}: Jo baat zubaan par laana mushkil ho,\n"
                    "woh khamoshi aankhon mein padh li jaati hai."
                )[:MAX_HOOK_CHARS_HI]
                base.payoff = ""
            else:
                base.hook = (
                    f"Day {suffix_num}: Sometimes the quietest rooms hold the loudest healing.\n"
                    "Give yourself permission to rest without explaining why."
                )[:MAX_HOOK_CHARS]
                base.payoff = ""
            if forced_style:
                base.style_preset = forced_style
            base.hashtags = sanitize_hashtags(base.hashtags, fallback_pillar, language=language)
            valid_candidates = [base]

        if not valid_candidates:
            prior_feedback = f"Deterministic validation rejected all drafts: {'; '.join(rejection_reasons)}"
            logger.warning("Ranked batch attempt %d/%d rejected: %s", attempt, max_attempts, rejection_reasons)
            continue

        if mock or not settings.has_gemini:
            evaluation = _critic_evaluate_mock(valid_candidates)
        else:
            evaluation = _call_gemini_critic(
                settings,
                valid_candidates,
                audio_track,
                language=language,
                taste_profile=taste_profile,
            )

        score_by_idx = {s.candidate_index: s for s in evaluation.scores}
        fallback_score = evaluation.scores[0]
        ranked = [
            (cand, score_by_idx.get(idx, fallback_score))
            for idx, cand in enumerate(valid_candidates)
        ]
        ranked.sort(key=lambda pair: pair[1].overall_score, reverse=True)
        if len(ranked) > len(best_ranked) or (
            ranked and best_ranked and ranked[0][1].overall_score > best_ranked[0][1].overall_score
        ):
            best_ranked = ranked

        if ranked and ranked[0][1].overall_score >= MIN_CRITIC_SCORE and (
            len(ranked) >= min(num_candidates, 3) or mock or not settings.has_gemini
        ):
            return ctx, ranked[:num_candidates]

        if ranked:
            prior_feedback = (
                f"Best candidate from attempt {attempt} scored {ranked[0][1].overall_score:.2f}. "
                f"Critique: {ranked[0][1].reasoning}"
            )

    if best_ranked:
        return ctx, best_ranked[:num_candidates]

    raise RuntimeError(f"Failed to produce ranked quotes after {max_attempts} attempts.")


def generate_winning_quote(
    settings: Settings,
    db: Database,
    *,
    pillar: Pillar,
    trend_brief: TrendBrief,
    audio_track: AudioTrack | None = None,
    language: Language = "en",
    forced_style: StylePreset | None = None,
    mock: bool = False,
    max_attempts: int = 3,
) -> tuple[QuoteCandidate, CriticScore]:
    """Retrieve famous quotes via Google Search Grounding, select & critique, return winner."""
    past_quotes = db.get_last_quotes(limit=50)
    top_winners = db.get_top_winning_quotes(min_reach=50, limit=5)
    pillar_weights = db.get_pillar_weights()
    prior_feedback = ""
    best_fallback: tuple[QuoteCandidate, CriticScore] | None = None

    for attempt in range(1, max_attempts + 1):
        if mock or not settings.has_gemini:
            pool = MOCK_CANDIDATES_HI if language == "hi" else MOCK_CANDIDATES
            raw_candidates = [c.model_copy(deep=True) for c in pool[pillar]]
        else:
            google_quotes_context = (
                _search_google_quotes(
                    settings=settings,
                    pillar=pillar,
                    language=language,
                    trend_brief=trend_brief,
                    past_quotes=past_quotes,
                    prior_feedback=prior_feedback,
                )
                if settings.enable_google_search_quotes
                else ""
            )
            raw_candidates = _call_gemini_ideation(
                settings=settings,
                pillar=pillar,
                trend_brief=trend_brief,
                audio_track=audio_track,
                past_quotes=past_quotes,
                top_winners=top_winners,
                attempt=attempt,
                language=language,
                prior_feedback=prior_feedback,
                google_quotes_context=google_quotes_context,
                pillar_weights=pillar_weights,
            )

        valid_candidates, rejection_reasons = _collect_valid_candidates(
            raw_candidates,
            pillar=pillar,
            past_quotes=past_quotes,
            language=language,
            forced_style=forced_style,
        )

        # In mock mode, synthesize unique fallback wording if all templates exist in DB
        if not valid_candidates and (mock or not settings.has_gemini):
            pool = MOCK_CANDIDATES_HI if language == "hi" else MOCK_CANDIDATES
            base = pool[pillar][0].model_copy(deep=True)
            suffix_num = len(past_quotes) + attempt
            if language == "hi":
                base.hook = (
                    f"Din {suffix_num}: Jo baat zubaan par laana mushkil ho,\n"
                    "woh khamoshi aankhon mein padh li jaati hai."
                )[:MAX_HOOK_CHARS_HI]
                base.payoff = ""
            else:
                base.hook = (
                    f"Day {suffix_num}: Sometimes the quietest rooms hold the loudest healing.\n"
                    "Give yourself permission to rest without explaining why."
                )[:MAX_HOOK_CHARS]
                base.payoff = ""
            if forced_style:
                base.style_preset = forced_style
            base.hashtags = sanitize_hashtags(base.hashtags, pillar, language=language)
            valid_candidates = [base]

        if not valid_candidates:
            prior_feedback = f"Deterministic validation rejected all drafts: {'; '.join(rejection_reasons)}"
            logger.warning("Attempt %d/%d rejected all drafts: %s", attempt, max_attempts, rejection_reasons)
            continue

        if mock or not settings.has_gemini:
            evaluation = _critic_evaluate_mock(valid_candidates)
        else:
            evaluation = _call_gemini_critic(settings, valid_candidates, audio_track, language=language)

        best_idx = max(0, min(evaluation.best_index, len(valid_candidates) - 1))
        best_score = next(
            (s for s in evaluation.scores if s.candidate_index == best_idx),
            evaluation.scores[0],
        )
        if best_fallback is None or best_score.overall_score > best_fallback[1].overall_score:
            best_fallback = (valid_candidates[best_idx], best_score)

        if evaluation.passed and best_score.overall_score >= MIN_CRITIC_SCORE:
            return valid_candidates[best_idx], best_score

        prior_feedback = (
            f"Best selection from attempt {attempt} scored {best_score.overall_score:.2f} "
            f"(needs >= {MIN_CRITIC_SCORE:.1f}). Critique: {best_score.reasoning}"
        )
        logger.warning(
            "Attempt %d/%d failed Critic Gate (score=%.2f < %.1f): %s",
            attempt,
            max_attempts,
            best_score.overall_score,
            MIN_CRITIC_SCORE,
            best_score.reasoning,
        )

    if best_fallback is not None and best_fallback[1].overall_score >= 7.5:
        logger.warning(
            "Returning best-of-%d fallback (score=%.2f >= 7.5): %s",
            max_attempts,
            best_fallback[1].overall_score,
            best_fallback[1].reasoning,
        )
        return best_fallback

    raise RuntimeError(f"Failed to produce a quote passing quality gates after {max_attempts} attempts.")


def _call_gemini_ideation(
    *,
    settings: Settings,
    pillar: Pillar | None,
    trend_brief: TrendBrief,
    audio_track: AudioTrack | None = None,
    past_quotes: list[tuple[str, str]],
    top_winners: list[dict],
    attempt: int,
    language: Language = "en",
    prior_feedback: str = "",
    google_quotes_context: str = "",
    num_candidates: int = 3,
    taste_profile: dict[str, list[str]] | None = None,
    pillar_weights: dict[Pillar, float] | None = None,
) -> list[QuoteCandidate]:
    client = genai.Client(api_key=settings.gemini_api_key)
    pillar_info = PILLAR_CONFIG[pillar] if pillar is not None else {
        "description": "Balanced MIX across all 7 categories: love, heartbreak, betrayal, emotional, nostalgia, motivational, and travel.",
        "visual_tone": "moody dawn, rain window at night, warm candlelight, scenic mountain highway, twilight city bokeh",
        "audio_mood": "soulful Hindi/Punjabi/English lofi vocal",
    }
    recent_lines = [f"- {h.replace(chr(10), ' ')} {p}" for h, p in past_quotes[:25]]
    winner_lines = [
        (
            f"- [{w['pillar']}] {w['hook']} {w['payoff']} "
            f"(views={w.get('views', 0)}, likes={w.get('likes', 0)}, "
            f"shares={w.get('shares', 0)}, saved={w.get('saved', 0)}, "
            f"reach={w.get('reach', 0)}, song={w.get('audio_title') or 'n/a'})"
        )
        for w in top_winners
    ]
    taste = taste_profile or {"liked": [], "disliked": []}
    taste_block = ""
    if taste.get("liked") or taste.get("disliked"):
        taste_block = (
            f"\nOWNER'S LIKED STYLE (generate lines with this exact emotional punch & vibe — never copy verbatim):\n"
            f"{chr(10).join('- ' + x for x in taste.get('liked', [])) or '- None yet'}\n"
            f"OWNER REJECTED — AVOID THIS VIBE:\n"
            f"{chr(10).join('- ' + x for x in taste.get('disliked', [])) or '- None yet'}\n"
        )

    weights_guide = ""
    if pillar is None and pillar_weights:
        vals = list(pillar_weights.values())
        if vals and (max(vals) - min(vals)) >= 0.02:
            ranked_w = sorted(pillar_weights.items(), key=lambda kv: kv[1], reverse=True)
            pct_str = ", ".join(f"{p} ({round(w * 100)}%)" for p, w in ranked_w)
            weights_guide = (
                f"\n  TOP-PERFORMING CATEGORIES FROM WEEKLY INSTAGRAM INSIGHTS: {pct_str}. "
                f"Give MORE of the {num_candidates} slots to higher-percentage categories while keeping 1-2 fresh wildcard picks."
            )

    if language == "hi":
        taste_examples = (
            "GOLD-STANDARD TASTE EXAMPLES (make viewers FEEL this & DM it — NEVER copy these verbatim):\n"
            "FORMAT A — ULTRA-SHORT 1-PUNCH HITS (`payoff = \"\"`, 35–95 chars):\n"
            "- emotional: \"Sab theek hai, lekin achha kuch nahi lag raha.\"\n"
            "- love: \"Baat agar sukoon ki karu to tera dikh jana hi kaafi hai.\"\n"
            "- betrayal: \"Aaj samajh aaya, jise apna maana woh kabhi hamare the hi nahi.\"\n"
            "- love: \"Din bhar ki saari tension khatam ho jaati hai,\\nJab tumse 5 minute baat ho jaati hai.\"\n"
            "- nostalgia: \"Mere paas zyada dost nahi hain,\\nPar jo ek hai, woh poori duniya ke barabar hai.\"\n\n"
            "FORMAT B — 2-PART TIMED REVEAL REELS (`hook` at 0s -> `payoff` fades in at 2.4s):\n"
            "- heartbreak: hook=\"Usse lagta hai mujhe uski yaad nahi aati...\" | payoff=\"Kaise bataun ki din mein ek minute bhi aisa nahi jab woh dimaag mein na ho.\"\n"
            "- betrayal: hook=\"Bharosa toh sab par kiya tha...\" | payoff=\"Par peeth peeche khanzar hamesha apno ke haath mein dekha.\"\n"
            "- emotional: hook=\"Sabko lagta hai main bahut strong hoon...\" | payoff=\"Bas apna dard kisi ko dikhana nahi aata.\"\n"
            "- love: hook=\"Poori duniya ke liye busy rehta hoon...\" | payoff=\"Par tumhara ek 'Free ho?' aate hi sab chhod deta hoon.\"\n"
        )
        category_mix_rule = (
            f"- CATEGORY MIX: Spread these candidates across a balanced MIX of love, heartbreak, betrayal, emotional, nostalgia, motivational, and travel (set each item's `pillar` accurately from those 7 names; skew slightly toward high-share feelings: love, betrayal, heartbreak, emotional).{weights_guide}\n"
            if pillar is None
            else f"- Keep every candidate focused on pillar '{pillar}'.\n"
        )
        half_n = max(1, num_candidates // 2)
        lang_rules = (
            f"LANGUAGE & AUDIENCE CONNECTION: Write 'hook', optional 'payoff', and 'caption' in ultra-relatable, SHORT everyday Hinglish "
            f"using ENGLISH LETTERS ONLY (ZERO Devanagari!). Make viewers FEEL it in 1 second — not just read it — so they Like, Save, or DM it to a specific person.\n"
            f"{category_mix_rule}"
            f"- MIX FORMATS EVENLY (~{half_n} FORMAT A ultra-short 1-punch hits with payoff=\"\", and ~{num_candidates - half_n} FORMAT B 2-part timed reveals with hook at 0s + payoff fading in at 2.4s).\n"
            f"- KEEP IT SHORT! No bloated paragraphs: Format A hooks = 35–95 chars; Format B hooks = 35–75 chars & payoffs = 35–115 chars.\n"
            f"- NO poet signatures ('— Author') in payoff, NO classical ghazals, NO difficult Urdu words (ibaadat, khalal, javedani, muqaddar, taqdeer, visaal, hijr), and NO mild diary observations.\n"
            f"- Write 'caption' as 2 short conversational Hinglish lines + a specific DM/comment CTA ('Uss ek insaan ko bhejo...', 'Comment mein 🖤 drop karo').\n"
            f"- Choose 4 to 5 surgical tags (e.g. hindiquotes, dilkibaat, relatablequotes, deepthoughts, yaadein, lovequotes, safar) — zero spam tags.\n"
            f"- Keep 'hashtags', 'visual_prompt', 'video_search_query', and 'music_search_query' in English letters.\n\n"
            f"{taste_examples}"
        )
        hook_rule_line = "1. hook: Short punchy text shown at 0s (either the complete short quote for Format A, OR the 1-line suspense/setup for Format B)."
        payoff_rule_line = "2. payoff: For Format A = \"\" (empty string). For Format B = emotional reveal fading in at 2.4s (never an author name!)."
    else:
        lang_rules = (
            f"LANGUAGE: Write 'hook', 'payoff', and 'caption' in crisp English. "
            f"Put the ENTIRE complete famous quote inside 'hook' (use \\n between natural stanza/sentence breaks; <= {MAX_HOOK_CHARS} chars). "
            f"Put ONLY the author attribution in 'payoff' (e.g. '— Marcus Aurelius', or '' if anonymous; <= {MAX_PAYOFF_CHARS} chars)."
        )
        hook_rule_line = "1. hook: THE COMPLETE QUOTE displayed all at once on screen (use \\n between couplet or sentence breaks for clean center typography)."
        payoff_rule_line = "2. payoff: Author name ONLY formatted as \"— Author Name\" (or \"\" if anonymous/unattributed). NEVER split the quote across hook and payoff."

    feedback_block = (
        f"\nFix this exact critique from the previous rejected attempt:\n{prior_feedback}\n"
        if prior_feedback
        else ""
    )
    google_block = (
        f"\nREAL QUOTES & FEELINGS RETRIEVED FROM GOOGLE SEARCH (draw inspiration or preserve strongest real truths — never generic AI platitudes):\n"
        f"{google_quotes_context}\n"
        if google_quotes_context
        else f"\nCreate {num_candidates} fresh, original, deeply felt everyday Hinglish quotes directly from human insight (zero blog-copied clichés, zero filler).\n"
    )
    audio_line = (
        f'\nSelected background track: "{audio_track.title}" by {audio_track.artist} (mood tags: {audio_track.mood_tags}).'
        if audio_track is not None
        else ""
    )
    target_label = "MIXED categories (love, heartbreak, betrayal, emotional, nostalgia, motivational, travel)" if pillar is None else f"pillar '{pillar}'"

    prompt = f"""
Curate {num_candidates} distinct, emotionally powerful Instagram Quote-Reel concepts (attempt #{attempt}) for {target_label}.
Theme: {pillar_info['description']}{audio_line}
{lang_rules}{taste_block}{feedback_block}{google_block}

Daily Trend Brief:
- Trending themes: {trend_brief.trending_themes}
- Winning patterns: {trend_brief.winning_hook_patterns}
- Visual vibes: {trend_brief.recommended_visual_vibes}

Top-performing past Reels (learn emotional resonance, never repeat):
{winner_lines or ['None yet — optimize for saves and DM shares.']}

Recently published quotes (DO NOT repeat or paraphrase any of these):
{recent_lines or ['None yet.']}

Strict rules per candidate:
{hook_rule_line}
{payoff_rule_line}
3. visual_prompt: Detailed 9:16 portrait scene in English matching the quote mood ({pillar_info['visual_tone']}), explicitly asking for clean dark negative space in the center and ZERO text/letters/watermarks.
4. video_search_query: 2-3 simple English stock-video keywords (e.g. "rain window night", "dark ocean waves", "golden hour sunset", "misty mountain dawn").
5. music_search_query: 1-2 simple English keywords to search Instagram Music (/ig_audio) choosing Hindi, Punjabi, OR English vibe that makes the viewer FEEL this quote most deeply (e.g. "lofi hindi song", "punjabi slowed", "billie eilish slowed", "cigarettes after sex", "night changes slowed", "sad piano").
6. audio_mood: 2-3 word emotional audio mood phrase.
7. caption: Natural, conversational 1-2 line reflection + low-friction CTA inviting viewers to save, DM a friend/partner, or drop a quick comment/emoji.
8. hashtags: 4 to 5 surgical, niche-aligned tags (without #; no generic spam like fyp/viral/explorepage).
9. style_preset: choose one of dark_minimal, cinematic_film, midnight_glow.
"""
    response = client.models.generate_content(
        model=settings.gemini_text_model,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=CandidateBatch,
            temperature=0.78,
        ),
    )
    batch = CandidateBatch.model_validate_json(response.text)
    return batch.candidates


def _call_gemini_critic(
    settings: Settings,
    candidates: list[QuoteCandidate],
    audio_track: AudioTrack | None = None,
    language: Language = "en",
    taste_profile: dict[str, list[str]] | None = None,
) -> CriticEvaluation:
    client = genai.Client(api_key=settings.gemini_api_key)
    rendered_list = [
        {
            "candidate_index": idx,
            "pillar": c.pillar,
            "hook_0s": c.hook,
            "reveal_or_author": c.payoff,
            "caption": c.caption,
            "visual_prompt": c.visual_prompt,
            "music_search_query": c.music_search_query,
            "audio_mood": c.audio_mood,
        }
        for idx, c in enumerate(candidates)
    ]
    taste = taste_profile or {"liked": [], "disliked": []}
    taste_note = ""
    if taste.get("liked") or taste.get("disliked"):
        taste_note = (
            f"\nOWNER PREFERENCES:\n"
            f"- Liked: {taste.get('liked', [])}\n"
            f"- Disliked: {taste.get('disliked', [])}\n"
            f"Boost candidates matching the Liked emotional punch; penalize ones resembling Disliked.\n"
        )
    lang_note = (
        "These quotes are for a viral relatable Hinglish Reels page (English letters only). "
        "CRITICAL: Every ordinary viewer must FEEL it immediately in <1 second and want to Like, Save, or DM someone. "
        "Reward short, raw, conversational hits (and strong 0s->2.4s 2-part reveals where the hook creates tension and the reveal lands hard). "
        "HEAVILY PENALIZE bloated multi-clause sentences, classical ghazals, difficult Urdu words, AND mild soft diary observations with zero emotional sting."
        if language == "hi"
        else "Evaluate universal human truth, instant emotional connection, and Reels shareability."
    )
    audio_fit_rule = (
        f'- audio_visual_fit: Match with "{audio_track.title}" ({audio_track.mood_tags}) and scene prompt.'
        if audio_track is not None
        else "- audio_visual_fit: Match between the quote, scene visual_prompt, and music_search_query / audio_mood."
    )
    prompt = f"""
You are a ruthless viral Instagram Reels editor. {lang_note}
{taste_note}Score each candidate from 1.0 to 10.0 on:
- scroll_stop: Does hook_0s immediately hook attention or hit emotionally in <1.5 seconds?
- anti_cliche: Raw human truth & authenticity (penalize fake AI clichés & mild filler; reward punchy real feelings).
- shareability: Likelihood someone Likes, Saves, or DMs this to a friend/partner saying 'so us' or 'feel this'.
{audio_fit_rule}

Compute overall_score as the average of the four scores.
Set approved=true and passed=true ONLY if the best candidate has overall_score >= {MIN_CRITIC_SCORE}.

Candidates:
{rendered_list}
"""
    response = client.models.generate_content(
        model=settings.gemini_text_model,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=CriticEvaluation,
            temperature=0.2,
        ),
    )
    return CriticEvaluation.model_validate_json(response.text)

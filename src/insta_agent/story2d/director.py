"""Gemini AI Director converting any raw script/topic into a 2D HTML/CSS/SVG Story Reel Plan."""

from __future__ import annotations

import logging
import re
from typing import Sequence

from google import genai
from google.genai import types
from pydantic import BaseModel, Field

from insta_agent.config import Settings
from insta_agent.story2d.schemas import (
    BgmMood,
    Story2DCharacter,
    Story2DProp,
    Story2DReelPlan,
    Story2DScene,
    Story2DSfxCue,
    sanitize_custom_svg,
)

logger = logging.getLogger(__name__)

STORY2D_CATEGORIES: dict[str, dict[str, str]] = {
    "relatable_funny": {
        "label": "😂 Relatable Funny",
        "bgm": "comedy_quirky",
        "guidance": "Hilarious everyday Indian relatable life moments (friends, family, traffic, food, plans failing) with sharp comedic timing and a punchy shareable ending.",
    },
    "sarcasm": {
        "label": "😏 Sarcasm",
        "bgm": "comedy_quirky",
        "guidance": "Sharp witty desi sarcasm, deadpan irony, and reality-vs-expectation slams that make viewers laugh and tag friends.",
    },
    "emotional": {
        "label": "💔 Emotional",
        "bgm": "nostalgia_warm",
        "guidance": "Touching, heartfelt storytelling about parents, quiet sacrifices, growing up, or true friendship that feels genuinely moving without being preachy.",
    },
    "moral": {
        "label": "📖 Moral / Lesson",
        "bgm": "nostalgia_warm",
        "guidance": "A modern short fable or real-life observation delivering one crisp, memorable life lesson with an impactful twist at the end.",
    },
    "corporate": {
        "label": "💼 Corporate / Office",
        "bgm": "corporate_upbeat",
        "guidance": "Indian corporate/office humor about bosses, pointless meetings, appraisals, emails, deadlines, and weekend plans collapsing.",
    },
    "nostalgia": {
        "label": "🌅 Nostalgia",
        "bgm": "nostalgia_warm",
        "guidance": "Warm 90s/2000s Indian childhood memories — school days, summer vacations, Nani ka ghar, power cuts, and simpler friendships.",
    },
    "surprise": {
        "label": "🎲 Surprise Viral Mix",
        "bgm": "comedy_quirky",
        "guidance": "Any fresh, ultra-relatable viral Indian slice-of-life observation with an unexpected funny or clever twist.",
    },
}


class GeneratedStoryScript(BaseModel):
    title: str = Field(description="Short catchy Reel title (3-7 words)")
    script: str = Field(description="Complete single-narrator storytelling script split into short punchy paragraphs")
    bgm_mood: BgmMood = "comedy_quirky"


_PROMPT_PREFIX_RE = re.compile(r"^\s*(?:prompt|topic|idea|about|make\s+a\s+reel\s+on)\s*[:\-]\s*", re.IGNORECASE)


def looks_like_topic_prompt(user_text: str) -> bool:
    """Return True if user text reads like a topic/idea prompt rather than a finished script."""
    raw = str(user_text or "").strip()
    if not raw:
        return True
    if _PROMPT_PREFIX_RE.match(raw):
        return True
    non_empty_lines = [ln for ln in raw.splitlines() if ln.strip()]
    sentence_ends = len(re.findall(r"[।.!?]+", raw))
    return len(raw) < 190 and len(non_empty_lines) < 3 and sentence_ends < 3


def _duration_targets(target_duration_sec: int) -> tuple[str, str]:
    d = max(20, int(target_duration_sec or 45))
    if d <= 35:
        return "4-5", "65-85"
    if d <= 50:
        return "5-6", "100-125"
    return "6-7", "135-165"


def generate_story2d_script(
    settings: Settings,
    *,
    mode: str = "auto",
    category: str = "relatable_funny",
    topic_prompt: str = "",
    target_duration_sec: int = 45,
    language: str = "hi",
    previous_scripts: Sequence[str] = (),
    mock: bool = False,
) -> dict[str, str]:
    """Generate a single-narrator storytelling script for a chosen category or user topic prompt."""
    cat_key = category if category in STORY2D_CATEGORIES else "relatable_funny"
    cat_meta = STORY2D_CATEGORIES[cat_key]
    para_range, word_range = _duration_targets(target_duration_sec)
    clean_topic = _PROMPT_PREFIX_RE.sub("", str(topic_prompt or "").strip()).strip()

    if mock or not settings.has_gemini:
        subject = clean_topic or cat_meta["label"]
        if language == "hi":
            script = (
                f"अरे सुनो! {subject} की असली कहानी यही है — उम्मीदें आसमान पर होती हैं, और हकीकत बिल्कुल ज़मीन पर!\n\n"
                "शुरुआत में सब बड़ा आसान और फिल्मी लगता है, लेकिन दो मिनट बाद ही असली ड्रामा शुरू हो जाता है।\n\n"
                "दुनिया के सारे बड़े प्लान आखिर में एक कप चाय और हँसी पर खत्म होते हैं! "
                "टैग करो अपने उस दोस्त को जिसे ये सबसे ज़्यादा सूट करता है!"
            )
        else:
            script = (
                f"Here is the real story about {subject}: expectations start sky high, reality hits in 2 seconds!\n\n"
                "Everyone acts super confident at first, until the first tiny obstacle exposes the whole plan.\n\n"
                "In the end, you just laugh it off and pretend it was always meant to happen. Tag someone who lives this!"
            )
        return {
            "title": (clean_topic[:48] or cat_meta["label"].split(" ", 1)[-1]).strip(),
            "script": script,
            "bgm_mood": cat_meta["bgm"],
        }

    lang_instruction = (
        "Write strictly in natural, punchy conversational HINDI (Devanagari script — e.g. 'अरे भाई, जब मेहमान घर आते हैं...') with authentic everyday Indian phrasing. Use zero character name prefixes or stage directions."
        if language == "hi"
        else "Write strictly in natural, punchy conversational ENGLISH with vivid relatable storytelling. Use zero character name prefixes or stage directions."
    )
    avoid_block = ""
    if previous_scripts:
        snippets = "\n---\n".join(s.strip()[:220] for s in list(previous_scripts)[-3:] if s.strip())
        if snippets:
            avoid_block = (
                "\nDO NOT repeat the angle, opening hook, or jokes from these previous drafts — write a FRESH take:\n"
                f"{snippets}\n"
            )
    if mode == "prompt" and clean_topic:
        core_brief = (
            f"USER TOPIC / IDEA PROMPT:\n\"\"\"\n{clean_topic}\n\"\"\"\n"
            "Build a gripping, fresh, highly shareable single-narrator animated Reel script directly around this idea."
        )
    else:
        core_brief = (
            f"CATEGORY: {cat_meta['label']} ({cat_key})\n"
            f"CREATIVE ANGLE: {cat_meta['guidance']}\n"
            "Pick an original, super-relatable everyday Indian concept (NOT Goa plan and NOT barber katora cut unless asked) that grabs attention in the very first 2 seconds."
        )

    prompt = f"""
You are a viral short-form storytelling writer for animated 2D Instagram Reels (@realsarcastic3151 style).

{core_brief}
{avoid_block}
REQUIREMENTS:
- Target duration: **~{int(target_duration_sec)} seconds** when narrated aloud.
- Length: **{para_range} short punchy paragraphs** totaling roughly **{word_range} words** (blank line between beats).
- Format: **SINGLE NARRATOR storytelling ONLY** (if characters speak, weave their quotes naturally into the narrator's line — no "Person A:" labels).
- {lang_instruction}
- Start with an irresistible scroll-stopping hook line in paragraph 1.
- Ground every paragraph in concrete, vivid everyday Indian locations & physical objects (e.g., living room sofa/fan, barber shop mirror/scissors, kitchen gas stove/chai pan, crowded train coach, office desk/mug) so the 2D animator can draw rich detailed scenes matching every line!
- End with a punchy twist/moral/relatable outro + short natural CTA (like "टैग करो उस दोस्त को..." for funny/sarcasm, or a thoughtful closing line for emotional/moral).
- Set `bgm_mood` to the best fit (e.g. `{cat_meta['bgm']}`).
"""
    client = genai.Client(api_key=settings.gemini_api_key)
    for model_name in ("gemini-3.5-flash", "gemini-3.5-flash-lite", "gemini-2.5-flash"):
        try:
            res = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=GeneratedStoryScript,
                    temperature=0.85,
                ),
            )
            gen = GeneratedStoryScript.model_validate_json(res.text)
            return {
                "title": (gen.title or "2D Story Reel").strip(),
                "script": (gen.script or "").strip(),
                "bgm_mood": gen.bgm_mood or cat_meta["bgm"],
            }
        except Exception as exc:
            logger.warning("Story2D script generation failed on %s: %s", model_name, exc)

    raise RuntimeError("Failed to generate Story2D script across Gemini models.")


def _infer_default_bgm(script_text: str) -> BgmMood:
    low = (script_text or "").lower()
    if any(k in low for k in ("office", "corporate", "emi", "salary", "boss", "meeting", "deadline", "laptop")):
        return "corporate_upbeat"
    if any(k in low for k in ("nani", "school", "bachpan", "yaad", "nostalgia", "bell", "childhood", "puran")):
        return "nostalgia_warm"
    if any(k in low for k in ("shock", "twist", "secret", "mystery", "horror", "dark", "raaz")):
        return "dramatic_reveal"
    return "comedy_quirky"


def _build_mock_plan(
    script_text: str,
    *,
    handle: str,
    language: str,
    voice_gender: str,
    bgm_mood: str,
) -> Story2DReelPlan:
    resolved_bgm: BgmMood = _infer_default_bgm(script_text) if bgm_mood == "auto" else bgm_mood  # type: ignore[assignment]
    if language == "hi":
        scenes = [
            Story2DScene(
                scene_index=1,
                headline_line1="DOSTON KA GOA PLAN",
                headline_line2="= SCIENCE FICTION!",
                highlight_words=["SCIENCE", "FICTION!"],
                narration_text="दोस्तों का गोवा प्लान, दुनिया का सबसे बड़ा साइंस फिक्शन है! <laugh>",
                voice_direction="Playful, cheeky Indian stand-up comedian opening a viral story with a big sarcastic grin and crisp Reel energy",
                background="beach",
                visual_elements=["sunny Goa beach", "ocean waves", "palm tree", "beach umbrella", "SCI-FI starburst"],
                characters=[
                    Story2DCharacter(name="Rohan", x_pct=34, y_pct=75, hair_style="spiky", shirt_color="#FF7A1A", has_glasses=True, expression="happy", pose="both_hands_up"),
                    Story2DCharacter(name="Aman", x_pct=66, y_pct=75, hair_style="cap", shirt_color="#2563EB", cap_color="#EF4444", expression="laugh", pose="wave"),
                ],
                props=[
                    Story2DProp(kind="starburst", x_pct=50, y_pct=36, scale=1.05, delay_frac=0.22, title="SCI-FI!", accent_color="#FFE047"),
                ],
                sfx_cues=[Story2DSfxCue(sfx="pop", at_frac=0.22, volume_db=-5.0)],
                transition_in="pop_zoom",
            ),
            Story2DScene(
                scene_index=2,
                headline_line1="WHATSAPP GROUP:",
                headline_line2="500 MSG IN 1 DAY!",
                highlight_words=["500", "MSG"],
                narration_text="व्हाट्सएप ग्रुप बनता है, नाम रखते हैं गोवा पक्का, और पाँच सौ मैसेज एक दिन में!",
                voice_direction="Excited, hyped-up friend reading rapid group chat chaos, fast upbeat pace with rising amused energy",
                background="dark_bulb",
                visual_elements=["dark room", "hanging glowing yellow bulb", "WhatsApp phone with group chat", "500 unread badge"],
                characters=[
                    Story2DCharacter(name="Rohan", x_pct=22, y_pct=79, scale=0.88, hair_style="spiky", shirt_color="#16A34A", expression="happy", pose="both_hands_up"),
                    Story2DCharacter(name="Aman", x_pct=78, y_pct=79, scale=0.88, hair_style="cap", cap_color="#2563EB", shirt_color="#F59E0B", expression="laugh", pose="both_hands_up"),
                ],
                props=[
                    Story2DProp(
                        kind="whatsapp_phone",
                        x_pct=50,
                        y_pct=44,
                        scale=1.0,
                        delay_frac=0.05,
                        title="GOA PAKKA! (4)",
                        items=["Bhai pakka iss baar!", "Flight book karo aaj!", "Shorts & shades ready!", "500 messages later..."],
                        counter_start=12,
                        counter_end=500,
                        accent_color="#16A34A",
                    ),
                ],
                sfx_cues=[
                    Story2DSfxCue(sfx="whatsapp_ding", at_frac=0.14, volume_db=-6.0),
                    Story2DSfxCue(sfx="whatsapp_ding", at_frac=0.38, volume_db=-6.0),
                    Story2DSfxCue(sfx="tick_up", at_frac=0.58, volume_db=-8.0),
                ],
                transition_in="slide_left",
            ),
            Story2DScene(
                scene_index=3,
                headline_line1="TICKET BOOK KARNE PAR",
                headline_line2="DAADI BEEMAR!",
                highlight_words=["DAADI", "BEEMAR!"],
                narration_text="फिर आती है टिकट बुक करने की बारी! <short pause> और अचानक एक भाई की दादी बीमार हो जाती है। धड़ाम!",
                voice_direction="Suspenseful dramatic buildup that suddenly drops into deadpan disbelief and comedic punch on the last word",
                background="brick_wall",
                visual_elements=["brick wall", "Delhi to Goa flight ticket", "DHADAAM starburst", "daadi excuse speech bubble"],
                characters=[
                    Story2DCharacter(name="Vikram", x_pct=28, y_pct=75, hair_style="spiky", shirt_color="#3B82F6", expression="sweating", pose="both_hands_up"),
                ],
                props=[
                    Story2DProp(kind="ticket_card", x_pct=50, y_pct=34, delay_frac=0.05, title="DELHI TO GOA", subtitle="PRICE: Rs. 8,499"),
                    Story2DProp(kind="starburst", x_pct=50, y_pct=51, delay_frac=0.62, title="DHADAAM!", accent_color="#FFE047", shake_screen=True),
                    Story2DProp(kind="speech_bubble", x_pct=68, y_pct=69, delay_frac=0.36, title="Bhai daadi beemar ho gayi!", tail_dir="left"),
                ],
                sfx_cues=[
                    Story2DSfxCue(sfx="cash", at_frac=0.12, volume_db=-7.0),
                    Story2DSfxCue(sfx="dhadaam", at_frac=0.62, volume_db=-3.0),
                ],
                transition_in="cut",
            ),
            Story2DScene(
                scene_index=4,
                headline_line1="CHHUTTI NAHI MILI",
                headline_line2="AUR SEEN = GAYAB!",
                highlight_words=["SEEN", "GAYAB!"],
                narration_text="दूसरा बोलता है ऑफिस से छुट्टी नहीं मिल रही, <sigh> और तीसरा सिर्फ सीन करके गायब हो जाता है!",
                voice_direction="Mock-annoyed, sarcastic exasperation like imitating lame friend excuses, trailing off with dry deadpan irony",
                background="split_pink_blue",
                visual_elements=["split comparison background", "leave rejected card", "seen ghosted card", "fading friend"],
                characters=[
                    Story2DCharacter(name="Amit", x_pct=27, y_pct=73, hair_style="neat", shirt_color="#7C3AED", expression="sad", pose="idle"),
                    Story2DCharacter(name="Karan", x_pct=73, y_pct=73, hair_style="curly", shirt_color="#64748B", has_glasses=True, expression="neutral", pose="shrug", fade_out_at_frac=0.58),
                ],
                props=[
                    Story2DProp(
                        kind="excuse_cards",
                        x_pct=50,
                        y_pct=41,
                        delay_frac=0.08,
                        items=["EXCUSE #2|LEAVE|REJECTED!|#EF4444", "EXCUSE #3|SEEN!|GHOSTED!|#2563EB"],
                    ),
                ],
                sfx_cues=[
                    Story2DSfxCue(sfx="stamp", at_frac=0.22, volume_db=-5.0),
                    Story2DSfxCue(sfx="ghost_fade", at_frac=0.58, volume_db=-5.0),
                ],
                transition_in="fade",
            ),
            Story2DScene(
                scene_index=5,
                headline_line1="GOA CANCELLED...",
                headline_line2="CHALO MOMOS KHAO!",
                highlight_words=["MOMOS", "KHAO!"],
                narration_text="एंड रिज़ल्ट? गोवा तो नहीं, बस घर के पास वाली मोमोज़ की रेहड़ी! <laugh> टैग करो अपने उस फेक फ्रेंड को!",
                voice_direction="Warm amused chuckle with witty punchline reveal, ending with playful energetic call-to-action",
                background="sunset_street",
                visual_elements=["evening street road", "sunset sky", "Sharma Momos cart", "steaming momos plates"],
                characters=[
                    Story2DCharacter(name="Rohan", x_pct=34, y_pct=76, hair_style="spiky", shirt_color="#FF7A1A", expression="dizzy", pose="shrug"),
                    Story2DCharacter(name="Aman", x_pct=66, y_pct=76, hair_style="cap", cap_color="#EF4444", shirt_color="#2563EB", expression="sad", pose="shrug"),
                ],
                props=[
                    Story2DProp(kind="street_stall", x_pct=50, y_pct=49, scale=1.08, delay_frac=0.06, title="SHARMA MOMOS", accent_color="#DC2626"),
                ],
                sfx_cues=[
                    Story2DSfxCue(sfx="sad_trombone", at_frac=0.18, volume_db=-6.0),
                    Story2DSfxCue(sfx="pop", at_frac=0.72, volume_db=-7.0),
                ],
                transition_in="pop_zoom",
            ),
        ]
        return Story2DReelPlan(
            title="Goa Plan Reality",
            handle=handle,
            language="hi",
            bgm_mood=resolved_bgm,
            voice_gender=voice_gender,  # type: ignore[arg-type]
            caption="Doston ka Goa plan sirf WhatsApp group mein hi complete hota hai… reality mein momos hi naseeb hote hain! Tag karo us fake friend ko.",
            hashtags=["GoaPlan", "FriendsTrip", "HindiReels", "DesiMemes", "DesiSarcasm"],
            cover_text="GOA PLAN = SCI-FI!",
            pinned_comment="Tumhare group mein daadi wala excuse kaun maarta hai? 👇",
            scenes=scenes,
        )

    return Story2DReelPlan(
        title="Quick 2D Story",
        handle=handle,
        language="en",
        bgm_mood=resolved_bgm,
        voice_gender=voice_gender,  # type: ignore[arg-type]
        caption=(script_text or "").strip()[:180],
        hashtags=["RelatableReels", "AnimatedStory", "ComedyReel", "EverydayLife", "ViralShort"],
        cover_text="STORY TIME!",
        pinned_comment="Which part felt too real? Comment below!",
        scenes=[
            Story2DScene(
                scene_index=1,
                headline_line1="REALITY CHECK",
                headline_line2="VS EXPECTATIONS!",
                highlight_words=["REALITY", "EXPECTATIONS!"],
                narration_text=(script_text or "When your big plan meets reality!").strip()[:220],
                voice_direction="Playful, expressive storyteller with lively comedic timing and relatable Reel energy",
                background="pastel_cream",
                visual_elements=["clean comic stage", "BOOM starburst"],
                characters=[Story2DCharacter(name="Alex", x_pct=50, y_pct=75, expression="shocked", pose="both_hands_up")],
                props=[Story2DProp(kind="starburst", x_pct=50, y_pct=38, title="BOOM!", shake_screen=True)],
                sfx_cues=[Story2DSfxCue(sfx="pop", at_frac=0.15)],
                transition_in="pop_zoom",
            )
        ],
    )


def _sanitize_plan(plan: Story2DReelPlan, *, narration_mode: str = "narrator") -> Story2DReelPlan:
    for sc in plan.scenes:
        if sc.background_svg:
            sc.background_svg = sanitize_custom_svg(sc.background_svg)
        for pr in sc.props:
            if pr.kind == "custom_svg" or pr.svg_markup:
                pr.svg_markup = sanitize_custom_svg(pr.svg_markup)
        if narration_mode != "dialogue":
            if sc.dialogue and not (sc.narration_text or "").strip():
                sc.narration_text = " ".join(
                    (t.text or "").strip() for t in sc.dialogue if (t.text or "").strip()
                ).strip()
            sc.dialogue = []
    if narration_mode != "dialogue":
        plan.speaker_voices = []
    else:
        dedup_voices = []
        seen_speakers: set[str] = set()
        for sv in plan.speaker_voices:
            key = (sv.speaker or "").strip().lower()
            if not key or key in seen_speakers:
                continue
            seen_speakers.add(key)
            dedup_voices.append(sv)
            if len(dedup_voices) >= 2:
                break
        plan.speaker_voices = dedup_voices
    clean_tags: list[str] = []
    seen: set[str] = set()
    for t in plan.hashtags:
        tok = re.sub(r"[^A-Za-z0-9_]", "", str(t).lstrip("#"))
        if len(tok) >= 2 and tok.lower() not in seen:
            seen.add(tok.lower())
            clean_tags.append(tok)
        if len(clean_tags) >= 5:
            break
    plan.hashtags = clean_tags
    return plan


def plan_story2d_from_script(
    settings: Settings,
    script_text: str,
    *,
    handle: str = "@realsarcastic3151",
    language: str = "hi",
    voice_gender: str = "male",
    bgm_mood: str = "auto",
    art_mode: str = "pro",
    narration_mode: str = "narrator",
    target_duration_sec: int = 45,
    mock: bool = False,
) -> Story2DReelPlan:
    """Convert any raw story/comedy/relatable script into a structured 2D animated Reel plan."""
    clean_script = (script_text or "").strip()
    if not clean_script:
        raise ValueError("Script text cannot be empty.")

    if mock or not settings.has_gemini:
        return _sanitize_plan(
            _build_mock_plan(
                clean_script,
                handle=handle,
                language=language,
                voice_gender=voice_gender,
                bgm_mood=bgm_mood,
            ),
            narration_mode=narration_mode,
        )

    lang_rule = (
        "Write `narration_text` in crisp natural HINDI (Devanagari script — e.g. 'दोस्तों का गोवा प्लान, दुनिया का सबसे बड़ा साइंस फिक्शन है!') so Hindi TTS pronounces every word perfectly. Keep `headline_line1`/`headline_line2` in punchy ROMAN HINDI / HINGLISH ALL-CAPS (e.g. 'DOSTON KA GOA PLAN', '= SCIENCE FICTION!')."
        if language == "hi"
        else "Write `narration_text` in crisp natural conversational ENGLISH and headlines in punchy ALL-CAPS."
    )
    bgm_rule = (
        f"Set `bgm_mood` to '{bgm_mood}'."
        if bgm_mood != "auto"
        else "Choose the best `bgm_mood` from: comedy_quirky, corporate_upbeat, nostalgia_warm, dramatic_reveal."
    )
    voice_mode_rule = (
        "11. **SINGLE NARRATOR STORYTELLING ONLY (`narration_mode='narrator'`):**\n"
        "   - Leave `speaker_voices` as `[]` and every scene's `dialogue` as `[]`.\n"
        "   - Write ALL spoken lines into `scene.narration_text` as ONE charismatic Indian storyteller narrating the entire story (including quoting characters inside the storytelling line with playful energy, vivid per-scene `voice_direction`, and occasional `<laugh>`, `<sigh>`, `<gasp>`, or `<short pause>`)."
        if narration_mode != "dialogue"
        else "11. **2-SPEAKER CHARACTER DIALOGUE (`speaker_voices` & `dialogue`):**\n"
        "   - Whenever the script involves two characters talking (e.g., Customer vs Barber, Mummy vs Beta, Boss vs Employee, Trainer vs Me), define **EXACTLY 2 `speaker_voices`** on the plan with contrasting voices (e.g., `Puck` for young/anxious/narrator, `Charon` or `Orus` for deep/boisterous male, `Aoede` or `Kore` for female).\n"
        "   - Populate `scene.dialogue` with 1–2 crisp back-and-forth turns per scene (each with `speaker`, Devanagari Hindi/English `text`, and vivid `voice_direction`), match `character.name` on screen to those exact speaker names so the right character lip-syncs, and still fill `scene.narration_text` as a concise fallback line."
    )

    scene_range, _word_range = _duration_targets(target_duration_sec)
    prompt = f"""
You are a viral 2D flat-vector cartoon Reel director (like @realsarcastic3151 animated story Reels in 1080x1920 vertical format).
Convert the user's script below into a hilarious, punchy, visually varied **{scene_range} scene** animated 2D Reel plan targeting **~{int(target_duration_sec)} seconds**!

USER SCRIPT:
\"\"\"
{clean_script}
\"\"\"

STRICT LITERAL VISUAL-TO-NARRATION FIDELITY & FULL-DETAIL ART DIRECTION:
1. Keep the user's exact jokes, beats, and punchlines — break them into **{scene_range} punchy, visually dynamic scenes** paced cleanly for **~{int(target_duration_sec)} seconds total** so visuals, environments, character poses, and animated props change with every single beat of the narration!
2. {lang_rule}
3. {bgm_rule} Set `handle` to '{handle}' and `voice_gender` to '{voice_gender}'.
4. **`visual_elements` INVENTORY RULE (ZERO MISSING OBJECTS):**
   - For EVERY scene, populate `visual_elements` FIRST with an explicit checklist of: (a) the exact physical location/room mentioned or implied in `narration_text`, AND (b) EVERY physical object, food item, vehicle, tool, furniture piece, gadget, or gag the narrator mentions.
   - **EVERY SINGLE item listed in `visual_elements` MUST visibly appear on screen** via `background`/`background_svg`, `props` (built-in or bespoke `custom_svg`), or `characters`. Never skip or replace a narrated object with a generic card!
5. **FULL-DETAIL ENVIRONMENTAL BACKGROUNDS (NEVER LAZY BLANK WALLS):**
   - Pick the exact detailed preset matching where the scene takes place:
     - House / living room / drawing room → `home_warm` (detailed Indian living room: window with curtains, spinning ceiling fan, sofa with cushions, wall clock, framed photo, glowing lamp, potted plant, rug)
     - Barber shop / salon / haircut → `barber_shop` (lit vanity mirror, rotating barber pole, salon counter with scissors/comb/spray/powder, barber chair, "MEN'S SALON" sign, checkered floor)
     - Bedroom / waking up / sleeping → `bedroom` (bed, pillow, quilt, curtained window, bedside lamp, wall clock, wardrobe, rug)
     - Kitchen / cooking / chai making → `kitchen` (ceramic tiles, spice shelf, gas stove with steaming chai pan, window, fridge, checkered floor)
     - Cafe / chai tapri / dhaba snack → `cafe_shop` (striped awning, menu chalkboard, hanging bulbs, steaming kettle & cutting chai glasses)
     - Gym / workout → `gym` (mirror wall, dumbbell rack, barbell bench, fitness poster, spotlights, rubber floor)
     - Bazaar / street market / shopping → `street_market` (colorful striped shop awnings, festive fairy lights, shop signboards, street paving)
     - Hospital / doctor / clinic → `hospital_clinic` (red cross badge, pulsing green ECG heartbeat monitor, blinds window, medical cabinet)
     - Train station / railway platform → `train_station` (canopy roof, yellow station signboard, hanging clock, blue Express train coach, yellow platform line)
     - Office / corporate desk / meeting → `office_navy` (glass skyline window, whiteboard with rising chart, wall clock, lights, plant, desk & monitor)
     - School / college / classroom → `classroom` (green chalkboard with chalk doodles, barred sunny window, wall clock, notice board, teacher desk)
     - Beach / Goa → `beach` | Daytime outdoor park → `sky_blue` | Evening road/street → `sunset_street` | Night city → `night_city` | Dramatic spotlight → `dark_bulb` | Split A-vs-B comparison → `split_pink_blue`.
   - **FORBIDDEN:** NEVER lazily pick plain `pastel_cream` or `brick_wall` when the narrator describes a real physical place! Also NEVER repeat the same `background` preset twice in one Reel unless the story explicitly returns to that exact room — vary across presets or author bespoke `background_svg`.
   - **BESPOKE `background="custom_svg"`:** Whenever a scene is set somewhere NOT listed above (e.g., wedding mandap, crowded metro coach, rooftop terrace, highway dhaba, traffic jam, exam hall, rainy street, bathroom, terrace kite flying) OR needs specific narrated room details (broken AC, birthday banners, rain outside the window, messy room piles), set `background="custom_svg"` and author a **rich multi-layered flat-vector `<svg viewBox="0 0 1080 1920" width="1080" height="1920">`** containing **at least 8–12 architectural/environmental elements** (sky/wall gradient, floor horizon at `y=1480..1540` with tiles/rug/road, windows/doors, furniture/counters, wall signs/posters, lighting fixtures, ambient details, bold `5px` `#151515` comic outlines). Keep the top band `y=0..330` uncluttered so the bold headline stays crisp and readable. NO scripts, NO event handlers, NO `<foreignObject>`.
6. **NO OVERLAPPING ELEMENTS** on the 1080x1920 canvas:
   - Top headline occupies 5%–20% height (max 5 words per line, ALL-CAPS, include 1–3 words in `highlight_words`).
   - Props sit in the MIDDLE zone (`y_pct` between 32 and 55). Include **2–4 staggered props per scene** whenever multiple objects are narrated, spreading compact props horizontally (e.g. `x_pct=28` & `72`, or `25`, `52`, `78`) and timing each prop's `delay_frac` to pop in right when the narrator mentions that exact object!
   - **WIDE CENTERPIECE PROPS (`x_pct: 50`):** Any wide prop (`whatsapp_phone`, `laptop_counter`, `comparison_cards`, `excuse_cards`, `orbit_cycle`, `street_stall`, `ticket_card`) MUST stay centered at `x_pct: 50` — NEVER push it off to the side next to another big prop! If adding a 2nd prop in the same scene, use a compact `starburst` or `speech_bubble` staggered cleanly at a non-overlapping `y_pct` / `delay_frac`.
   - Characters sit in the LOWER zone (`y_pct` between 72 and 80, `x_pct`: single=50 or 28; pair=32 & 68; phone flanked=22 & 78).
7. **DRAW EVERY NARRATED OBJECT WITH ANIMATED PROPS (`custom_svg` + built-in UI props):**
   - Built-in props (for digital/card/impact moments — never repeat consecutively):
     - `whatsapp_phone`: group chats / messaging (`title`, `items` = 3-4 short chat lines, `counter_start`/`counter_end` for unread badge).
     - `laptop_counter`: office problems / work / coding (`items` = up to 4 short alert pills, `counter_start`/`counter_end`).
     - `comparison_cards`: A vs B contrast (`items` = ["LEFT_TITLE|LEFT_BIG|LEFT_SUB|X", "RIGHT_TITLE|RIGHT_BIG|RIGHT_SUB|"]).
     - `orbit_cycle`: endless loop / meetings / procrastination (`items` = 3 short `"TITLE|SUB|#HEX"` items).
     - `thought_bubbles`: overthinking / daydreaming (`title` = desk item, `items` = 3 short thought bubbles).
     - `alarm_clock`: morning / late / deadline (`title` = `"5:30"` or `"5:30 AM"`, short `subtitle` `<= 10 chars` like `"UTH!!"` or `"SNOOZE!"`).
     - `ticket_card`: flight / bill / EMI / price shock (`title` = "DELHI TO GOA", `subtitle` = "PRICE: Rs. 8,499").
     - `speech_bubble`: character dialogue line (`title` = short line, `tail_dir` = left/right).
     - `starburst`: punchline slam like `"DHADAAM!"`, `"SCI-FI!"`, `"BOOM!"` (`shake_screen: true` on big impacts!).
     - `street_stall`: momos/chai/tapri street cart ending (`title` = "SHARMA MOMOS").
     - `excuse_cards`: 2 split cards (`items` = ["EXCUSE #2|LEAVE|REJECTED!|#EF4444", "EXCUSE #3|SEEN!|GHOSTED!|#2563EB"]). MUST use 4 pipe-separated parts `"TOP|MID|BOT|#HEX"` or 2 parts `"TOP|MID"` — NEVER put a `#HEX` color in the 2nd slot!
   - **Bespoke `custom_svg` props (ACTIVELY USE FOR EVERY NARRATED PHYSICAL OBJECT):** Whenever the narrator mentions a physical item (scissors, electric trimmer, barber mirror reflection, steaming chai cup, flying chappal, scooter/bike, exam paper, suitcase, dumbbell, stethoscope, umbrella, cake, tiffin box, broken fan, smartphone, remote, plate of pakoras, etc.), draw it with `kind="custom_svg"` using a detailed multi-shape flat-vector `<svg viewBox="0 0 560 420" width="560" height="420">` (`5px` `#151515` comic outlines, vibrant fills, highlights, drop shadow ellipse, NO scripts/events/`<foreignObject>`). Keep all shapes inside safe padding `x=30..530, y=30..390`, keep any `<text>` short (1–3 words, `font-size <= 24`, `text-anchor="middle"`), never wider than 70% of its inner box, and prefer clear visual illustrations over cramped text.
   - **Animate every prop with `motion`:** pick the best living motion from `float`, `bounce`, `shake`, `swing`, `slide_right`, `slide_left`, `pulse`, `static` (e.g., `shake` for buzzing trimmer/ringing phone/anger, `bounce` for excited food/surprise, `swing` for hanging scissors/chappal/clock, `slide_right`/`slide_left` for vehicles/entering objects, `pulse` for glowing alerts/heartbeat).
8. **CHARACTER ACTING & EXPRESSIONS:**
   - Give characters distinct outfits, hair styles (`spiky`, `cap`, `curly`, `neat`, `bun`, `ponytail`, `bald`), and accessories (`has_glasses`, `has_tie`, `has_id_badge`, `has_mustache`).
   - Use `fade_out_at_frac: 0.55` when a friend ghosts/disappears!
   - Match `expression` (`happy`, `laugh`, `shocked`, `sweating`, `sad`, `angry`, `dizzy`, `smug`, `neutral`) and ALL 9 poses (`wave`, `both_hands_up`, `shrug`, `arms_crossed`, `point_right`, `point_left`, `facepalm`, `desk_sit`, `idle`).
9. **SOUND EFFECTS (`sfx_cues`):** Add 1–3 crisp cues per scene using ONLY:
   `pop`, `whatsapp_ding`, `dhadaam`, `alarm`, `ghost_fade`, `boing`, `whoosh`, `tick_up`, `sad_trombone`, `chime`, `sparkle`, `stamp`, `sigh`, `keyboard`, `cash`, `record_scratch`, `clock_tick`.
   Sync `at_frac` to match the prop's `delay_frac` or punchline moment!
10. Also populate `caption` (Roman Hindi/English relatable caption), `hashtags` (5 niche tags without `#`), `cover_text` (short 3-word cover text), and `pinned_comment`.
11. **EXPRESSIVE VOICE ACTING (`voice_direction` & inline cues):**
   - For EVERY scene, write a vivid, scene-specific English `voice_direction` matching the exact emotion (e.g., cheeky sarcastic opener, hyped-up rapid chat energy, dramatic suspense + deadpan punchline, exasperated imitation of lame excuses, warm amused chuckle outro).
   - Sparingly place supported inline vocal tags inside `narration_text` or `dialogue[].text` ONLY where they heighten comedy or emotion: `<laugh>`, `<sigh>`, `<gasp>`, `<short pause>` (at most 1 tag per turn; never overuse).
12. **ART MODE (`art_mode="{art_mode}"`):** Keep bold flat-vector comic clarity, saturated harmonious palettes, crisp `5px` `#151515` outlines, and zero cluttered overlap between background focal objects and foreground props.
{voice_mode_rule}
"""
    client = genai.Client(api_key=settings.gemini_api_key)
    model_order = (
        ["gemini-3.8-flash", "gemini-3.5-flash", "gemini-3.5-flash-lite", "gemini-2.5-flash"]
        if art_mode == "pro"
        else [settings.gemini_text_model, "gemini-3.5-flash", "gemini-3.5-flash-lite", "gemini-2.5-flash"]
    )
    for model_name in dict.fromkeys(model_order):
        if not model_name:
            continue
        try:
            res = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=Story2DReelPlan,
                    temperature=0.55,
                    max_output_tokens=24576,
                ),
            )
            plan = Story2DReelPlan.model_validate_json(res.text)
            plan.handle = handle
            plan.language = "hi" if language == "hi" else "en"
            return _sanitize_plan(plan, narration_mode=narration_mode)
        except Exception as exc:
            logger.warning("Story2D director failed on %s: %s", model_name, exc)

    logger.warning("Falling back to mock Story2D plan because all Gemini models failed.")
    return _sanitize_plan(
        _build_mock_plan(
            clean_script,
            handle=handle,
            language=language,
            voice_gender=voice_gender,
            bgm_mood=bgm_mood,
        ),
        narration_mode=narration_mode,
    )

"""Gemini AI Director converting any raw script/topic into a 2D HTML/CSS/SVG Story Reel Plan."""

from __future__ import annotations

import logging
import re

from google import genai
from google.genai import types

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

    prompt = f"""
You are a viral 2D flat-vector cartoon Reel director (like @realsarcastic3151 animated story Reels in 1080x1920 vertical format).
Convert the user's script below into a hilarious, punchy, visually varied **6 to 7 scene** animated 2D Reel plan!

USER SCRIPT:
\"\"\"
{clean_script}
\"\"\"

STRICT ART DIRECTION & LAYOUT RULES:
1. Keep the user's exact jokes, beats, and punchlines — break them into **6 to 7 punchy, visually dynamic scenes (3.5–6 seconds of narration each)** so visuals, backgrounds, character poses, and animated props change rapidly with every single beat of the narration!
2. {lang_rule}
3. {bgm_rule} Set `handle` to '{handle}' and `voice_gender` to '{voice_gender}'.
4. **NO OVERLAPPING ELEMENTS** on the 1080x1920 canvas:
   - Top headline occupies 5%–20% height (max 5 words per line, ALL-CAPS, include 1–3 words in `highlight_words`).
   - Props sit in the MIDDLE zone (`y_pct` between 32 and 52). Encourage **2 staggered props per scene** where helpful (e.g., main visual prop at `delay_frac: 0.06`, reaction `speech_bubble` at `delay_frac: 0.38`, or punchline `starburst` at `delay_frac: 0.65`) positioned cleanly without overlapping each other or characters so the 2D animation evolves with the narration!
   - Characters sit in the LOWER zone (`y_pct` between 72 and 80, `x_pct`: single=50 or 28; pair=32 & 68; phone flanked=22 & 78).
5. **MATCH PROP TYPES TO STORY BEATS** (vary across scenes — never repeat the same background or prop consecutively!):
   - `whatsapp_phone`: group chats / messaging (`title`, `items` = 3-4 short chat lines, `counter_start`/`counter_end` for unread badge).
   - `laptop_counter`: office problems / work / coding (`items` = up to 4 short red/orange/blue alert pills, `counter_start`/`counter_end`).
   - `comparison_cards`: A vs B contrast (`items` = ["LEFT_TITLE|LEFT_BIG|LEFT_SUB|X", "RIGHT_TITLE|RIGHT_BIG|RIGHT_SUB|"]).
   - `orbit_cycle`: endless loop / meetings / procrastination (`items` = 3 short `"TITLE|SUB|#HEX"` items).
   - `thought_bubbles`: overthinking / daydreaming (`title` = desk item like "TIFFIN", `items` = 3 short thought bubbles).
   - `alarm_clock`: morning / late / deadline (`title` = "6:30 AM", `subtitle` = "UTH!!").
   - `ticket_card`: flight / bill / EMI / price shock (`title` = "DELHI TO GOA", `subtitle` = "PRICE: Rs. 8,499").
   - `speech_bubble`: character dialogue line (`title` = short line, `tail_dir` = left/right).
   - `starburst`: punchline slam like `"DHADAAM!"`, `"SCI-FI!"`, `"BOOM!"` (`shake_screen: true` on big impacts!).
   - `street_stall`: momos/chai/tapri street cart ending (`title` = "SHARMA MOMOS").
   - `excuse_cards`: 2 split cards (`items` = ["EXCUSE #2|LEAVE|REJECTED!|#EF4444", "EXCUSE #3|SEEN!|GHOSTED!|#2563EB"]). MUST use 4 pipe-separated parts `"TOP|MID|BOT|#HEX"` or 2 parts `"TOP|MID"` — NEVER put a `#HEX` color in the 2nd slot!
   - `custom_svg`: simple flat-vector `<svg viewBox="0 0 400 300">...</svg>` ONLY if no built-in prop fits (no scripts/events).
6. **CHARACTER ACTING & EXPRESSIONS:**
   - Give characters distinct outfits, hair styles (`spiky`, `cap`, `curly`, `neat`, `bun`, `ponytail`), optional `has_glasses`/`has_tie`/`has_id_badge`.
   - Use `fade_out_at_frac: 0.55` when a friend ghosts/disappears!
   - Match `expression` (`happy`, `laugh`, `shocked`, `sweating`, `sad`, `angry`, `dizzy`, `smug`) and `pose` (`wave`, `both_hands_up`, `shrug`, `arms_crossed`, `idle`).
7. **SOUND EFFECTS (`sfx_cues`):** Add 1–3 crisp cues per scene using ONLY:
   `pop`, `whatsapp_ding`, `dhadaam`, `alarm`, `ghost_fade`, `boing`, `whoosh`, `tick_up`, `sad_trombone`, `chime`, `sparkle`, `stamp`, `sigh`, `keyboard`, `cash`, `record_scratch`, `clock_tick`.
   Sync `at_frac` to match the prop's `delay_frac` or punchline moment!
8. Also populate `caption` (Roman Hindi/English relatable caption), `hashtags` (5 niche tags without `#`), `cover_text` (short 3-word cover text), and `pinned_comment`.
9. **EXPRESSIVE VOICE ACTING (`voice_direction` & inline cues):**
   - For EVERY scene, write a vivid, scene-specific English `voice_direction` matching the exact emotion (e.g., cheeky sarcastic opener, hyped-up rapid chat energy, dramatic suspense + deadpan punchline, exasperated imitation of lame excuses, warm amused chuckle outro).
   - Sparingly place supported inline vocal tags inside `narration_text` or `dialogue[].text` ONLY where they heighten comedy or emotion: `<laugh>`, `<sigh>`, `<gasp>`, `<short pause>` (at most 1 tag per turn; never overuse).
10. **PRO CUSTOM-SVG BACKGROUNDS & BESPOKE OBJECTS (`art_mode="{art_mode}"`):**
   - When the story happens in a unique setting not covered by standard presets (e.g., barber salon, gym, wedding hall, Indian train, doctor clinic, kitchen, hostel room), set `background="custom_svg"` and author a crisp, colorful, flat-vector `background_svg` (`<svg viewBox="0 0 1080 1920" width="1080" height="1920">...`) with bold `5px` `#151515` comic outlines, a clean floor horizon at `y=1480..1540`, and an uncluttered top band (`y=0..330`) so the headline stays super readable. NO scripts, NO event handlers, NO `<foreignObject>`.
   - For unique foreground objects (e.g., giant scissors, electric trimmer, barber mirror, hair pile, dumbbell, cricket bat, scooter), use `kind="custom_svg"` with bold flat-vector `<svg viewBox="0 0 560 420" width="560" height="420">` (`5px` `#151515` strokes, vibrant fills, centered cleanly, NO scripts/events).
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

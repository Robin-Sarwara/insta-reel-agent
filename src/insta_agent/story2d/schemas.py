"""Pydantic v2 schemas and SVG sanitizer for the 2D HTML/CSS/SVG Story Reel Engine."""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, Field

HairStyle = Literal["spiky", "cap", "curly", "neat", "bun", "ponytail", "bald"]
VoiceName = Literal["Puck", "Charon", "Orus", "Fenrir", "Aoede", "Kore", "Leda", "Zephyr"]
Expression = Literal["happy", "laugh", "shocked", "sweating", "sad", "angry", "dizzy", "smug", "neutral"]
Pose = Literal["wave", "both_hands_up", "shrug", "arms_crossed", "point_right", "point_left", "facepalm", "desk_sit", "idle"]
PropKind = Literal[
    "whatsapp_phone",
    "laptop_counter",
    "comparison_cards",
    "orbit_cycle",
    "thought_bubbles",
    "alarm_clock",
    "ticket_card",
    "speech_bubble",
    "starburst",
    "street_stall",
    "excuse_cards",
    "custom_svg",
]
SfxName = Literal[
    "pop",
    "whatsapp_ding",
    "dhadaam",
    "alarm",
    "ghost_fade",
    "boing",
    "whoosh",
    "tick_up",
    "sad_trombone",
    "chime",
    "sparkle",
    "stamp",
    "sigh",
    "keyboard",
    "cash",
    "record_scratch",
    "clock_tick",
]
PropMotion = Literal["float", "bounce", "shake", "swing", "slide_right", "slide_left", "pulse", "static"]
BackgroundName = Literal[
    "beach",
    "dark_bulb",
    "brick_wall",
    "split_pink_blue",
    "sunset_street",
    "office_navy",
    "pastel_cream",
    "sky_blue",
    "classroom",
    "home_warm",
    "night_city",
    "barber_shop",
    "bedroom",
    "kitchen",
    "cafe_shop",
    "gym",
    "street_market",
    "hospital_clinic",
    "train_station",
    "custom_svg",
]
BgmMood = Literal["comedy_quirky", "corporate_upbeat", "nostalgia_warm", "dramatic_reveal"]
TransitionIn = Literal["cut", "pop_zoom", "slide_left", "fade"]

_SCRIPT_TAG_RE = re.compile(r"<\s*(script|foreignObject|iframe|object|embed)\b[^>]*>.*?<\s*/\s*\1\s*>", re.IGNORECASE | re.DOTALL)
_SELF_CLOSING_BAD_RE = re.compile(r"<\s*(script|foreignObject|iframe|object|embed)\b[^>]*/?\s*>", re.IGNORECASE)
_EVENT_ATTR_RE = re.compile(r"\s+on[a-z]+\s*=\s*(?:\"[^\"]*\"|'[^']*'|[^\s>]+)", re.IGNORECASE)
_JS_URI_RE = re.compile(r"(?:href|xlink:href|src)\s*=\s*([\"'])\s*javascript:[^\"']*\1", re.IGNORECASE)


def sanitize_custom_svg(raw_svg: str) -> str:
    """Strip executable tags, inline event handlers, and javascript: URIs from LLM-generated SVG."""
    if not raw_svg:
        return ""
    cleaned = _SCRIPT_TAG_RE.sub("", str(raw_svg))
    cleaned = _SELF_CLOSING_BAD_RE.sub("", cleaned)
    cleaned = _EVENT_ATTR_RE.sub("", cleaned)
    cleaned = _JS_URI_RE.sub("", cleaned)
    return cleaned.strip()[:45000]


class Story2DCharacter(BaseModel):
    name: str = Field(default="Hero", description="Character label")
    x_pct: float = Field(default=50.0, ge=12.0, le=88.0)
    y_pct: float = Field(default=74.0, ge=52.0, le=86.0)
    scale: float = Field(default=1.0, ge=0.65, le=1.35)
    hair_style: HairStyle = "spiky"
    shirt_color: str = "#FF7A1A"
    pants_color: str = "#475569"
    skin_color: str = "#F5C6A5"
    cap_color: str = "#EF4444"
    has_glasses: bool = False
    has_tie: bool = False
    has_id_badge: bool = False
    has_mustache: bool = False
    expression: Expression = "happy"
    pose: Pose = "wave"
    fade_out_at_frac: float = Field(default=0.0, ge=0.0, le=1.0, description="0.0 = stay solid; >0 fades character out like a ghost")
    speak: bool = True


class Story2DProp(BaseModel):
    kind: PropKind
    x_pct: float = Field(default=50.0, ge=10.0, le=90.0)
    y_pct: float = Field(default=41.0, ge=18.0, le=78.0)
    scale: float = Field(default=1.0, ge=0.5, le=1.4)
    delay_frac: float = Field(default=0.08, ge=0.0, le=0.85)
    title: str = ""
    subtitle: str = ""
    items: list[str] = Field(default_factory=list)
    accent_color: str = "#FFE047"
    counter_start: int = 0
    counter_end: int = 0
    shake_screen: bool = False
    motion: PropMotion = "float"
    tail_dir: Literal["left", "right", "bottom"] = "left"
    svg_markup: str = ""


class Story2DSfxCue(BaseModel):
    sfx: SfxName
    at_frac: float = Field(default=0.1, ge=0.0, le=0.95)
    volume_db: float = Field(default=-6.0, ge=-18.0, le=0.0)


class SpeakerVoiceProfile(BaseModel):
    speaker: str = Field(description="Character/speaker name, e.g. 'Customer' or 'Barber'")
    voice_name: VoiceName = "Puck"


class Story2DDialogueTurn(BaseModel):
    speaker: str = Field(description="Exact speaker name matching `speaker_voices`")
    text: str = Field(description="Spoken Hindi Devanagari or English line (optional <laugh>/<sigh>/<gasp>/<short pause>)")
    voice_direction: str = Field(default="", description="Acting emotion & delivery style for this turn")


class Story2DScene(BaseModel):
    scene_index: int = Field(ge=1)
    headline_line1: str = Field(description="Short punchy ALL-CAPS Hinglish/English top headline line 1 (max 5 words)")
    headline_line2: str = Field(default="", description="Short punchy ALL-CAPS line 2 (max 5 words)")
    highlight_words: list[str] = Field(default_factory=list, description="1-3 words from headline to highlight in gold/coral")
    narration_text: str = Field(description="Natural spoken Hindi Devanagari (if language=hi) or English line for TTS voiceover")
    voice_direction: str = Field(
        default="",
        description="Concise acting & emotion direction for expressive TTS (e.g. 'Playful sarcastic Indian storyteller with energetic grin and crisp Reel pacing')",
    )
    dialogue: list[Story2DDialogueTurn] = Field(
        default_factory=list,
        description="Optional 1-2 speaker dialogue turns for this scene; overrides narration_text when non-empty",
    )
    visual_elements: list[str] = Field(
        default_factory=list,
        description="Explicit checklist of the exact physical setting + EVERY object/prop mentioned in this scene's narration that MUST be visibly drawn on screen",
    )
    background: BackgroundName = "pastel_cream"
    background_svg: str = Field(
        default="",
        description="Optional bespoke flat-vector <svg viewBox='0 0 1080 1920'> scene background when custom setting fits better than standard presets",
    )
    bg_color_a: str = ""
    bg_color_b: str = ""
    characters: list[Story2DCharacter] = Field(default_factory=list)
    props: list[Story2DProp] = Field(default_factory=list)
    sfx_cues: list[Story2DSfxCue] = Field(default_factory=list)
    transition_in: TransitionIn = "pop_zoom"


class Story2DReelPlan(BaseModel):
    title: str
    handle: str = "@realsarcastic3151"
    language: Literal["hi", "en"] = "hi"
    bgm_mood: BgmMood = "comedy_quirky"
    voice_gender: Literal["male", "female"] = "male"
    speaker_voices: list[SpeakerVoiceProfile] = Field(
        default_factory=list,
        description="Up to 2 distinct voice profiles for multi-speaker dialogue",
    )
    caption: str = ""
    hashtags: list[str] = Field(default_factory=list)
    cover_text: str = ""
    pinned_comment: str = ""
    scenes: list[Story2DScene] = Field(min_length=1)

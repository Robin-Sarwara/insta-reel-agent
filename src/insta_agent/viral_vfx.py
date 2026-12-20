"""Studio-grade 60fps Viral VFX & Beat-Drop Engine.

Mimics viral Instagram Reel edit styles across 5 distinct categories:
- `viral_mashup`: All FX combined with randomized beat choreography & bass flutter
- `car_cutout_funk`: Heavy `rembg` 3D floating subject cutout drops + rapid macro beat strobes
- `split_panel_velocity`: 2-panel vertical splits, 2-strip horizontal splits & floating PiP velocity cards
- `stomp_title_strobe`: Letter-by-letter bass-stomp 3D depth typography behind subject + RGB strobe
- `cinema_strip_hype`: 3-bar horizontal cinema strips, X-mask geometric wipes & kinetic word flashes

Every edit automatically detects the track's hardest sub-bass drop (skipping slow
intro tunes), extracts exact kick/beat onsets, and drives real-time bass-reactive
image flutter ("feeling the bass") at 60fps.
"""

from __future__ import annotations

import logging
import math
import random
import subprocess
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Sequence

import cv2
import httpx
import numpy as np
from google import genai
from google.genai import types
from io import BytesIO
from PIL import Image, ImageDraw, ImageFont, ImageOps
from pydantic import BaseModel, Field
from scipy.signal import butter, filtfilt, find_peaks

from insta_agent.audio import search_deezer_audio, search_itunes_audio
from insta_agent.config import Settings, resolve_ffmpeg_exe

logger = logging.getLogger(__name__)

ViralEditStyle = Literal[
    "auto_best",
    "viral_mashup",
    "car_cutout_funk",
    "split_panel_velocity",
    "stomp_title_strobe",
    "cinema_strip_hype",
    "soft_cinema_slowmo",
    "part_flash_glow",
    "lyrical_car_edit",
    "portal_slide_reveal",
]

VIRAL_STYLE_CHOICES: list[tuple[ViralEditStyle, str]] = [
    ("auto_best", "🤖 Auto-Best Smart Mix (AI Picks Best Style)"),
    ("viral_mashup", "💥 Viral Mashup (60fps Cutout + Splits + Bass Flutter)"),
    ("car_cutout_funk", "🔥 3D Cutout Funk Drop (rembg Drop-In + Macro Flashes)"),
    ("split_panel_velocity", "⚡ Split-Panel Velocity (Vertical/Horizontal Splits + PiP)"),
    ("stomp_title_strobe", "🎬 3D Stomp Depth & RGB Strobe (Text Behind Subject)"),
    ("cinema_strip_hype", "🎞️ Cinema Strip & X-Mask Hype (3-Bar Reveals + Wipes)"),
    ("soft_cinema_slowmo", "🌙 Smooth Cinema Slow-Mo (Silky Glides + Crisp Macro Cuts)"),
    ("part_flash_glow", "💡 Part-Flash Glow Edit (Headlight/Grille/Wheel/Glass Pulse)"),
    ("lyrical_car_edit", "🎤 Lyrical Car Edit (Word-by-Word Lyrics + Fast Cuts)"),
    ("portal_slide_reveal", "🌀 Portal Cutout & Ghost-Slide (Diagonal Mask + Flow)"),
]

_GROUND_VEHICLE_KEYWORDS = ("car", "bike", "superbike", "suv", "truck", "auto", "motor", "lambo", "ferrari", "bmw", "porsche", "audi", "mustang", "bugatti", "mclaren", "supra", "gtr", "aston", "nissan", "toyota")


def allowed_viral_styles_for_category(
    category_name: str = "",
    *,
    is_ground_vehicle: bool | None = None,
    include_auto: bool = True,
) -> list[tuple[ViralEditStyle, str]]:
    """Return edit styles compatible with `category_name` (hides car-only `part_flash_glow` on non-vehicles)."""
    cat_low = (category_name or "").strip().lower()
    if is_ground_vehicle is None:
        allow_part_flash = (not cat_low) or any(tok in cat_low for tok in _GROUND_VEHICLE_KEYWORDS)
    else:
        allow_part_flash = bool(is_ground_vehicle)
    out: list[tuple[ViralEditStyle, str]] = []
    for k, lbl in VIRAL_STYLE_CHOICES:
        if k == "auto_best" and not include_auto:
            continue
        if k == "part_flash_glow" and not allow_part_flash:
            continue
        out.append((k, lbl))
    return out


class AutoStyleDecision(BaseModel):
    """AI Vision decision choosing the single highest-impact edit style for uploaded media."""

    selected_style: Literal[
        "viral_mashup",
        "car_cutout_funk",
        "split_panel_velocity",
        "stomp_title_strobe",
        "cinema_strip_hype",
        "soft_cinema_slowmo",
        "part_flash_glow",
        "lyrical_car_edit",
        "portal_slide_reveal",
    ] = "viral_mashup"
    reason: str = Field(default="Balanced high-impact 60fps mix for this media.")
    recommended_grade: ViralGradeMode = "aggressive_auto"
    recommended_flutter: ViralFlutterIntensity = "intense"


def select_best_viral_style_ai(
    settings: Settings,
    *,
    image_paths: Sequence[Path],
    category_name: str = "",
    subject_name: str = "",
    user_instructions: str = "",
    recent_styles: Sequence[str] = (),
    is_ground_vehicle: bool | None = None,
    mock: bool = False,
) -> AutoStyleDecision:
    """Inspect uploaded media & metadata to pick the single BEST edit style (never repeats back-to-back!)."""
    allowed = [k for k, _ in allowed_viral_styles_for_category(category_name, is_ground_vehicle=is_ground_vehicle, include_auto=False)]
    hay = f"{category_name} {subject_name} {user_instructions}".lower()
    is_hero = any(w in hay for w in ("hero", "spider", "batman", "iron", "aveng", "super", "anime", "goku", "gojo", "thor", "joker"))
    is_luxury_calm = any(w in hay for w in ("yacht", "aston", "rolls", "bentley", "soft", "smooth", "slow", "sunset", "peace", "luxury", "manor"))
    is_jet = any(w in hay for w in ("jet", "fighter", "aircraft", "plane", "f-22", "f22", "f-35", "su-57", "rafale"))
    is_travel_or_portrait = any(w in hay for w in ("trip", "mountain", "kasol", "manali", "beach", "travel", "portrait", "wedding", "selfie"))

    def _fallback() -> AutoStyleDecision:
        if is_hero:
            prefs: list[str] = ["portal_slide_reveal", "stomp_title_strobe", "car_cutout_funk", "viral_mashup", "split_panel_velocity"]
            grade: ViralGradeMode = "aggressive_auto"
            flutter: ViralFlutterIntensity = "intense"
            why = "Hero/action subject shines with 3D cutout portal reveal & dramatic depth strobe."
        elif is_luxury_calm:
            prefs = ["soft_cinema_slowmo", "lyrical_car_edit", "portal_slide_reveal", "cinema_strip_hype"]
            grade = "cinematic_travel"
            flutter = "balanced"
            why = "Refined luxury/scenic mood fits silky smooth glides & moody cinema transitions."
        elif is_jet:
            prefs = ["portal_slide_reveal", "stomp_title_strobe", "split_panel_velocity", "cinema_strip_hype", "viral_mashup"]
            grade = "aggressive_auto"
            flutter = "intense"
            why = "Fighter jet energy pops with diagonal cutout reveal, stomp titles & speed splits."
        elif is_travel_or_portrait:
            prefs = ["lyrical_car_edit", "soft_cinema_slowmo", "viral_mashup", "split_panel_velocity"]
            grade = "cinematic_travel"
            flutter = "balanced"
            why = "Travel/portrait set looks best with lyrical pacing, silky fades & balanced motion."
        else:
            prefs = ["part_flash_glow", "viral_mashup", "portal_slide_reveal", "car_cutout_funk", "soft_cinema_slowmo", "split_panel_velocity", "lyrical_car_edit"]
            grade = "aggressive_auto"
            flutter = "intense"
            why = "Ground vehicle set rotates across part-flash glow, cutouts, splits & smooth cinema."

        filtered = [p for p in prefs if p in allowed] or allowed
        recent_set = {str(r).strip() for r in list(recent_styles)[:2]}
        pick = next((p for p in filtered if p not in recent_set), filtered[0])
        return AutoStyleDecision(
            selected_style=pick,  # type: ignore[arg-type]
            reason=why,
            recommended_grade=grade,
            recommended_flutter=flutter,
        )

    if mock or not settings.has_gemini or not image_paths:
        return _fallback()

    img_exts = {".png", ".jpg", ".jpeg", ".webp"}
    valid_imgs = [Path(x) for x in image_paths if Path(x).exists() and Path(x).suffix.lower() in img_exts][:MAX_VIRAL_IMAGES]
    sampled = valid_imgs if len(valid_imgs) <= 4 else [valid_imgs[i] for i in sorted({0, len(valid_imgs) // 3, (2 * len(valid_imgs)) // 3, len(valid_imgs) - 1})]
    thumb_parts: list[object] = []
    for p in sampled:
        try:
            with Image.open(p) as im:
                im = ImageOps.exif_transpose(im).convert("RGB")
                im.thumbnail((448, 448), Image.Resampling.LANCZOS)
                buf = BytesIO()
                im.save(buf, format="JPEG", quality=80)
            thumb_parts.append(types.Part.from_bytes(data=buf.getvalue(), mime_type="image/jpeg"))
        except Exception:
            continue

    recent_str = ", ".join(list(recent_styles)[:4]) or "none"
    allowed_str = ", ".join(allowed)
    has_videos = any(Path(x).suffix.lower() not in img_exts for x in image_paths)
    prompt = f"""
You are an elite viral Instagram Reels Creative Director choosing the SINGLE BEST edit style for the attached media!
Context:
- Category: {category_name or "(auto-detect from images)"}
- Subject / Folder: {subject_name or "(unknown)"}
- User note: {user_instructions or "(none)"}
- Media count: {len(image_paths)} ({'includes video clips' if has_videos else 'photos only'})
- Recently used styles to AVOID repeating: {recent_str}

Allowed `selected_style` choices (pick EXACTLY ONE from this list ONLY): {allowed_str}

Quick style guide:
- `portal_slide_reveal`: #1 for iconic superheroes, anime, fighter jets, bold centered hero silhouettes, and dramatic car cutouts!
- `part_flash_glow`: #1 ONLY for clear crisp cars/bikes/SUVs/trucks with visible headlights, grille, windshield, wheels!
- `soft_cinema_slowmo`: #1 for luxury grand tourers (Aston/Rolls/Bentley), yachts, calm scenic travel, golden hour, elegant moody sets!
- `lyrical_car_edit`: #1 for emotional moody night scenes, rain shots, aesthetic road trips, or storytelling sets!
- `car_cutout_funk`: #1 for aggressive street supercars/superbikes with dramatic dark backgrounds & bass drops!
- `stomp_title_strobe`: #1 for explosive hype reveals, muscle cars, fighter jets, athletes, badass stances!
- `split_panel_velocity`: #1 for 6+ diverse multi-angle action shots (looks crazy when cycling angles)!
- `cinema_strip_hype`: #1 for sleek editorial 3-bar film strips & geometric transitions!
- `viral_mashup`: #1 versatile mixed-style high-energy edit when you want ALL effects blended!

Return JSON matching `AutoStyleDecision` with a crisp 1-sentence `reason`.
"""
    try:
        client = genai.Client(api_key=settings.gemini_api_key)
        res = client.models.generate_content(
            model=settings.gemini_video_editor_model or "gemini-3.8-flash",
            contents=[*thumb_parts, prompt],
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=AutoStyleDecision,
                temperature=0.35,
            ),
        )
        decision = AutoStyleDecision.model_validate_json(res.text)
        if decision.selected_style not in allowed:
            return _fallback()
        return decision
    except Exception as exc:
        logger.warning("AutoStyleDecision failed (%s); using smart heuristic.", exc)
        return _fallback()

# Diverse high-impact beat-drop track pools by subject vibe (rotated so the agent NEVER repeats!)
VIRAL_MUSIC_POOL: tuple[str, ...] = (
    "NEXT! NCTS",
    "FUNK NA MIRA Rezcaze",
    "Dxrk RAVE",
    "Hensonn Flare",
    "Kerosene Crystal Castles",
    "DVRST Close Eyes",
    "Kordhell Live Another Day",
    "MUPP Vendetta",
    "Tokyo Drift Teriyaki Boyz",
    "Memory Reboot VOJ",
    "INTERWORLD METAMORPHOSIS",
    "MoonDeity NEON BLADE",
    "Hensonn Sahara",
    "PlayaPhonk Phonky Town",
)

VIRAL_TRAVEL_MUSIC_POOL: tuple[str, ...] = (
    "Ilahi Mohit Chauhan",
    "Khaabon Ke Parinday",
    "Safarnama Lucky Ali",
    "Midnight City M83",
    "Sooraj Dooba Hai Arijit",
    "Memory Reboot VOJ",
    "Riptide Vance Joy",
    "Daylight David Kushner",
    "Nadaan Parinde Mohit",
    "Phir Se Ud Chala",
)

VIRAL_PORTRAIT_MUSIC_POOL: tuple[str, ...] = (
    "Winning Speech Karan Aujla",
    "Cheques Shubh",
    "Elevated Shubh",
    "Softly Karan Aujla",
    "No Love Shubh",
    "52 Bars Karan Aujla",
    "King Shit Shubh",
    "Memory Reboot VOJ",
    "Still Rollin Shubh",
    "Sweater Weather",
)

VIRAL_SOFT_SLOWMO_MUSIC_POOL: tuple[str, ...] = (
    "Snowfall Oneheart",
    "Memory Reboot Slowed VOJ",
    "Sunsetz Cigarettes After Sex",
    "Apocalypse Cigarettes After Sex",
    "Resonance HOME",
    "After Dark Mr Kitty",
    "Sparks Coldplay",
    "Night We Met Lord Huron",
    "Midnight City M83",
    "Bloom Paper Kites",
)

VIRAL_LYRICAL_CAR_MUSIC_POOL: tuple[str, ...] = (
    "After Dark Mr Kitty",
    "Sweater Weather The Neighbourhood",
    "Starboy The Weeknd",
    "I Wanna Be Yours Arctic Monkeys",
    "Night Changes One Direction",
    "Daylight David Kushner",
    "Die For You The Weeknd",
    "Blinding Lights The Weeknd",
    "Ilahi Mohit Chauhan",
    "Khaabon Ke Parinday",
)

ViralGradeMode = Literal["aggressive_auto", "cinematic_travel", "clean_portrait"]
ViralFlutterIntensity = Literal["intense", "balanced"]


class ViralTitleOption(BaseModel):
    """One scene-matched punchy uppercase title pair for the 60fps Viral VFX engine."""

    title_main: str = Field(description="1-2 short uppercase words for giant 3D depth stomp & drop hero (max 14 chars).")
    title_sub: str = Field(description="1-2 short uppercase words below main title (max 18 chars).")
    outro_main: str = Field(default="", description="Optional 1-2 word outro punch (defaults to title_main).")
    outro_sub: str = Field(default="PURE VIBES", description="Short uppercase outro tagline.")


class ViralCreativeBrief(BaseModel):
    """Gemini Vision creative plan adapting the 60fps Viral VFX engine to ANY subject/photos."""

    detected_category: Literal["auto", "travel", "portrait", "fitness", "lifestyle", "nature", "event"] = "lifestyle"
    scene_description: str = Field(default="", description="One crisp sentence describing what is in the uploaded images.")
    title_options: list[ViralTitleOption] = Field(default_factory=list, description="Exactly 3 distinct punchy title pairs matching these images.")
    recommended_songs: list[str] = Field(default_factory=list, description="Exactly 3 distinct high-energy beat-drop song queries matching the exact mood of these images.")
    accent_hex: str = Field(default="#EB202A", description="Vibrant hex accent color harmonizing with the photos (e.g. #84EB26 lime, #FAC319 gold, #EB202A red, #37C3FF cyan).")
    recommended_grade: ViralGradeMode = "cinematic_travel"
    recommended_flutter: ViralFlutterIntensity = "intense"


def _hex_to_rgb(hex_str: str, fallback: tuple[int, int, int] = (235, 32, 42)) -> tuple[int, int, int]:
    cleaned = (hex_str or "").strip().lstrip("#")
    if len(cleaned) == 6:
        try:
            return (int(cleaned[0:2], 16), int(cleaned[2:4], 16), int(cleaned[4:6], 16))
        except ValueError:
            pass
    return fallback


def plan_viral_vfx_creative_options(
    settings: Settings,
    *,
    image_paths: Sequence[Path],
    user_instructions: str = "",
    scene_hint: str = "",
    exclude_songs: Sequence[str] = (),
    mock: bool = False,
) -> ViralCreativeBrief:
    """Inspect ANY uploaded images (cars, trips, portraits, gym, etc.) and propose 3 titles, 3 songs, accent color & grade."""
    hay = f"{user_instructions} {scene_hint}".lower()
    is_auto = any(w in hay for w in ("car", "lambo", "bmw", "porsche", "ferrari", "bike", "gt 650", "hunter", "supra", "supercar", "drift"))
    is_travel = any(w in hay for w in ("trip", "kasol", "manali", "goa", "mountain", "hills", "travel", "beach", "roadtrip", "vacation", "sunset", "ladakh"))
    is_gym = any(w in hay for w in ("gym", "workout", "fitness", "lift", "physique", "training"))

    def _fallback() -> ViralCreativeBrief:
        if is_auto:
            return ViralCreativeBrief(
                detected_category="auto",
                scene_description=scene_hint or "High-impact automotive showcase",
                title_options=[
                    ViralTitleOption(title_main="UNLEASHED", title_sub="PURE POWER", outro_main="BEAST MODE", outro_sub="NO LIMITS"),
                    ViralTitleOption(title_main="VELOCITY", title_sub="NIGHT RUN", outro_main="PURE SPEED", outro_sub="UNSTOPPABLE"),
                    ViralTitleOption(title_main="BUILT DIFFERENT", title_sub="STREET KING", outro_main="DOMINANCE", outro_sub="FULL THROTTLE"),
                ],
                recommended_songs=list(VIRAL_MUSIC_POOL[:3]),
                accent_hex="#EB202A",
                recommended_grade="aggressive_auto",
                recommended_flutter="intense",
            )
        if is_travel:
            return ViralCreativeBrief(
                detected_category="travel",
                scene_description=scene_hint or "Scenic travel adventure photos",
                title_options=[
                    ViralTitleOption(title_main="WANDERLUST", title_sub="PURE ESCAPE", outro_main="MEMORIES", outro_sub="FOREVER WILD"),
                    ViralTitleOption(title_main="INTO THE WILD", title_sub="NO REGRETS", outro_main="FREEDOM", outro_sub="SOUL TRIP"),
                    ViralTitleOption(title_main="THE JOURNEY", title_sub="LIVE FREE", outro_main="UNFORGETTABLE", outro_sub="CHASING HORIZONS"),
                ],
                recommended_songs=list(VIRAL_TRAVEL_MUSIC_POOL[:3]),
                accent_hex="#FAC319",
                recommended_grade="cinematic_travel",
                recommended_flutter="balanced",
            )
        if is_gym:
            return ViralCreativeBrief(
                detected_category="fitness",
                scene_description=scene_hint or "High-energy fitness & gym photos",
                title_options=[
                    ViralTitleOption(title_main="NO EXCUSES", title_sub="BEAST MODE", outro_main="RELENTLESS", outro_sub="EARNED DAILY"),
                    ViralTitleOption(title_main="DISCIPLINE", title_sub="BUILT DIFFERENT", outro_main="UNSTOPPABLE", outro_sub="PURE GRIT"),
                    ViralTitleOption(title_main="LOCKED IN", title_sub="ZERO LIMITS", outro_main="STRONGER", outro_sub="EVERY REP"),
                ],
                recommended_songs=["Winning Speech Karan Aujla", "NEXT! NCTS", "Elevated Shubh"],
                accent_hex="#EB202A",
                recommended_grade="aggressive_auto",
                recommended_flutter="intense",
            )
        return ViralCreativeBrief(
            detected_category="portrait",
            scene_description=scene_hint or "Personal lifestyle / portrait photos",
            title_options=[
                ViralTitleOption(title_main="MAIN CHARACTER", title_sub="PURE AURA", outro_main="UNSTOPPABLE", outro_sub="OWN THE MOMENT"),
                ViralTitleOption(title_main="TIMELESS", title_sub="DIFFERENT VIBE", outro_main="ICONIC", outro_sub="NO LIMITS"),
                ViralTitleOption(title_main="FEARLESS", title_sub="MY STORY", outro_main="UNMATCHED", outro_sub="STAY REAL"),
            ],
            recommended_songs=list(VIRAL_PORTRAIT_MUSIC_POOL[:3]),
            accent_hex="#37C3FF",
            recommended_grade="clean_portrait",
            recommended_flutter="balanced",
        )

    if mock or not settings.has_gemini:
        return _fallback()

    img_exts = {".png", ".jpg", ".jpeg", ".webp"}
    valid_imgs = [Path(x) for x in image_paths if Path(x).exists() and Path(x).suffix.lower() in img_exts][:MAX_VIRAL_IMAGES]
    # Sample up to 4 evenly spaced images across the whole batch (keeps API cost ~₹0.30 even for 15 photos!)
    if len(valid_imgs) <= 4:
        sampled_imgs = valid_imgs
    else:
        sampled_idxs = sorted({0, len(valid_imgs) // 3, (2 * len(valid_imgs)) // 3, len(valid_imgs) - 1})
        sampled_imgs = [valid_imgs[i] for i in sampled_idxs]
    thumb_parts: list[object] = []
    for p in sampled_imgs:
        try:
            with Image.open(p) as im:
                im = ImageOps.exif_transpose(im).convert("RGB")
                im.thumbnail((512, 512), Image.Resampling.LANCZOS)
                buf = BytesIO()
                im.save(buf, format="JPEG", quality=82)
            thumb_parts.append(types.Part.from_bytes(data=buf.getvalue(), mime_type="image/jpeg"))
        except Exception:
            continue

    excluded_note = ", ".join(exclude_songs[:8]) if exclude_songs else "None"
    prompt = f"""
You are a viral Instagram Reels Creative Director preparing a 60fps beat-drop VFX edit for the attached photos!
These photos could be ANYTHING: cars/bikes, mountain/beach trips, solo portraits, friends, gym, sneakers, weddings, or night street photography.

User prompt / notes: {user_instructions or "(none — inspect the photos and choose the coolest vibe!)"}
Scene hint: {scene_hint or "(none)"}
Recently used songs to AVOID repeating: {excluded_note}

Return JSON matching `ViralCreativeBrief`:
1. `detected_category`: one of `auto`, `travel`, `portrait`, `fitness`, `lifestyle`, `nature`, `event`.
2. `scene_description`: 1 crisp sentence naming the exact subject/place/color visible in the photos (e.g. "Verde Mantis Lamborghini Aventador SVJ on wet midnight asphalt" or "Solo traveler posing in misty green Kasol mountain valley").
3. `title_options`: EXACTLY 3 distinct, super punchy, Instagram-viral uppercase title pairs (`title_main` 1-2 short words max 14 chars + `title_sub` 1-2 short words + `outro_main` + `outro_sub`) tailored SPECIFICALLY to what's in these photos (e.g. actual car model, trip location, or attitude vibe!).
4. `recommended_songs`: EXACTLY 3 distinct, real, popular beat-drop songs searchable on Apple Music/iTunes that fit THIS exact category & mood (avoid recently used songs!).
   - For cars/bikes/gym -> hard phonk / Brazilian funk / dark bass drops (e.g. "NEXT! NCTS", "Dxrk RAVE", "Hensonn Flare", "DVRST Close Eyes", "FUNK NA MIRA Rezcaze", "Kordhell Live Another Day").
   - For travel/trips/mountains/beach -> uplifting Hindi/English travel drops (e.g. "Ilahi Mohit Chauhan", "Khaabon Ke Parinday", "Safarnama Lucky Ali", "Midnight City M83", "Sooraj Dooba Hai").
   - For portraits/friends/attitude -> Punjabi hip-hop / aura bass drops (e.g. "Winning Speech Karan Aujla", "Cheques Shubh", "Elevated Shubh", "Softly Karan Aujla", "Memory Reboot VOJ").
5. `accent_hex`: 1 vibrant hex color that pops beautifully against these photos (match the car paint, sunset gold, mountain emerald, ocean cyan, or warm ivory).
6. `recommended_grade`:
   - `aggressive_auto` for cars, bikes, night neon, gym.
   - `cinematic_travel` for trips, mountains, beaches, nature, sunsets.
   - `clean_portrait` for human portraits, friends, events (preserves natural skin tones!).
7. `recommended_flutter`: `intense` for cars/bikes/gym/phonk; `balanced` for travel/portraits so faces stay crystal clean while still feeling every bass kick.
"""
    try:
        client = genai.Client(api_key=settings.gemini_api_key)
        model_name = settings.gemini_video_editor_model or "gemini-3.8-flash"
        res = client.models.generate_content(
            model=model_name,
            contents=[*thumb_parts, prompt],
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=ViralCreativeBrief,
                temperature=0.55,
            ),
        )
        brief = ViralCreativeBrief.model_validate_json(res.text)
        if not brief.title_options:
            brief.title_options = _fallback().title_options
        if not brief.recommended_songs:
            brief.recommended_songs = _fallback().recommended_songs
        return brief
    except Exception as exc:
        logger.warning("Gemini ViralCreativeBrief failed (%s); using smart fallback.", exc)
        return _fallback()

REEL_W = 1080
REEL_H = 1920
MAX_VIRAL_IMAGES = 15


@dataclass(frozen=True)
class BeatDropAnalysis:
    """Exact drop-aligned music window, continuous sub-bass envelope, and beat/kick grid."""

    source_audio_path: Path
    sliced_audio_path: Path
    source_duration_sec: float
    window_start_sec: float
    window_duration_sec: float
    drop_time_in_window_sec: float
    beat_times_sec: tuple[float, ...]
    strong_beat_times_sec: tuple[float, ...]
    bpm: float
    bass_env_100hz: tuple[float, ...] = ()


def _load_wav_mono(ffmpeg_exe: str, audio_path: Path, wav_path: Path, sr: int = 22050) -> tuple[np.ndarray, int]:
    wav_path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [ffmpeg_exe, "-y", "-loglevel", "error", "-i", str(audio_path), "-ac", "1", "-ar", str(sr), str(wav_path)],
        check=True,
    )
    with wave.open(str(wav_path), "rb") as wf:
        rate = wf.getframerate()
        samples = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    return samples, rate


def _compute_subbass_envelope(samples: np.ndarray, sr: int, hop_sec: float = 0.01) -> tuple[np.ndarray, float]:
    """Return smooth sub-bass (20-145 Hz) RMS envelope at 100 Hz frame rate."""
    b, a = butter(4, 145.0 / (sr / 2.0), btype="low")
    bass = filtfilt(b, a, samples)
    hop = max(1, int(round(sr * hop_sec)))
    win = max(hop, int(round(sr * 0.04)))
    n_frames = max(1, (len(bass) - win) // hop)
    sq = bass ** 2
    csum = np.concatenate(([0.0], np.cumsum(sq, dtype=np.float64)))
    starts = np.arange(n_frames) * hop
    env = np.sqrt(np.maximum(0.0, (csum[starts + win] - csum[starts]) / float(win)))
    return env.astype(np.float32), float(hop) / float(sr)


def _compute_onset_strength(samples: np.ndarray, sr: int, hop_sec: float = 0.01) -> tuple[np.ndarray, float]:
    """Combined sub-bass kick + mid/high percussive spectral-flux onset envelope."""
    hop = max(1, int(round(sr * hop_sec)))
    n_fft = 1024
    if len(samples) < n_fft:
        return np.zeros(1, dtype=np.float32), hop_sec

    b_low, a_low = butter(4, 140.0 / (sr / 2.0), btype="low")
    bass_sig = filtfilt(b_low, a_low, samples)
    b_hi, a_hi = butter(4, [250.0 / (sr / 2.0), 4500.0 / (sr / 2.0)], btype="band")
    perc_sig = filtfilt(b_hi, a_hi, samples)

    n_frames = (len(samples) - n_fft) // hop
    win_h = np.hanning(n_fft).astype(np.float32)
    bass_e = np.empty(n_frames, dtype=np.float32)
    perc_e = np.empty(n_frames, dtype=np.float32)
    for i in range(n_frames):
        s = i * hop
        seg_b = bass_sig[s : s + n_fft] * win_h
        seg_p = perc_sig[s : s + n_fft] * win_h
        bass_e[i] = float(np.sqrt(np.mean(seg_b * seg_b)))
        perc_e[i] = float(np.sqrt(np.mean(seg_p * seg_p)))

    d_bass = np.maximum(0.0, np.diff(bass_e, prepend=bass_e[0]))
    d_perc = np.maximum(0.0, np.diff(perc_e, prepend=perc_e[0]))
    d_bass /= float(np.max(d_bass) + 1e-6)
    d_perc /= float(np.max(d_perc) + 1e-6)
    combined = 0.68 * d_bass + 0.32 * d_perc
    return combined, float(hop) / float(sr)


def analyze_music_drop_and_beats(
    audio_path: Path,
    *,
    ffmpeg_exe: str,
    work_dir: Path,
    target_duration_sec: float = 16.5,
    buildup_sec: float = 3.0,
) -> BeatDropAnalysis:
    """Find the hardest bass drop, slice starting `buildup_sec` before it, and extract exact beat timestamps."""
    work_dir.mkdir(parents=True, exist_ok=True)
    full_wav = work_dir / "_full_audio.wav"
    samples, sr = _load_wav_mono(ffmpeg_exe, audio_path, full_wav, sr=22050)
    total_dur = len(samples) / float(sr)
    clip_dur = min(float(target_duration_sec), max(4.0, total_dur - 0.1))

    bass_env, dt = _compute_subbass_envelope(samples, sr, hop_sec=0.01)
    pre_n = int(round(2.0 / dt))
    post_n = int(round(3.5 / dt))
    best_drop_sec = min(buildup_sec, total_dur * 0.25)
    best_score = -1.0

    min_drop_t = max(1.0, buildup_sec * 0.5)
    max_drop_t = max(min_drop_t + 0.5, total_dur - max(6.0, clip_dur - buildup_sec - 1.5))

    step = max(1, int(round(0.05 / dt)))
    for idx in range(int(round(min_drop_t / dt)), min(len(bass_env) - post_n, int(round(max_drop_t / dt))), step):
        pre_mean = float(np.mean(bass_env[max(0, idx - pre_n) : idx]))
        post_mean = float(np.mean(bass_env[idx : min(len(bass_env), idx + post_n)]))
        jump = post_mean - pre_mean
        sustained = float(np.mean(bass_env[idx : min(len(bass_env), idx + int(round((clip_dur - buildup_sec) / dt)))]))
        score = jump * 1.65 + sustained * 0.95
        if score > best_score:
            best_score = score
            best_drop_sec = idx * dt

    onset_full, odt = _compute_onset_strength(samples, sr, hop_sec=0.01)
    lo_i = max(0, int(round((best_drop_sec - 0.35) / odt)))
    hi_i = min(len(onset_full) - 1, int(round((best_drop_sec + 0.35) / odt)))
    if hi_i > lo_i:
        refined_idx = lo_i + int(np.argmax(onset_full[lo_i : hi_i + 1]))
        best_drop_sec = refined_idx * odt

    window_start = max(0.0, best_drop_sec - buildup_sec)
    if window_start + clip_dur > total_dur:
        window_start = max(0.0, total_dur - clip_dur)
    drop_in_window = max(0.5, best_drop_sec - window_start)

    sliced_audio = work_dir / f"{audio_path.stem}_drop_slice.m4a"
    fade_out_start = max(0.5, clip_dur - 0.9)
    subprocess.run(
        [
            ffmpeg_exe,
            "-y",
            "-loglevel",
            "error",
            "-ss",
            f"{window_start:.3f}",
            "-t",
            f"{clip_dur:.3f}",
            "-i",
            str(audio_path),
            "-af",
            f"afade=t=in:st=0:d=0.12,afade=t=out:st={fade_out_start:.3f}:d=0.90",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            str(sliced_audio),
        ],
        check=True,
    )

    slice_wav = work_dir / "_slice_audio.wav"
    s_samples, s_sr = _load_wav_mono(ffmpeg_exe, sliced_audio, slice_wav, sr=22050)
    onset_env, s_dt = _compute_onset_strength(s_samples, s_sr, hop_sec=0.01)
    slice_bass_env, _ = _compute_subbass_envelope(s_samples, s_sr, hop_sec=0.01)
    bass_peak = float(np.percentile(slice_bass_env, 98)) if slice_bass_env.size else 1.0
    norm_bass = np.clip(slice_bass_env / max(1e-5, bass_peak), 0.0, 1.25)

    drop_frame = int(round(drop_in_window / s_dt))
    post_onset = onset_env[min(len(onset_env) - 1, drop_frame) :]
    bpm = 128.0
    if len(post_onset) > 200:
        ac = np.correlate(post_onset - np.mean(post_onset), post_onset - np.mean(post_onset), mode="full")
        ac = ac[len(ac) // 2 :]
        min_lag = int(round((60.0 / 168.0) / s_dt))
        max_lag = min(len(ac) - 1, int(round((60.0 / 92.0) / s_dt)))
        if max_lag > min_lag:
            best_lag = min_lag + int(np.argmax(ac[min_lag : max_lag + 1]))
            bpm = round(60.0 / (best_lag * s_dt), 1)

    beat_period = 60.0 / max(90.0, min(170.0, bpm))
    min_dist = max(12, int(round(beat_period * 0.62 / s_dt)))
    peaks, _ = find_peaks(onset_env, distance=min_dist, prominence=0.12, height=0.18)
    raw_beats = [round(float(p * s_dt), 3) for p in peaks]

    beats: list[float] = []
    t_cursor = drop_in_window
    while t_cursor - beat_period >= 0.25:
        t_cursor -= beat_period
        near = [rb for rb in raw_beats if abs(rb - t_cursor) <= 0.065]
        beats.append(round(near[0] if near else t_cursor, 3))
    beats.sort()
    beats.append(round(drop_in_window, 3))
    t_cursor = drop_in_window
    while t_cursor + beat_period <= clip_dur - 0.15:
        t_cursor += beat_period
        near = [rb for rb in raw_beats if abs(rb - t_cursor) <= 0.075]
        snapped = near[0] if near else t_cursor
        beats.append(round(snapped, 3))
        t_cursor = 0.65 * t_cursor + 0.35 * snapped

    strong: list[float] = [round(drop_in_window, 3)]
    for bt in beats:
        if bt <= drop_in_window + 0.05:
            continue
        idx_b = min(len(onset_env) - 1, int(round(bt / s_dt)))
        lo = max(0, idx_b - 3)
        hi = min(len(onset_env), idx_b + 4)
        if float(np.max(onset_env[lo:hi])) >= 0.34:
            strong.append(bt)

    logger.info(
        "BeatDropAnalysis: window=%.2fs..%.2fs | drop@%.2fs | bpm=%.1f | beats=%d | strong=%d",
        window_start,
        window_start + clip_dur,
        drop_in_window,
        bpm,
        len(beats),
        len(strong),
    )
    return BeatDropAnalysis(
        source_audio_path=audio_path,
        sliced_audio_path=sliced_audio,
        source_duration_sec=round(total_dur, 3),
        window_start_sec=round(window_start, 3),
        window_duration_sec=round(clip_dur, 3),
        drop_time_in_window_sec=round(drop_in_window, 3),
        beat_times_sec=tuple(beats),
        strong_beat_times_sec=tuple(strong),
        bpm=bpm,
        bass_env_100hz=tuple(round(float(x), 4) for x in norm_bass),
    )


def fetch_fresh_viral_music(
    work_dir: Path,
    *,
    requested_query: str = "",
    exclude_titles: Sequence[str] = (),
    seed: int | None = None,
) -> tuple[Path, str, str] | None:
    """Download a fresh, non-repeating beat-drop track preview via iTunes/Deezer."""
    work_dir.mkdir(parents=True, exist_ok=True)
    excluded = {t.strip().lower() for t in exclude_titles if t and t.strip()}
    rng = random.Random(seed)

    queries: list[str] = []
    if requested_query.strip():
        queries.append(requested_query.strip())
    pool = list(VIRAL_MUSIC_POOL)
    rng.shuffle(pool)
    for q in pool:
        if q.lower() not in {x.lower() for x in queries}:
            queries.append(q)

    with httpx.Client(timeout=25.0, follow_redirects=True) as client:
        for q in queries[:8]:
            candidates = search_itunes_audio(q, limit=4) + search_deezer_audio(q, limit=3)
            for track in candidates:
                title_key = (track.title or "").strip().lower()
                if not requested_query.strip() and any(ex in title_key for ex in excluded):
                    continue
                dl_url = str(track.download_url or "").strip()
                if not dl_url:
                    continue
                try:
                    resp = client.get(dl_url)
                    if resp.status_code != 200 or len(resp.content) < 50_000:
                        continue
                    ct = (resp.headers.get("content-type") or "").lower()
                    if "text/html" in ct:
                        continue
                    ext = ".mp3" if ("mpeg" in ct or dl_url.lower().endswith(".mp3")) else ".m4a"
                    safe_name = "".join(c if c.isalnum() else "_" for c in (track.title or "track"))[:36].strip("_") or "track"
                    dest = work_dir / f"{safe_name}{ext}"
                    dest.write_bytes(resp.content)
                    return dest, (track.title or q), (track.artist or "")
                except Exception as exc:
                    logger.debug("Viral music fetch failed for %s: %s", q, exc)
                    continue
    return None


# ---------------------------------------------------------------------------
# Easing curves (CapCut Flow-2 / After Effects velocity graphs)
# ---------------------------------------------------------------------------


def ease_out_expo(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1.0 if t >= 1.0 else 1.0 - (2.0 ** (-10.0 * t))


def ease_in_out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 4 * t * t * t if t < 0.5 else 1 - ((-2 * t + 2) ** 3) / 2


def ease_flow2(t: float) -> float:
    """Fast explosive entry -> silky deceleration (CapCut 'Flow 2' graph)."""
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 4.2


def ease_snap_overshoot(t: float) -> float:
    """Elastic punch-in overshoot used on cutout slams and card pops."""
    t = max(0.0, min(1.0, t))
    c1 = 1.45
    c3 = c1 + 1.0
    return 1.0 + c3 * ((t - 1.0) ** 3) + c1 * ((t - 1.0) ** 2)


# ---------------------------------------------------------------------------
# Image/video prep, rembg subject cutout, & 60fps VFX primitives
# ---------------------------------------------------------------------------


def extract_frames_from_videos(
    ffmpeg_exe: str,
    video_paths: Sequence[Path],
    work_dir: Path,
    *,
    frames_per_video: int = 3,
) -> list[Path]:
    """Extract sharp evenly-spaced high-res still frames from uploaded videos for viral VFX mixing."""
    out_dir = work_dir / "_extracted_video_frames"
    out_dir.mkdir(parents=True, exist_ok=True)
    extracted: list[Path] = []
    for vi, vp in enumerate(video_paths):
        # Probe duration quickly via ffmpeg stderr
        probe = subprocess.run([ffmpeg_exe, "-i", str(vp)], capture_output=True, text=True)
        dur = 8.0
        for line in (probe.stderr or "").splitlines():
            if "Duration:" in line:
                try:
                    raw_t = line.split("Duration:")[1].split(",")[0].strip()
                    hh, mm, ss = raw_t.split(":")
                    dur = max(1.0, int(hh) * 3600 + int(mm) * 60 + float(ss))
                except Exception:
                    pass
                break
        n = max(1, frames_per_video)
        for fi in range(n):
            ts = dur * (0.18 + 0.64 * (fi / max(1, n - 1))) if n > 1 else dur * 0.45
            dest = out_dir / f"vid{vi:02d}_f{fi:02d}.jpg"
            res = subprocess.run(
                [ffmpeg_exe, "-y", "-loglevel", "error", "-ss", f"{ts:.2f}", "-i", str(vp), "-frames:v", "1", "-q:v", "2", str(dest)],
                capture_output=True,
                text=True,
            )
            if res.returncode == 0 and dest.exists() and dest.stat().st_size > 5000:
                extracted.append(dest)
    return extracted


def _fit_landscape_full_subject_9_16(bgr_orig: np.ndarray, tw: int, th: int) -> np.ndarray:
    """Fit a landscape/wide photo (e.g. 16:9) into 9:16 showing 100% of the full subject width.

    Seamlessly extends the top sky/horizon and bottom road/foreground with soft-blurred
    mirror extensions and cosine-feathered top/bottom blending (zero black bars, zero clipped car).
    """
    oh, ow = bgr_orig.shape[:2]
    # Gentle 1.06x overscan trims only 3% empty outer edge while keeping 100% of the car large & bold
    fg_w_full = int(round(tw * 1.06))
    fg_h = max(64, min(th, int(round(fg_w_full * (oh / float(max(1, ow)))))))
    resized = cv2.resize(bgr_orig, (fg_w_full, fg_h), interpolation=cv2.INTER_LANCZOS4)
    x_crop = max(0, (fg_w_full - tw) // 2)
    fg = resized[:, x_crop : x_crop + tw]

    # Place crisp full-width car slightly below center (54%) to leave clean open sky headroom for titles
    y0 = max(0, min(th - fg_h, int(round(th * 0.54 - fg_h * 0.5))))
    y1 = y0 + fg_h

    canvas = np.zeros((th, tw, 3), dtype=np.uint8)
    overlap = max(24, int(round(fg_h * 0.14)))

    # 1. Seamless Top Sky Extension (stretch only top 3% pure sky band + heavy blur -> zero upside-down trees/hills!)
    if y0 > 0:
        sky_band_h = max(6, int(round(fg_h * 0.03)))
        sky_src = fg[:sky_band_h, :]
        # Smooth horizontally first so any corner clouds/hills melt into pure atmospheric sky gradient
        sky_src = cv2.GaussianBlur(sky_src, (max(41, (int(tw * 0.08) | 1)), 5), 0)
        top_ext = cv2.resize(sky_src, (tw, y0 + overlap), interpolation=cv2.INTER_LINEAR)
        k_top = max(51, (int(tw * 0.075) | 1))
        top_ext = cv2.GaussianBlur(top_ext, (k_top, k_top), 0)
        grad_top = np.linspace(0.74, 1.0, top_ext.shape[0], dtype=np.float32)[:, None, None]
        top_ext = np.clip(top_ext.astype(np.float32) * grad_top, 0, 255).astype(np.uint8)
        canvas[: y0 + overlap, :] = top_ext[: min(th, y0 + overlap), :]

    # 2. Seamless Bottom Road/Asphalt Extension (stretch only bottom 5% ground band + heavy blur -> zero tire ghost!)
    if y1 < th:
        road_band_h = max(8, int(round(fg_h * 0.05)))
        # Trim outer 6% right edge when sampling ground color so any corner icon never smears downward
        road_src = fg[max(0, fg_h - road_band_h) :, : max(32, int(tw * 0.92))]
        road_src = cv2.GaussianBlur(road_src, (max(41, (int(tw * 0.08) | 1)), 5), 0)
        bot_need = (th - y1) + overlap
        bot_ext = cv2.resize(road_src, (tw, bot_need), interpolation=cv2.INTER_LINEAR)
        k_bot = max(51, (int(tw * 0.075) | 1))
        bot_ext = cv2.GaussianBlur(bot_ext, (k_bot, k_bot), 0)
        grad_bot = np.linspace(1.0, 0.56, bot_ext.shape[0], dtype=np.float32)[:, None, None]
        bot_ext = np.clip(bot_ext.astype(np.float32) * grad_bot, 0, 255).astype(np.uint8)
        start_y = max(0, y1 - overlap)
        canvas[start_y:th, :] = bot_ext[: th - start_y, :]

    # 3. Cosine-feathered vertical blend of the crisp full-width subject band onto the extended canvas
    feather_top = max(22, min(fg_h // 5, int(round(fg_h * 0.14))))
    feather_bot = max(28, min(fg_h // 4, int(round(fg_h * 0.21))))
    alpha = np.ones((fg_h, 1, 1), dtype=np.float32)
    if y0 > 0 and feather_top > 1:
        ramp_t = 0.5 * (1.0 - np.cos(np.linspace(0.0, np.pi, feather_top, dtype=np.float32)))
        alpha[:feather_top, 0, 0] = ramp_t
    if y1 < th and feather_bot > 1:
        ramp_b = 0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, feather_bot, dtype=np.float32)))
        alpha[fg_h - feather_bot :, 0, 0] = ramp_b

    roi = canvas[y0:y1, :].astype(np.float32)
    blended = roi * (1.0 - alpha) + fg.astype(np.float32) * alpha
    canvas[y0:y1, :] = np.clip(blended, 0, 255).astype(np.uint8)
    return canvas


def load_cover_9_16(
    path: Path,
    *,
    width: int = REEL_W,
    height: int = REEL_H,
    centering: tuple[float, float] = (0.5, 0.5),
    zoom_margin: float = 1.0,
) -> np.ndarray:
    """Load an image as BGR uint8 fitted cleanly to 9:16 (auto full-subject framing for landscape photos)."""
    tw = int(round(width * zoom_margin))
    th = int(round(height * zoom_margin))
    with Image.open(path) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
        ow, oh = im.size
        # Landscape / wide photos (aspect > 0.90): preserve 100% of full car/subject width with seamless sky/road extend!
        if oh > 0 and (ow / float(oh)) > 0.90:
            bgr_orig = cv2.cvtColor(np.array(im, dtype=np.uint8), cv2.COLOR_RGB2BGR)
            return _fit_landscape_full_subject_9_16(bgr_orig, tw, th)
        fitted = ImageOps.fit(im, (tw, th), method=Image.Resampling.LANCZOS, centering=centering)
    return cv2.cvtColor(np.array(fitted, dtype=np.uint8), cv2.COLOR_RGB2BGR)


def load_macro_crop_9_16(
    path: Path,
    *,
    box_norm: tuple[float, float, float, float],
    width: int = REEL_W,
    height: int = REEL_H,
    zoom_margin: float = 1.0,
) -> np.ndarray:
    """Crop a high-res normalized region (x0, y0, x1, y1) and fit cleanly to 9:16 BGR."""
    tw = int(round(width * zoom_margin))
    th = int(round(height * zoom_margin))
    with Image.open(path) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
        w, h = im.size
        x0 = int(round(max(0.0, min(0.95, box_norm[0])) * w))
        y0 = int(round(max(0.0, min(0.95, box_norm[1])) * h))
        x1 = int(round(max(box_norm[0] + 0.05, min(1.0, box_norm[2])) * w))
        y1 = int(round(max(box_norm[1] + 0.05, min(1.0, box_norm[3])) * h))
        crop = im.crop((x0, y0, x1, y1))
        fitted = ImageOps.fit(crop, (tw, th), method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))
    return cv2.cvtColor(np.array(fitted, dtype=np.uint8), cv2.COLOR_RGB2BGR)


def extract_subject_cutout_bgra(
    bgr_frame: np.ndarray,
    *,
    session: object | None = None,
) -> np.ndarray:
    """Use `rembg` to extract a clean transparent BGRA foreground subject cutout."""
    from rembg import remove

    rgb = cv2.cvtColor(bgr_frame, cv2.COLOR_BGR2RGB)
    pil_in = Image.fromarray(rgb)
    pil_out = remove(pil_in, session=session) if session is not None else remove(pil_in)
    rgba = np.array(pil_out.convert("RGBA"), dtype=np.uint8)
    alpha = rgba[:, :, 3]
    alpha = cv2.GaussianBlur(alpha, (3, 3), 0.7)
    alpha = np.where(alpha < 18, 0, alpha).astype(np.uint8)
    bgra = cv2.cvtColor(rgba[:, :, :3], cv2.COLOR_RGB2BGR)
    return np.dstack([bgra, alpha])


def grade_aggressive_auto(bgr: np.ndarray) -> np.ndarray:
    """Rich dark-cinema automotive/street grade: crisp highlights, cool deep shadows, punchy vibrance."""
    arr = bgr.astype(np.float32) / 255.0
    arr = np.clip(arr + 0.22 * (arr * (1.0 - arr) * (2.0 * arr - 1.0)) * 2.3, 0.0, 1.0)
    luma = (0.114 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.299 * arr[:, :, 2])[:, :, None]
    sh = np.power(1.0 - luma, 1.7)
    arr[:, :, 0] = np.clip(arr[:, :, 0] + sh[:, :, 0] * 0.028, 0.0, 1.0)
    arr = np.clip(luma + (arr - luma) * 1.14, 0.0, 1.0)
    out = np.clip(arr * 255.0, 0, 255).astype(np.uint8)
    blur = cv2.GaussianBlur(out, (0, 0), 1.3)
    return cv2.addWeighted(out, 1.20, blur, -0.20, 0)


def grade_cinematic_travel(bgr: np.ndarray) -> np.ndarray:
    """Warm filmic travel grade: golden highlights, lifted teal shadows, vibrant skies & natural foliage."""
    arr = bgr.astype(np.float32) / 255.0
    arr = np.clip(arr + 0.16 * (arr * (1.0 - arr) * (2.0 * arr - 1.0)) * 2.0, 0.0, 1.0)
    luma = (0.114 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.299 * arr[:, :, 2])[:, :, None]
    sh = np.power(1.0 - luma, 1.8)
    hi = np.power(luma, 1.8)
    arr[:, :, 0] = np.clip(arr[:, :, 0] + sh[:, :, 0] * 0.022 - hi[:, :, 0] * 0.014, 0.0, 1.0)
    arr[:, :, 2] = np.clip(arr[:, :, 2] + hi[:, :, 0] * 0.026, 0.0, 1.0)
    arr = np.clip(luma + (arr - luma) * 1.10, 0.0, 1.0)
    out = np.clip(arr * 255.0, 0, 255).astype(np.uint8)
    blur = cv2.GaussianBlur(out, (0, 0), 1.2)
    return cv2.addWeighted(out, 1.12, blur, -0.12, 0)


def grade_clean_portrait(bgr: np.ndarray) -> np.ndarray:
    """Natural portrait-safe cinema polish: preserves true skin tones with gentle contrast & crispness."""
    arr = bgr.astype(np.float32) / 255.0
    arr = np.clip(arr + 0.11 * (arr * (1.0 - arr) * (2.0 * arr - 1.0)) * 1.9, 0.0, 1.0)
    luma = (0.114 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.299 * arr[:, :, 2])[:, :, None]
    arr = np.clip(luma + (arr - luma) * 1.05, 0.0, 1.0)
    out = np.clip(arr * 255.0, 0, 255).astype(np.uint8)
    blur = cv2.GaussianBlur(out, (0, 0), 1.1)
    return cv2.addWeighted(out, 1.08, blur, -0.08, 0)


def grade_luxury_soft_cinema(bgr: np.ndarray) -> np.ndarray:
    """Moody low-key luxury cinema grade matching soft automotive edits (zero harsh sharpen shimmer)."""
    arr = bgr.astype(np.float32) / 255.0
    # Slight filmic toe/shoulder darkening for rich moody low-key look (like snow BMW / autumn Porsche edits)
    arr = np.power(np.clip(arr, 0.0, 1.0), 1.18)
    arr = np.clip(arr * 0.90 + 0.015, 0.0, 1.0)
    # Gentle S-curve contrast without clipping highlights or crushing shadow detail
    arr = np.clip(arr + 0.14 * (arr * (1.0 - arr) * (2.0 * arr - 1.0)) * 2.1, 0.0, 1.0)
    luma = (0.114 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.299 * arr[:, :, 2])[:, :, None]
    sh = np.power(1.0 - luma, 1.9)
    hi = np.power(luma, 1.9)
    # Subtle cool-slate shadows, soft warm ivory highlights
    arr[:, :, 0] = np.clip(arr[:, :, 0] + sh[:, :, 0] * 0.020 - hi[:, :, 0] * 0.010, 0.0, 1.0)
    arr[:, :, 2] = np.clip(arr[:, :, 2] + hi[:, :, 0] * 0.016, 0.0, 1.0)
    # Refined restrained saturation (pure luxury film, never garish)
    arr = np.clip(luma + (arr - luma) * 0.98, 0.0, 1.0)
    out = np.clip(arr * 255.0, 0, 255).astype(np.uint8)
    # Whisper-soft anti-alias bloom (zero unsharp mask -> zero moire/shimmer during slow glides!)
    return cv2.GaussianBlur(out, (3, 3), 0.45)


def grade_teal_cinema(bgr: np.ndarray) -> np.ndarray:
    """Moody dark teal-cyan automotive cinema grade matching viral lyrical car edits."""
    arr = bgr.astype(np.float32) / 255.0
    # Deeper atmospheric exposure so white/crimson typography pops off the dark paint & sky
    arr = np.power(np.clip(arr, 0.0, 1.0), 1.24)
    arr = np.clip(arr * 0.80 + 0.010, 0.0, 1.0)
    luma = (0.114 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.299 * arr[:, :, 2])[:, :, None]
    sh = np.power(1.0 - luma, 1.65)
    hi = np.power(luma, 1.9)
    # Push deep shadows & mid-darks into rich moody teal-cyan (classic rain-drive aesthetic)
    arr[:, :, 0] = np.clip(arr[:, :, 0] + sh[:, :, 0] * 0.095 - hi[:, :, 0] * 0.012, 0.0, 1.0)  # B
    arr[:, :, 1] = np.clip(arr[:, :, 1] + sh[:, :, 0] * 0.072, 0.0, 1.0)                       # G
    arr[:, :, 2] = np.clip(arr[:, :, 2] - sh[:, :, 0] * 0.032 + hi[:, :, 0] * 0.025, 0.0, 1.0)  # R
    # Slight desaturation for filmic polish
    arr = np.clip(luma + (arr - luma) * 0.88, 0.0, 1.0)
    return np.clip(arr * 255.0, 0, 255).astype(np.uint8)


def _apply_grade_mode(bgr: np.ndarray, grade_mode: ViralGradeMode) -> np.ndarray:
    if grade_mode == "cinematic_travel":
        return grade_cinematic_travel(bgr)
    if grade_mode == "clean_portrait":
        return grade_clean_portrait(bgr)
    return grade_aggressive_auto(bgr)


_VIGNETTE_CACHE: dict[tuple[int, int, float], np.ndarray] = {}


def apply_vignette(bgr: np.ndarray, strength: float = 0.30) -> np.ndarray:
    h, w = bgr.shape[:2]
    key = (w, h, round(strength, 2))
    blended = _VIGNETTE_CACHE.get(key)
    if blended is None:
        yy, xx = np.ogrid[:h, :w]
        ny = (yy - h * 0.5) / (h * 0.55)
        nx = (xx - w * 0.5) / (w * 0.55)
        r2 = nx * nx + ny * ny
        mask = np.clip(1.0 - np.maximum(0.0, r2 - 0.35) * 0.55, 0.35, 1.0).astype(np.float32)[:, :, None]
        blended = (1.0 - (1.0 - mask) * strength).astype(np.float32)
        _VIGNETTE_CACHE[key] = blended
    return np.clip(bgr.astype(np.float32) * blended, 0, 255).astype(np.uint8)


def transform_frame(
    src_bgr: np.ndarray,
    *,
    out_w: int = REEL_W,
    out_h: int = REEL_H,
    zoom: float = 1.0,
    dx: float = 0.0,
    dy: float = 0.0,
    angle_deg: float = 0.0,
) -> np.ndarray:
    """Smooth affine zoom/pan/rotate camera transform with edge replication (never black borders)."""
    sh, sw = src_bgr.shape[:2]
    cx, cy = sw * 0.5, sh * 0.5
    base_scale = max(out_w / float(sw), out_h / float(sh)) * max(0.2, zoom)
    mat = cv2.getRotationMatrix2D((cx, cy), angle_deg, base_scale)
    mat[0, 2] += (out_w * 0.5 - cx) + dx
    mat[1, 2] += (out_h * 0.5 - cy) + dy
    return cv2.warpAffine(
        src_bgr,
        mat,
        (out_w, out_h),
        flags=cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_REFLECT_101,
    )


def apply_directional_blur(bgr: np.ndarray, amount: float, axis: Literal["x", "y"] = "x") -> np.ndarray:
    """Fast 1D directional whip-pan motion blur."""
    k = int(round(amount))
    if k < 3:
        return bgr
    if k % 2 == 0:
        k += 1
    k = min(k, 41)
    kernel = np.zeros((k, k), dtype=np.float32)
    if axis == "x":
        kernel[k // 2, :] = 1.0 / k
    else:
        kernel[:, k // 2] = 1.0 / k
    return cv2.filter2D(bgr, -1, kernel)


def apply_rgb_split(bgr: np.ndarray, shift_px: int) -> np.ndarray:
    """Chromatic aberration RGB split synced to bass hits."""
    s = int(round(shift_px))
    if s <= 0:
        return bgr
    out = bgr.copy()
    out[:, s:, 2] = bgr[:, :-s, 2]
    out[:, :-s, 0] = bgr[:, s:, 0]
    return out


def apply_flash(bgr: np.ndarray, intensity: float) -> np.ndarray:
    """Clean exposure flash / bloom punch (intensity 0..1)."""
    if intensity <= 0.005:
        return bgr
    alpha = min(0.88, max(0.0, intensity))
    return np.clip(bgr.astype(np.float32) * (1.0 - alpha) + 255.0 * alpha, 0, 255).astype(np.uint8)


def apply_bass_flutter(
    bgr: np.ndarray,
    *,
    bass_level: float,
    beat_imp: float,
    frame_idx: int,
    intensity: ViralFlutterIntensity = "intense",
) -> np.ndarray:
    """Pure image flutter 'feeling the bass': micro-vibration, elastic sub-bass breathe, & impact RGB pulse."""
    energy = max(0.0, min(1.3, 0.55 * bass_level + 0.75 * beat_imp))
    if energy < 0.22:
        return bgr
    scale_k = 0.65 if intensity == "balanced" else 1.0
    pulse = max(0.0, energy - 0.20)
    zoom_bump = 1.0 + (0.048 * pulse + 0.022 * beat_imp) * scale_k
    osc_x = math.sin(frame_idx * 1.85) + 0.5 * math.cos(frame_idx * 3.1)
    osc_y = math.cos(frame_idx * 2.15)
    dx = osc_x * 9.5 * scale_k * pulse * (0.4 + 0.6 * beat_imp)
    dy = osc_y * 7.5 * scale_k * pulse * (0.4 + 0.6 * beat_imp)
    ang = math.sin(frame_idx * 1.45) * 0.95 * scale_k * pulse * beat_imp
    out = transform_frame(bgr, zoom=zoom_bump, dx=dx, dy=dy, angle_deg=ang)
    if beat_imp > 0.45:
        out = apply_flash(out, 0.14 * scale_k * (beat_imp - 0.40))
    rgb_px = int(round(10.0 * scale_k * max(0.0, pulse - 0.30) * (0.45 + 0.55 * beat_imp)))
    if rgb_px >= 2:
        out = apply_rgb_split(out, rgb_px)
    return out


def composite_bgra_onto_bgr(
    bg_bgr: np.ndarray,
    fg_bgra: np.ndarray,
    *,
    scale: float = 1.0,
    dx: float = 0.0,
    dy: float = 0.0,
    angle_deg: float = 0.0,
    opacity: float = 1.0,
    shadow_offset: tuple[int, int] = (0, 24),
    shadow_alpha: float = 0.45,
) -> np.ndarray:
    """Fast composite of scaled/shifted BGRA cutout with 4x-downsampled soft drop shadow onto `bg_bgr`."""
    h, w = bg_bgr.shape[:2]
    sh, sw = fg_bgra.shape[:2]
    cx, cy = sw * 0.5, sh * 0.5
    mat = cv2.getRotationMatrix2D((cx, cy), angle_deg, max(0.05, scale))
    mat[0, 2] += (w * 0.5 - cx) + dx
    mat[1, 2] += (h * 0.5 - cy) + dy
    warped = cv2.warpAffine(
        fg_bgra,
        mat,
        (w, h),
        flags=cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=(0, 0, 0, 0),
    )
    a = (warped[:, :, 3].astype(np.float32) * (max(0.0, min(1.0, opacity)) / 255.0))
    out = bg_bgr.astype(np.float32)

    if shadow_alpha > 0.01:
        sx, sy = shadow_offset
        # Fast 4x downsampled Gaussian shadow (visually identical, 5x faster at 60fps!)
        small_w, small_h = max(16, w // 4), max(16, h // 4)
        a_small = cv2.resize(a, (small_w, small_h), interpolation=cv2.INTER_AREA)
        sh_m = np.float32([[1, 0, sx / 4.0], [0, 1, sy / 4.0]])
        sh_small = cv2.warpAffine(a_small, sh_m, (small_w, small_h), borderMode=cv2.BORDER_CONSTANT, borderValue=0)
        sh_small = cv2.GaussianBlur(sh_small, (9, 9), 3.0) * shadow_alpha
        sh_a = cv2.resize(sh_small, (w, h), interpolation=cv2.INTER_LINEAR)
        out *= 1.0 - sh_a[:, :, None]

    fg_rgb = warped[:, :, :3].astype(np.float32)
    out = out * (1.0 - a[:, :, None]) + fg_rgb * a[:, :, None]
    return np.clip(out, 0, 255).astype(np.uint8)


def render_bold_title_layer(
    text: str,
    *,
    font_path: Path,
    font_size: int = 160,
    color_rgb: tuple[int, int, int] = (230, 28, 36),
    stroke_rgb: tuple[int, int, int] = (0, 0, 0),
    stroke_width: int = 0,
    y_center_ratio: float = 0.34,
    letter_spacing: int = 6,
    subtitle: str = "",
    subtitle_size: int = 54,
    subtitle_color_rgb: tuple[int, int, int] = (255, 255, 255),
) -> np.ndarray:
    """Render an RGBA (returned as BGRA) crisp bold typography layer for 3D depth or stomp intros."""
    canvas = Image.new("RGBA", (REEL_W, REEL_H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    try:
        font = ImageFont.truetype(str(font_path), font_size)
    except OSError:
        font = ImageFont.load_default()

    chars = list(text)
    widths = [draw.textbbox((0, 0), ch, font=font, stroke_width=stroke_width)[2] for ch in chars]
    total_w = sum(widths) + letter_spacing * max(0, len(chars) - 1)
    # Auto-shrink font if text exceeds 92% frame width
    if total_w > int(REEL_W * 0.92) and font_size > 72:
        scale_down = (REEL_W * 0.90) / max(1, total_w)
        font_size = max(72, int(round(font_size * scale_down)))
        try:
            font = ImageFont.truetype(str(font_path), font_size)
        except OSError:
            font = ImageFont.load_default()
        widths = [draw.textbbox((0, 0), ch, font=font, stroke_width=stroke_width)[2] for ch in chars]
        total_w = sum(widths) + letter_spacing * max(0, len(chars) - 1)

    bbox_full = draw.textbbox((0, 0), text or "A", font=font, stroke_width=stroke_width)
    text_h = bbox_full[3] - bbox_full[1]

    x = int((REEL_W - total_w) / 2)
    y = int(REEL_H * y_center_ratio - text_h / 2)

    for ch, cw in zip(chars, widths):
        draw.text((x, y + 6), ch, font=font, fill=(0, 0, 0, 175))
        draw.text(
            (x, y),
            ch,
            font=font,
            fill=(*color_rgb, 255),
            stroke_width=stroke_width,
            stroke_fill=(*stroke_rgb, 255) if stroke_width > 0 else None,
        )
        x += cw + letter_spacing

    if subtitle.strip():
        try:
            sub_font = ImageFont.truetype(str(font_path), subtitle_size)
        except OSError:
            sub_font = ImageFont.load_default()
        sb = draw.textbbox((0, 0), subtitle, font=sub_font, stroke_width=2)
        sw = sb[2] - sb[0]
        sx = int((REEL_W - sw) / 2)
        sy = y + bbox_full[3] + 24
        draw.text((sx, sy + 4), subtitle, font=sub_font, fill=(0, 0, 0, 185))
        draw.text(
            (sx, sy),
            subtitle,
            font=sub_font,
            fill=(*subtitle_color_rgb, 255),
            stroke_width=2,
            stroke_fill=(0, 0, 0, 225),
        )

    rgba = np.array(canvas, dtype=np.uint8)
    bgr = cv2.cvtColor(rgba[:, :, :3], cv2.COLOR_RGB2BGR)
    return np.dstack([bgr, rgba[:, :, 3]])


def render_split_panel_vertical(
    dark_bg_bgr: np.ndarray,
    panel_bgr: np.ndarray,
    progress: float,
) -> np.ndarray:
    """2-panel vertical split sliding together/apart over pre-blurred darkened background."""
    p = ease_flow2(progress)
    out = dark_bg_bgr.copy()

    box_w, box_h = 840, 1360
    x0 = (REEL_W - box_w) // 2
    y0 = (REEL_H - box_h) // 2
    gap = 26
    half_w = (box_w - gap) // 2

    resized = cv2.resize(panel_bgr, (box_w, box_h), interpolation=cv2.INTER_LINEAR)
    left_half = resized[:, :half_w]
    right_half = resized[:, box_w - half_w :]

    slide_px = int(round((1.0 - p) * 260.0))
    for img_half, px, py in (
        (left_half, x0, y0 + slide_px),
        (right_half, x0 + half_w + gap, y0 - slide_px),
    ):
        dst_y1 = max(0, py)
        dst_y2 = min(REEL_H, py + box_h)
        src_y1 = dst_y1 - py
        src_y2 = src_y1 + (dst_y2 - dst_y1)
        if dst_y2 > dst_y1:
            out[dst_y1:dst_y2, px : px + half_w] = img_half[src_y1:src_y2, :]
            cv2.rectangle(out, (px, dst_y1), (px + half_w - 1, dst_y2 - 1), (12, 12, 16), 4)
    return out


def render_split_strip_horizontal(
    dark_bg_bgr: np.ndarray,
    top_bgr: np.ndarray,
    bot_bgr: np.ndarray,
    progress: float,
) -> np.ndarray:
    """2-strip horizontal split sliding in from opposite left/right edges."""
    p = ease_flow2(progress)
    out = dark_bg_bgr.copy()
    strip_w, strip_h = 920, 500
    x_center = (REEL_W - strip_w) // 2
    y_top = 410
    y_bot = 990
    offset = int(round((1.0 - p) * 420.0))

    for src, y_pos, dx in ((top_bgr, y_top, -offset), (bot_bgr, y_bot, offset)):
        band = cv2.resize(src[REEL_H // 4 : (3 * REEL_H) // 4, :], (strip_w, strip_h), interpolation=cv2.INTER_LINEAR)
        px = x_center + dx
        dx1 = max(0, px)
        dx2 = min(REEL_W, px + strip_w)
        sx1 = dx1 - px
        sx2 = sx1 + (dx2 - dx1)
        if dx2 > dx1:
            out[y_pos : y_pos + strip_h, dx1:dx2] = band[:, sx1:sx2]
            cv2.rectangle(out, (dx1, y_pos), (dx2 - 1, y_pos + strip_h - 1), (10, 10, 14), 4)
    return out


def render_pip_card(
    dark_bg_bgr: np.ndarray,
    card_bgr: np.ndarray,
    progress: float,
    *,
    zoom_card: float = 1.07,
) -> np.ndarray:
    """Floating Picture-in-Picture zoom card over pre-blurred darkened background."""
    p = ease_snap_overshoot(min(1.0, progress * 1.45))
    out = dark_bg_bgr.copy()
    cw = int(round(780 * (0.86 + 0.14 * min(1.06, p))))
    ch = int(round(1080 * (0.86 + 0.14 * min(1.06, p))))
    cw = max(100, min(REEL_W - 20, cw))
    ch = max(100, min(REEL_H - 20, ch))
    card_zoomed = transform_frame(card_bgr, out_w=cw, out_h=ch, zoom=1.0 + (zoom_card - 1.0) * progress)
    x0 = (REEL_W - cw) // 2
    y0 = (REEL_H - ch) // 2
    pad = 14
    sy1, sy2 = max(0, y0 + pad), min(REEL_H, y0 + ch + pad)
    sx1, sx2 = max(0, x0 + pad), min(REEL_W, x0 + cw + pad)
    out[sy1:sy2, sx1:sx2] = (out[sy1:sy2, sx1:sx2].astype(np.float32) * 0.45).astype(np.uint8)
    out[y0 : y0 + ch, x0 : x0 + cw] = card_zoomed
    cv2.rectangle(out, (x0, y0), (x0 + cw - 1, y0 + ch - 1), (255, 255, 255), 3)
    return out


def render_cinema_three_bars(
    img_a: np.ndarray,
    img_b: np.ndarray,
    img_c: np.ndarray,
    progress: float,
) -> np.ndarray:
    """3 stacked horizontal cinema strips sliding in opposite directions."""
    p = ease_flow2(progress)
    out = np.full((REEL_H, REEL_W, 3), 8, dtype=np.uint8)
    bar_h = 540
    gap = 44
    ys = (110, 110 + bar_h + gap, 110 + 2 * (bar_h + gap))
    dirs = (-1, 1, -1)
    imgs = (img_a, img_b, img_c)
    for src, y0, direction in zip(imgs, ys, dirs):
        band = cv2.resize(src[520:1400, :], (REEL_W, bar_h), interpolation=cv2.INTER_LINEAR)
        shift = int(round((1.0 - p) * 480.0 * direction))
        if abs(shift) > 14:
            band = apply_directional_blur(band, min(23, abs(shift) / 16.0), axis="x")
        px = shift
        dx1 = max(0, px)
        dx2 = min(REEL_W, px + REEL_W)
        sx1 = dx1 - px
        sx2 = sx1 + (dx2 - dx1)
        if dx2 > dx1:
            out[y0 : y0 + bar_h, dx1:dx2] = band[:, sx1:sx2]
    return out


_X_WIPE_GRID: np.ndarray | None = None


def render_x_mask_wipe(
    img_a: np.ndarray,
    img_b: np.ndarray,
    progress: float,
) -> np.ndarray:
    """Bold geometric X-prism reveal transition (cached coordinate grid for 60fps speed)."""
    global _X_WIPE_GRID
    if _X_WIPE_GRID is None:
        yy, xx = np.mgrid[0:REEL_H, 0:REEL_W]
        nx = (xx - REEL_W * 0.5) / (REEL_W * 0.5)
        ny = (yy - REEL_H * 0.5) / (REEL_H * 0.5)
        _X_WIPE_GRID = np.minimum(np.abs(nx + ny * 0.65), np.abs(nx - ny * 0.65)).astype(np.float32)

    p = ease_in_out_cubic(progress)
    mask = (_X_WIPE_GRID < p * 1.45).astype(np.float32)
    mask = cv2.GaussianBlur(mask, (9, 9), 2.5)[:, :, None]
    blended = img_a.astype(np.float32) * (1.0 - mask) + img_b.astype(np.float32) * mask
    return np.clip(blended, 0, 255).astype(np.uint8)


_LIGHT_LEAK_X: np.ndarray | None = None


class FocalMacroShot(BaseModel):
    """Normalized focal-point pullback / dolly pan camera move for soft cinema slow-mo edits."""

    part_name: str = Field(default="detail", description="Target car/subject detail, e.g. headlight, wheel, grille_badge, taillight.")
    fx0: float = Field(default=0.5, description="Start macro focus X (0..1).")
    fy0: float = Field(default=0.64, description="Start macro focus Y (0..1).")
    zoom0: float = Field(default=2.35, description="Start macro zoom (1.8..2.7).")
    fx1: float = Field(default=0.5, description="End reveal focus X (0..1).")
    fy1: float = Field(default=0.52, description="End reveal focus Y (0..1).")
    zoom1: float = Field(default=1.04, description="End reveal zoom (1.0..1.18).")


class FocalMacroPlan(BaseModel):
    shots: list[FocalMacroShot] = Field(default_factory=list)


def render_focal_ken_burns(
    src_bgr: np.ndarray,
    *,
    fx: float,
    fy: float,
    zoom: float,
    out_w: int = REEL_W,
    out_h: int = REEL_H,
    smooth_cubic: bool = True,
) -> np.ndarray:
    """Silky sub-pixel optical zoom / dolly pan anchored cleanly on `(fx, fy)` with zero jitter or borders."""
    sh, sw = src_bgr.shape[:2]
    z = max(1.0, float(zoom))
    # Source scale matching cover fit * zoom
    base_scale = max(out_w / float(sw), out_h / float(sh)) * z
    # Half visible region in source pixels
    half_w = (out_w * 0.5) / base_scale
    half_h = (out_h * 0.5) / base_scale
    # Clamp focus center cleanly inside image bounds so zero edge reflection ever shows!
    cx = max(half_w, min(sw - half_w, float(fx) * sw))
    cy = max(half_h, min(sh - half_h, float(fy) * sh))
    # Float64 matrix for exact sub-pixel stability across 60fps frames
    mat = np.array(
        [
            [base_scale, 0.0, out_w * 0.5 - cx * base_scale],
            [0.0, base_scale, out_h * 0.5 - cy * base_scale],
        ],
        dtype=np.float64,
    )
    interp = cv2.INTER_CUBIC if smooth_cubic else cv2.INTER_LINEAR
    return cv2.warpAffine(
        src_bgr,
        mat,
        (out_w, out_h),
        flags=interp,
        borderMode=cv2.BORDER_REFLECT_101,
    )


def _log_zoom(z0: float, z1: float, progress: float) -> float:
    """Constant-perceptual-velocity optical zoom in log space (eliminates sluggish/whip uneven zoom speed)."""
    p = max(0.0, min(1.0, float(progress)))
    a = max(1.0, float(z0))
    b = max(1.0, float(z1))
    return float(a * ((b / a) ** p))


def _build_soft_cinema_shots(
    *,
    num_plates: int,
    focal_shots: Sequence[FocalMacroShot],
    total_duration_sec: float,
    beat_times_sec: Sequence[float] = (),
) -> list[dict[str, object]]:
    """Build smooth slowedit1/slowmoedit2-style timeline: alternating wide hero & dedicated crisp macro cuts.

    Every shot glides gently at 2.0-4.2%/sec in log-space zoom with zero rubber-band whip & zero bass jitter.
    """
    n_p = max(1, num_plates)
    # Target ~1.5-2.0s per shot (opening hero slightly longer ~2.4s, closing hero ~2.3s), matching reference edits!
    entries: list[dict[str, object]] = []

    # Alternate: wide 0 -> macro 0 -> wide 1 -> macro 1 -> ... -> closing wide hero
    ordered: list[tuple[str, int]] = []
    if n_p == 1:
        ordered = [("wide", 0), ("macro", 0), ("wide", 0)]
    else:
        for i in range(n_p):
            ordered.append(("wide", i))
            # Insert a dedicated crisp macro cut between wide shots (skip extra after last so outro lands cleanly on wide hero!)
            if i < n_p - 1 and total_duration_sec >= 11.0:
                ordered.append(("macro", i))
        # Ensure we don't crowd super-short reels or 10+ photo batches
        max_shots = max(n_p, int(round(total_duration_sec / 1.45)))
        if len(ordered) > max_shots:
            # Keep every wide plate first, then fill remaining slots evenly with macros
            wides = [("wide", i) for i in range(n_p)]
            extra_slots = max(0, max_shots - n_p)
            macros = [("macro", i) for i in range(min(extra_slots, n_p))]
            ordered = []
            for i in range(n_p):
                ordered.append(wides[i])
                if i < len(macros):
                    ordered.append(macros[i])

    # Weighted durations: opening hero 1.35x, closing hero 1.35x, wide 1.05x, macro 0.90x
    weights: list[float] = []
    for idx_o, (mode, _) in enumerate(ordered):
        if idx_o == 0 or idx_o == len(ordered) - 1:
            weights.append(1.38)
        elif mode == "wide":
            weights.append(1.06)
        else:
            weights.append(0.90)
    w_sum = sum(weights) or 1.0

    raw_cuts: list[float] = [0.0]
    acc = 0.0
    for w in weights[:-1]:
        acc += (w / w_sum) * total_duration_sec
        raw_cuts.append(acc)
    raw_cuts.append(total_duration_sec)

    # Gently snap interior cuts toward nearest music beat (within +-0.22s) so cuts feel hypnotic & musical!
    beats = [float(b) for b in beat_times_sec if 0.5 < b < total_duration_sec - 0.5]
    snapped: list[float] = [0.0]
    for c in raw_cuts[1:-1]:
        best_c = c
        if beats:
            nearest = min(beats, key=lambda b: abs(b - c))
            if abs(nearest - c) <= 0.22 and nearest - snapped[-1] >= 1.05:
                best_c = nearest
        snapped.append(max(snapped[-1] + 0.95, min(total_duration_sec - 0.95, best_c)))
    snapped.append(total_duration_sec)

    # Gentle glide patterns alternating push-in / drift-out + subtle micro-pan (zero violent zooming!)
    pan_patterns = (
        (0.49, 0.505, 0.51, 0.495),
        (0.512, 0.50, 0.488, 0.50),
        (0.50, 0.512, 0.50, 0.490),
        (0.488, 0.495, 0.512, 0.505),
    )
    for idx_o, (mode, plate_idx) in enumerate(ordered):
        t0 = snapped[idx_o]
        t1 = snapped[idx_o + 1]
        fs = focal_shots[plate_idx % len(focal_shots)] if focal_shots else FocalMacroShot()
        push_in = (idx_o % 2 == 0)
        z_a, z_b = (1.01, 1.075) if push_in else (1.075, 1.01)
        if mode == "macro":
            # Dedicated crisp macro plate already cropped cleanly around the detail -> gentle silky drift!
            z_a, z_b = (1.015, 1.085) if not push_in else (1.085, 1.015)
        fx0, fy0, fx1, fy1 = pan_patterns[idx_o % len(pan_patterns)]
        # Opening shot gently pulls in/out centered cleanly; subtle breath transitions only on phrase shifts
        if idx_o == 0:
            trans_kind = "none"
        elif idx_o % 3 == 0:
            trans_kind = "velvet_dip"
        else:
            trans_kind = "clean_fade"
        entries.append(
            {
                "t0": t0,
                "t1": t1,
                "kind": "soft_slowmo",
                "params": {
                    "mode": mode,
                    "plate": plate_idx,
                    "prev_idx": idx_o - 1,
                    "fx0": fx0,
                    "fy0": fy0,
                    "zoom0": z_a,
                    "fx1": fx1,
                    "fy1": fy1,
                    "zoom1": z_b,
                    "part_name": ("full_stance" if mode == "wide" else fs.part_name),
                    "trans_in": trans_kind,
                    "title": "hero" if idx_o == 0 else ("outro" if idx_o == len(ordered) - 1 else ""),
                },
            }
        )
    return entries


def detect_focal_macro_shots(
    settings: Settings,
    image_paths: Sequence[Path],
    *,
    mock: bool = False,
) -> list[FocalMacroShot]:
    """Use Gemini Vision to pinpoint headlights, badges, wheels & taillights for luxury zoom-out reveals."""
    count = len(image_paths)
    default_presets = [
        FocalMacroShot(part_name="grille_badge", fx0=0.50, fy0=0.66, zoom0=2.45, fx1=0.50, fy1=0.50, zoom1=1.04),
        FocalMacroShot(part_name="front_wheel", fx0=0.60, fy0=0.68, zoom0=2.35, fx1=0.50, fy1=0.50, zoom1=1.04),
        FocalMacroShot(part_name="side_sweep", fx0=0.24, fy0=0.65, zoom0=2.30, fx1=0.50, fy1=0.50, zoom1=1.04),
        FocalMacroShot(part_name="taillight", fx0=0.28, fy0=0.63, zoom0=2.35, fx1=0.50, fy1=0.50, zoom1=1.04),
        FocalMacroShot(part_name="rear_badge", fx0=0.50, fy0=0.64, zoom0=2.45, fx1=0.50, fy1=0.50, zoom1=1.04),
    ]
    fallback = [default_presets[i % len(default_presets)] for i in range(count)]
    if mock or not settings.has_gemini or count == 0:
        return fallback

    parts: list[object] = []
    for idx, p in enumerate(image_paths[:10]):
        try:
            with Image.open(p) as im:
                im = ImageOps.exif_transpose(im).convert("RGB")
                im.thumbnail((512, 910), Image.Resampling.LANCZOS)
                buf = BytesIO()
                im.save(buf, format="JPEG", quality=82)
            parts.append(f"Image index={idx} ({Path(p).name}):")
            parts.append(types.Part.from_bytes(data=buf.getvalue(), mime_type="image/jpeg"))
        except Exception:
            return fallback

    parts.append(
        f"""
You are a luxury automotive / commercial cinematographer directing a silky slow-mo MACRO ZOOM-OUT reel.
Return EXACTLY {count} entries in `shots` (matching image index 0..{count - 1} in order).
For each image, pinpoint the BEST visual detail on the main subject (headlight, winged badge/grille, forged wheel/rim, side roofline, or taillight/rear badge) to start a dramatic macro close-up pullback from:
- `fx0`, `fy0`: exact normalized coordinates (0.0..1.0) directly ON that detail
- `zoom0`: 2.25..2.55 for crisp macro opening
- `fx1`, `fy1`: 0.50, 0.50 (full subject reveal)
- `zoom1`: 1.03..1.06
Return JSON matching `FocalMacroPlan`.
"""
    )
    try:
        client = genai.Client(api_key=settings.gemini_api_key)
        res = client.models.generate_content(
            model=settings.gemini_video_editor_model or "gemini-3.8-flash",
            contents=parts,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=FocalMacroPlan,
                temperature=0.1,
            ),
        )
        plan = FocalMacroPlan.model_validate_json(res.text)
        out: list[FocalMacroShot] = []
        for i in range(count):
            if i < len(plan.shots):
                sh = plan.shots[i]
                out.append(
                    FocalMacroShot(
                        part_name=sh.part_name,
                        fx0=max(0.08, min(0.92, float(sh.fx0))),
                        fy0=max(0.08, min(0.92, float(sh.fy0))),
                        zoom0=max(1.85, min(2.75, float(sh.zoom0))),
                        fx1=max(0.25, min(0.75, float(sh.fx1))),
                        fy1=max(0.25, min(0.75, float(sh.fy1))),
                        zoom1=max(1.01, min(1.18, float(sh.zoom1))),
                    )
                )
            else:
                out.append(fallback[i])
        return out
    except Exception as exc:
        logger.warning("Focal macro detection failed (%s); using smart presets.", exc)
        return fallback


def render_soft_focus_dissolve(
    img_a: np.ndarray,
    img_b: np.ndarray,
    progress: float,
) -> np.ndarray:
    """Silky cinema cross-dissolve using continuous float Gaussian sigma (zero odd-kernel stepping lag)."""
    p = ease_in_out_cubic(progress)
    sigma_a = p * 5.2
    sigma_b = (1.0 - p) * 5.2
    soft_a = cv2.GaussianBlur(img_a, (0, 0), sigmaX=sigma_a, sigmaY=sigma_a) if sigma_a > 0.25 else img_a
    soft_b = cv2.GaussianBlur(img_b, (0, 0), sigmaX=sigma_b, sigmaY=sigma_b) if sigma_b > 0.25 else img_b
    return cv2.addWeighted(soft_a, 1.0 - p, soft_b, p, 0.0)


def render_light_leak_sweep(
    img_a: np.ndarray,
    img_b: np.ndarray,
    progress: float,
) -> np.ndarray:
    """Dreamy warm amber anamorphic light-leak sweep gliding across a silky cross-dissolve."""
    global _LIGHT_LEAK_X
    if _LIGHT_LEAK_X is None:
        _LIGHT_LEAK_X = np.linspace(0.0, 1.0, REEL_W, dtype=np.float32)[None, :]

    p = ease_in_out_cubic(progress)
    base = cv2.addWeighted(img_a, 1.0 - p, img_b, p, 0.0).astype(np.float32)
    # Sweeping vertical beam of golden-amber light across frame
    center = -0.25 + p * 1.50
    beam = np.exp(-((_LIGHT_LEAK_X - center) / 0.24) ** 2) * math.sin(p * math.pi)
    flare = np.zeros((REEL_H, REEL_W, 3), dtype=np.float32)
    flare[:, :, 0] = beam * 48.0    # B
    flare[:, :, 1] = beam * 128.0   # G
    flare[:, :, 2] = beam * 215.0   # R (warm golden amber)
    # Screen-like soft additive blend
    out = 255.0 - (255.0 - base) * (1.0 - np.clip(flare / 255.0, 0.0, 0.65))
    return np.clip(out, 0, 255).astype(np.uint8)


def render_soft_zoom_dissolve(
    img_a: np.ndarray,
    img_b: np.ndarray,
    progress: float,
) -> np.ndarray:
    """Luxurious slow optical zoom-through dissolve between two car angles."""
    p = ease_in_out_cubic(progress)
    za = 1.02 + 0.10 * p
    zb = 1.11 - 0.09 * p
    fa = transform_frame(img_a, zoom=za)
    fb = transform_frame(img_b, zoom=zb)
    k = int(round(math.sin(p * math.pi) * 14.0)) | 1
    if k >= 3:
        fa = cv2.GaussianBlur(fa, (k, k), 0)
        fb = cv2.GaussianBlur(fb, (k, k), 0)
    return cv2.addWeighted(fa, 1.0 - p, fb, p, 0.0)


# ---------------------------------------------------------------------------
# Dynamic non-repeating choreography builder per style category
# ---------------------------------------------------------------------------


class PartFlashRegion(BaseModel):
    """Tight normalized polygon outline for one glowing car/subject part (headlight, grille, glass, wheel, tail)."""

    part_name: str = Field(default="headlights", description="e.g. headlights, grille, windshield, front_wheel, rear_wheel, taillights, exhaust.")
    points: list[list[float]] = Field(
        default_factory=list,
        description="Normalized [x, y] vertices (0.0..1.0) hugging the EXACT contour of this part (6-14 points).",
    )
    glow_tint: Literal["white", "ice", "crimson", "amber"] = Field(
        default="white",
        description="Pure white for headlights/grille/glass/wheels; crimson for taillights if desired.",
    )


class PartFlashImagePlan(BaseModel):
    image_index: int = 0
    parts: list[PartFlashRegion] = Field(default_factory=list)


class PartFlashBatchPlan(BaseModel):
    images: list[PartFlashImagePlan] = Field(default_factory=list)


def detect_car_part_flash_masks(
    settings: Settings,
    image_paths: Sequence[Path],
    *,
    mock: bool = False,
) -> list[list[PartFlashRegion]]:
    """Use Gemini Vision to outline exact glowing polygons (headlights, grille, windshield, wheels, taillights) per photo."""
    count = len(image_paths)
    default_regions = [
        PartFlashRegion(
            part_name="headlights",
            points=[[0.14, 0.56], [0.34, 0.57], [0.35, 0.62], [0.15, 0.61]],
            glow_tint="white",
        ),
        PartFlashRegion(
            part_name="grille",
            points=[[0.31, 0.65], [0.69, 0.65], [0.68, 0.75], [0.32, 0.75]],
            glow_tint="white",
        ),
        PartFlashRegion(
            part_name="windshield",
            points=[[0.30, 0.57], [0.70, 0.57], [0.74, 0.65], [0.26, 0.65]],
            glow_tint="ice",
        ),
        PartFlashRegion(
            part_name="front_wheel",
            points=[[0.18, 0.68], [0.30, 0.66], [0.34, 0.74], [0.28, 0.81], [0.18, 0.80], [0.14, 0.74]],
            glow_tint="white",
        ),
    ]
    fallback = [[r.model_copy(deep=True) for r in default_regions] for _ in range(count)]
    if mock or not settings.has_gemini or count == 0:
        return fallback

    results: list[list[PartFlashRegion]] = []
    client = genai.Client(api_key=settings.gemini_api_key)
    model_name = settings.gemini_video_editor_model or "gemini-3.8-flash"

    # Analyze each image in clean 1-image calls for MAXIMUM polygon coordinate precision (zero cross-image drift!)
    for idx, p in enumerate(image_paths):
        try:
            with Image.open(p) as im:
                im = ImageOps.exif_transpose(im).convert("RGB")
                # Work in EXACT 9:16 cover framing so polygon coords match rendered canvas 1:1!
                ow, oh = im.size
                if oh > 0 and (ow / float(oh)) <= 0.90:
                    im = ImageOps.fit(im, (720, 1280), method=Image.Resampling.LANCZOS, centering=(0.5, 0.52))
                else:
                    im.thumbnail((720, 1280), Image.Resampling.LANCZOS)
                buf = BytesIO()
                im.save(buf, format="JPEG", quality=88)

            prompt = (
                "You are a precision VFX rotoscoping artist for a viral car-part GLOW FLASH edit (like CapCut headlight/grille/windshield/wheel pulses).\n"
                "For this single car photo, return 4 to 5 DISTINCT visible car parts in `parts` (in the best flash order from front to back or top to bottom).\n"
                "CRITICAL: Always outline ONE SINGLE part per entry (NEVER combine left+right headlights or front+rear wheels into one polygon!).\n"
                "Pick ONLY parts that are CLEARLY visible in this exact angle:\n"
                "- Front / Front 3/4 view: `left_headlight`, `right_headlight`, `grille`, `windshield`, `front_wheel`\n"
                "- Side view: `front_wheel`, `rear_wheel`, `side_window`, `side_vent`\n"
                "- Rear / Rear 3/4 view: `left_taillight`, `right_taillight`, `rear_window`, `rear_wheel`, `diffuser`\n"
                "CRITICAL COORDINATE RULES:\n"
                "- Return `points` as a closed normalized polygon list of 6 to 14 `[x, y]` pairs where `x` is 0.0 (left edge) to 1.0 (right edge) and `y` is 0.0 (top edge) to 1.0 (bottom edge).\n"
                "- Trace the EXACT tight outer edge of ONLY that part (do NOT include the bumper/road/sky around it!).\n"
                "- For `headlight` / `grille` / `windshield` / `wheel` / `side_window`: set `glow_tint=\"white\"` (or `\"ice\"` for glass).\n"
                "- For `taillight`: set `glow_tint=\"crimson\"`.\n"
                "Return JSON matching `PartFlashImagePlan`."
            )
            parsed: PartFlashImagePlan | None = None
            last_exc: Exception | None = None
            for attempt in range(2):
                try:
                    res = client.models.generate_content(
                        model=model_name,
                        contents=[
                            types.Part.from_bytes(data=buf.getvalue(), mime_type="image/jpeg"),
                            prompt,
                        ],
                        config=types.GenerateContentConfig(
                            response_mime_type="application/json",
                            response_schema=PartFlashImagePlan,
                            temperature=0.05,
                        ),
                    )
                    parsed = PartFlashImagePlan.model_validate_json(res.text)
                    break
                except Exception as exc_try:
                    last_exc = exc_try
            if parsed is None:
                raise last_exc or RuntimeError("Empty PartFlashImagePlan")
            valid_parts: list[PartFlashRegion] = []
            for reg in parsed.parts:
                pts = [
                    [max(0.0, min(1.0, float(pt[0]))), max(0.0, min(1.0, float(pt[1])))]
                    for pt in reg.points
                    if isinstance(pt, (list, tuple)) and len(pt) >= 2
                ]
                if len(pts) >= 3:
                    valid_parts.append(
                        PartFlashRegion(
                            part_name=(reg.part_name or "part").strip().lower(),
                            points=pts,
                            glow_tint=reg.glow_tint if reg.glow_tint in ("white", "ice", "crimson", "amber") else "white",
                        )
                    )
            results.append(valid_parts[:6] if valid_parts else fallback[idx])
            logger.info(
                "PartFlash polygons [%d %s]: %s",
                idx,
                Path(p).name,
                ", ".join(f"{r.part_name}({len(r.points)}pt)" for r in results[-1]),
            )
        except Exception as exc:
            logger.warning("PartFlash polygon detection failed on %s (%s); using fallback.", p, exc)
            results.append(fallback[idx])
    return results


def _chaikin_smooth_closed(pts: np.ndarray, iterations: int = 2) -> np.ndarray:
    """Subdivide a closed polygon smoothly (Chaikin corner cutting) for organic car contours."""
    cur = pts.astype(np.float32)
    for _ in range(iterations):
        nxt = np.empty((len(cur) * 2, 2), dtype=np.float32)
        p_next = np.roll(cur, -1, axis=0)
        nxt[0::2] = 0.75 * cur + 0.25 * p_next
        nxt[1::2] = 0.25 * cur + 0.75 * p_next
        cur = nxt
    return cur


def build_part_glow_layer(
    shape_hw: tuple[int, int],
    region: PartFlashRegion,
) -> tuple[np.ndarray, np.ndarray]:
    """Rasterize a razor-clean core fill mask + multi-layer optical bloom halo for one car part."""
    h, w = shape_hw
    mask_u8 = np.zeros((h, w), dtype=np.uint8)
    pts_px = np.array(
        [[pt[0] * (w - 1), pt[1] * (h - 1)] for pt in region.points],
        dtype=np.float32,
    )
    tokens = set((region.part_name or "").lower().replace("-", "_").split("_"))
    is_single_wheel = bool(tokens & {"wheel", "rim", "tire", "tyre"}) and not bool(tokens & {"wheels", "rims", "tires", "tyres", "trim"})
    drew_ellipse = False
    if is_single_wheel and len(pts_px) >= 5:
        bx, by, bw, bh = cv2.boundingRect(np.round(pts_px).astype(np.int32))
        if bw > 16 and bh > 16:
            ell = cv2.fitEllipse(pts_px)
            (ecx, ecy), (ew, eh), _ang = ell
            max_side = max(ew, eh)
            min_side = max(1.0, min(ew, eh))
            # Guard against degenerate elongated ovals spanning across the whole car!
            if (
                max_side / min_side <= 1.75
                and ew <= bw * 1.28
                and eh <= bh * 1.28
                and bx <= ecx <= bx + bw
                and by <= ecy <= by + bh
            ):
                cv2.ellipse(mask_u8, ell, 255, thickness=-1, lineType=cv2.LINE_AA)
                drew_ellipse = True
    if not drew_ellipse:
        if len(pts_px) >= 3:
            smooth_pts = _chaikin_smooth_closed(pts_px, iterations=2)
            cv2.fillPoly(mask_u8, [np.round(smooth_pts).astype(np.int32)], 255, lineType=cv2.LINE_AA)
        else:
            cv2.fillPoly(mask_u8, [np.round(pts_px).astype(np.int32)], 255, lineType=cv2.LINE_AA)
    # Feather edge softly so the glowing part melts organically into adjacent bodywork (zero jagged edges!)
    core = cv2.GaussianBlur(mask_u8.astype(np.float32) / 255.0, (0, 0), sigmaX=2.6, sigmaY=2.6)
    core = np.clip(core * 1.12, 0.0, 1.0)

    # 3-layer optical bloom halo: crisp tight rim + rich mid glow + wide atmospheric spill
    b1 = cv2.GaussianBlur(core, (0, 0), sigmaX=10.0, sigmaY=10.0)
    b2 = cv2.GaussianBlur(core, (0, 0), sigmaX=28.0, sigmaY=28.0)
    b3 = cv2.GaussianBlur(core, (0, 0), sigmaX=58.0, sigmaY=58.0)
    halo = np.clip(0.55 * b1 + 0.45 * b2 + 0.30 * b3, 0.0, 1.35)

    # BGR bloom tint colors (core stays blinding near-white; outer halo carries subtle mood tint!)
    if region.glow_tint == "crimson":
        halo_bgr = np.array([62.0, 68.0, 255.0], dtype=np.float32)
        core_bgr = np.array([218.0, 224.0, 255.0], dtype=np.float32)
    elif region.glow_tint == "ice":
        halo_bgr = np.array([255.0, 240.0, 212.0], dtype=np.float32)
        core_bgr = np.array([255.0, 252.0, 246.0], dtype=np.float32)
    elif region.glow_tint == "amber":
        halo_bgr = np.array([96.0, 198.0, 255.0], dtype=np.float32)
        core_bgr = np.array([225.0, 246.0, 255.0], dtype=np.float32)
    else:
        halo_bgr = np.array([248.0, 250.0, 255.0], dtype=np.float32)
        core_bgr = np.array([255.0, 255.0, 255.0], dtype=np.float32)

    glow_bgr = np.clip(
        core[:, :, None] * core_bgr[None, None, :] * 0.25 + halo[:, :, None] * halo_bgr[None, None, :] * 0.92,
        0.0,
        255.0,
    ).astype(np.float32)
    return core, glow_bgr


def apply_part_flash_pulse(
    base_bgr: np.ndarray,
    core_mask: np.ndarray,
    glow_bgr: np.ndarray,
    intensity: float,
    *,
    glow_tint: str = "white",
) -> np.ndarray:
    """Composite a dazzling CapCut-style selective car-part flash pulse at `intensity` (0..1), ROI-accelerated."""
    k = max(0.0, min(1.0, float(intensity)))
    if k < 0.015:
        return base_bgr
    # Crop blend strictly to non-zero halo bounding box (5-8x faster at 60fps!)
    ys, xs = np.where(glow_bgr[:, :, 0] + glow_bgr[:, :, 1] + glow_bgr[:, :, 2] > 2.0)
    if ys.size == 0:
        return base_bgr
    y0, y1 = int(ys.min()), int(ys.max()) + 1
    x0, x1 = int(xs.min()), int(xs.max()) + 1

    out_full = base_bgr.copy()
    roi = base_bgr[y0:y1, x0:x1].astype(np.float32)
    halo_norm = np.clip((glow_bgr[y0:y1, x0:x1] * k) / 255.0, 0.0, 0.95)
    blended = 255.0 - (255.0 - roi) * (1.0 - halo_norm)
    core_col = np.array([222.0, 228.0, 255.0], dtype=np.float32) if glow_tint == "crimson" else np.array([255.0, 255.0, 255.0], dtype=np.float32)
    c_alpha = np.clip(core_mask[y0:y1, x0:x1] * (0.94 * (k ** 0.72)), 0.0, 0.96)[:, :, None]
    blended = blended * (1.0 - c_alpha) + core_col[None, None, :] * c_alpha
    out_full[y0:y1, x0:x1] = np.clip(blended, 0, 255).astype(np.uint8)
    return out_full


@dataclass(frozen=True)
class LyricalWordEvent:
    """One word-locked kinetic lyric event for `lyrical_car_edit`."""

    word: str
    start_sec: float
    end_sec: float
    kind: Literal["normal", "accent", "hero_giant"] = "normal"


_LYRICAL_POWER_WORDS: frozenset[str] = frozenset(
    {
        "love", "moon", "alive", "fire", "soul", "night", "heart", "die", "fly",
        "sky", "feel", "dark", "forever", "burn", "fall", "fell", "dreams", "dream",
        "stars", "eyes", "yours", "mine", "wild", "lost", "free", "always", "never",
        "light", "shadow", "pain", "save", "stay", "run", "high", "low", "alone",
        "dil", "pyaar", "pyar", "ishq", "raat", "zindagi", "yaad", "jaan", "sukoon",
        "khwaab", "chaand", "chand", "saath", "tu", "tere", "meri", "junoon",
    }
)


def build_lyrical_word_events(
    cues: Sequence[object],
    *,
    duration_sec: float,
) -> list[LyricalWordEvent]:
    """Flatten word-synced `LyricCue`s into clean `normal` / `accent` (crimson) / `hero_giant` word events."""
    raw_words: list[tuple[str, float, float]] = []
    for cue in cues:
        words = getattr(cue, "words", None) or []
        for wt in words:
            clean = "".join(ch for ch in str(getattr(wt, "word", "") or "").strip() if ch.isalnum() or ch in ("'", "-"))
            if not clean:
                continue
            s_t = max(0.0, float(getattr(wt, "start_sec", 0.0)))
            e_t = min(duration_sec, max(s_t + 0.14, float(getattr(wt, "end_sec", s_t + 0.30))))
            raw_words.append((clean.upper(), s_t, e_t))
    if not raw_words:
        return []

    events: list[LyricalWordEvent] = []
    last_hero_t = -9.0
    for idx, (w_txt, s_t, e_t) in enumerate(raw_words):
        # Extend hold slightly up to next word start (max +0.35s gap fill so words never flicker blank awkwardly!)
        if idx + 1 < len(raw_words):
            nxt_s = raw_words[idx + 1][1]
            e_hold = min(nxt_s, max(e_t, min(nxt_s, e_t + 0.25)))
        else:
            e_hold = min(duration_sec, max(e_t + 0.45, duration_sec - 0.10))
        dur_w = e_hold - s_t
        low = w_txt.lower().strip("'-")
        is_last = idx == len(raw_words) - 1
        if is_last:
            kind: Literal["normal", "accent", "hero_giant"] = "accent"
        elif (dur_w >= 0.68 or (low in _LYRICAL_POWER_WORDS and dur_w >= 0.48)) and len(w_txt) >= 3 and (s_t - last_hero_t) >= 2.2:
            kind = "hero_giant"
            last_hero_t = s_t
        elif low in _LYRICAL_POWER_WORDS or (idx > 0 and idx % 5 == 0):
            kind = "accent"
        else:
            kind = "normal"
        events.append(LyricalWordEvent(word=w_txt, start_sec=round(s_t, 3), end_sec=round(e_hold, 3), kind=kind))
    return events


def render_lyrical_word_layer(
    event: LyricalWordEvent,
    *,
    font_path: Path,
) -> np.ndarray:
    """Render one condensed viral lyric word layer (`normal`, crimson `accent`, or colossal stretched `hero_giant`)."""
    clean_word = (event.word or "").strip().upper()
    if not clean_word:
        return np.zeros((REEL_H, REEL_W, 4), dtype=np.uint8)

    if event.kind == "hero_giant":
        # Colossal edge-to-edge vertically-stretched translucent poster word (like MOON / LOVE in lyricaledit.mp4!)
        tmp_w, tmp_h = 1100, 620
        tmp_im = Image.new("RGBA", (tmp_w, tmp_h), (0, 0, 0, 0))
        dr = ImageDraw.Draw(tmp_im)
        fs = 420
        try:
            fnt = ImageFont.truetype(str(font_path), fs)
        except OSError:
            fnt = ImageFont.load_default()
        bb = dr.textbbox((0, 0), clean_word, font=fnt)
        tw, th = max(1, bb[2] - bb[0]), max(1, bb[3] - bb[1])
        # Scale tight crop horizontally to ~94% screen width and stretch vertically to ~64% height!
        crop_im = Image.new("RGBA", (tw + 24, th + 24), (0, 0, 0, 0))
        cdr = ImageDraw.Draw(crop_im)
        cdr.text((-bb[0] + 12, -bb[1] + 12), clean_word, font=fnt, fill=(238, 240, 236, 178))
        target_w = int(REEL_W * 0.94)
        target_h = int(REEL_H * 0.62)
        stretched = crop_im.resize((target_w, target_h), Image.Resampling.LANCZOS)
        canvas = Image.new("RGBA", (REEL_W, REEL_H), (0, 0, 0, 0))
        canvas.paste(stretched, ((REEL_W - target_w) // 2, (REEL_H - target_h) // 2), stretched)
        rgba = np.array(canvas, dtype=np.uint8)
        bgr = cv2.cvtColor(rgba[:, :, :3], cv2.COLOR_RGB2BGR)
        return np.dstack([bgr, rgba[:, :, 3]])

    # Crisp centered normal / crimson accent word (condensed tall poster style, dark edge keeps red sharp even on red cars!)
    color_rgb = (228, 32, 36) if event.kind == "accent" else (240, 244, 242)
    font_size = 186 if event.kind == "accent" else 156
    return render_bold_title_layer(
        clean_word,
        font_path=font_path,
        font_size=font_size,
        color_rgb=color_rgb,
        stroke_rgb=(0, 0, 0),
        stroke_width=(4 if event.kind == "accent" else 2),
        y_center_ratio=0.50,
        letter_spacing=4,
    )


_PORTAL_GRID_XY: tuple[np.ndarray, np.ndarray] | None = None


def render_ghost_slide_flow(
    plates: Sequence[np.ndarray],
    *,
    t_sec: float,
    clip_dur: float = 0.62,
    direction: int = 1,
    shift_px: float = 240.0,
    dark_canvas: np.ndarray | None = None,
) -> np.ndarray:
    """Dual-track staggered horizontal slide & ghost fade flow (editTutorial.mp4).

    Two overlapping tracks staggered by exactly `0.5 * clip_dur`: each photo glides
    horizontally (left -> center -> right, or reverse if `direction=-1`) while fading
    smoothly `0% -> 100% -> 0%` opacity so transitions stay fluid with zero jarring cuts.
    """
    n = max(1, len(plates))
    dur_c = max(0.24, float(clip_dur))
    half_c = dur_c * 0.5
    if dark_canvas is not None:
        base_h, base_w = dark_canvas.shape[:2]
        acc = dark_canvas.astype(np.float32)
    else:
        base_h, base_w = plates[0].shape[:2]
        acc = np.full((base_h, base_w, 3), 10.0, dtype=np.float32)

    # Track A (clips 0, 2, 4...) & Track B (clips 1, 3, 5... staggered by +half_c)
    slot_idx = int(math.floor(max(0.0, t_sec) / half_c))
    active_slots = (slot_idx - 1, slot_idx)
    dir_sign = 1.0 if direction >= 0 else -1.0

    accum_rgb = np.zeros((base_h, base_w, 3), dtype=np.float32)
    total_w = 0.0
    for sl in active_slots:
        if sl < 0:
            continue
        t_start = sl * half_c
        u = (t_sec - t_start) / dur_c
        if u < 0.0 or u > 1.0:
            continue
        # Smooth bell opacity: 0% at edges, 100% peak right at center (u=0.5)!
        op = math.sin(u * math.pi) ** 1.10
        if op <= 0.01:
            continue
        # Smooth horizontal glide left -> center -> right (with subtle 1.06 -> 1.02 breathe)
        dx = dir_sign * (u - 0.5) * 2.0 * float(shift_px)
        zoom_u = 1.07 - 0.03 * math.sin(u * math.pi)
        img = plates[sl % n]
        warped = transform_frame(img, out_w=base_w, out_h=base_h, zoom=zoom_u, dx=dx)
        accum_rgb += warped.astype(np.float32) * op
        total_w += op

    if total_w <= 0.001:
        return np.clip(acc, 0, 255).astype(np.uint8)
    # Mix cleanly over dark cinema backdrop using total opacity capped at 1.0 (smooth ghost overlap!)
    alpha = min(1.0, total_w)
    fg = accum_rgb / max(1e-4, total_w)
    out = acc * (1.0 - alpha) + fg * alpha
    return np.clip(out, 0, 255).astype(np.uint8)


def render_diagonal_mirror_mask_reveal(
    bg_bgr: np.ndarray,
    montage_bgr: np.ndarray,
    fg_cutout_bgra: np.ndarray,
    *,
    progress: float,
    angle_deg: float = -27.0,
    accent_rgb: tuple[int, int, int] = (255, 255, 255),
    feather_px: float = 0.014,
    cutout_scale: float = 1.0,
    cutout_dy: float = 0.0,
    shadow_alpha: float = 0.52,
) -> np.ndarray:
    """3-layer Diagonal Mirror-Mask Subject Depth Reveal (editTutorial2.mp4).

    - Layer 1 (Background): hero base image (slightly darkened for depth separation)
    - Layer 2 (Midground): rapid action montage revealed through an expanding Mirror Mask
      rotating smoothly `0 deg -> angle_deg` (`-27 deg`) from hairline slit to full canvas
    - Layer 3 (Foreground): clean `rembg` hero cutout anchored boldly in front
    """
    global _PORTAL_GRID_XY
    h, w = bg_bgr.shape[:2]
    if _PORTAL_GRID_XY is None or _PORTAL_GRID_XY[0].shape != (h, w):
        yy, xx = np.mgrid[0:h, 0:w]
        nx = ((xx - w * 0.5) / float(max(1, h))).astype(np.float32)
        ny = ((yy - h * 0.5) / float(max(1, h))).astype(np.float32)
        _PORTAL_GRID_XY = (nx, ny)
    nx, ny = _PORTAL_GRID_XY

    p = max(0.0, min(1.0, float(progress)))
    e_rot = ease_in_out_cubic(min(1.0, p / 0.85))
    e_open = ease_in_out_cubic(p)
    theta = math.radians(float(angle_deg) * e_rot)
    cos_t = math.cos(theta)
    sin_t = math.sin(theta)

    # Signed perpendicular distance from the rotating center mirror line
    dist = np.abs(-nx * sin_t + ny * cos_t)
    # Start as a crisp hairline slit (0.008) and expand smoothly to clear all 4 screen corners (~0.66)
    half_open = 0.008 + 0.66 * e_open
    f_band = max(0.006, float(feather_px))
    mask = np.clip((half_open - dist) / f_band, 0.0, 1.0)

    bg_f = bg_bgr.astype(np.float32)
    mt_f = montage_bgr.astype(np.float32)
    mid = bg_f * (1.0 - mask[:, :, None]) + mt_f * mask[:, :, None]

    # Subtle glowing rim highlight tracing the expanding slit boundary while portal is opening
    if 0.02 < p < 0.94:
        edge_glow = np.exp(-((dist - half_open) / 0.011) ** 2) * (1.0 - 0.55 * p)
        rim_bgr = np.array(
            [float(accent_rgb[2]), float(accent_rgb[1]), float(accent_rgb[0])],
            dtype=np.float32,
        )
        # Blend bright white core + subtle subject accent hue along slit edges
        rim_mix = 0.55 * np.array([255.0, 255.0, 255.0], dtype=np.float32) + 0.45 * rim_bgr
        mid = mid + edge_glow[:, :, None] * rim_mix[None, None, :] * 0.72

    mid_u8 = np.clip(mid, 0, 255).astype(np.uint8)
    return composite_bgra_onto_bgr(
        mid_u8,
        fg_cutout_bgra,
        scale=cutout_scale,
        dy=cutout_dy,
        shadow_offset=(0, 22),
        shadow_alpha=shadow_alpha,
    )


def _build_stomp_progression(title_main: str) -> list[str]:
    clean = (title_main or "BEAST").strip().upper()
    if len(clean) <= 3:
        return [clean[: i + 1] for i in range(len(clean))]
    # 4 progressive stomp hits leading to full word
    pts = [
        max(1, len(clean) // 4),
        max(2, len(clean) // 2),
        max(3, (len(clean) * 3) // 4),
        len(clean),
    ]
    out: list[str] = []
    for p in pts:
        sub = clean[:p].strip()
        if sub and (not out or out[-1] != sub):
            out.append(sub)
    if out[-1] != clean:
        out.append(clean)
    return out


def _build_style_choreography(
    *,
    style: ViralEditStyle,
    num_plates: int,
    num_macros: int,
    cutout_indices: list[int],
    rng: random.Random,
) -> list[tuple[int, str, dict[str, object]]]:
    """Generate a FRESH, non-repeating beat choreography guaranteeing EVERY uploaded image (up to 15) appears."""
    n_p = max(1, num_plates)
    n_m = max(1, num_macros)
    p_deck = list(range(n_p))
    m_deck = list(range(n_m))
    rng.shuffle(p_deck)
    rng.shuffle(m_deck)
    dirs = ["left", "right", "up"]

    p_pos = [0]
    m_pos = [0]
    shown_plates: set[int] = set()

    def next_p(*, count_as_shown: bool = True) -> int:
        idx = p_deck[p_pos[0] % n_p]
        p_pos[0] += 1
        if count_as_shown:
            shown_plates.add(idx)
        return idx

    def next_m() -> int:
        idx = m_deck[m_pos[0] % n_m]
        m_pos[0] += 1
        if idx < n_p:
            shown_plates.add(idx)
        return idx

    def pick_cut(step: int) -> int:
        c = cutout_indices[step % len(cutout_indices)]
        shown_plates.add(c)
        return c

    # Always slam the main drop with a massive hero punch + title!
    seq: list[tuple[int, str, dict[str, object]]] = [
        (2, "hero_punch", {"plate": next_p(), "zoom0": 1.24, "zoom1": 1.03, "angle0": rng.choice([-2.4, 2.4]), "title": "hero"}),
    ]

    # When user uploads 9-15 photos, use snappy 1-beat pacing on punches so EVERY photo gets screen time!
    fast_span = 1 if n_p >= 9 else 2

    if style == "car_cutout_funk":
        pattern = [
            (1, "macro_whip", {"macro": next_m(), "dir": rng.choice(dirs), "zoom0": 1.20, "zoom1": 1.04}),
            (1, "macro_whip", {"macro": next_m(), "dir": rng.choice(dirs), "zoom0": 1.18, "zoom1": 1.02}),
            (2, "cutout_drop", {"bg_plate": next_p(count_as_shown=False), "cutout_idx": pick_cut(1)}),
            (1, "hero_punch", {"plate": next_p(), "zoom0": 1.20, "zoom1": 1.03, "angle0": -2.0}),
            (1, "macro_whip", {"macro": next_m(), "dir": rng.choice(dirs), "zoom0": 1.22, "zoom1": 1.04}),
            (2, "cinema_bars", {"a": next_p(), "b": next_p(), "c": next_p()}),
            (1, "hero_punch", {"plate": next_p(), "zoom0": 1.19, "zoom1": 1.02, "angle0": 2.0}),
            (1, "macro_whip", {"macro": next_m(), "dir": rng.choice(dirs), "zoom0": 1.22, "zoom1": 1.05}),
            (2, "cutout_drop", {"bg_plate": next_p(count_as_shown=False), "cutout_idx": pick_cut(2)}),
            (2, "split_vert", {"bg": next_p(count_as_shown=False), "panel": next_p()}),
            (1, "macro_whip", {"macro": next_m(), "dir": rng.choice(dirs), "zoom0": 1.20, "zoom1": 1.04}),
            (1, "hero_punch", {"plate": next_p(), "zoom0": 1.20, "zoom1": 1.03, "angle0": -1.8}),
        ]
        seq.extend(pattern)

    elif style == "split_panel_velocity":
        pattern = [
            (2, "split_vert", {"bg": next_p(count_as_shown=False), "panel": next_p()}),
            (1, "hero_punch", {"plate": next_p(), "zoom0": 1.18, "zoom1": 1.03, "angle0": 1.8}),
            (2, "split_horiz", {"bg": next_p(count_as_shown=False), "top": next_m(), "bot": next_m()}),
            (2, "pip_card", {"bg": next_p(count_as_shown=False), "card": next_p()}),
            (1, "macro_whip", {"macro": next_m(), "dir": "right", "zoom0": 1.20, "zoom1": 1.04}),
            (2, "cinema_bars", {"a": next_p(), "b": next_p(), "c": next_p()}),
            (2, "split_vert", {"bg": next_p(count_as_shown=False), "panel": next_p()}),
            (2, "pip_card", {"bg": next_p(count_as_shown=False), "card": next_p()}),
            (2, "split_horiz", {"bg": next_p(count_as_shown=False), "top": next_m(), "bot": next_m()}),
            (fast_span, "hero_punch", {"plate": next_p(), "zoom0": 1.18, "zoom1": 1.02, "angle0": 2.0, "title": "outro"}),
        ]
        seq.extend(pattern)

    elif style == "stomp_title_strobe":
        pattern = [
            (1, "hero_punch", {"plate": next_p(), "zoom0": 1.22, "zoom1": 1.02, "angle0": 2.2}),
            (1, "macro_whip", {"macro": next_m(), "dir": "left", "zoom0": 1.22, "zoom1": 1.04}),
            (1, "hero_punch", {"plate": next_p(), "zoom0": 1.22, "zoom1": 1.02, "angle0": -2.2}),
            (1, "macro_whip", {"macro": next_m(), "dir": "right", "zoom0": 1.22, "zoom1": 1.04}),
            (2, "cinema_bars", {"a": next_p(), "b": next_p(), "c": next_p()}),
            (1, "hero_punch", {"plate": next_p(), "zoom0": 1.22, "zoom1": 1.03, "angle0": 1.8}),
            (1, "macro_whip", {"macro": next_m(), "dir": "up", "zoom0": 1.24, "zoom1": 1.05}),
            (2, "cutout_drop", {"bg_plate": next_p(count_as_shown=False), "cutout_idx": pick_cut(2)}),
            (1, "hero_punch", {"plate": next_p(), "zoom0": 1.20, "zoom1": 1.02, "angle0": -1.8}),
            (1, "macro_whip", {"macro": next_m(), "dir": "right", "zoom0": 1.22, "zoom1": 1.04}),
            (2, "x_wipe", {"a": next_p(), "b": next_p()}),
        ]
        seq.extend(pattern)

    elif style == "soft_cinema_slowmo":
        # Lush slow-mo grand-tourer sequence: zero strobe, silky optical dissolves & light leaks
        trans_cycle = ("soft_focus", "light_leak", "soft_zoom")
        seq = []
        for idx_s in range(max(n_p, 6)):
            p_cur = next_p()
            trans_kind = trans_cycle[idx_s % len(trans_cycle)]
            seq.append(
                (
                    4,
                    "soft_slowmo",
                    {
                        "plate": p_cur,
                        "zoom0": 1.00 if idx_s % 2 == 0 else 1.09,
                        "zoom1": 1.09 if idx_s % 2 == 0 else 1.00,
                        "pan_dir": -1 if idx_s % 2 == 0 else 1,
                        "trans_in": trans_kind,
                        "title": "hero" if idx_s == 0 else ("outro" if idx_s == max(n_p, 6) - 1 else ""),
                    },
                )
            )
        return seq

    elif style == "part_flash_glow":
        # Part-by-part headlight / grille / windshield / wheel glow-flash sequence
        seq = []
        for idx_p in range(max(n_p, 4)):
            seq.append((4, "part_flash", {"plate": next_p()}))
        return seq

    elif style == "lyrical_car_edit":
        # Word-by-word synced lyric transformation sequence across every uploaded car angle
        seq = []
        for idx_p in range(max(n_p, 4)):
            seq.append((2, "lyrical_word", {"plate": next_p()}))
        return seq

    elif style == "portal_slide_reveal":
        # Dual-tutorial signature: staggered ghost-slide conveyor -> diagonal mirror-mask portal reveal -> outro
        seq = [(1, "ghost_slide", {"dir": 1, "plate": next_p()}) for _ in range(n_p)]
        seq.append((8, "portal_reveal", {"cutout_idx": pick_cut(0), "plate": 0}))
        seq.append((4, "ghost_slide", {"dir": -1, "plate": next_p()}))
        seq.append((2, "depth_outro", {"plate": pick_cut(0), "cutout_idx": pick_cut(0)}))
        return seq

    elif style == "cinema_strip_hype":
        pattern = [
            (2, "cinema_bars", {"a": next_p(), "b": next_p(), "c": next_p()}),
            (2, "x_wipe", {"a": next_p(), "b": next_p()}),
            (1, "hero_punch", {"plate": next_p(), "zoom0": 1.20, "zoom1": 1.04, "angle0": -1.6}),
            (1, "macro_whip", {"macro": next_m(), "dir": "right", "zoom0": 1.20, "zoom1": 1.04}),
            (2, "cinema_bars", {"a": next_p(), "b": next_p(), "c": next_p()}),
            (2, "split_horiz", {"bg": next_p(count_as_shown=False), "top": next_m(), "bot": next_m()}),
            (2, "x_wipe", {"a": next_p(), "b": next_p()}),
            (2, "pip_card", {"bg": next_p(count_as_shown=False), "card": next_p()}),
        ]
        seq.extend(pattern)

    else:
        # `viral_mashup`: Shuffle modular viral blocks so EVERY run has fresh order & cuts!
        blocks: list[list[tuple[int, str, dict[str, object]]]] = [
            [
                (1, "hero_punch", {"plate": next_p(), "zoom0": 1.20, "zoom1": 1.04, "angle0": -1.8}),
                (1, "macro_whip", {"macro": next_m(), "dir": rng.choice(dirs), "zoom0": 1.18, "zoom1": 1.02}),
            ],
            [(2, "split_vert", {"bg": next_p(count_as_shown=False), "panel": next_p()})],
            [(2, "cutout_drop", {"bg_plate": next_p(count_as_shown=False), "cutout_idx": pick_cut(1)})],
            [(2, "split_horiz", {"bg": next_p(count_as_shown=False), "top": next_m(), "bot": next_m()})],
            [(2, "cinema_bars", {"a": next_p(), "b": next_p(), "c": next_p()})],
            [(2, "pip_card", {"bg": next_p(count_as_shown=False), "card": next_p()})],
            [(2, "x_wipe", {"a": next_p(), "b": next_p()})],
            [
                (1, "hero_punch", {"plate": next_p(), "zoom0": 1.22, "zoom1": 1.04, "angle0": 1.8}),
                (1, "macro_whip", {"macro": next_m(), "dir": rng.choice(dirs), "zoom0": 1.20, "zoom1": 1.03}),
            ],
        ]
        rng.shuffle(blocks)
        for blk in blocks:
            seq.extend(blk)

    # GUARANTEE EVERY SINGLE UPLOADED IMAGE (up to 15) appears clearly in the Reel!
    unseen = [i for i in p_deck if i not in shown_plates]
    while len(unseen) >= 3:
        a, b, c = unseen.pop(0), unseen.pop(0), unseen.pop(0)
        seq.append((2, "cinema_bars", {"a": a, "b": b, "c": c}))
        shown_plates.update((a, b, c))
    for rem_idx in unseen:
        seq.append((1, "hero_punch", {"plate": rem_idx, "zoom0": 1.20, "zoom1": 1.03, "angle0": rng.choice([-1.8, 1.8])}))
        shown_plates.add(rem_idx)

    seq.append((2, "depth_outro", {"plate": pick_cut(0), "cutout_idx": pick_cut(0)}))

    # Extra safety tail blocks in case of higher-BPM or longer 22s+ tracks
    seq.extend(
        [
            (2, "hero_punch", {"plate": next_p(), "zoom0": 1.18, "zoom1": 1.02, "angle0": -1.8, "title": "outro"}),
            (2, "split_vert", {"bg": next_p(count_as_shown=False), "panel": next_p()}),
            (2, "depth_outro", {"plate": pick_cut(0), "cutout_idx": pick_cut(0)}),
        ]
    )
    return seq


def _auto_macro_crops_for_images(imgs: Sequence[Path]) -> list[tuple[int, tuple[float, float, float, float]]]:
    """Build crisp macro crop boxes covering every uploaded image (at least 6, up to 15)."""
    boxes = [
        (0.05, 0.28, 0.60, 0.82),
        (0.38, 0.32, 0.94, 0.86),
        (0.18, 0.34, 0.82, 0.86),
        (0.02, 0.40, 0.62, 0.94),
        (0.36, 0.16, 0.92, 0.74),
        (0.42, 0.42, 0.98, 0.96),
    ]
    n = max(1, len(imgs))
    total = max(6, n)
    return [(i % n, boxes[i % len(boxes)]) for i in range(total)]


# ---------------------------------------------------------------------------
# High-level 60fps Viral VFX Renderer (works on ANY images or videos!)
# ---------------------------------------------------------------------------


def render_viral_car_edit(
    settings: Settings,
    *,
    image_paths: Sequence[Path],
    audio_path: Path,
    output_mp4: Path,
    work_dir: Path,
    title_main: str = "UNLEASHED",
    title_sub: str = "PURE ENERGY",
    outro_main: str = "",
    outro_sub: str = "PURE VIBES",
    accent_rgb: tuple[int, int, int] = (235, 32, 42),
    style: ViralEditStyle = "viral_mashup",
    grade_mode: ViralGradeMode = "aggressive_auto",
    flutter_intensity: ViralFlutterIntensity = "intense",
    no_title: bool = False,
    target_duration_sec: float = 16.5,
    buildup_sec: float = 3.0,
    fps: int = 60,
    seed: int | None = None,
    bass_flutter: bool = True,
    song_title: str = "",
    lyric_language: Literal["en", "hi"] = "en",
) -> dict[str, object]:
    """Render an ultra-crisp 60fps beat-locked viral edit with real sub-bass image flutter."""
    if not image_paths:
        raise ValueError("At least 1 image or video is required.")
    ffmpeg_exe = resolve_ffmpeg_exe(settings)
    work_dir.mkdir(parents=True, exist_ok=True)
    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)

    # Support BOTH images and videos (extract crisp frames from videos if user sent videos!)
    img_exts = {".png", ".jpg", ".jpeg", ".webp"}
    imgs: list[Path] = []
    vids: list[Path] = []
    for raw_p in image_paths:
        p = Path(raw_p)
        if not p.exists():
            continue
        if p.suffix.lower() in img_exts:
            imgs.append(p)
        else:
            vids.append(p)
    if vids:
        imgs.extend(extract_frames_from_videos(ffmpeg_exe, vids, work_dir, frames_per_video=max(2, 6 // len(vids))))
    if not imgs:
        raise ValueError("No readable images/frames found for viral VFX edit.")

    requested_style = style
    if style == "auto_best":
        decision = select_best_viral_style_ai(
            settings,
            image_paths=imgs,
            user_instructions=f"{title_main} {title_sub}".strip(),
        )
        style = decision.selected_style
        grade_mode = decision.recommended_grade
        flutter_intensity = decision.recommended_flutter
        bass_flutter = style not in {"soft_cinema_slowmo", "part_flash_glow", "lyrical_car_edit", "portal_slide_reveal"}
        logger.info("Auto-Best resolved style=%s (%s)", style, decision.reason)

    # 1. Exact music drop, continuous bass curve, & beat grid analysis
    analysis = analyze_music_drop_and_beats(
        audio_path,
        ffmpeg_exe=ffmpeg_exe,
        work_dir=work_dir,
        target_duration_sec=target_duration_sec,
        buildup_sec=buildup_sec,
    )
    dur = analysis.window_duration_sec
    drop_t = analysis.drop_time_in_window_sec
    total_frames = int(round(dur * fps))

    is_soft_mode = style == "soft_cinema_slowmo"
    is_flash_mode = style == "part_flash_glow"
    is_lyrical_mode = style == "lyrical_car_edit"
    is_portal_mode = style == "portal_slide_reveal"
    # 2. Load & grade plates + macro crops + pre-blurred backgrounds (up to MAX_VIRAL_IMAGES = 15!)
    capped_imgs = imgs[:MAX_VIRAL_IMAGES]
    plates: list[np.ndarray] = []
    macros: list[np.ndarray] = []
    base_1080: list[np.ndarray] = []
    macro_1080: list[np.ndarray] = []
    dark_blur_1080: list[np.ndarray] = []
    cutout_indices: list[int] = [0]
    cutouts: dict[int, np.ndarray] = {}

    if not is_soft_mode and not is_flash_mode and not is_lyrical_mode and not is_portal_mode:
        for p in capped_imgs:
            raw = load_cover_9_16(p, width=REEL_W, height=REEL_H, centering=(0.5, 0.52), zoom_margin=1.18)
            plates.append(_apply_grade_mode(raw, grade_mode))

        for idx_i, box in _auto_macro_crops_for_images(capped_imgs):
            m_img = load_macro_crop_9_16(capped_imgs[idx_i % len(capped_imgs)], box_norm=box, width=REEL_W, height=REEL_H, zoom_margin=1.16)
            macros.append(_apply_grade_mode(m_img, grade_mode))

        base_1080 = [transform_frame(pl, zoom=1.0) for pl in plates]
        macro_1080 = [transform_frame(m, zoom=1.0) for m in macros]
        # Pre-blur dark backgrounds ONCE (instead of 990 times inside the render loop!)
        dark_blur_1080 = [
            (cv2.GaussianBlur(b, (25, 25), 0).astype(np.float32) * 0.44).astype(np.uint8)
            for b in base_1080
        ]

        # 3. Extract up to 3 clean transparent foreground subject cutouts via `rembg` (spread across batch)
        logger.info("Extracting transparent subject cutouts with rembg...")
        from rembg import new_session

        rembg_sess = new_session("u2net")
        cutout_candidates = [0, len(base_1080) // 2, len(base_1080) - 1]
        cutout_indices = list(dict.fromkeys(cutout_candidates))
        cutouts = {
            ci: extract_subject_cutout_bgra(base_1080[ci], session=rembg_sess)
            for ci in cutout_indices
        }

    font_candidates = [
        settings.assets_dir / "fonts" / "Oswald-Medium.ttf",
        settings.assets_dir / "fonts" / "Poppins-SemiBold.ttf",
        settings.assets_dir / "fonts" / "Montserrat-Medium.ttf",
    ]
    bold_font = next((f for f in font_candidates if f.exists()), font_candidates[0])

    stomp_steps = _build_stomp_progression(title_main)
    stomp_layers = [
        render_bold_title_layer(
            txt,
            font_path=bold_font,
            font_size=215,
            color_rgb=accent_rgb,
            stroke_rgb=(0, 0, 0),
            stroke_width=6,
            y_center_ratio=0.31,
            letter_spacing=10,
            subtitle=(title_sub if txt == stomp_steps[-1] else ""),
            subtitle_size=58,
            subtitle_color_rgb=(255, 255, 255),
        )
        for txt in stomp_steps
    ]
    hero_white_title = render_bold_title_layer(
        title_main.upper(),
        font_path=bold_font,
        font_size=175,
        color_rgb=(255, 255, 255),
        stroke_rgb=(0, 0, 0),
        stroke_width=8,
        y_center_ratio=0.22,
        letter_spacing=10,
        subtitle=title_sub.upper(),
        subtitle_size=54,
        subtitle_color_rgb=accent_rgb,
    )
    outro_word = render_bold_title_layer(
        (outro_main or title_main).upper(),
        font_path=bold_font,
        font_size=158,
        color_rgb=(255, 255, 255),
        stroke_rgb=(0, 0, 0),
        stroke_width=6,
        y_center_ratio=0.79,
        letter_spacing=12,
        subtitle=outro_sub.upper(),
        subtitle_size=46,
        subtitle_color_rgb=accent_rgb,
    )

    # 4. Build dynamic beat-locked scene timeline anchored directly to `drop_t` & real kicks
    post_beats = [b for b in analysis.beat_times_sec if b >= drop_t - 0.01]
    if not post_beats or post_beats[0] > drop_t + 0.05:
        post_beats = [drop_t, *post_beats]

    def b_at(idx: int) -> float:
        if idx < len(post_beats):
            return post_beats[idx]
        step_b = 60.0 / max(95.0, analysis.bpm)
        return min(dur, post_beats[-1] + (idx - len(post_beats) + 1) * step_b)

    choreo = _build_style_choreography(
        style=style,
        num_plates=max(1, len(capped_imgs)),
        num_macros=max(1, len(macros)),
        cutout_indices=cutout_indices,
        rng=rng,
    )
    scenes: list[dict[str, object]] = []
    b_cursor = 0
    for span, kind, params in choreo:
        t0 = b_at(b_cursor)
        if t0 >= dur - 0.15:
            break
        t1 = min(dur, b_at(b_cursor + span))
        if t1 - t0 < 0.18:
            break
        scenes.append({"t0": t0, "t1": t1, "kind": kind, "params": params})
        b_cursor += span
    if scenes:
        scenes[-1]["t1"] = dur

    beats_np = np.array(analysis.beat_times_sec, dtype=np.float32)
    bass_arr = np.array(analysis.bass_env_100hz, dtype=np.float32)

    def _beat_impulse(t_sec: float, decay_sec: float = 0.12) -> float:
        diffs = t_sec - beats_np
        valid = diffs[diffs >= -0.004]
        if valid.size == 0:
            return 0.0
        dt_since = float(np.min(valid))
        if dt_since > decay_sec * 3.0:
            return 0.0
        return math.exp(-max(0.0, dt_since) / max(0.02, decay_sec))

    def _bass_at(t_sec: float) -> float:
        if bass_arr.size == 0:
            return 0.0
        idx_b = min(bass_arr.size - 1, max(0, int(round(t_sec * 100.0))))
        return float(bass_arr[idx_b])

    # 5. Stream raw 60fps BGR frames directly into FFmpeg H.264 encoder
    ff_cmd = [
        ffmpeg_exe,
        "-y",
        "-loglevel",
        "error",
        "-f",
        "rawvideo",
        "-vcodec",
        "rawvideo",
        "-pix_fmt",
        "bgr24",
        "-s",
        f"{REEL_W}x{REEL_H}",
        "-r",
        str(fps),
        "-i",
        "-",
        "-i",
        str(analysis.sliced_audio_path),
        "-map",
        "0:v:0",
        "-map",
        "1:a:0",
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-crf",
        "17",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-shortest",
        "-movflags",
        "+faststart",
        str(output_mp4),
    ]

    logger.info(
        "Rendering %d frames (%.2fs @ %dfps, style=%s, %d beat-locked scenes) -> %s",
        total_frames,
        dur,
        fps,
        style,
        len(scenes),
        output_mp4.name,
    )

    proc = subprocess.Popen(ff_cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    assert proc.stdin is not None

    intro_split_t = drop_t * 0.62
    intro_plate_idx = cutout_indices[0]
    intro_bg_dark: np.ndarray | None = None
    cutout_intro: np.ndarray | None = None
    cutout_drop_hero: np.ndarray | None = None
    drop_bg_blur: np.ndarray | None = None
    if not is_soft_mode and not is_flash_mode and not is_lyrical_mode and not is_portal_mode:
        intro_bg_dark = (cv2.GaussianBlur(base_1080[intro_plate_idx], (15, 15), 0).astype(np.float32) * 0.58).astype(np.uint8)
        cutout_intro = cutouts[intro_plate_idx]
        cutout_drop_hero = cutouts[cutout_indices[-1]]
        drop_bg_blur = dark_blur_1080[min(1, len(dark_blur_1080) - 1)]

    portal_plates: list[np.ndarray] = []
    portal_montage_plates: list[np.ndarray] = []
    portal_hero_bg: np.ndarray | None = None
    portal_hero_cutout: np.ndarray | None = None
    portal_dark_canvas: np.ndarray | None = None
    portal_title_layer: np.ndarray | None = None
    portal_outro_layer: np.ndarray | None = None
    portal_t1 = dur * 0.30
    portal_t2 = dur * 0.72
    portal_t3 = dur * 0.89

    if is_portal_mode:
        for p in capped_imgs:
            raw_pt = load_cover_9_16(p, width=REEL_W, height=REEL_H, centering=(0.5, 0.50), zoom_margin=1.16)
            portal_plates.append(_apply_grade_mode(raw_pt, grade_mode))
        # Build crisp 1080x1920 montage plates (mix of full frames + macro details for blazing 0.12s flash loop!)
        portal_base_1080 = [transform_frame(pl, zoom=1.0) for pl in portal_plates]
        portal_montage_plates.extend(portal_base_1080)
        for idx_i, box in _auto_macro_crops_for_images(capped_imgs):
            m_pt = load_macro_crop_9_16(capped_imgs[idx_i % len(capped_imgs)], box_norm=box, width=REEL_W, height=REEL_H, zoom_margin=1.02)
            portal_montage_plates.append(_apply_grade_mode(m_pt, grade_mode))
        # Extract crisp foreground cutout of hero photo #0 for the 3-layer Diagonal Mirror-Mask Reveal!
        logger.info("Extracting transparent hero subject cutout for Portal Cutout Reveal...")
        from rembg import new_session

        rembg_sess = new_session("u2net")
        portal_hero_cutout = extract_subject_cutout_bgra(portal_base_1080[0], session=rembg_sess)
        portal_hero_bg = np.clip(portal_base_1080[0].astype(np.float32) * 0.64, 0, 255).astype(np.uint8)
        portal_dark_canvas = (
            cv2.GaussianBlur(portal_base_1080[0], (31, 31), 0).astype(np.float32) * 0.22
        ).astype(np.uint8)

        # Snap act boundaries cleanly toward musical beats
        beats_p = [float(b) for b in analysis.beat_times_sec if 1.0 < b < dur - 1.0]
        def _snap_b(target_t: float) -> float:
            if not beats_p:
                return target_t
            cand_b = min(beats_p, key=lambda b: abs(b - target_t))
            return cand_b if abs(cand_b - target_t) <= 0.35 else target_t

        portal_t1 = max(2.8, _snap_b(dur * 0.28))
        portal_t2 = max(portal_t1 + 4.2, min(dur - 2.6, _snap_b(dur * 0.72)))
        portal_t3 = max(portal_t2 + 1.5, min(dur - 1.4, _snap_b(dur * 0.88)))

        portal_title_layer = render_bold_title_layer(
            title_main.upper(),
            font_path=bold_font,
            font_size=148,
            color_rgb=accent_rgb,
            stroke_rgb=(0, 0, 0),
            stroke_width=4,
            y_center_ratio=0.19,
            letter_spacing=12,
            subtitle=title_sub.upper(),
            subtitle_size=40,
            subtitle_color_rgb=(245, 245, 248),
        )
        portal_outro_layer = render_bold_title_layer(
            (outro_main or title_main).upper(),
            font_path=bold_font,
            font_size=152,
            color_rgb=(255, 255, 255),
            stroke_rgb=(0, 0, 0),
            stroke_width=5,
            y_center_ratio=0.79,
            letter_spacing=12,
            subtitle=outro_sub.upper(),
            subtitle_size=42,
            subtitle_color_rgb=accent_rgb,
        )
        scenes = [
            {"t0": 0.0, "t1": portal_t1, "kind": "ghost_slide", "params": {"dir": 1}},
            {"t0": portal_t1, "t1": portal_t2, "kind": "portal_reveal", "params": {"angle": -27.0}},
            {"t0": portal_t2, "t1": portal_t3, "kind": "ghost_slide", "params": {"dir": -1}},
            {"t0": portal_t3, "t1": dur, "kind": "depth_outro", "params": {}},
        ]
        logger.info(
            "Portal Cutout & Ghost-Slide: slide1=0..%.2fs | portal(-27deg)=%.2f..%.2fs | slide2=%.2f..%.2fs | outro=%.2f..%.2fs (%d plates, %d montage frames)",
            portal_t1, portal_t1, portal_t2, portal_t2, portal_t3, portal_t3, dur,
            len(portal_plates), len(portal_montage_plates),
        )

    lyrical_plates: list[np.ndarray] = []
    lyrical_events: list[LyricalWordEvent] = []
    lyrical_layers: list[np.ndarray] = []
    lyrical_cut_times: list[tuple[float, float, int]] = []  # (t0, t1, plate_idx)

    if is_lyrical_mode:
        from insta_agent.lyrics_agents import run_lyrics_subagents
        from insta_agent.models import AudioTrack

        # Build moody dark teal-cyan graded full-stance + dedicated macro detail plates
        for p in capped_imgs:
            raw_l = load_cover_9_16(p, width=REEL_W, height=REEL_H, centering=(0.5, 0.52), zoom_margin=1.10)
            lyrical_plates.append(grade_teal_cinema(raw_l))
        for idx_i, box in _auto_macro_crops_for_images(capped_imgs):
            m_l = load_macro_crop_9_16(capped_imgs[idx_i % len(capped_imgs)], box_norm=box, width=REEL_W, height=REEL_H, zoom_margin=1.10)
            lyrical_plates.append(grade_teal_cinema(m_l))

        # Run real multi-agent transcriber + word-by-word sync directly on the EXACT sliced audio!
        a_track = AudioTrack(
            audio_id="lyrical_car",
            source="local",
            title=(song_title or audio_path.stem or "Track"),
            artist="",
            local_path=str(analysis.sliced_audio_path),
            duration_ms=int(round(dur * 1000)),
        )
        lyrics_plan = run_lyrics_subagents(
            settings,
            a_track,
            start_sec=0.0,
            duration_sec=dur,
            language=lyric_language,
            temp_dir=work_dir / "_lyrics_sub",
            mood_category="travel",
        )
        lyrical_events = build_lyrical_word_events(lyrics_plan.cues, duration_sec=dur)
        if not lyrical_events:
            # Clean minimal beat-word fallback if instrumental track has zero vocals
            fb_words = [title_main.upper(), *(title_sub.upper().split()), (outro_main or "DRIVE").upper()]
            fb_words = [w for w in fb_words if w]
            step_w = dur / max(1, len(fb_words))
            lyrical_events = [
                LyricalWordEvent(
                    word=w,
                    start_sec=round(i * step_w + 0.1, 3),
                    end_sec=round((i + 1) * step_w, 3),
                    kind=("hero_giant" if i == len(fb_words) - 1 else ("accent" if i % 2 == 1 else "normal")),
                )
                for i, w in enumerate(fb_words)
            ]
        lyrical_layers = [render_lyrical_word_layer(ev, font_path=bold_font) for ev in lyrical_events]

        # Build fast word-locked car transformation cuts (AND dynamic intro/break cuts during vocal pauses!)
        cut_pts: list[float] = [0.0]
        first_word_t = lyrical_events[0].start_sec if lyrical_events else dur
        # Keep intro alive with smooth ~1.15s beat-synced car angle transformations before the singer enters!
        t_intro = 1.15
        while t_intro < first_word_t - 0.35:
            cut_pts.append(round(t_intro, 3))
            t_intro += 1.15
        for ev in lyrical_events:
            # Fill any long instrumental break > 1.6s between sung words
            while ev.start_sec - cut_pts[-1] > 1.65:
                cut_pts.append(round(cut_pts[-1] + 1.15, 3))
            if ev.kind == "hero_giant":
                # Rapid transformation flash montage right behind colossal MOON / LOVE words!
                t_c = ev.start_sec
                while t_c < ev.end_sec - 0.18:
                    if t_c - cut_pts[-1] >= 0.30:
                        cut_pts.append(round(t_c, 3))
                    t_c += 0.34
            elif ev.start_sec - cut_pts[-1] >= 0.42:
                cut_pts.append(round(ev.start_sec, 3))
        cut_pts = [t for t in cut_pts if t < dur - 0.15]
        cut_pts.append(dur)
        lyrical_cut_times = [
            (cut_pts[i], cut_pts[i + 1], i % max(1, len(lyrical_plates)))
            for i in range(len(cut_pts) - 1)
        ]
        scenes = [
            {"t0": t0_c, "t1": t1_c, "kind": "lyrical_word", "params": {"plate": pi}}
            for t0_c, t1_c, pi in lyrical_cut_times
        ]
        logger.info(
            "Lyrical Car Edit: %d synced words (%d hero_giant, %d accent) | %d fast car cuts",
            len(lyrical_events),
            sum(1 for e in lyrical_events if e.kind == "hero_giant"),
            sum(1 for e in lyrical_events if e.kind == "accent"),
            len(lyrical_cut_times),
        )

    flash_bases: list[np.ndarray] = []
    flash_layers_per_plate: list[list[tuple[str, str, np.ndarray, np.ndarray]]] = []
    flash_events: list[tuple[float, int, int]] = []  # (beat_time, plate_idx, part_idx)
    flash_plate_windows: list[tuple[float, float, int]] = []

    if is_flash_mode:
        # Build crisp moody plates (slightly deeper darks so pure-white part flashes BLINDINGLY pop!)
        part_plans = detect_car_part_flash_masks(settings, capped_imgs)
        for idx_i, p in enumerate(capped_imgs):
            raw_fl = load_cover_9_16(p, width=REEL_W, height=REEL_H, centering=(0.5, 0.52), zoom_margin=1.0)
            graded_fl = grade_aggressive_auto(raw_fl)
            # Subtle 15% exposure pull-down for cinema punch so glowing white headlights/grille/wheels POP hard!
            darkened_fl = np.clip(graded_fl.astype(np.float32) * 0.84, 0, 255).astype(np.uint8)
            flash_bases.append(darkened_fl)
            p_layers: list[tuple[str, str, np.ndarray, np.ndarray]] = []
            for reg in part_plans[idx_i]:
                core_m, glow_bgr = build_part_glow_layer((REEL_H, REEL_W), reg)
                p_layers.append((reg.part_name, reg.glow_tint, core_m, glow_bgr))
            flash_layers_per_plate.append(p_layers)

        # Divide reel cleanly across all uploaded cars/angles (snapped near music beats!)
        n_fp = len(flash_bases)
        raw_step = dur / float(max(1, n_fp))
        beats_all = [float(b) for b in analysis.beat_times_sec if 0.35 <= b <= dur - 0.15]
        # Guarantee brisk flash beats even on slow tracks (~2.0-2.5 flashes/sec)
        if len(beats_all) < int(dur * 1.4):
            step_f = 60.0 / max(105.0, min(145.0, analysis.bpm or 128.0))
            beats_all = [round(t, 3) for t in np.arange(0.55, dur - 0.15, step_f)]

        cuts_f = [0.0]
        for k_c in range(1, n_fp):
            target_c = k_c * raw_step
            near_b = min(beats_all, key=lambda b: abs(b - target_c)) if beats_all else target_c
            cuts_f.append(near_b if abs(near_b - target_c) <= 0.35 and near_b - cuts_f[-1] >= 1.4 else target_c)
        cuts_f.append(dur)

        flash_plate_windows = [(cuts_f[i], cuts_f[i + 1], i) for i in range(n_fp)]
        soft_fl_title = render_bold_title_layer(
            title_main.upper(),
            font_path=bold_font,
            font_size=76,
            color_rgb=(248, 248, 248),
            stroke_rgb=(0, 0, 0),
            stroke_width=2,
            y_center_ratio=0.14,
            letter_spacing=16,
            subtitle=title_sub.upper(),
            subtitle_size=28,
            subtitle_color_rgb=(218, 222, 230),
        )
        scenes = [
            {"t0": t0_w, "t1": t1_w, "kind": "part_flash", "params": {"plate": pi, "parts": [x[0] for x in flash_layers_per_plate[pi]]}}
            for t0_w, t1_w, pi in flash_plate_windows
        ]
        # Assign one part-flash per beat inside each car's window (skip very first 0.5s for clean dramatic reveal!)
        for t0_w, t1_w, pi in flash_plate_windows:
            n_parts = max(1, len(flash_layers_per_plate[pi]))
            w_beats = [b for b in beats_all if (t0_w - 0.02) <= b < (t1_w - 0.10) and b >= 0.45]
            for bi, bt in enumerate(w_beats):
                flash_events.append((bt, pi, bi % n_parts))
        logger.info(
            "PartFlash timeline: %d cars, %d beat-synced part flashes",
            n_fp,
            len(flash_events),
        )

    if is_soft_mode:
        # Build supersampled moody low-key plates (1.5x canvas -> silky INTER_CUBIC downsample, zero shimmer!)
        soft_w, soft_h = int(round(REEL_W * 1.5)), int(round(REEL_H * 1.5))
        focal_shots = detect_focal_macro_shots(settings, capped_imgs)
        soft_wide_hi: list[np.ndarray] = []
        soft_macro_hi: list[np.ndarray] = []
        for idx_i, p in enumerate(capped_imgs):
            raw_hi = load_cover_9_16(p, width=soft_w, height=soft_h, centering=(0.5, 0.52), zoom_margin=1.0)
            graded_wide = grade_luxury_soft_cinema(raw_hi)
            soft_wide_hi.append(graded_wide)

            fs = focal_shots[idx_i % len(focal_shots)]
            # Crop a crisp dedicated macro detail shot (like slowmoedit2.mp4's wheel / headlight / badge cuts!)
            # Using zoom ~1.95-2.10x on supersampled canvas + gentle smooth cubic upsample (zero harsh unsharp shimmer!)
            macro_z = max(1.85, min(2.20, float(fs.zoom0) * 0.84))
            macro_hi = render_focal_ken_burns(
                raw_hi,
                fx=fs.fx0,
                fy=fs.fy0,
                zoom=macro_z,
                out_w=soft_w,
                out_h=soft_h,
                smooth_cubic=True,
            )
            soft_macro_hi.append(grade_luxury_soft_cinema(macro_hi))

        scenes = _build_soft_cinema_shots(
            num_plates=len(capped_imgs),
            focal_shots=focal_shots,
            total_duration_sec=dur,
            beat_times_sec=analysis.beat_times_sec,
        )
        # Render minimalist refined luxury title layers (small tracked sans, never garish/blocking!)
        soft_hero_title = render_bold_title_layer(
            title_main.upper(),
            font_path=bold_font,
            font_size=76,
            color_rgb=(244, 242, 236),
            stroke_rgb=(0, 0, 0),
            stroke_width=0,
            y_center_ratio=0.14,
            letter_spacing=18,
            subtitle=title_sub.upper(),
            subtitle_size=28,
            subtitle_color_rgb=(210, 206, 198),
        )
        soft_outro_title = render_bold_title_layer(
            (outro_main or title_main).upper(),
            font_path=bold_font,
            font_size=68,
            color_rgb=(244, 242, 236),
            stroke_rgb=(0, 0, 0),
            stroke_width=0,
            y_center_ratio=0.84,
            letter_spacing=16,
            subtitle=outro_sub.upper(),
            subtitle_size=24,
            subtitle_color_rgb=(210, 206, 198),
        )
        logger.info(
            "Soft Cinema smooth shots (%d): %s",
            len(scenes),
            " -> ".join(
                f"{s['params']['mode']}:{s['params']['part_name']}({s['t1']-s['t0']:.2f}s)"  # type: ignore[index]
                for s in scenes
            ),
        )

    def _soft_shot_frame(sc_dict: dict[str, object], p_norm: float) -> np.ndarray:
        pr_s = sc_dict["params"]  # type: ignore[assignment]
        src_hi = soft_wide_hi if pr_s["mode"] == "wide" else soft_macro_hi
        pl_hi = src_hi[int(pr_s["plate"]) % len(src_hi)]
        p_cl = max(0.0, min(1.0, p_norm))
        # Subtle cosine-blended constant velocity (88% linear + 12% gentle sine cushion): silky hypnotic drift!
        e_vel = 0.88 * p_cl + 0.12 * (0.5 - 0.5 * math.cos(math.pi * p_cl))
        fx_c = float(pr_s["fx0"]) + (float(pr_s["fx1"]) - float(pr_s["fx0"])) * e_vel
        fy_c = float(pr_s["fy0"]) + (float(pr_s["fy1"]) - float(pr_s["fy0"])) * e_vel
        # Log-space optical zoom -> mathematically uniform speed at every single frame, ZERO bass jitter!
        z_c = _log_zoom(float(pr_s["zoom0"]), float(pr_s["zoom1"]), e_vel)
        return render_focal_ken_burns(pl_hi, fx=fx_c, fy=fy_c, zoom=z_c, out_w=REEL_W, out_h=REEL_H, smooth_cubic=True)

    try:
        for f_idx in range(total_frames):
            t_sec = f_idx / float(fps)
            imp = _beat_impulse(t_sec, decay_sec=0.12)
            bass_lvl = _bass_at(t_sec)
            frame: np.ndarray

            if is_soft_mode:
                sc = scenes[-1]
                for cand in scenes:
                    if float(cand["t0"]) <= t_sec < float(cand["t1"]):
                        sc = cand
                        break
                t0 = float(sc["t0"])
                t1 = float(sc["t1"])
                local_t = max(0.0, t_sec - t0)
                local_dur = max(0.2, t1 - t0)
                prog = min(1.0, local_t / local_dur)
                pr = sc["params"]  # type: ignore[assignment]
                prev_idx = int(pr["prev_idx"])

                cur_frame = _soft_shot_frame(sc, prog)

                # Razor-smooth short 0.14s (8-frame) velvet cross-fade or subtle dip — zero stepping blur or glare!
                trans_dur = min(0.16, local_dur * 0.11)
                t_kind = str(pr["trans_in"])
                if prev_idx >= 0 and t_kind == "clean_fade" and local_t < trans_dur:
                    tp = ease_in_out_cubic(local_t / max(0.01, trans_dur))
                    prev_frame = _soft_shot_frame(scenes[prev_idx], 1.0)
                    frame = cv2.addWeighted(prev_frame, 1.0 - tp, cur_frame, tp, 0.0)
                elif prev_idx >= 0 and t_kind == "velvet_dip" and local_t < trans_dur * 1.1:
                    # Subtle filmic exposure breath (dips softly to 0.72, never cheesy flash!)
                    dp = local_t / max(0.01, trans_dur * 1.1)
                    if dp < 0.45:
                        prev_frame = _soft_shot_frame(scenes[prev_idx], 1.0)
                        k_dim = 1.0 - 0.30 * (dp / 0.45)
                        frame = (prev_frame.astype(np.float32) * k_dim).astype(np.uint8)
                    else:
                        k_dim = 0.70 + 0.30 * ((dp - 0.45) / 0.55)
                        frame = (cur_frame.astype(np.float32) * k_dim).astype(np.uint8)
                else:
                    frame = cur_frame

                if not no_title and pr.get("title") == "hero" and 0.14 < prog < 0.88:
                    fade_in = min(1.0, (prog - 0.14) / 0.22)
                    fade_out = min(1.0, (0.88 - prog) / 0.20)
                    frame = composite_bgra_onto_bgr(
                        frame, soft_hero_title, scale=1.0, opacity=min(fade_in, fade_out) * 0.88, shadow_alpha=0.0
                    )
                elif not no_title and pr.get("title") == "outro" and prog > 0.20:
                    t_alpha = min(1.0, (prog - 0.20) / 0.24)
                    frame = composite_bgra_onto_bgr(
                        frame, soft_outro_title, scale=1.0, opacity=t_alpha * 0.86, shadow_alpha=0.0
                    )

                # Smooth cinema fade-in (0.45s = 27f) and long graceful fade-out to black (0.95s = 57f)
                if f_idx < 27:
                    g_in = ease_in_out_cubic(f_idx / 27.0)
                    frame = (frame.astype(np.float32) * g_in).astype(np.uint8)
                rem_frames = total_frames - 1 - f_idx
                if rem_frames < 57:
                    g_out = ease_in_out_cubic(max(0.0, rem_frames / 57.0))
                    frame = (frame.astype(np.float32) * g_out).astype(np.uint8)

            elif is_portal_mode:
                assert portal_hero_bg is not None and portal_hero_cutout is not None and portal_dark_canvas is not None
                if t_sec < portal_t1:
                    # Act 1: Exact editTutorial.mp4 staggered dual-track horizontal ghost-slide (L -> R)
                    frame = render_ghost_slide_flow(
                        portal_plates,
                        t_sec=t_sec,
                        clip_dur=0.68,
                        direction=1,
                        shift_px=235.0,
                        dark_canvas=portal_dark_canvas,
                    )
                    if t_sec > portal_t1 - 0.14:
                        frame = apply_flash(frame, 0.28 * ((t_sec - (portal_t1 - 0.14)) / 0.14))

                elif t_sec < portal_t2:
                    # Act 2: Exact editTutorial2.mp4 3-layer Diagonal Mirror-Mask Cutout Reveal!
                    p_act = (t_sec - portal_t1) / max(0.2, portal_t2 - portal_t1)
                    # Hold full expanded portal montage for the final 18% of Act 2 so the hype payoff hits!
                    p_mask = min(1.0, p_act / 0.82)
                    # Rapid-fire 0.12s (7-frame @ 60fps) looping action montage behind hero cutout!
                    montage_idx = int((t_sec - portal_t1) / 0.12) % len(portal_montage_plates)
                    mt_frame = transform_frame(
                        portal_montage_plates[montage_idx],
                        zoom=1.04 + 0.04 * math.sin(montage_idx * 1.1),
                    )
                    # Subtle alive breathing push on hero background & cutout
                    bg_live = transform_frame(portal_hero_bg, zoom=1.0 + 0.045 * p_act)
                    frame = render_diagonal_mirror_mask_reveal(
                        bg_live,
                        mt_frame,
                        portal_hero_cutout,
                        progress=p_mask,
                        angle_deg=-27.0,
                        accent_rgb=accent_rgb,
                        cutout_scale=1.0 + 0.06 * p_act,
                        shadow_alpha=0.58,
                    )
                    if not no_title and portal_title_layer is not None and 0.05 < p_act < 0.88:
                        t_op = min(1.0, (p_act - 0.05) / 0.14) * min(1.0, (0.88 - p_act) / 0.16)
                        # Place typography BEHIND or framing hero head cleanly with subtle scale-in
                        frame = composite_bgra_onto_bgr(
                            frame,
                            portal_title_layer,
                            scale=1.05 - 0.05 * ease_out_expo(min(1.0, p_act * 3.0)),
                            opacity=t_op * 0.92,
                            shadow_alpha=0.0,
                        )
                    # Crisp impact flash right as the portal slice ignites
                    local_p = t_sec - portal_t1
                    if local_p < 0.10:
                        frame = apply_flash(frame, 0.42 * (1.0 - local_p / 0.10))

                elif t_sec < portal_t3:
                    # Act 3: Faster reverse ghost-slide reprise (R -> L)
                    frame = render_ghost_slide_flow(
                        portal_plates,
                        t_sec=(t_sec - portal_t2),
                        clip_dur=0.52,
                        direction=-1,
                        shift_px=255.0,
                        dark_canvas=portal_dark_canvas,
                    )
                    local_s2 = t_sec - portal_t2
                    if local_s2 < 0.08:
                        frame = apply_flash(frame, 0.30 * (1.0 - local_s2 / 0.08))

                else:
                    # Act 4: Clean 3D Hero Cutout Depth Finale
                    p_out = (t_sec - portal_t3) / max(0.15, dur - portal_t3)
                    bg_out = transform_frame(portal_hero_bg, zoom=1.02 + 0.06 * p_out)
                    if not no_title and portal_title_layer is not None:
                        bg_out = composite_bgra_onto_bgr(bg_out, portal_title_layer, scale=1.0 + 0.03 * p_out, opacity=0.72, shadow_alpha=0.0)
                    frame = composite_bgra_onto_bgr(
                        bg_out,
                        portal_hero_cutout,
                        scale=1.02 + 0.05 * p_out,
                        shadow_offset=(0, 20),
                        shadow_alpha=0.55,
                    )
                    if not no_title and portal_outro_layer is not None:
                        frame = composite_bgra_onto_bgr(frame, portal_outro_layer, scale=1.0, opacity=min(1.0, p_out * 3.0), shadow_alpha=0.0)

                if f_idx < 14:
                    frame = (frame.astype(np.float32) * ease_in_out_cubic(f_idx / 14.0)).astype(np.uint8)
                rem_frames = total_frames - 1 - f_idx
                if rem_frames < 28:
                    frame = (frame.astype(np.float32) * ease_in_out_cubic(max(0.0, rem_frames / 28.0))).astype(np.uint8)

            elif is_lyrical_mode:
                c_t0, c_t1, p_idx = lyrical_cut_times[-1]
                for ct0, ct1, pi in lyrical_cut_times:
                    if ct0 <= t_sec < ct1:
                        c_t0, c_t1, p_idx = ct0, ct1, pi
                        break
                local_t = max(0.0, t_sec - c_t0)
                local_dur = max(0.15, c_t1 - c_t0)
                prog = min(1.0, local_t / local_dur)

                # Smooth punch-in / drift on every fast car transformation cut
                cut_zoom = _log_zoom(1.08, 1.01, prog)
                frame = render_focal_ken_burns(
                    lyrical_plates[p_idx],
                    fx=0.50 + (0.015 if p_idx % 2 == 0 else -0.015) * prog,
                    fy=0.50,
                    zoom=cut_zoom,
                    out_w=REEL_W,
                    out_h=REEL_H,
                    smooth_cubic=True,
                )

                # Find active word-locked lyric event
                active_idx = -1
                for wi, ev in enumerate(lyrical_events):
                    if ev.start_sec <= t_sec <= ev.end_sec:
                        active_idx = wi
                        break

                # Clean fade to dark black on the very last ~1.1s so the final crimson word lingers dramatically!
                rem_sec = max(0.0, dur - t_sec)
                if rem_sec < 1.15:
                    bg_dim = max(0.0, (rem_sec - 0.35) / 0.80)
                    frame = (frame.astype(np.float32) * bg_dim).astype(np.uint8)

                if active_idx >= 0:
                    ev = lyrical_events[active_idx]
                    ev_t = max(0.0, t_sec - ev.start_sec)
                    ev_dur = max(0.12, ev.end_sec - ev.start_sec)
                    # Crisp pop-in scale right on vocal attack!
                    if ev.kind == "hero_giant":
                        w_sc = 1.05 - 0.05 * ease_out_expo(min(1.0, ev_t / 0.16))
                        w_alpha = min(1.0, ev_t / 0.06) * min(1.0, (ev.end_sec - t_sec) / 0.08 if ev.end_sec - t_sec < 0.08 else 1.0)
                    else:
                        w_sc = 1.10 - 0.10 * ease_out_expo(min(1.0, ev_t / 0.12))
                        w_alpha = min(1.0, ev_t / 0.04)
                    # Subtle white exposure micro-flash on crimson accent cuts
                    if ev.kind == "accent" and local_t < 0.07:
                        frame = apply_flash(frame, 0.22 * (1.0 - local_t / 0.07))
                    frame = composite_bgra_onto_bgr(
                        frame,
                        lyrical_layers[active_idx],
                        scale=w_sc,
                        opacity=w_alpha,
                        shadow_alpha=0.0,
                    )

                # Smooth opening fade-in & closing fade-out
                if f_idx < 14:
                    frame = (frame.astype(np.float32) * ease_in_out_cubic(f_idx / 14.0)).astype(np.uint8)
                rem_frames = total_frames - 1 - f_idx
                if rem_frames < 24:
                    frame = (frame.astype(np.float32) * max(0.0, rem_frames / 24.0)).astype(np.uint8)

            elif is_flash_mode:
                # Find active car window
                w_t0, w_t1, p_idx = flash_plate_windows[-1]
                for wt0, wt1, pi in flash_plate_windows:
                    if wt0 <= t_sec < wt1:
                        w_t0, w_t1, p_idx = wt0, wt1, pi
                        break
                local_t = max(0.0, t_sec - w_t0)
                local_dur = max(0.2, w_t1 - w_t0)
                prog = min(1.0, local_t / local_dur)

                base_img = flash_bases[p_idx]
                p_layers = flash_layers_per_plate[p_idx]

                # Sum active beat-synced part flash pulses (snap ON sharp, silky exponential decay!)
                work_img = base_img
                max_pulse = 0.0
                for bt, e_pi, part_i in flash_events:
                    if e_pi != p_idx:
                        continue
                    dt_b = t_sec - bt
                    if -0.015 <= dt_b <= 0.48:
                        # Instant 1-frame snap attack -> silky exponential bloom falloff
                        att = 1.0 if dt_b >= 0.0 else max(0.0, 1.0 + dt_b / 0.015)
                        decay = math.exp(-max(0.0, dt_b) / 0.145)
                        pulse_k = att * decay
                        if pulse_k > 0.02:
                            p_name, p_tint, core_m, glow_bgr = p_layers[part_i % len(p_layers)]
                            work_img = apply_part_flash_pulse(work_img, core_m, glow_bgr, pulse_k, glow_tint=p_tint)
                            max_pulse = max(max_pulse, pulse_k)

                # Smooth glacial zoom + tiny crisp beat-lock punch (keeps car parts razor-locked & legible!)
                slow_z = _log_zoom(1.00, 1.055, prog)
                cut_punch = 0.032 * math.exp(-local_t / 0.11) if p_idx > 0 else 0.0
                hit_bump = 0.016 * max_pulse
                frame = render_focal_ken_burns(
                    work_img,
                    fx=0.50,
                    fy=0.51,
                    zoom=slow_z + cut_punch + hit_bump,
                    out_w=REEL_W,
                    out_h=REEL_H,
                    smooth_cubic=True,
                )

                # Crisp subtle white camera-cut micro-flash right on angle switches
                if p_idx > 0 and local_t < 0.08:
                    frame = apply_flash(frame, 0.24 * (1.0 - local_t / 0.08))

                # Subtle minimal luxury title only during first 2.2s if user didn't pick No Title
                if not no_title and p_idx == 0 and 0.12 < prog < 0.72:
                    t_a = min(1.0, (prog - 0.12) / 0.16) * min(1.0, (0.72 - prog) / 0.16)
                    frame = composite_bgra_onto_bgr(frame, soft_fl_title, scale=1.0, opacity=t_a * 0.90, shadow_alpha=0.0)

                # Clean cinema fade-in (0.30s) & graceful fade-out to black (0.75s)
                if f_idx < 18:
                    frame = (frame.astype(np.float32) * ease_in_out_cubic(f_idx / 18.0)).astype(np.uint8)
                rem_frames = total_frames - 1 - f_idx
                if rem_frames < 45:
                    frame = (frame.astype(np.float32) * ease_in_out_cubic(max(0.0, rem_frames / 45.0))).astype(np.uint8)

            elif t_sec < intro_split_t:
                prog = t_sec / max(0.01, intro_split_t)
                step_idx = min(len(stomp_steps) - 1, int(prog * len(stomp_steps)))
                local_step_p = (prog * len(stomp_steps)) - step_idx
                stomp_scale = 1.12 - 0.12 * ease_out_expo(min(1.0, local_step_p * 2.4))
                frame = transform_frame(intro_bg_dark, zoom=1.0 + 0.06 * prog)
                if not no_title:
                    frame = composite_bgra_onto_bgr(frame, stomp_layers[step_idx], scale=stomp_scale, shadow_alpha=0.0)
                frame = composite_bgra_onto_bgr(
                    frame, cutout_intro, scale=1.0 + 0.05 * prog, dy=12.0 * (1.0 - prog), shadow_offset=(0, 18), shadow_alpha=0.55
                )
                if local_step_p < 0.14:
                    frame = apply_flash(frame, 0.24 * (1.0 - local_step_p / 0.14))
                    frame = apply_rgb_split(frame, int(round(10 * (1.0 - local_step_p / 0.14))))
                if f_idx < 10:
                    frame = (frame.astype(np.float32) * (f_idx / 10.0)).astype(np.uint8)

            elif t_sec < drop_t:
                prog = (t_sec - intro_split_t) / max(0.01, drop_t - intro_split_t)
                e = ease_flow2(prog)
                bg_f = transform_frame(drop_bg_blur, zoom=1.02 + 0.15 * prog)
                c_scale = 0.45 + 0.63 * e
                c_dy = -340.0 * (1.0 - e) + 18.0 * math.sin(prog * math.pi)
                frame = composite_bgra_onto_bgr(
                    bg_f,
                    cutout_drop_hero,
                    scale=c_scale,
                    dy=c_dy,
                    shadow_offset=(0, int(65 * (1.0 - e) + 18)),
                    shadow_alpha=0.62,
                )
                if prog > 0.84:
                    swell = (prog - 0.84) / 0.16
                    frame = apply_flash(frame, 0.58 * swell)
                    frame = apply_rgb_split(frame, int(round(16 * swell)))

            else:
                sc = scenes[-1]
                for cand in scenes:
                    if float(cand["t0"]) <= t_sec < float(cand["t1"]):
                        sc = cand
                        break
                t0 = float(sc["t0"])
                t1 = float(sc["t1"])
                local_t = max(0.0, t_sec - t0)
                local_dur = max(0.05, t1 - t0)
                prog = min(1.0, local_t / local_dur)
                kind = str(sc["kind"])
                pr = sc["params"]  # type: ignore[assignment]
                cut_imp = math.exp(-local_t / 0.09)

                if kind == "hero_punch":
                    pl = plates[int(pr["plate"]) % len(plates)]
                    e = ease_flow2(prog)
                    z = float(pr["zoom0"]) + (float(pr["zoom1"]) - float(pr["zoom0"])) * e
                    ang = float(pr.get("angle0", 0.0)) * (1.0 - e)
                    frame = transform_frame(pl, zoom=z, angle_deg=ang)
                    if not no_title and pr.get("title") == "hero" and prog < 0.92:
                        t_sc = 1.12 - 0.12 * ease_out_expo(min(1.0, prog * 3.0))
                        frame = composite_bgra_onto_bgr(frame, hero_white_title, scale=t_sc, shadow_alpha=0.0)
                    elif not no_title and pr.get("title") == "outro":
                        frame = composite_bgra_onto_bgr(frame, outro_word, scale=1.0, shadow_alpha=0.0)

                elif kind == "macro_whip":
                    m_pl = macros[int(pr["macro"]) % len(macros)]
                    e = ease_flow2(prog)
                    direction = str(pr.get("dir", "left"))
                    slide_rem = (1.0 - e) * 215.0
                    dx = -slide_rem if direction == "left" else (slide_rem if direction == "right" else 0.0)
                    dy = -slide_rem if direction == "up" else 0.0
                    z = float(pr["zoom0"]) + (float(pr["zoom1"]) - float(pr["zoom0"])) * e
                    frame = transform_frame(m_pl, zoom=z, dx=dx, dy=dy, angle_deg=1.6 * cut_imp * (-1 if direction == "left" else 1))
                    if cut_imp > 0.25:
                        frame = apply_directional_blur(frame, 17.0 * cut_imp, axis=("y" if direction == "up" else "x"))

                elif kind == "split_vert":
                    bg_d = transform_frame(dark_blur_1080[int(pr["bg"]) % len(dark_blur_1080)], zoom=1.04 + 0.08 * prog)
                    pan_i = base_1080[int(pr["panel"]) % len(base_1080)]
                    frame = render_split_panel_vertical(bg_d, pan_i, min(1.0, prog * 1.35))

                elif kind == "split_horiz":
                    bg_d = transform_frame(dark_blur_1080[int(pr["bg"]) % len(dark_blur_1080)], zoom=1.04 + 0.08 * prog)
                    top_i = macro_1080[int(pr["top"]) % len(macro_1080)]
                    bot_i = macro_1080[int(pr["bot"]) % len(macro_1080)]
                    frame = render_split_strip_horizontal(bg_d, top_i, bot_i, min(1.0, prog * 1.4))

                elif kind == "cutout_drop":
                    bg_idx = int(pr["bg_plate"]) % len(dark_blur_1080)
                    c_idx = int(pr["cutout_idx"])
                    fg_cut = cutouts[c_idx]
                    e = ease_snap_overshoot(min(1.0, prog * 1.45))
                    if prog < 0.56:
                        bg_f = transform_frame(dark_blur_1080[bg_idx], zoom=1.02 + 0.07 * prog)
                        c_sc = 0.52 + 0.50 * e
                        c_dy = -260.0 * (1.0 - min(1.0, e))
                        frame = composite_bgra_onto_bgr(bg_f, fg_cut, scale=c_sc, dy=c_dy, shadow_offset=(0, 34), shadow_alpha=0.6)
                    else:
                        land_p = (prog - 0.56) / 0.44
                        z = 1.09 - 0.07 * ease_out_expo(land_p)
                        frame = transform_frame(plates[c_idx % len(plates)], zoom=z)
                        if land_p < 0.16:
                            frame = apply_flash(frame, 0.48 * (1.0 - land_p / 0.16))

                elif kind == "cinema_bars":
                    a_i = base_1080[int(pr["a"]) % len(base_1080)]
                    b_i = base_1080[int(pr["b"]) % len(base_1080)]
                    c_i = base_1080[int(pr["c"]) % len(base_1080)]
                    frame = render_cinema_three_bars(a_i, b_i, c_i, min(1.0, prog * 1.45))

                elif kind == "pip_card":
                    bg_d = transform_frame(dark_blur_1080[int(pr["bg"]) % len(dark_blur_1080)], zoom=1.05 + 0.07 * prog)
                    card_i = base_1080[int(pr["card"]) % len(base_1080)]
                    frame = render_pip_card(bg_d, card_i, prog)

                elif kind == "x_wipe":
                    a_i = transform_frame(plates[int(pr["a"]) % len(plates)], zoom=1.06)
                    b_i = transform_frame(plates[int(pr["b"]) % len(plates)], zoom=1.0 + 0.08 * prog)
                    frame = render_x_mask_wipe(a_i, b_i, min(1.0, prog * 1.4))

                elif kind == "depth_outro":
                    c_idx = int(pr["cutout_idx"])
                    bg_f = transform_frame(plates[c_idx % len(plates)], zoom=1.0 + 0.07 * prog)
                    bg_f = (bg_f.astype(np.float32) * 0.72).astype(np.uint8)
                    if not no_title:
                        bg_f = composite_bgra_onto_bgr(bg_f, stomp_layers[-1], scale=1.0 + 0.04 * prog, shadow_alpha=0.0)
                    frame = composite_bgra_onto_bgr(
                        bg_f, cutouts[c_idx], scale=1.0 + 0.06 * prog, shadow_offset=(0, 22), shadow_alpha=0.55
                    )
                    if not no_title:
                        frame = composite_bgra_onto_bgr(frame, outro_word, scale=1.0, shadow_alpha=0.0)

                else:
                    frame = transform_frame(plates[0], zoom=1.0 + 0.06 * prog)

                # PURE BASS FLUTTER ("feeling the bass" on every 808 kick & sustained sub-bass!)
                if bass_flutter:
                    frame = apply_bass_flutter(
                        frame, bass_level=bass_lvl, beat_imp=imp, frame_idx=f_idx, intensity=flutter_intensity
                    )

                # Hard drop flash right on main drop_t or crisp cut flash on scene boundaries
                if abs(t_sec - drop_t) < 0.11:
                    drop_f = max(0.0, 1.0 - abs(t_sec - drop_t) / 0.11)
                    frame = apply_flash(frame, 0.75 * drop_f)
                    frame = apply_rgb_split(frame, int(round(20 * drop_f)))
                elif cut_imp > 0.38:
                    frame = apply_flash(frame, 0.26 * cut_imp)

                rem_frames = total_frames - 1 - f_idx
                if rem_frames < 24:
                    frame = (frame.astype(np.float32) * max(0.0, rem_frames / 24.0)).astype(np.uint8)

            frame = apply_vignette(frame, strength=(0.22 if is_soft_mode else (0.34 if is_lyrical_mode else (0.28 if is_flash_mode or is_portal_mode else 0.30))))
            proc.stdin.write(frame.tobytes())
    finally:
        try:
            proc.stdin.close()
        except Exception:
            pass
        stderr_out = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
        rc = proc.wait()
        if rc != 0:
            raise RuntimeError(f"FFmpeg 60fps render failed (rc={rc}): {stderr_out[:600]}")

    return {
        "status": "EDITED",
        "engine": "viral_vfx_60fps",
        "style": style,
        "video_path": str(output_mp4),
        "duration_sec": round(dur, 2),
        "fps": fps,
        "resolution": f"{REEL_W}x{REEL_H}",
        "bpm": analysis.bpm,
        "music_window_start_sec": analysis.window_start_sec,
        "music_drop_in_reel_sec": analysis.drop_time_in_window_sec,
        "beats_count": len(analysis.beat_times_sec),
        "scenes_count": len(scenes),
        "size_mb": round(output_mp4.stat().st_size / (1024 * 1024), 2),
    }

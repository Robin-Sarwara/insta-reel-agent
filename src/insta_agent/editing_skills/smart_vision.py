"""Smart Vision Auto-Router connecting Vision analysis + Vector RAG + 87 Skills + Viral Engines.

Pipeline:
1. Analyze media (photo thumbnails or video keyframes + local CV motion/brightness probes)
   into a structured `MediaVisionProfile`.
2. Query `LocalVectorIndex` (Gemini embeddings + cached NumPy cosine similarity) for top
   matching Edit Recipes and conflict-free finishing skills.
3. Enforce strict slot rules:
   - 1 Base Engine (`video_crazy_edit` for real moving clips; `viral_vfx` for photos)
   - At most 1 `hero_vfx` skill (skips neural cutout skills if edges aren't clean!)
   - At most 1 `polish_grade` skill
   - Optional `speech_captions` ONLY if `has_speech=True`
   - Always locks `final-polish-qc-pass` last
4. Execute base engine + finishing skill chain cleanly with honest validation reporting.
"""

from __future__ import annotations

import json
import logging
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, Sequence

import cv2
import numpy as np
from google import genai
from google.genai import types
from pydantic import BaseModel, Field

from insta_agent.config import Settings
from insta_agent.editing_skills.executor import ExecutionResult, execute_skill_plan
from insta_agent.editing_skills.planner import (
    EditingSkillPlan,
    PlanResult,
    SkillStepPlan,
    plan_edit_with_gemini,
)
from insta_agent.editing_skills.registry import SkillRegistry
from insta_agent.editing_skills.vector_index import (
    LocalVectorIndex,
    edit_recipes_from_db_rows,
    get_skill_slot_rule,
)

logger = logging.getLogger(__name__)


class MediaVisionProfile(BaseModel):
    media_mode: Literal["photos", "videos", "mixed"] = "photos"
    subject_type: Literal["car", "bike", "talking_head", "travel", "general"] = "general"
    energy_level: Literal["hype_aggressive", "luxury_smooth", "cinematic_dramatic", "story_emotional"] = (
        "hype_aggressive"
    )
    lighting_mood: Literal["dark_neon", "daylight_clean", "golden_hour", "studio_high_contrast"] = (
        "studio_high_contrast"
    )
    has_speech: bool = False
    clean_cutout_subject: bool = True
    visual_summary: str = ""
    vibe_search_query: str = ""


class _GeminiVisionProfileSchema(BaseModel):
    subject_type: Literal["car", "bike", "talking_head", "travel", "general"] = "car"
    energy_level: Literal["hype_aggressive", "luxury_smooth", "cinematic_dramatic", "story_emotional"] = (
        "hype_aggressive"
    )
    lighting_mood: Literal["dark_neon", "daylight_clean", "golden_hour", "studio_high_contrast"] = (
        "studio_high_contrast"
    )
    has_speech: bool = False
    clean_cutout_subject: bool = True
    visual_summary: str = Field(description="1-sentence factual description of the shots.")
    vibe_search_query: str = Field(
        description="Rich 8-14 word semantic query describing the ideal edit style, energy, mood, and VFX."
    )


TIMELINE_PATTERNS: dict[str, dict[str, Any]] = {
    "drop_climax": {
        "label": "Drop Climax (3.0s buildup -> drop slam)",
        "buildup_sec": 3.0,
        "peak_trigger": "drop",
        "preferred_energies": ("hype_aggressive", "cinematic_dramatic"),
    },
    "instant_hook": {
        "label": "Instant Hook (1.5s scroll-stopper -> fast rush)",
        "buildup_sec": 1.5,
        "peak_trigger": "hook",
        "preferred_energies": ("hype_aggressive",),
    },
    "double_peak": {
        "label": "Double Peak (2.4s dual climax -> punch loop)",
        "buildup_sec": 2.4,
        "peak_trigger": "dual",
        "preferred_energies": ("hype_aggressive", "cinematic_dramatic"),
    },
    "slow_burn": {
        "label": "Slow-Burn (3.6s glide -> mid-chorus bloom)",
        "buildup_sec": 3.6,
        "peak_trigger": "chorus",
        "preferred_energies": ("luxury_smooth", "story_emotional", "cinematic_dramatic"),
    },
}


@dataclass
class SmartVisionDecision:
    profile: MediaVisionProfile
    base_engine: Literal["viral_vfx", "video_crazy_edit"]
    base_style: str
    grade_mode: str
    flutter_intensity: str
    matched_recipes: list[tuple[str, float]]
    candidate_skill_scores: list[tuple[str, str, float]]
    skill_plan: EditingSkillPlan
    plan_result: PlanResult | None
    hero_skill: str
    polish_skill: str
    reason: str
    timeline_pattern: str = "drop_climax"
    buildup_sec: float = 3.0
    pattern_signature: str = ""


def _resize_to_jpeg_bytes(bgr: np.ndarray, max_side: int = 512) -> bytes | None:
    if bgr is None or bgr.size == 0:
        return None
    h, w = bgr.shape[:2]
    scale = min(1.0, float(max_side) / float(max(h, w, 1)))
    if scale < 1.0:
        bgr = cv2.resize(bgr, (max(1, int(w * scale)), max(1, int(h * scale))), interpolation=cv2.INTER_AREA)
    ok, buf = cv2.imencode(".jpg", bgr, [cv2.IMWRITE_JPEG_QUALITY, 78])
    return bytes(buf.tobytes()) if ok else None


def _collect_vision_thumbnails(
    image_paths: Sequence[Path],
    video_paths: Sequence[Path],
    *,
    max_thumbs: int = 6,
) -> tuple[list[bytes], float]:
    """Return `(jpeg_thumbnails, mean_luma)` from photos and/or representative video keyframes."""
    thumbs: list[bytes] = []
    lumas: list[float] = []

    for vp in list(video_paths)[:4]:
        if len(thumbs) >= max_thumbs:
            break
        cap = cv2.VideoCapture(str(vp))
        if not cap.isOpened():
            continue
        total_f = max(1, int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 1))
        for frac in (0.30, 0.65):
            if len(thumbs) >= max_thumbs:
                break
            cap.set(cv2.CAP_PROP_POS_FRAMES, int(total_f * frac))
            ok, frame = cap.read()
            if not ok or frame is None:
                continue
            lumas.append(float(np.mean(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY))))
            jb = _resize_to_jpeg_bytes(frame, 512)
            if jb:
                thumbs.append(jb)
        cap.release()

    for ip in list(image_paths)[:max_thumbs]:
        if len(thumbs) >= max_thumbs:
            break
        arr = cv2.imread(str(ip), cv2.IMREAD_COLOR)
        if arr is None:
            continue
        lumas.append(float(np.mean(cv2.cvtColor(arr, cv2.COLOR_BGR2GRAY))))
        jb = _resize_to_jpeg_bytes(arr, 512)
        if jb:
            thumbs.append(jb)

    mean_luma = float(np.mean(lumas)) if lumas else 110.0
    return thumbs, mean_luma


def _heuristic_vision_profile(
    *,
    media_mode: Literal["photos", "videos", "mixed"],
    mean_luma: float,
    subject_hint: str,
    user_instructions: str,
) -> MediaVisionProfile:
    blob = f"{subject_hint} {user_instructions}".lower()
    if any(k in blob for k in ("bike", "kawasaki", "ducati", "yamaha", "ninja", "ktm", "r1", "h2r", "moto")):
        subj: Literal["car", "bike", "talking_head", "travel", "general"] = "bike"
    elif any(k in blob for k in ("car", "ferrari", "lambo", "porsche", "bmw", "mustang", "audi", "mclaren", "supra", "gtr", "aston", "bugatti", "mercedes")):
        subj = "car"
    elif any(k in blob for k in ("talk", "podcast", "speech", "interview", "explainer")):
        subj = "talking_head"
    elif any(k in blob for k in ("travel", "trip", "mountain", "sunset", "vlog", "beach")):
        subj = "travel"
    else:
        subj = "car" if media_mode == "photos" else "general"

    if any(k in blob for k in ("smooth", "soft", "slowmo", "calm", "golden", "luxury", "aesthetic")):
        energy: Literal["hype_aggressive", "luxury_smooth", "cinematic_dramatic", "story_emotional"] = "luxury_smooth"
    elif any(k in blob for k in ("lyric", "sad", "emotional", "story", "night drive")):
        energy = "story_emotional"
    elif mean_luma < 85.0 or any(k in blob for k in ("phonk", "crazy", "hype", "bass", "aggressive", "flash", "drop")):
        energy = "hype_aggressive"
    elif subj in {"car", "bike"}:
        energy = "hype_aggressive" if media_mode == "videos" else "cinematic_dramatic"
    else:
        energy = "cinematic_dramatic"

    if mean_luma < 75.0:
        light: Literal["dark_neon", "daylight_clean", "golden_hour", "studio_high_contrast"] = "dark_neon"
    elif mean_luma > 155.0:
        light = "daylight_clean"
    elif any(k in blob for k in ("gold", "sunset", "warm")):
        light = "golden_hour"
    else:
        light = "studio_high_contrast"

    has_speech = subj == "talking_head" or any(k in blob for k in ("caption", "subtitle", "voice", "talking"))
    clean_cutout = media_mode == "photos" and subj in {"car", "bike"}
    query = (
        f"{light.replace('_', ' ')} {energy.replace('_', ' ')} {subj} "
        f"{'real moving video cuts speed ramp' if media_mode in {'videos', 'mixed'} else 'photo edit reveal'} "
        f"{subject_hint} {user_instructions}"
    ).strip()
    return MediaVisionProfile(
        media_mode=media_mode,
        subject_type=subj,
        energy_level=energy,
        lighting_mood=light,
        has_speech=has_speech,
        clean_cutout_subject=clean_cutout,
        visual_summary=f"{media_mode} of {subj} (luma={mean_luma:.0f}, {light})",
        vibe_search_query=query,
    )


def analyze_media_with_vision(
    settings: Settings,
    *,
    image_paths: Sequence[Path] = (),
    video_paths: Sequence[Path] = (),
    subject_hint: str = "",
    user_instructions: str = "",
    user_taste_rules: Sequence[str] = (),
    mock: bool = False,
) -> MediaVisionProfile:
    """Inspect thumbnails/keyframes with Gemini Vision (cheap 512px JPEGs) + local CV fallback."""
    has_imgs = len(image_paths) > 0
    has_vids = len(video_paths) > 0
    media_mode: Literal["photos", "videos", "mixed"] = (
        "mixed" if (has_imgs and has_vids) else ("videos" if has_vids else "photos")
    )
    thumbs, mean_luma = _collect_vision_thumbnails(image_paths, video_paths)
    fallback = _heuristic_vision_profile(
        media_mode=media_mode,
        mean_luma=mean_luma,
        subject_hint=subject_hint,
        user_instructions=user_instructions,
    )
    if mock or not settings.has_gemini or not thumbs:
        return fallback

    taste_note = ""
    clean_rules = [str(r).strip() for r in user_taste_rules if str(r).strip()][:8]
    if clean_rules:
        taste_note = (
            "\nOwner's learned taste preferences (from past ratings/reviews — factor these into `vibe_search_query` and `energy_level`):\n"
            + "\n".join(f"- {r}" for r in clean_rules)
            + "\n"
        )
    prompt = f"""
You are the Smart Vision director for an Instagram Reels editing agent.
Look closely at the attached frames ({media_mode}) and classify the footage accurately.

Context hint: {subject_hint or "(none)"}
User request: {user_instructions or "(none)"}
Measured average frame brightness (0-255): {mean_luma:.1f}{taste_note}

Rules:
- Set `clean_cutout_subject=true` ONLY if the main subject (car/bike) is crisp, centered, and cleanly separated from the background (NOT blurry shaky wide crowds or obstructed shots).
- Set `has_speech=true` ONLY if this looks like talking-head/spoken commentary content.
- Write `vibe_search_query` as a rich 8-14 word phrase for semantic vector search over edit recipes & VFX skills.
"""
    parts: list[Any] = [types.Part.from_bytes(data=jb, mime_type="image/jpeg") for jb in thumbs]
    parts.append(prompt)
    client = genai.Client(api_key=settings.gemini_api_key)
    for model_name in dict.fromkeys([settings.gemini_utility_model, "gemini-2.5-flash", settings.gemini_text_model]):
        if not model_name:
            continue
        try:
            res = client.models.generate_content(
                model=model_name,
                contents=parts,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=_GeminiVisionProfileSchema,
                    temperature=0.15,
                ),
            )
            parsed = _GeminiVisionProfileSchema.model_validate_json(res.text)
            return MediaVisionProfile(
                media_mode=media_mode,
                subject_type=parsed.subject_type,
                energy_level=parsed.energy_level,
                lighting_mood=parsed.lighting_mood,
                has_speech=parsed.has_speech,
                clean_cutout_subject=parsed.clean_cutout_subject,
                visual_summary=parsed.visual_summary.strip() or fallback.visual_summary,
                vibe_search_query=parsed.vibe_search_query.strip() or fallback.vibe_search_query,
            )
        except Exception as exc:
            logger.warning("Smart Vision analysis failed on %s: %s", model_name, exc)
    return fallback


def _parse_recent_tokens(recent_styles: Sequence[str]) -> tuple[set[str], set[str]]:
    """Split entries like `viral_mashup+impact-shake-trend-rhythm` into recent styles & hero skills."""
    styles: set[str] = set()
    skills: set[str] = set()
    for raw in recent_styles:
        txt = str(raw or "").strip()
        if not txt:
            continue
        if "+" in txt:
            st, sk = txt.split("+", 1)
            if st.strip():
                styles.add(st.strip())
            if sk.strip():
                skills.add(sk.strip())
        else:
            styles.add(txt)
    return styles, skills


def route_smart_vision_edit(
    settings: Settings,
    *,
    image_paths: Sequence[Path] = (),
    video_paths: Sequence[Path] = (),
    category_name: str = "",
    subject_name: str = "",
    user_instructions: str = "",
    recent_styles: Sequence[str] = (),
    recent_patterns: Sequence[dict[str, Any]] = (),
    feedback_profile: dict[str, Any] | None = None,
    learned_recipes: Sequence[dict[str, Any]] = (),
    target_duration_sec: float = 16.0,
    title_text: str = "",
    mock: bool = False,
    registry: SkillRegistry | None = None,
    vector_index: LocalVectorIndex | None = None,
) -> SmartVisionDecision:
    """Analyze footage -> retrieve best recipe & conflict-free skills via Vector Index -> build JSON plan."""
    from insta_agent.drive_queue import is_ground_vehicle_category
    from insta_agent.viral_vfx import allowed_viral_styles_for_category

    fb = feedback_profile or {}
    blocked_sigs: set[str] = set(fb.get("blocked_signatures") or ())
    rare_sigs: set[str] = set(fb.get("rare_signatures") or ())
    quarantined_styles: set[str] = set(fb.get("quarantined_styles") or ())
    quarantined_skills: set[str] = set(fb.get("quarantined_skills") or ())
    style_scores: dict[str, float] = dict(fb.get("style_scores") or {})
    skill_scores: dict[str, float] = dict(fb.get("skill_scores") or {})
    pattern_scores: dict[str, float] = dict(fb.get("pattern_scores") or {})
    taste_lessons: list[str] = [str(r) for r in (fb.get("taste_lessons") or ())]

    reg = registry or SkillRegistry()
    extra_recs = edit_recipes_from_db_rows(learned_recipes) if learned_recipes else []
    v_idx = vector_index or LocalVectorIndex(settings, registry=reg, mock=mock, extra_recipes=extra_recs)

    subject_hint = f"{category_name} {subject_name}".strip()
    profile = analyze_media_with_vision(
        settings,
        image_paths=image_paths,
        video_paths=video_paths,
        subject_hint=subject_hint,
        user_instructions=user_instructions,
        user_taste_rules=taste_lessons,
        mock=mock,
    )

    recent_base_styles, recent_hero_skills = _parse_recent_tokens(recent_styles)
    base_engine: Literal["viral_vfx", "video_crazy_edit"] = (
        "video_crazy_edit" if len(video_paths) > 0 else "viral_vfx"
    )

    # Query Vector DB for top matching Edit Recipes (honors user ratings & blocks!)
    matched_recipes_raw = v_idx.search_recipes(
        profile.vibe_search_query,
        media_mode=profile.media_mode,
        subject_type=profile.subject_type,
        exclude_styles=list(recent_base_styles),
        blocked_styles=list(quarantined_styles),
        style_score_adjustments=style_scores,
        top_k=5,
    )
    is_gv = (
        is_ground_vehicle_category(category_name)
        if category_name
        else (profile.subject_type in {"car", "bike"})
    )
    raw_allowed_style_keys = [
        k
        for k, _lbl in allowed_viral_styles_for_category(
            category_name, is_ground_vehicle=is_gv, include_auto=False
        )
    ]
    non_quarantined_styles = [k for k in raw_allowed_style_keys if k not in quarantined_styles]
    allowed_style_keys = non_quarantined_styles or raw_allowed_style_keys

    # Pick base style from top vector recipe respecting category constraints & offline fallback compatibility
    chosen_style = ""
    chosen_grade = "dark_cinema"
    chosen_flutter = "medium"
    top_recipe = matched_recipes_raw[0][0] if matched_recipes_raw else None
    for rec, _score in matched_recipes_raw:
        if rec.base_style in allowed_style_keys and rec.base_style not in recent_base_styles:
            chosen_style = rec.base_style
            chosen_grade = rec.grade_mode
            chosen_flutter = rec.flutter_intensity
            top_recipe = rec
            break
    if not chosen_style:
        if not is_gv and "portal_slide_reveal" in allowed_style_keys and "portal_slide_reveal" not in recent_base_styles:
            chosen_style = "portal_slide_reveal"
        elif top_recipe and top_recipe.base_style in allowed_style_keys:
            chosen_style = top_recipe.base_style
            chosen_grade = top_recipe.grade_mode
            chosen_flutter = top_recipe.flutter_intensity
        else:
            chosen_style = next((k for k in allowed_style_keys if k not in recent_base_styles), allowed_style_keys[0])

    # Preserve exact deterministic default when offline/no-gemini for non-ground-vehicle tests
    if not settings.has_gemini and not is_gv and base_engine == "viral_vfx":
        if "portal_slide_reveal" in allowed_style_keys and "portal_slide_reveal" not in recent_base_styles:
            chosen_style = "portal_slide_reveal"

    # Query Vector DB for conflict-free finishing skills (honors quarantined & rated skills!)
    hero_exclude = list(recent_hero_skills | quarantined_skills)
    hero_candidates = v_idx.search_skills(
        profile.vibe_search_query,
        allowed_slots=("hero_vfx",),
        require_clean_cutout_ok=profile.clean_cutout_subject,
        exclude_slugs=hero_exclude,
        skill_score_adjustments=skill_scores,
        top_k=8,
    )
    if not hero_candidates:
        # Relax recency first, NEVER relax quarantine unless zero skills remain
        hero_candidates = v_idx.search_skills(
            profile.vibe_search_query,
            allowed_slots=("hero_vfx",),
            require_clean_cutout_ok=profile.clean_cutout_subject,
            exclude_slugs=list(quarantined_skills),
            skill_score_adjustments=skill_scores,
            top_k=8,
        )
    polish_candidates = v_idx.search_skills(
        profile.vibe_search_query,
        allowed_slots=("polish_grade",),
        require_clean_cutout_ok=True,
        exclude_slugs=list(quarantined_skills),
        skill_score_adjustments=skill_scores,
        top_k=6,
    )

    hero_skill = ""
    if top_recipe:
        for pref in top_recipe.preferred_hero_skills:
            rule = get_skill_slot_rule(pref)
            if (
                pref not in recent_hero_skills
                and pref not in quarantined_skills
                and reg.get(pref) is not None
                and (not rule.requires_clean_cutout or profile.clean_cutout_subject)
            ):
                hero_skill = pref
                break
    if not hero_skill and hero_candidates:
        hero_skill = hero_candidates[0][0].slug

    polish_skill = ""
    if top_recipe:
        for pref in top_recipe.preferred_polish_skills:
            if pref not in quarantined_skills and reg.get(pref) is not None:
                polish_skill = pref
                break
    if not polish_skill and polish_candidates:
        polish_skill = polish_candidates[0][0].slug

    # Rotate Timeline Choreography Pattern & HARD-BLOCK `worst` + cool down `average` combos!
    used_signatures = {
        str(p.get("pattern_signature") or "").strip()
        for p in recent_patterns
        if str(p.get("pattern_signature") or "").strip()
    }
    avoid_signatures = blocked_sigs | rare_sigs | used_signatures
    recent_tp = [
        str(p.get("timeline_pattern") or "").strip()
        for p in list(recent_patterns)[:2]
        if str(p.get("timeline_pattern") or "").strip()
    ]
    recent_polish = {
        str(p.get("polish_skill") or "").strip()
        for p in list(recent_patterns)[:2]
        if str(p.get("polish_skill") or "").strip()
    }

    preferred_tps = sorted(
        [
            tp_key
            for tp_key, tp_cfg in TIMELINE_PATTERNS.items()
            if profile.energy_level in tp_cfg["preferred_energies"]
        ],
        key=lambda k: -float(pattern_scores.get(k, 0.0)),
    )
    other_tps = sorted(
        [tp_key for tp_key in TIMELINE_PATTERNS if tp_key not in preferred_tps],
        key=lambda k: -float(pattern_scores.get(k, 0.0)),
    )
    ordered_tps = [
        *[k for k in preferred_tps if k not in recent_tp],
        *[k for k in other_tps if k not in recent_tp],
        *[k for k in preferred_tps if k in recent_tp],
        *[k for k in other_tps if k in recent_tp],
    ]
    timeline_pattern = ordered_tps[0]

    def _sig(bs: str, tp: str, hs: str, ps: str) -> str:
        return f"{bs}|{tp}|{hs}|{ps}"

    # Strictly avoid blocked (`worst`), rare (`average`), and recently used combos!
    def _pick_fresh_combo(disallowed: set[str]) -> bool:
        nonlocal chosen_style, timeline_pattern, hero_skill, polish_skill
        if _sig(chosen_style, timeline_pattern, hero_skill, polish_skill) not in disallowed:
            return True
        for tp_cand in ordered_tps:
            if _sig(chosen_style, tp_cand, hero_skill, polish_skill) not in disallowed:
                timeline_pattern = tp_cand
                return True
        polish_pool = [sp.slug for sp, _sl, _sc in polish_candidates if sp.slug != hero_skill]
        for ps_cand in [*[p for p in polish_pool if p not in recent_polish], *polish_pool]:
            for tp_cand in ordered_tps:
                if _sig(chosen_style, tp_cand, hero_skill, ps_cand) not in disallowed:
                    polish_skill = ps_cand
                    timeline_pattern = tp_cand
                    return True
        hero_pool = [sp.slug for sp, _sl, _sc in hero_candidates]
        for hs_cand in hero_pool:
            for ps_cand in [polish_skill, *[sp.slug for sp, _sl, _sc in polish_candidates if sp.slug != hs_cand]]:
                for tp_cand in ordered_tps:
                    if _sig(chosen_style, tp_cand, hs_cand, ps_cand) not in disallowed:
                        hero_skill = hs_cand
                        polish_skill = ps_cand
                        timeline_pattern = tp_cand
                        return True
        # Rotate base style too before ever touching a blocked combo!
        for bs_cand in allowed_style_keys:
            for hs_cand in hero_pool or [hero_skill]:
                for ps_cand in [polish_skill, *[sp.slug for sp, _sl, _sc in polish_candidates if sp.slug != hs_cand]]:
                    for tp_cand in ordered_tps:
                        if _sig(bs_cand, tp_cand, hs_cand, ps_cand) not in disallowed:
                            chosen_style = bs_cand
                            hero_skill = hs_cand
                            polish_skill = ps_cand
                            timeline_pattern = tp_cand
                            return True
        return False

    if not _pick_fresh_combo(avoid_signatures):
        # Relax recent_used & average only — NEVER relax permanent `blocked_sigs` (`worst`)!
        _pick_fresh_combo(blocked_sigs)
    elif polish_skill in recent_polish and len(polish_candidates) > 1:
        alt_ps = next(
            (
                sp.slug
                for sp, _sl, _sc in polish_candidates
                if sp.slug not in recent_polish
                and sp.slug != hero_skill
                and _sig(chosen_style, timeline_pattern, hero_skill, sp.slug) not in avoid_signatures
            ),
            "",
        )
        if alt_ps:
            polish_skill = alt_ps

    tp_meta = TIMELINE_PATTERNS[timeline_pattern]
    buildup_sec = float(tp_meta["buildup_sec"])
    peak_trigger = str(tp_meta["peak_trigger"])
    pattern_signature = _sig(chosen_style, timeline_pattern, hero_skill, polish_skill)

    selected_slugs: list[str] = []
    if profile.has_speech and reg.get("word-by-word-auto-captions") is not None:
        selected_slugs.append("word-by-word-auto-captions")
    if hero_skill:
        selected_slugs.append(hero_skill)
    if polish_skill and polish_skill != hero_skill:
        selected_slugs.append(polish_skill)
    if reg.get("final-polish-qc-pass") is not None:
        selected_slugs.append("final-polish-qc-pass")

    plan_res = plan_edit_with_gemini(
        settings,
        reg,
        user_prompt=f"{profile.vibe_search_query} | subject={subject_hint or profile.subject_type}",
        video_meta={
            "media_mode": profile.media_mode,
            "base_engine": base_engine,
            "base_style": chosen_style,
            "lighting_mood": profile.lighting_mood,
            "energy_level": profile.energy_level,
            "clean_cutout_subject": profile.clean_cutout_subject,
            "timeline_pattern": timeline_pattern,
            "buildup_sec": buildup_sec,
            "peak_trigger": peak_trigger,
        },
        requested_slugs=selected_slugs,
        target_duration_sec=target_duration_sec,
        title_text=title_text,
        user_taste_rules=taste_lessons,
        max_skills=max(1, len(selected_slugs)),
        mock=mock,
    )

    # Guarantee `final-polish-qc-pass` stays LAST and zero duplicate slots sneak in
    ordered_steps: list[SkillStepPlan] = []
    seen_slots: set[str] = set()
    qc_step: SkillStepPlan | None = None
    for st in plan_res.plan.steps:
        slot = get_skill_slot_rule(st.skill_slug).slot
        if slot == "qc":
            qc_step = st
            continue
        if slot in seen_slots:
            continue
        seen_slots.add(slot)
        ordered_steps.append(st)
    if qc_step is not None:
        ordered_steps.append(qc_step)
    elif reg.get("final-polish-qc-pass") is not None:
        ordered_steps.append(SkillStepPlan(skill_slug="final-polish-qc-pass", reason="Mandatory final QC pass."))

    final_plan = plan_res.plan.model_copy(update={"steps": ordered_steps})
    recipe_label = f"{top_recipe.title}" if top_recipe else chosen_style
    reason = (
        f"Vector match '{recipe_label}' ({profile.subject_type}, {profile.lighting_mood}, "
        f"{profile.energy_level}) -> {base_engine} [{chosen_style}] | pattern={timeline_pattern} ({buildup_sec:.1f}s) "
        f"+ {hero_skill or 'clean-base'} + {polish_skill or 'none'}."
    )

    cand_scores = [
        *[(s.slug, sl, sc) for s, sl, sc in hero_candidates[:4]],
        *[(s.slug, sl, sc) for s, sl, sc in polish_candidates[:3]],
    ]
    return SmartVisionDecision(
        profile=profile,
        base_engine=base_engine,
        base_style=chosen_style,
        grade_mode=chosen_grade,
        flutter_intensity=chosen_flutter,
        matched_recipes=[(r.recipe_id, sc) for r, sc in matched_recipes_raw],
        candidate_skill_scores=cand_scores,
        skill_plan=final_plan,
        plan_result=plan_res,
        hero_skill=hero_skill,
        polish_skill=polish_skill,
        reason=reason,
        timeline_pattern=timeline_pattern,
        buildup_sec=buildup_sec,
        pattern_signature=pattern_signature,
    )


def apply_smart_vision_finishing_chain(
    settings: Settings,
    *,
    base_video: Path,
    decision: SmartVisionDecision,
    output_dir: Path,
) -> ExecutionResult:
    """Apply the Vision-selected 2–3 skill finishing chain onto the rendered base Reel + QC."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    exec_res = execute_skill_plan(
        settings,
        input_video=base_video,
        plan=decision.skill_plan,
        output_dir=output_dir,
        plan_result=decision.plan_result,
    )
    summary = {
        "profile": decision.profile.model_dump(),
        "base_engine": decision.base_engine,
        "base_style": decision.base_style,
        "grade_mode": decision.grade_mode,
        "matched_recipes": decision.matched_recipes,
        "candidate_skill_scores": decision.candidate_skill_scores,
        "hero_skill": decision.hero_skill,
        "polish_skill": decision.polish_skill,
        "timeline_pattern": decision.timeline_pattern,
        "buildup_sec": decision.buildup_sec,
        "pattern_signature": decision.pattern_signature,
        "reason": decision.reason,
        "finishing_passed": exec_res.passed,
        "repair_attempted": exec_res.repair_attempted,
        "repaired": exec_res.repaired,
        "elapsed_sec": exec_res.elapsed_sec,
        "checks": [(c.name, c.passed, c.detail) for c in exec_res.validation.checks],
    }
    (output_dir / "smart_vision_report.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return exec_res


def render_smart_vision_edit(
    settings: Settings,
    *,
    output_mp4: Path,
    work_dir: Path,
    audio_path: Path,
    image_paths: Sequence[Path] = (),
    video_paths: Sequence[Path] = (),
    category_name: str = "",
    subject_name: str = "",
    user_instructions: str = "",
    recent_styles: Sequence[str] = (),
    title_main: str = "",
    title_sub: str = "",
    target_duration_sec: float = 15.0,
    song_title: str = "",
    mock: bool = False,
) -> dict[str, Any]:
    """End-to-end Smart Vision demo/production edit: route -> base engine -> skill finishing chain -> QC."""
    from insta_agent.config import resolve_ffmpeg_exe
    from insta_agent.editor_agents import VideoUnderstandingAgent
    from insta_agent.models import EditMediaAsset, VoiceEditBrief
    from insta_agent.renderer import verify_mp4
    from insta_agent.upload_reel import _probe_video_streams
    from insta_agent.video_crazy_edit import render_crazy_video_montage
    from insta_agent.viral_vfx import render_viral_car_edit

    output_mp4 = Path(output_mp4)
    work_dir = Path(work_dir)
    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    work_dir.mkdir(parents=True, exist_ok=True)

    decision = route_smart_vision_edit(
        settings,
        image_paths=image_paths,
        video_paths=video_paths,
        category_name=category_name,
        subject_name=subject_name,
        user_instructions=user_instructions,
        recent_styles=recent_styles,
        target_duration_sec=target_duration_sec,
        title_text=title_main,
        mock=mock,
    )

    base_mp4 = work_dir / "base_engine.mp4"
    title_use = (title_main or subject_name or category_name or "APEX").strip().upper()[:18]
    sub_use = (title_sub or decision.profile.subject_type.upper()).strip().upper()[:18]

    if decision.base_engine == "video_crazy_edit":
        ff = resolve_ffmpeg_exe(settings)
        probed_assets: list[EditMediaAsset] = []
        for idx, vp in enumerate(video_paths):
            pr = _probe_video_streams(ff, Path(vp))
            probed_assets.append(
                EditMediaAsset(
                    media_id=f"m{idx+1}",
                    kind="video",
                    local_path=str(vp),
                    filename=Path(vp).name,
                    width=int(pr["width"] or 1080),
                    height=int(pr["height"] or 1920),
                    duration_sec=float(pr["duration_sec"] or 5.0),
                    has_audio=bool(pr["has_audio"]),
                )
            )
        brief = VoiceEditBrief(
            raw_transcript=user_instructions or subject_name,
            normalized_instructions=user_instructions or f"Smart Vision crazy edit for {subject_name or 'ride'}",
            target_duration_sec=target_duration_sec,
            keep_original_audio=False,
            auto_subtitles=decision.profile.has_speech,
        )
        v_report = VideoUnderstandingAgent.inspect_videos(
            settings,
            media_assets=probed_assets,
            brief=brief,
            ffmpeg_exe=ff,
            work_dir=work_dir / "_v_inspect",
            mock=mock,
        )
        base_res = render_crazy_video_montage(
            settings,
            video_paths=video_paths,
            audio_path=audio_path,
            output_mp4=base_mp4,
            work_dir=work_dir / "_base_vid",
            video_report=v_report,
            title_main=title_use,
            title_sub=sub_use,
            style=decision.base_style,  # type: ignore[arg-type]
            grade_mode=decision.grade_mode,
            no_title=not bool(title_main or subject_name),
            target_duration_sec=target_duration_sec,
            buildup_sec=decision.buildup_sec,
            song_title=song_title,
            mock=mock,
        )
    else:
        base_res = render_viral_car_edit(
            settings,
            image_paths=image_paths,
            audio_path=audio_path,
            output_mp4=base_mp4,
            work_dir=work_dir / "_base_photo",
            title_main=title_use,
            title_sub=sub_use,
            outro_main=title_use,
            outro_sub="PURE MACHINE",
            style=decision.base_style,  # type: ignore[arg-type]
            grade_mode=decision.grade_mode,  # type: ignore[arg-type]
            flutter_intensity=decision.flutter_intensity,  # type: ignore[arg-type]
            target_duration_sec=target_duration_sec,
            buildup_sec=decision.buildup_sec,
            fps=60,
            bass_flutter=(decision.base_style not in {"soft_cinema_slowmo", "part_flash_glow", "lyrical_car_edit", "portal_slide_reveal"}),
            song_title=song_title,
        )

    finish_dir = work_dir / "_finishing"
    exec_res = apply_smart_vision_finishing_chain(
        settings,
        base_video=base_mp4,
        decision=decision,
        output_dir=finish_dir,
    )
    used_finishing = exec_res.passed and exec_res.output_mp4.exists()
    shutil.copy2(exec_res.output_mp4 if used_finishing else base_mp4, output_mp4)
    mp4_info = verify_mp4(output_mp4, settings)

    return {
        "status": "EDITED",
        "output_mp4": str(output_mp4),
        "used_finishing_chain": used_finishing,
        "finishing_passed": exec_res.passed,
        "base_engine": decision.base_engine,
        "base_style": decision.base_style,
        "grade_mode": decision.grade_mode,
        "hero_skill": decision.hero_skill,
        "polish_skill": decision.polish_skill,
        "timeline_pattern": decision.timeline_pattern,
        "buildup_sec": decision.buildup_sec,
        "pattern_signature": decision.pattern_signature,
        "skill_steps": [s.skill_slug for s in decision.skill_plan.steps],
        "matched_recipes": decision.matched_recipes,
        "profile": decision.profile.model_dump(),
        "reason": decision.reason,
        "music_title": song_title,
        "base_result": base_res,
        "validation_checks": [(c.name, c.passed, c.detail) for c in exec_res.validation.checks],
        "mp4_info": mp4_info,
    }

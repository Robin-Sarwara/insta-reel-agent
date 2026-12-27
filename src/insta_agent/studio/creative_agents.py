"""Layer 2: Creative Intelligence Agents (Agents 5-7) integrated with the Gemini Research Knowledge Base."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from insta_agent.studio.agent_base import BaseAgent, UsageAccumulator
from insta_agent.studio.knowledge import KnowledgeBase
from insta_agent.studio.providers import ModelProvider
from insta_agent.studio.schemas import (
    CreativeBrief,
    CreativeDirection,
    CreativeStrategy,
    EditingRecipePlan,
    EvidenceRef,
    ExcludedSkillDecision,
    MediaIntelligenceReport,
    OutputSettings,
    SelectedSkillDecision,
    UserInstructions,
)

logger = logging.getLogger(__name__)

_ALL_EXECUTABLE_STYLES = {
    "cinematic_travel",
    "fast_social_reel",
    "photo_story_montage",
    "talking_head_dialogue",
    "luxury_showcase",
    "minimalist_narrative",
    "recipe_cinematic_travel_visual_poem",
    "recipe_fast_social_retention_reel",
    "recipe_emotional_wedding_memory",
    "recipe_documentary_verite_interview",
    "recipe_automotive_sports_velocity",
    "recipe_luxury_brand_craftsmanship",
}


# ---------------------------------------------------------------------------
# Agent 5: Story and Context Analyst
# ---------------------------------------------------------------------------

class StoryInput(BaseModel):
    media_report: MediaIntelligenceReport
    user_instructions: UserInstructions
    output_settings: OutputSettings


class StoryContextAnalyst(BaseAgent[StoryInput, CreativeBrief]):
    agent_id = "story_context_analyst"
    name = "Story and Context Analyst"
    description = "Interprets the unified MediaIntelligenceReport to form a grounded CreativeBrief."
    input_schema = StoryInput
    output_schema = CreativeBrief
    dependencies = ("video_intelligence_analyst", "image_intelligence_analyst", "audio_intelligence_analyst")
    max_retries = 1

    def _heuristic(self, payload: StoryInput) -> CreativeBrief:
        mr = payload.media_report
        ui = payload.user_instructions
        n_vid = len(mr.valid_video_ids)
        n_img = len(mr.valid_image_ids)
        is_montage = (not mr.has_speech) and (n_img >= 2 or n_vid >= 3 or mr.has_music)

        important: list[EvidenceRef] = []
        problems: list[str] = []
        redundant: list[str] = []

        # Flag duplicate/retake clusters honestly
        seen_clusters: dict[str, str] = {}
        v_sorted = sorted(mr.video_analyses, key=lambda v: v.visual_quality_score + v.motion_score * 30.0, reverse=True)
        for v in v_sorted:
            if v.take_cluster_hash and v.take_cluster_hash in seen_clusters:
                redundant.append(v.asset_id)
            elif v.take_cluster_hash:
                seen_clusters[v.take_cluster_hash] = v.asset_id
        for v in v_sorted[:6]:
            if v.is_poor_quality:
                problems.append(f"Video {v.asset_id} has poor visual quality (score={v.visual_quality_score}, brightness={v.brightness_mean}).")
            if v.moments:
                best_m = max(v.moments, key=lambda m: m.energy_score + (m.sharpness_score / 250.0))
                important.append(EvidenceRef(asset_id=v.asset_id, start_time=best_m.start_time, end_time=best_m.end_time, note=best_m.description))
        if len(v_sorted) > 8:
            for v in v_sorted[8:]:
                if v.asset_id not in redundant:
                    redundant.append(v.asset_id)

        i_sorted = sorted(mr.image_analyses, key=lambda i: i.visual_quality_score, reverse=True)
        for im in i_sorted[:5]:
            if im.is_poor_quality:
                problems.append(f"Image {im.asset_id} is low quality/sharpness (score={im.visual_quality_score}).")
            if im.has_parallax_hazard:
                problems.append(f"Image {im.asset_id} flagged parallax hazard: {', '.join(im.parallax_hazard_reasons)}.")
            important.append(EvidenceRef(asset_id=im.asset_id, note=f"{im.orientation} photo ({im.recommended_animation})"))
        if len(i_sorted) > 8:
            redundant.extend([i.asset_id for i in i_sorted[8:]])

        if mr.corrupted_asset_ids:
            problems.append(f"Quarantined corrupted assets: {', '.join(mr.corrupted_asset_ids)}")

        music_audio = next((a for a in mr.audio_analyses if a.asset_id == mr.primary_music_asset_id), None)
        if mr.has_speech:
            pacing = "balanced"
            structure = "dialogue_led_narrative"
            narrative = ui.prompt or "Spoken story supported by contextual visuals and clear audio ducking."
        elif is_montage and music_audio and (music_audio.estimated_bpm or 0) >= 115 and music_audio.beats_confidence >= 0.45:
            pacing = "rapid"
            structure = "music_driven_montage"
            narrative = ui.prompt or "High-energy visual montage synchronized to rhythmic music peaks."
        elif mr.avg_visual_quality < 42.0:
            pacing = "slow"
            structure = "clean_recovery_sequence"
            narrative = ui.prompt or "Restrained, technically stabilized sequence focusing on clarity."
        else:
            pacing = "balanced"
            structure = "three_act_visual_montage" if is_montage else "establishing_to_resolution"
            narrative = ui.prompt or "Cohesive visual journey from strong opener to calm closing frame."

        subject = ui.title_text or (ui.prompt[:60] if ui.prompt else f"{mr.media_profile.replace('_', ' ')} edit")
        return CreativeBrief(
            subject=subject,
            main_narrative=narrative,
            story_structure=structure,
            is_montage_preferred=is_montage,
            important_scenes=important,
            redundant_asset_ids=redundant,
            emotional_progression=["inhale_establish", "build_interest", "peak_emphasis", "exhale_resolution"],
            opening_concept="Lead with the highest-quality, most visually engaging shot.",
            middle_concept="Alternate pacing and visual variety without repeating identical frames.",
            ending_concept="Hold the strongest closing visual slightly longer with a clean fade.",
            recommended_pacing=pacing,  # type: ignore[arg-type]
            storytelling_problems=problems,
            reasoning=f"Derived from {n_vid} valid video(s), {n_img} valid image(s), has_speech={mr.has_speech}, has_music={mr.has_music}, avg_quality={mr.avg_visual_quality}.",
        )

    def _execute(self, payload: StoryInput, usage: UsageAccumulator) -> CreativeBrief:
        if self.provider and not getattr(self.provider, "is_fallback", True):
            try:
                compact_summary = {
                    "profile": payload.media_report.media_profile,
                    "videos": [
                        {"id": v.asset_id, "dur": v.duration_sec, "fps": v.fps, "q": v.visual_quality_score, "mot": v.motion_score, "subject": v.subject, "tone": v.emotional_tone}
                        for v in payload.media_report.video_analyses
                    ],
                    "images": [
                        {"id": i.asset_id, "orient": i.orientation, "q": i.visual_quality_score, "anim": i.recommended_animation, "hazard": i.has_parallax_hazard, "subject": i.subject}
                        for i in payload.media_report.image_analyses
                    ],
                    "audio": [
                        {"id": a.asset_id, "kind": a.source_kind, "dur": a.duration_sec, "bpm": a.estimated_bpm, "bpm_conf": a.bpm_confidence, "speech": a.has_speech}
                        for a in payload.media_report.audio_analyses
                    ],
                    "instructions": payload.user_instructions.model_dump(),
                }
                resp = self.provider.generate_structured(
                    system_prompt="You are a Story and Context Analyst for video editing. Never invent media details not present in the JSON.",
                    user_prompt=f"Create a CreativeBrief from this MediaIntelligenceReport:\n{compact_summary}",
                    response_schema=CreativeBrief,
                    temperature=0.2,
                )
                usage.record(
                    prompt_tokens=resp.prompt_tokens,
                    output_tokens=resp.output_tokens,
                    estimated_cost_usd=resp.estimated_cost_usd,
                    model_name=resp.model_name,
                )
                return resp.parsed
            except Exception as exc:
                logger.warning("StoryContextAnalyst LLM fallback to heuristic: %s", exc)
        return self._heuristic(payload)


# ---------------------------------------------------------------------------
# Agent 6: AI Creative Director
# ---------------------------------------------------------------------------

class DirectorInput(BaseModel):
    media_report: MediaIntelligenceReport
    creative_brief: CreativeBrief
    user_instructions: UserInstructions
    output_settings: OutputSettings


def _load_full_feedback_profile(db_path: Path | None) -> dict[str, Any]:
    empty: dict[str, Any] = {
        "quarantined_styles": set(),
        "style_scores": {},
        "quarantined_skills": set(),
        "skill_scores": {},
        "taste_lessons": [],
    }
    if not db_path or not db_path.exists():
        return empty
    try:
        from insta_agent.db import Database

        fb = Database(db_path).get_feedback_profile()
        return {
            "quarantined_styles": set(fb.get("quarantined_styles") or set()),
            "style_scores": dict(fb.get("style_scores") or {}),
            "quarantined_skills": set(fb.get("quarantined_skills") or set()),
            "skill_scores": dict(fb.get("skill_scores") or {}),
            "taste_lessons": list(fb.get("taste_lessons") or []),
        }
    except Exception as exc:
        logger.debug("Feedback profile unavailable (%s); continuing without blocks.", exc)
        return empty


class CreativeDirectorAgent(BaseAgent[DirectorInput, CreativeDirection]):
    agent_id = "creative_director"
    name = "AI Creative Director"
    description = "Establishes editing style, visual identity, mood, pacing, and creative philosophies using ranked recipes."
    input_schema = DirectorInput
    output_schema = CreativeDirection
    dependencies = ("story_context_analyst",)
    max_retries = 1

    def __init__(
        self,
        provider: ModelProvider | None = None,
        kb: KnowledgeBase | None = None,
        db_path: Path | None = None,
    ) -> None:
        super().__init__(provider=provider)
        self.kb = kb or KnowledgeBase()
        self.db_path = Path(db_path) if db_path else None

    def _pick_non_quarantined_style(
        self,
        initial_style: str,
        payload: DirectorInput,
        quarantined_styles: set[str],
        style_scores: dict[str, float],
    ) -> str:
        if not quarantined_styles or payload.user_instructions.preferred_style.strip():
            return initial_style
        if initial_style not in quarantined_styles:
            return initial_style
        ranked = self.kb.rank_recipes(
            media_profile=payload.media_report.media_profile,
            has_speech=payload.media_report.has_speech,
            has_music=payload.media_report.has_music,
            has_videos=bool(payload.media_report.valid_video_ids),
            has_images=bool(payload.media_report.valid_image_ids),
            has_high_fps_video=any(v.is_high_fps_capable for v in payload.media_report.video_analyses),
            avg_visual_quality=payload.media_report.avg_visual_quality,
            query_text=payload.user_instructions.prompt,
            preferred_style="",
            mood_hint=payload.user_instructions.mood_hint,
            top_k=12,
        )["ranked_executable"]
        candidates = [
            (r["score"] + float(style_scores.get(r["recipe_id"], 0.0)) * 4.0, r["recipe_id"])
            for r in ranked
            if r["recipe_id"] not in quarantined_styles
        ]
        if candidates:
            candidates.sort(key=lambda x: x[0], reverse=True)
            return candidates[0][1]
        return initial_style

    def _heuristic(self, payload: DirectorInput) -> CreativeDirection:
        mr = payload.media_report
        cb = payload.creative_brief
        ui = payload.user_instructions
        oset = payload.output_settings
        blob = f"{ui.prompt} {ui.mood_hint}".lower()
        pref = (ui.preferred_style or "").strip().lower()

        if pref in _ALL_EXECUTABLE_STYLES:
            style = pref
        elif mr.has_speech:
            # Keep backwards compatibility with existing scenario tests while supporting documentary recipe explicitly
            style = "recipe_documentary_verite_interview" if any(k in blob for k in ("documentary", "interview", "verite")) else "talking_head_dialogue"
        elif any(k in blob for k in ("automotive", "car", "bike", "sports", "velocity")):
            style = "recipe_automotive_sports_velocity"
        elif any(k in blob for k in ("wedding", "memory")):
            style = "recipe_emotional_wedding_memory"
        elif any(k in blob for k in ("craft", "craftsmanship")) or ("luxury" in blob and "brand" in blob):
            style = "recipe_luxury_brand_craftsmanship"
        elif "travel" in blob and any(k in blob for k in ("poem", "destination", "visual poem")):
            style = "recipe_cinematic_travel_visual_poem"
        elif mr.avg_visual_quality < 40.0:
            style = "minimalist_narrative"
        elif mr.media_profile in {"images_only", "images_with_music"}:
            style = "photo_story_montage"
        elif cb.recommended_pacing == "rapid" or "fast" in blob or "energy" in blob:
            style = "fast_social_reel"
        elif "luxury" in blob:
            style = "luxury_showcase"
        else:
            style = "cinematic_travel"

        fb = _load_full_feedback_profile(self.db_path)
        style = self._pick_non_quarantined_style(style, payload, fb["quarantined_styles"], fb["style_scores"])

        priorities = (
            ["dialogue_clarity", "technical_quality", "story_flow", "music_sync", "stylistic_vfx"]
            if mr.has_speech
            else ["technical_quality", "music_sync", "story_flow", "stylistic_vfx", "dialogue_clarity"]
        )

        mood = ui.mood_hint or (
            "clear and intimate"
            if mr.has_speech
            else ("energetic" if style in {"fast_social_reel", "recipe_automotive_sports_velocity", "recipe_fast_social_retention_reel"} else "cinematic and warm")
        )
        return CreativeDirection(
            editing_style=style,
            visual_identity=f"{style.replace('_', ' ').title()} aesthetic tailored to {mr.media_profile}",
            cinematic_approach="Shot-matched exposure with unified color finish and purposeful motion.",
            mood=mood,
            pacing=cb.recommended_pacing,
            storytelling_approach=cb.story_structure,
            color_direction="Technical exposure correction first, followed by cohesive gentle creative grade.",
            transition_philosophy="Hard cuts by default (restraint baseline); motivated transitions only at scene/section boundaries.",
            typography_direction="Safe-zone social captions on 9:16; TTSG-style 2-line subtitles on 16:9 OTT/documentary.",
            sound_design_direction="Balanced -14 LUFS mix (-1.0 dBTP ceiling); duck music under speech; smooth constant-power fades.",
            target_duration_sec=oset.target_duration_sec,
            target_aspect_ratio=oset.aspect_ratio,
            target_width=oset.width,
            target_height=oset.height,
            target_fps=oset.fps,
            priority_order=priorities,
            rationale=f"Selected '{style}' because media_profile={mr.media_profile}, has_speech={mr.has_speech}, avg_quality={mr.avg_visual_quality}, pacing={cb.recommended_pacing}.",
            evidence=cb.important_scenes[:4],
        )

    def _execute(self, payload: DirectorInput, usage: UsageAccumulator) -> CreativeDirection:
        fb = _load_full_feedback_profile(self.db_path)
        if self.provider and not getattr(self.provider, "is_fallback", True):
            try:
                ranked = self.kb.rank_recipes(
                    media_profile=payload.media_report.media_profile,
                    has_speech=payload.media_report.has_speech,
                    has_music=payload.media_report.has_music,
                    has_videos=bool(payload.media_report.valid_video_ids),
                    has_images=bool(payload.media_report.valid_image_ids),
                    has_high_fps_video=any(v.is_high_fps_capable for v in payload.media_report.video_analyses),
                    avg_visual_quality=payload.media_report.avg_visual_quality,
                    query_text=payload.user_instructions.prompt,
                    preferred_style=payload.user_instructions.preferred_style,
                    mood_hint=payload.user_instructions.mood_hint,
                    top_k=4,
                )
                allowed_list = ", ".join(sorted(_ALL_EXECUTABLE_STYLES - fb["quarantined_styles"]) or sorted(_ALL_EXECUTABLE_STYLES))
                taste_block = (
                    f"\nUserTasteLessonsFromPriorReviews: {fb['taste_lessons'][:8]}"
                    if fb["taste_lessons"]
                    else ""
                )
                resp = self.provider.generate_structured(
                    system_prompt=(
                        f"You are an experienced AI Creative Director. Pick editing_style strictly from: {allowed_list}. "
                        "Respect any UserTasteLessonsFromPriorReviews learned from the user's Telegram ratings."
                    ),
                    user_prompt=(
                        f"Brief: {payload.creative_brief.model_dump()}\n"
                        f"Output: {payload.output_settings.model_dump()}\n"
                        f"TopRankedExecutableRecipes: {ranked['ranked_executable']}\n"
                        f"CatalogueInspirationNonExecutable: {ranked['ranked_descriptive'][:2]}\n"
                        f"UserInstructions: {payload.user_instructions.model_dump()}"
                        f"{taste_block}"
                    ),
                    response_schema=CreativeDirection,
                    temperature=0.2,
                )
                usage.record(
                    prompt_tokens=resp.prompt_tokens,
                    output_tokens=resp.output_tokens,
                    estimated_cost_usd=resp.estimated_cost_usd,
                    model_name=resp.model_name,
                )
                d = resp.parsed
                if d.editing_style not in _ALL_EXECUTABLE_STYLES:
                    d.editing_style = ranked["ranked_executable"][0]["recipe_id"]
                d.editing_style = self._pick_non_quarantined_style(
                    d.editing_style, payload, fb["quarantined_styles"], fb["style_scores"]
                )
                d.target_duration_sec = payload.output_settings.target_duration_sec
                d.target_aspect_ratio = payload.output_settings.aspect_ratio
                d.target_width = payload.output_settings.width
                d.target_height = payload.output_settings.height
                d.target_fps = payload.output_settings.fps
                return d
            except Exception as exc:
                logger.warning("CreativeDirector LLM fallback to heuristic: %s", exc)
        return self._heuristic(payload)


# ---------------------------------------------------------------------------
# Agent 7: Editing Recipe and Skill Strategist
# ---------------------------------------------------------------------------

class StrategistInput(BaseModel):
    media_report: MediaIntelligenceReport
    creative_brief: CreativeBrief
    creative_direction: CreativeDirection
    user_instructions: UserInstructions


class RecipeSkillStrategist(BaseAgent[StrategistInput, EditingRecipePlan]):
    agent_id = "recipe_skill_strategist"
    name = "Editing Recipe and Skill Strategist"
    description = "Ranks executable + catalogue recipes, evaluates decision matrix, enforces preconditions/fallbacks, and blocks unresolved IDs."
    input_schema = StrategistInput
    output_schema = EditingRecipePlan
    dependencies = ("creative_director",)
    tools = ("knowledge_base_retrieval", "recipe_ranker", "decision_matrix", "compatibility_checker", "dependency_resolver")
    max_retries = 1

    def __init__(
        self,
        kb: KnowledgeBase | None = None,
        provider: ModelProvider | None = None,
        db_path: Path | None = None,
    ) -> None:
        super().__init__(provider=provider)
        self.kb = kb or KnowledgeBase()
        self.db_path = Path(db_path) if db_path else None

    def _load_feedback_profile(self) -> tuple[set[str], dict[str, float]]:
        if not self.db_path or not self.db_path.exists():
            return set(), {}
        try:
            from insta_agent.db import Database

            fb = Database(self.db_path).get_feedback_profile()
            return set(fb.get("quarantined_skills") or set()), dict(fb.get("skill_scores") or {})
        except Exception as exc:
            logger.debug("Feedback profile unavailable (%s); continuing without blocks.", exc)
            return set(), {}

    def _execute(self, payload: StrategistInput, usage: UsageAccumulator) -> EditingRecipePlan:
        mr = payload.media_report
        cd = payload.creative_direction
        ui = payload.user_instructions

        has_videos = len(mr.valid_video_ids) > 0
        has_images = len(mr.valid_image_ids) > 0
        has_high_fps = any(v.is_high_fps_capable for v in mr.video_analyses)
        has_parallax_candidate = any(
            i.recommended_animation == "parallax_2_5d" and not i.has_parallax_hazard
            for i in mr.image_analyses
        )
        has_hazard_image = any(i.has_parallax_hazard for i in mr.image_analyses)
        has_static_speech_vid = any(
            v.motion_score < 0.025 and v.shakiness_score < 0.015
            for v in mr.video_analyses
        ) and mr.has_speech
        is_ott_16x9 = cd.target_aspect_ratio == "16:9" and (
            mr.has_speech or "documentary" in cd.editing_style or "ott" in ui.prompt.lower()
        )

        # Rank both executable recipes and the 36 non-executable catalogue recipes
        ranked = self.kb.rank_recipes(
            media_profile=mr.media_profile,
            has_speech=mr.has_speech,
            has_music=mr.has_music,
            has_videos=has_videos,
            has_images=has_images,
            has_high_fps_video=has_high_fps,
            avg_visual_quality=mr.avg_visual_quality,
            query_text=f"{ui.prompt} {payload.creative_brief.subject}",
            preferred_style=cd.editing_style,
            mood_hint=ui.mood_hint,
            top_k=5,
        )
        inspiration_id = ranked["ranked_descriptive"][0]["recipe_id"] if ranked["ranked_descriptive"] else None

        recipe = self.kb.get_recipe(cd.editing_style)
        if recipe is None or recipe.get("executable") is False:
            # Never execute a descriptive non-executable recipe directly
            recipe = self.kb.get_recipe(ranked["ranked_executable"][0]["recipe_id"])
        if recipe is None:
            raise RuntimeError("KnowledgeBase returned zero executable recipes.")

        candidate_ids = list(recipe.get("required_skills", []))
        for opt in recipe.get("optional_skills", []):
            if opt not in candidate_ids:
                candidate_ids.append(opt)

        # Evaluate research decision matrix (records applicable scenarios & unresolved/blocked IDs)
        dm_results = self.kb.evaluate_decision_matrix(
            has_speech=mr.has_speech,
            has_music=mr.has_music,
            has_high_fps=has_high_fps,
            has_parallax_candidate=has_parallax_candidate,
            aspect_ratio=cd.target_aspect_ratio,
            editing_style=cd.editing_style,
            avg_visual_quality=mr.avg_visual_quality,
        )
        dm_matches = [r["scenario"] for r in dm_results]
        blocked_unresolved: list[str] = []
        for r in dm_results:
            for b in r["blocked_unresolved_skills"]:
                if b not in blocked_unresolved:
                    blocked_unresolved.append(b)

        excluded: list[ExcludedSkillDecision] = []
        applied_rules: list[str] = []
        fallbacks: list[str] = []

        # Compute media-derived flags for decision rule evaluation
        music_audio = next((a for a in mr.audio_analyses if a.asset_id == mr.primary_music_asset_id), None)
        best_beat_conf = music_audio.beats_confidence if music_audio else 0.0
        avg_brightness = (
            sum([v.brightness_mean for v in mr.video_analyses] + [i.brightness_mean for i in mr.image_analyses])
            / max(1, len(mr.video_analyses) + len(mr.image_analyses))
        )

        rule_excludes: dict[str, str] = {}
        rule_requires: list[tuple[str, str]] = []
        for rule in self.kb.decision_rules:
            cond = rule.get("condition", {})
            matched = True
            if "beat_confidence_lt" in cond and not (best_beat_conf < float(cond["beat_confidence_lt"])):
                matched = False
            if "has_speech" in cond and mr.has_speech != bool(cond["has_speech"]):
                matched = False
            if "has_music" in cond and mr.has_music != bool(cond["has_music"]):
                matched = False
            if "avg_visual_quality_lt" in cond and not (mr.avg_visual_quality < float(cond["avg_visual_quality_lt"])):
                matched = False
            if "avg_brightness_lt" in cond and not (avg_brightness < float(cond["avg_brightness_lt"])):
                matched = False
            if "min_brightness_lt" in cond and not (mr.min_brightness < float(cond["min_brightness_lt"])):
                matched = False
            if matched:
                applied_rules.append(rule["id"])
                act = rule.get("action", {})
                if "exclude_skill" in act:
                    rule_excludes[act["exclude_skill"]] = rule["reason"]
                if "require_skill" in act:
                    rule_requires.append((act["require_skill"], rule["reason"]))

        for req_sk, _ in rule_requires:
            if req_sk not in candidate_ids and req_sk not in rule_excludes:
                candidate_ids.append(req_sk)

        # Always ensure editorial restraint is explicitly included on luxury/minimal/poor-quality edits
        if ("luxury" in cd.editing_style or "minimal" in cd.editing_style or mr.avg_visual_quality < 42.0):
            if "editorial_restraint_hold" not in candidate_ids:
                candidate_ids.append("editorial_restraint_hold")

        # Substitute OTT subtitles vs social captions per platform aspect ratio
        if is_ott_16x9 and "typo_ott_subtitles" not in candidate_ids:
            candidate_ids.append("typo_ott_subtitles")

        # Filter candidates strictly by preconditions, executability, and honest fallbacks
        filtered: list[str] = []
        for raw_sid in candidate_ids:
            is_exec, resolved_or_err = self.kb.is_skill_executable(raw_sid)
            if not is_exec:
                excluded.append(ExcludedSkillDecision(skill_id=raw_sid, reason=resolved_or_err))
                if raw_sid not in blocked_unresolved:
                    blocked_unresolved.append(raw_sid)
                continue
            sid = resolved_or_err
            sk = self.kb.get_skill(sid)
            if not sk:
                excluded.append(ExcludedSkillDecision(skill_id=sid, reason="Skill not registered in KnowledgeBase."))
                continue
            if sid in rule_excludes:
                excluded.append(ExcludedSkillDecision(skill_id=sid, reason=rule_excludes[sid]))
                continue

            # Research skill preconditions & fallbacks
            if sid == "speed_bezier_ramp":
                if not has_videos or not has_high_fps or mr.avg_visual_quality < 45.0:
                    excluded.append(
                        ExcludedSkillDecision(
                            skill_id=sid,
                            reason=f"Precondition failed (has_videos={has_videos}, high_fps>=55={has_high_fps}, avg_q={mr.avg_visual_quality}).",
                        )
                    )
                    fallbacks.append("speed_bezier_ramp -> clean hard cuts + gentle motion (source < 55fps or low quality)")
                    continue
            if sid in {"parallax_2_5d", "photo_25d_parallax"}:
                if not has_images or not has_parallax_candidate:
                    reason_txt = (
                        "Parallax hazard detected (glass/mirror/railing/low-res)."
                        if has_hazard_image
                        else "No image met depth-separation threshold for 2.5D parallax."
                    )
                    excluded.append(ExcludedSkillDecision(skill_id=sid, reason=reason_txt))
                    if has_images:
                        fallbacks.append(f"{sid} -> ken_burns_motion (safe eased Ken Burns fallback)")
                        if "ken_burns_motion" not in filtered:
                            filtered.append("ken_burns_motion")
                    continue
            if sid == "trans_morph_cut":
                if not has_static_speech_vid:
                    excluded.append(
                        ExcludedSkillDecision(
                            skill_id=sid,
                            reason="Precondition failed: morph cut requires static locked-tripod speech footage.",
                        )
                    )
                    fallbacks.append("trans_morph_cut -> clean hard cut (subject/camera motion exceeds static threshold)")
                    continue
            if sid == "vfx_invisible_split_screen_comp":
                excluded.append(
                    ExcludedSkillDecision(
                        skill_id=sid,
                        reason="Requires explicit dual locked-tripod matching plates; not detected in current project.",
                    )
                )
                continue
            if sid == "cut_j_cut_audio_lead":
                if (len(mr.valid_video_ids) + len(mr.valid_image_ids)) < 2 or not mr.valid_audio_ids:
                    excluded.append(
                        ExcludedSkillDecision(
                            skill_id=sid,
                            reason="Requires >= 2 scenes and valid audio track with handles for J-cut pre-lap.",
                        )
                    )
                    continue
            if sid == "cut_on_action_match" and len(mr.valid_video_ids) < 2:
                excluded.append(ExcludedSkillDecision(skill_id=sid, reason="Requires >= 2 distinct video angles for cut-on-action."))
                continue
            if sid == "cut_match_visual_motion" and (len(mr.valid_video_ids) + len(mr.valid_image_ids)) < 2:
                excluded.append(ExcludedSkillDecision(skill_id=sid, reason="Requires >= 2 visual clips for match cut."))
                continue
            if sid == "ken_burns_motion" and not has_images:
                excluded.append(ExcludedSkillDecision(skill_id=sid, reason="No image assets present in project."))
                continue
            if sid == "speed_ramp" and not has_videos:
                excluded.append(ExcludedSkillDecision(skill_id=sid, reason="No video assets available for speed ramping."))
                continue
            if sid == "audio_ducking" and not (mr.has_speech and mr.has_music):
                excluded.append(ExcludedSkillDecision(skill_id=sid, reason="Speech and background music are not both present."))
                continue
            if sid == "audio_dialogue_duck_and_master" and not mr.valid_audio_ids:
                excluded.append(ExcludedSkillDecision(skill_id=sid, reason="No valid audio tracks to mix/master."))
                continue
            if sid == "j_l_cut" and not mr.has_speech:
                excluded.append(ExcludedSkillDecision(skill_id=sid, reason="No spoken dialogue detected for J/L cuts."))
                continue
            if sid == "word_by_word_captions":
                if is_ott_16x9:
                    excluded.append(ExcludedSkillDecision(skill_id=sid, reason="16:9 OTT/documentary context prefers typo_ott_subtitles."))
                    continue
                if not ui.enable_captions and not ui.title_text:
                    excluded.append(ExcludedSkillDecision(skill_id=sid, reason="Captions disabled and no title provided."))
                    continue
            if sid == "typo_ott_subtitles" and not ui.enable_captions:
                excluded.append(ExcludedSkillDecision(skill_id=sid, reason="Captions disabled by user instructions."))
                continue
            if sid == "beat_sync_cut" and (not mr.has_music or best_beat_conf < 0.45):
                excluded.append(ExcludedSkillDecision(skill_id=sid, reason=f"Insufficient beat confidence ({best_beat_conf:.2f})."))
                continue
            if mr.avg_visual_quality < float(sk.get("min_visual_quality", 0)):
                excluded.append(
                    ExcludedSkillDecision(
                        skill_id=sid,
                        reason=f"Media quality ({mr.avg_visual_quality}) below skill minimum ({sk.get('min_visual_quality')}).",
                    )
                )
                continue
            if sid not in filtered:
                filtered.append(sid)

        # Compatibility & dependency resolution (seed + research compatibility matrices)
        compat_checked, compat_warnings = self.kb.check_compatibility(filtered)
        ordered_ids = self.kb.resolve_dependencies(compat_checked)

        overrides = recipe.get("parameter_overrides", {})
        selected: list[SelectedSkillDecision] = []
        for idx, sid in enumerate(ordered_ids, start=1):
            sk = self.kb.get_skill(sid)
            if not sk:
                continue
            params = dict(sk.get("parameters", {}))
            if sid in overrides and isinstance(overrides[sid], dict):
                params.update(overrides[sid])
            if sid == "exposure_correction" and mr.min_brightness < 0.30:
                params["recommended_lift"] = round(min(0.16, 0.40 - mr.min_brightness), 3)
            selected.append(
                SelectedSkillDecision(
                    skill_id=sid,
                    name=sk["name"],
                    category=sk["category"],
                    order=idx,
                    parameters=params,
                    reason=f"Matched recipe '{recipe['id']}' ({recipe.get('source', 'sample_seed')}) and passed preconditions.",
                    source=sk.get("source", "sample_seed"),
                    confidence=0.88 if sk.get("source") == "gemini_deep_research" else 0.85,
                )
            )

        # Bridge all 87 taught skills + honor Telegram rating blocks/scores & taste lessons
        taught_notes = ""
        fb_full = _load_full_feedback_profile(self.db_path)
        if fb_full["taste_lessons"]:
            applied_rules.append(f"taste_lessons_applied:{len(fb_full['taste_lessons'])}")
        if ui.enable_taught_skills:
            quarantined_skills, skill_scores = fb_full["quarantined_skills"], fb_full["skill_scores"]
            # Prevent double color grading during auto-selection when recipe already grades footage
            effective_quarantine = set(quarantined_skills)
            if not ui.requested_skills and ({"color_managed_film_grade", "cinematic_color_grade"} & set(ordered_ids)):
                effective_quarantine.update({"colour-grading-glow-curves", "davinci-node-tree-colour-pipeline"})
            query_text = f"{ui.prompt} {ui.mood_hint} {cd.editing_style} {payload.creative_brief.subject}"
            taught_selected, taught_excluded = self.kb.retrieve_taught_skills(
                query_text=query_text,
                editing_style=cd.editing_style,
                media_profile=mr.media_profile,
                requested_slugs=ui.requested_skills,
                quarantined_skills=effective_quarantine,
                skill_scores=skill_scores,
                allow_cutout=(mr.avg_visual_quality >= 42.0),
                max_auto_hero=1,
                max_auto_polish=1,
            )
            for slug, ex_reason in taught_excluded:
                excluded.append(ExcludedSkillDecision(skill_id=slug, reason=ex_reason))

            existing_ids = {s.skill_id for s in selected}
            next_order = len(selected) + 1
            for tsk in taught_selected:
                tid = tsk["id"]
                if tid in existing_ids:
                    continue
                is_req = tid in {s.strip() for s in ui.requested_skills}
                selected.append(
                    SelectedSkillDecision(
                        skill_id=tid,
                        name=tsk["name"],
                        category=tsk["category"],
                        order=next_order,
                        parameters=dict(tsk.get("parameters") or {}),
                        reason=(
                            f"Explicitly requested taught skill '{tid}'."
                            if is_req
                            else f"Auto-matched taught skill (slot={tsk.get('slot', 'specialized')}, style={cd.editing_style})."
                        ),
                        source="local_skill_bridge",
                        confidence=0.92 if is_req else 0.78,
                    )
                )
                existing_ids.add(tid)
                next_order += 1
            if taught_selected:
                taught_notes = f", taught_skills={len(taught_selected)}"

        return EditingRecipePlan(
            recipe_id=recipe["id"],
            recipe_name=recipe["name"],
            kb_version=self.kb.version,
            executable=bool(recipe.get("executable", True)),
            source=recipe.get("source", "sample_seed"),
            inspiration_catalogue_recipe_id=inspiration_id,
            candidate_recipes_considered=ranked["ranked_executable"],
            selected_skills=selected,
            excluded_skills=excluded,
            fallback_substitutions=fallbacks,
            blocked_unresolved_skills=blocked_unresolved,
            decision_matrix_matches=dm_matches,
            compatibility_warnings=compat_warnings,
            applied_rules=applied_rules,
            rationale=(
                f"Selected executable recipe '{recipe['id']}' ({len(selected)} skills kept, {len(excluded)} excluded, "
                f"{len(fallbacks)} fallback(s), {len(blocked_unresolved)} unresolved blocked{taught_notes})."
            ),
        )


def run_creative_intelligence_layer(
    media_report: MediaIntelligenceReport,
    user_instructions: UserInstructions,
    output_settings: OutputSettings,
    *,
    kb: KnowledgeBase | None = None,
    provider: ModelProvider | None = None,
    db_path: Path | None = None,
) -> tuple[CreativeStrategy, list[Any]]:
    active_kb = kb or KnowledgeBase()
    runs: list[Any] = []
    story_agent = StoryContextAnalyst(provider=provider)
    brief, r1 = story_agent.run(
        StoryInput(media_report=media_report, user_instructions=user_instructions, output_settings=output_settings),
        stage="CREATIVE_ANALYSIS",
    )
    runs.append(r1)

    director_agent = CreativeDirectorAgent(provider=provider, kb=active_kb, db_path=db_path)
    direction, r2 = director_agent.run(
        DirectorInput(
            media_report=media_report,
            creative_brief=brief,
            user_instructions=user_instructions,
            output_settings=output_settings,
        ),
        stage="CREATIVE_ANALYSIS",
    )
    runs.append(r2)

    strategist = RecipeSkillStrategist(kb=active_kb, provider=provider, db_path=db_path)
    recipe_plan, r3 = strategist.run(
        StrategistInput(
            media_report=media_report,
            creative_brief=brief,
            creative_direction=direction,
            user_instructions=user_instructions,
        ),
        stage="EDITING_STRATEGY",
    )
    runs.append(r3)

    return CreativeStrategy(brief=brief, direction=direction, recipe_plan=recipe_plan), runs

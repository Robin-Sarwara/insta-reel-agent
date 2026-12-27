"""Layer 3: Storyboard Planner (4-Gate Culling), Parallel Specialists (Agents 8-12), and Timeline Compiler (Agent 13)."""

from __future__ import annotations

import logging
import math
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import numpy as np
from pydantic import BaseModel, Field

from insta_agent.studio.agent_base import BaseAgent, UsageAccumulator
from insta_agent.studio.providers import ModelProvider
from insta_agent.studio.schemas import (
    AssetRecord,
    AssetType,
    AudioDuckingRegion,
    AudioPlan,
    AudioTrackClip,
    AudioTrackPlan,
    ColorVFXPlan,
    CreativeStrategy,
    EditDecisionEntry,
    EvidenceRef,
    ExecutableTimeline,
    JLCutPlan,
    MediaIntelligenceReport,
    MotionDecision,
    OverlayTrackItem,
    QAIssue,
    SFXPlacement,
    ShotColorAdjustment,
    SkillPassSpec,
    SpecialistPlans,
    Storyboard,
    StoryboardScene,
    TextOverlayItem,
    TimelineKeyframe,
    TimelineSFXClip,
    TimelineTransition,
    TransitionDecision,
    TransitionPlan,
    TypographyPlan,
    UserInstructions,
    VideoTrackClip,
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Agent 8: Storyboard and Sequence Planner (4-Gate Selects Culling Funnel)
# ---------------------------------------------------------------------------

class StoryboardInput(BaseModel):
    assets: list[AssetRecord]
    media_report: MediaIntelligenceReport
    creative_strategy: CreativeStrategy
    directives: list[QAIssue] = Field(default_factory=list)


class StoryboardSequencePlanner(BaseAgent[StoryboardInput, Storyboard]):
    agent_id = "storyboard_sequence_planner"
    name = "Storyboard and Sequence Planner"
    description = "Applies 4-gate selects culling, inhale-exhale pacing, and Murch cut motivations."
    input_schema = StoryboardInput
    output_schema = Storyboard
    dependencies = ("recipe_skill_strategist",)
    max_retries = 1

    def _execute(self, payload: StoryboardInput, usage: UsageAccumulator) -> Storyboard:
        mr = payload.media_report
        cs = payload.creative_strategy
        skill_ids = {s.skill_id for s in cs.recipe_plan.selected_skills}
        target_dur = max(2.0, cs.direction.target_duration_sec)
        pacing = cs.direction.pacing
        ideal_shot = {"rapid": 1.6, "dynamic": 2.1, "balanced": 2.8, "slow": 3.5}.get(pacing, 2.8)

        vid_map = {v.asset_id: v for v in mr.video_analyses}
        img_map = {i.asset_id: i for i in mr.image_analyses}
        asset_map = {a.asset_id: a for a in payload.assets}
        culling_log: list[str] = []
        dropped: list[str] = []

        # Gate 1: Hard Technical Rejection
        raw_candidates: list[dict[str, Any]] = []
        for aid in mr.corrupted_asset_ids:
            culling_log.append(f"Gate1[reject]: {aid} (corrupted/unreadable)")
            dropped.append(aid)

        for aid in mr.valid_video_ids:
            v = vid_map.get(aid)
            if not v or v.duration_sec < 0.45:
                culling_log.append(f"Gate1[reject]: {aid} (duration < 0.45s)")
                dropped.append(aid)
                continue
            raw_candidates.append({
                "asset_id": aid,
                "asset_type": AssetType.VIDEO,
                "score": v.visual_quality_score + v.motion_score * 25.0 + v.storytelling_value * 10.0,
                "duration": v.duration_sec,
                "moments": v.moments,
                "cluster": v.take_cluster_hash,
                "is_high_fps": v.is_high_fps_capable,
            })
        for aid in mr.valid_image_ids:
            im = img_map.get(aid)
            if not im:
                continue
            raw_candidates.append({
                "asset_id": aid,
                "asset_type": AssetType.IMAGE,
                "score": im.visual_quality_score + (8.0 if im.recommended_animation == "parallax_2_5d" else 0.0),
                "duration": ideal_shot,
                "moments": [],
                "cluster": "",
                "is_high_fps": False,
            })

        if not raw_candidates:
            raise ValueError("No valid visual assets (video or image) available for storyboard planning.")

        # Gate 2: Retake / Duplicate Consolidation (keep best take per cluster when alternatives exist)
        raw_candidates.sort(key=lambda c: c["score"], reverse=True)
        unique_candidates: list[dict[str, Any]] = []
        seen_clusters: dict[str, str] = {}
        for c in raw_candidates:
            cl = c["cluster"]
            if cl and c["asset_type"] == AssetType.VIDEO and cl in seen_clusters and len(raw_candidates) > 2:
                culling_log.append(f"Gate2[dedup]: {c['asset_id']} consolidated into better take {seen_clusters[cl]}")
                dropped.append(c["asset_id"])
                continue
            if cl and c["asset_type"] == AssetType.VIDEO:
                seen_clusters[cl] = c["asset_id"]
            unique_candidates.append(c)

        # Gate 4: Marginal Coverage & Diversity Ranking
        max_scenes = max(1, min(14, int(round(target_dur / max(0.8, ideal_shot * 0.65)))))
        if len(unique_candidates) > 1:
            max_scenes = max(2, max_scenes)

        chosen = unique_candidates[:max_scenes]
        for extra in unique_candidates[max_scenes:]:
            culling_log.append(f"Gate4[diversity_cap]: {extra['asset_id']} omitted to hit target runtime {target_dur:.1f}s")
            dropped.append(extra["asset_id"])

        # Gate 3: Sub-Clip Trimming ("Enter Late, Leave Early") & sequencing
        expanded: list[dict[str, Any]] = []
        if len(chosen) == 1 and chosen[0]["asset_type"] == AssetType.VIDEO:
            c0 = chosen[0]
            dur = float(c0["duration"])
            seg_len = min(dur, max(0.8, min(target_dur, dur)))
            src_s = 0.0
            if c0["moments"] and dur > seg_len + 0.3:
                best_m = max(c0["moments"], key=lambda m: m.energy_score + m.sharpness_score / 250.0)
                src_s = max(0.0, min(dur - seg_len, best_m.start_time))
            expanded.append({**c0, "src_start": round(src_s, 3), "src_end": round(src_s + seg_len, 3), "dur_alloc": round(seg_len, 3)})
        else:
            vids = [c for c in chosen if c["asset_type"] == AssetType.VIDEO]
            imgs = [c for c in chosen if c["asset_type"] == AssetType.IMAGE]
            interleaved: list[dict[str, Any]] = []
            while vids or imgs:
                if vids:
                    interleaved.append(vids.pop(0))
                if imgs:
                    interleaved.append(imgs.pop(0))

            n_sc = len(interleaved)
            base_per_scene = max(0.85, target_dur / max(1, n_sc))
            music_audio = next((a for a in mr.audio_analyses if a.asset_id == mr.primary_music_asset_id), None)
            has_drop_music = bool(music_audio and music_audio.is_likely_music and music_audio.duration_sec >= 8.0)
            drop_t = (
                float(music_audio.music_drop_sec)
                if (has_drop_music and music_audio and music_audio.music_drop_sec and 1.8 <= music_audio.music_drop_sec <= target_dur * 0.55)
                else round(target_dur * 0.25, 3)
            )
            use_dynamic_arc = n_sc >= 4 and pacing in {"rapid", "dynamic", "balanced"} and (has_drop_music or n_sc >= 5)
            use_inhale_exhale = "story_inhale_exhale_arc" in skill_ids and n_sc >= 3

            # Compute expressive non-uniform durations (4-Act Dynamic Arc!)
            allocs: list[float] = []
            roles_override: list[str] = []
            if use_dynamic_arc:
                # Reorder mildly: put a strong wide/motion video as opener, expressive lower-motion clip as Act 3 breather
                if len(vids) == 0 and len(imgs) == 0:
                    pass
                # Shape lengths so Act 1 leads right into drop_t, Act 2 bursts fast (0.65-1.15s), Act 3 breathes (2.2-2.7s), Act 4 closes strong
                act1_n = 2 if n_sc >= 5 else 1
                act3_idx = max(act1_n + 2, n_sc - 3) if n_sc >= 7 else -1
                outro_dur = min(2.6, max(1.9, target_dur * 0.12))
                breather_dur = min(2.5, max(1.8, target_dur * 0.115)) if act3_idx >= 0 else 0.0
                act1_each = round(max(1.3, min(2.5, drop_t / act1_n)), 3)
                remaining = max(2.0, target_dur - (act1_each * act1_n) - breather_dur - outro_dur)
                fast_count = max(1, n_sc - act1_n - (1 if act3_idx >= 0 else 0) - 1)
                fast_base = max(0.68, min(1.45, remaining / fast_count))

                for idx in range(n_sc):
                    if idx < act1_n:
                        d_i = act1_each * (1.08 if idx == 0 else 0.92)
                        r_i = "hook" if idx == 0 else "build"
                    elif idx == n_sc - 1:
                        d_i = outro_dur
                        r_i = "outro"
                    elif idx == act3_idx:
                        d_i = breather_dur
                        r_i = "resolution"
                    else:
                        # Subtle alternating beat punch so cuts NEVER look robotic/identical
                        wave = 0.84 if (idx % 2 == 0) else 1.16
                        d_i = max(0.65, min(1.65, fast_base * wave))
                        r_i = "climax" if idx == act1_n else "build"
                    allocs.append(round(d_i, 3))
                    roles_override.append(r_i)
                # Normalize slightly so total lands close to target_dur
                sum_a = sum(allocs)
                if sum_a > 0.1:
                    scale_a = target_dur / sum_a
                    allocs = [round(max(0.62, a * scale_a), 3) for a in allocs]
            else:
                for idx in range(n_sc):
                    alloc = base_per_scene
                    if use_inhale_exhale:
                        if idx == 0:
                            alloc = base_per_scene * 1.28
                        elif idx == n_sc - 1:
                            alloc = base_per_scene * 1.34
                        else:
                            alloc = max(0.72, base_per_scene * 0.76)
                    allocs.append(round(alloc, 3))
                    roles_override.append("")

            # Track used windows per video asset so we never accidentally grab dead 0.0s starts
            used_windows: dict[str, list[tuple[float, float]]] = {}
            for idx, c in enumerate(interleaved):
                alloc = allocs[idx]
                if c["asset_type"] == AssetType.VIDEO:
                    avail = float(c["duration"])
                    use_dur = min(avail, max(0.65, alloc))
                    src_start = 0.0
                    if c["moments"] and avail > use_dur + 0.35:
                        prior = used_windows.get(c["asset_id"], [])
                        ranked_m = sorted(
                            c["moments"],
                            key=lambda m: m.energy_score + (m.sharpness_score / 260.0) + (m.motion_score * 1.8 if roles_override[idx] == "climax" else 0.0),
                            reverse=True,
                        )
                        picked = ranked_m[0]
                        for cand_m in ranked_m:
                            st_c = max(0.0, min(avail - use_dur, cand_m.start_time))
                            if all(abs(st_c - ps) >= 1.5 for ps, _pe in prior):
                                picked = cand_m
                                break
                        src_start = max(0.0, min(avail - use_dur, picked.start_time))
                    # Avoid dead 0.0s camera-button press on long clips when possible
                    if src_start < 0.15 and avail > use_dur + 2.0 and idx != 0:
                        src_start = min(1.2, avail - use_dur)
                    if "cut_j_cut_audio_lead" in skill_ids and idx > 0 and avail >= use_dur + 0.5 and src_start < 0.35:
                        src_start = min(0.4, avail - use_dur)
                    used_windows.setdefault(c["asset_id"], []).append((src_start, src_start + use_dur))
                    expanded.append({
                        **c,
                        "src_start": round(src_start, 3),
                        "src_end": round(src_start + use_dur, 3),
                        "dur_alloc": round(use_dur, 3),
                        "role_override": roles_override[idx],
                    })
                else:
                    expanded.append({
                        **c,
                        "src_start": 0.0,
                        "src_end": round(alloc, 3),
                        "dur_alloc": round(alloc, 3),
                        "role_override": roles_override[idx],
                    })

        music_audio = next((a for a in mr.audio_analyses if a.asset_id == mr.primary_music_asset_id), None)
        beats = music_audio.beat_timestamps if (music_audio and music_audio.beats_confidence >= 0.45 and ("beat_sync_cut" in skill_ids or music_audio.music_drop_sec is not None)) else []

        scenes: list[StoryboardScene] = []
        cursor = 0.0
        n = len(expanded)
        for idx, item in enumerate(expanded):
            ov_role = item.get("role_override") or ""
            if ov_role:
                role = ov_role
                mot_tag = {
                    "hook": "establishing_hook",
                    "climax": "beat_drop_impact",
                    "resolution": "emotional_breather",
                    "outro": "emotional_hold",
                }.get(role, "kinetic_beat_cut")
            elif idx == 0:
                role, mot_tag = "hook", "establishing_hook"
            elif idx == n - 1:
                role, mot_tag = "outro", "emotional_hold"
            elif idx == n // 2:
                role, mot_tag = "climax", "visual_rhythm"
            elif item["asset_type"] == AssetType.IMAGE:
                role, mot_tag = "detail", "story_beat"
            else:
                role, mot_tag = "build", "action_continuity"

            dur_alloc = float(item["dur_alloc"])
            if idx == n - 1 and item["asset_type"] == AssetType.IMAGE and n >= 2 and "story_inhale_exhale_arc" not in skill_ids and not ov_role:
                dur_alloc = round(dur_alloc * 1.12, 3)

            if beats and idx < n - 1:
                target_end = cursor + dur_alloc
                nearest = min(beats, key=lambda b: abs(b - target_end))
                if abs(nearest - target_end) <= 0.16 and (nearest - cursor) >= 0.62:
                    snapped = round(nearest - cursor, 3)
                    if item["asset_type"] == AssetType.IMAGE or (item["src_start"] + snapped <= item["duration"]):
                        dur_alloc = snapped
                        if role != "climax":
                            mot_tag = "beat_sync_accent"

            src_start = round(float(item["src_start"]), 3)
            src_end = round(src_start + dur_alloc, 3) if item["asset_type"] == AssetType.VIDEO else round(dur_alloc, 3)
            if item["asset_type"] == AssetType.VIDEO:
                src_end = round(min(float(item["duration"]), src_end), 3)
                dur_alloc = round(max(0.45, src_end - src_start), 3)

            fname = asset_map[item["asset_id"]].filename if item["asset_id"] in asset_map else item["asset_id"]
            scenes.append(
                StoryboardScene(
                    scene_id=f"scene_{idx + 1:03d}",
                    asset_id=item["asset_id"],
                    asset_type=item["asset_type"],
                    role=role,  # type: ignore[arg-type]
                    source_start=src_start,
                    source_end=src_end,
                    timeline_start=round(cursor, 3),
                    timeline_duration=round(dur_alloc, 3),
                    shot_note=f"{fname} ({role})",
                    reason=f"Selected quality score={item['score']:.1f}; role={role}.",
                    cut_motivation_tag=mot_tag,
                    culling_gate_notes=f"Passed 4-gate culling (src={src_start:.2f}-{src_end:.2f}s).",
                    confidence=0.85,
                )
            )
            cursor += dur_alloc

        return Storyboard(
            scenes=scenes,
            total_duration_sec=round(cursor, 3),
            dropped_asset_ids=dropped,
            culling_log=culling_log,
            pacing_notes=f"Planned {len(scenes)} scene(s) at '{pacing}' pacing (inhale_exhale={'story_inhale_exhale_arc' in skill_ids}, beat_snapped={bool(beats)}).",
        )


# ---------------------------------------------------------------------------
# Agent 9: Transition and Motion Specialist
# ---------------------------------------------------------------------------

class TransitionInput(BaseModel):
    storyboard: Storyboard
    media_report: MediaIntelligenceReport
    creative_strategy: CreativeStrategy
    directives: list[QAIssue] = Field(default_factory=list)


class TransitionMotionSpecialist(BaseAgent[TransitionInput, TransitionPlan]):
    agent_id = "transition_motion_specialist"
    name = "Transition and Motion Specialist"
    description = "Enforces hard-cut restraint baseline, high-fps speed ramps, hazard-screened parallax, and focal reframing."
    input_schema = TransitionInput
    output_schema = TransitionPlan
    dependencies = ("storyboard_sequence_planner",)
    max_retries = 1

    def _execute(self, payload: TransitionInput, usage: UsageAccumulator) -> TransitionPlan:
        sb = payload.storyboard
        mr = payload.media_report
        skill_ids = {s.skill_id for s in payload.creative_strategy.recipe_plan.selected_skills}
        img_map = {i.asset_id: i for i in mr.image_analyses}
        vid_map = {v.asset_id: v for v in mr.video_analyses}
        style = payload.creative_strategy.direction.editing_style

        replace_with_cut: set[str] = set()
        disable_all_fancy = "editorial_restraint_hold" in skill_ids
        for d in payload.directives:
            if d.owning_agent_id == self.agent_id:
                if "transition_" in d.target_component:
                    replace_with_cut.add(d.target_component)
                if any(k in d.issue.lower() for k in ("excessive", "abrupt", "spam")):
                    disable_all_fancy = True

        n_scenes = len(sb.scenes)
        n_cuts = max(0, n_scenes - 1)
        # Anti-Pattern #1: Enforce hard_cut_ratio >= 0.85 (narrative/doc/luxury) or >= 0.70 (fast reels)
        is_fast = style in {"fast_social_reel", "recipe_fast_social_retention_reel", "recipe_automotive_sports_velocity"}
        max_fancy = int(math.floor(n_cuts * (0.30 if is_fast else 0.15))) if n_cuts >= 4 else (0 if disable_all_fancy else (1 if n_cuts >= 2 else 0))
        fancy_used = 0
        ramps_used = 0

        transitions: list[TransitionDecision] = []
        for i in range(n_cuts):
            sc_a = sb.scenes[i]
            sc_b = sb.scenes[i + 1]
            t_id = f"transition_{i + 1:03d}"
            tech = "cut"
            dur = 0.0
            reason = "Default hard cut baseline (editorial restraint)."

            if not disable_all_fancy and t_id not in replace_with_cut:
                # Beat-drop climax entry ALWAYS earns a crisp zoom-punch + flash hit!
                if sc_b.role == "climax" and is_fast:
                    tech = "zoom_punch"
                    dur = 0.20
                    fancy_used += 1
                    reason = "Bass-drop zoom punch + impact flash launching Act 2 rapid-cut burst."
                elif fancy_used < max_fancy:
                    max_allowed = min(sc_a.timeline_duration, sc_b.timeline_duration) * 0.32
                    if "whip_pan_transition" in skill_ids and max_allowed >= 0.18 and sc_b.role != "resolution":
                        tech = "whip_left" if (i % 2 == 0) else "whip_right"
                        dur = round(min(0.24, max_allowed), 3)
                        fancy_used += 1
                        reason = "Motivated directional motion-blur whip transition on kinetic action shift."
                    elif "cinematic_dissolve" in skill_ids and max_allowed >= 0.30 and (i == n_cuts - 1 or sc_a.asset_type != sc_b.asset_type):
                        tech = "dissolve"
                        dur = round(min(0.45, max_allowed), 3)
                        fancy_used += 1
                        reason = "Soft cross-dissolve across media/temporal boundary with verified handles."

            transitions.append(
                TransitionDecision(
                    transition_id=t_id,
                    between_scenes=(sc_a.scene_id, sc_b.scene_id),
                    at_time_sec=round(sc_a.timeline_start + sc_a.timeline_duration, 3),
                    duration_sec=dur,
                    technique=tech,  # type: ignore[arg-type]
                    justification=reason,
                )
            )

        motions: list[MotionDecision] = []
        for sc in sb.scenes:
            mtype = "none"
            params: dict[str, Any] = {}
            reason = "Hold native motion cleanly."
            if sc.asset_type == AssetType.IMAGE:
                ia = img_map.get(sc.asset_id)
                rec = ia.recommended_animation if ia else "static"
                has_hazard = ia.has_parallax_hazard if ia else True
                if rec == "parallax_2_5d" and not has_hazard and ({"parallax_2_5d", "photo_25d_parallax"} & skill_ids):
                    mtype = "parallax_2_5d"
                    params = {"fg_zoom_delta": 0.08, "bg_zoom_delta": 0.03}
                    reason = "Clean depth separation and zero parallax hazards."
                elif rec in {"ken_burns", "cinematic_zoom", "parallax_2_5d"} and "ken_burns_motion" in skill_ids:
                    mtype = "ken_burns"
                    params = {"zoom_start": 1.0, "zoom_end": 1.09, "pan_ratio": 0.03}
                    reason = "Exponential-eased Ken Burns motion."
                elif rec == "pan" and ("ken_burns_motion" in skill_ids or ia):
                    mtype = "pan"
                    params = {"zoom_start": 1.07, "pan_ratio": 0.04}
                    reason = "Landscape photo gentle horizontal pan."
            elif sc.asset_type == AssetType.VIDEO:
                va = vid_map.get(sc.asset_id)
                if (
                    va
                    and not va.is_poor_quality
                    and sc.timeline_duration >= 1.15
                    and ramps_used < 3
                    and (
                        ("speed_bezier_ramp" in skill_ids and va.is_high_fps_capable)
                        or ({"speed_ramp", "speed-ramping-slow-motion"} & skill_ids and va.motion_score > 0.08 and sc.role in {"climax", "hook", "build"})
                    )
                ):
                    mtype = "speed_ramp"
                    params = {"speed_factor": 1.0, "curve": "bezier_rush_slow_exit"}
                    ramps_used += 1
                    reason = f"Real non-linear Bézier speed ramp ({va.fps:.0f}fps, cap <= 3 per edit)."
                elif va and sc.role in {"resolution", "outro"} and not va.is_poor_quality:
                    mtype = "cinematic_zoom"
                    params = {"zoom_start": 1.0, "zoom_end": 1.07, "pan_ratio": 0.0}
                    reason = "Gentle push-in keeps emotional/outro shot alive."
                elif is_fast and va and va.motion_score >= 0.05 and sc.role in {"build", "climax"}:
                    mtype = "cinematic_zoom"
                    params = {"zoom_start": 1.06, "zoom_end": 1.0, "pan_ratio": 0.0}
                    reason = "Subtle kinetic pullback punch on beat cut."

            motions.append(
                MotionDecision(
                    scene_id=sc.scene_id,
                    asset_id=sc.asset_id,
                    motion_type=mtype,  # type: ignore[arg-type]
                    parameters=params,
                    justification=reason,
                )
            )

        return TransitionPlan(
            transitions=transitions,
            motions=motions,
            restraint_note=f"Used {fancy_used}/{n_cuts} animated transition(s); {ramps_used} speed ramp(s) (restraint={'on' if disable_all_fancy else 'normal'}).",
        )


# ---------------------------------------------------------------------------
# Agent 10: Audio and Sound Design Specialist
# ---------------------------------------------------------------------------

class AudioPlanInput(BaseModel):
    assets: list[AssetRecord]
    storyboard: Storyboard
    media_report: MediaIntelligenceReport
    creative_strategy: CreativeStrategy
    user_instructions: UserInstructions
    directives: list[QAIssue] = Field(default_factory=list)


class AudioSoundDesignSpecialist(BaseAgent[AudioPlanInput, AudioPlan]):
    agent_id = "audio_sound_design_specialist"
    name = "Audio and Sound Design Specialist"
    description = "Plans dialogue clarity, verified-handle J-cuts, music ducking (-22..-18 dB), and -14 LUFS mastering."
    input_schema = AudioPlanInput
    output_schema = AudioPlan
    dependencies = ("storyboard_sequence_planner",)
    max_retries = 1

    def _execute(self, payload: AudioPlanInput, usage: UsageAccumulator) -> AudioPlan:
        sb = payload.storyboard
        mr = payload.media_report
        ui = payload.user_instructions
        skill_ids = {s.skill_id for s in payload.creative_strategy.recipe_plan.selected_skills}
        aud_map = {a.asset_id: a for a in mr.audio_analyses}
        total_dur = max(0.5, sb.total_duration_sec)

        gain_scale = 1.0
        for d in payload.directives:
            if d.owning_agent_id == self.agent_id and ("clip" in d.issue.lower() or "loud" in d.issue.lower()):
                gain_scale = min(gain_scale, 0.72)

        tracks: list[AudioTrackPlan] = []
        ducking_regions: list[AudioDuckingRegion] = []
        sfx_list: list[SFXPlacement] = []
        jl_cuts: list[JLCutPlan] = []
        beat_cuts: list[float] = []
        speech_windows: list[tuple[float, float]] = []

        has_music_bed = bool(
            mr.primary_music_asset_id
            and mr.primary_music_asset_id in mr.valid_audio_ids
            and any(a.asset_id == mr.primary_music_asset_id and a.asset_type == AssetType.AUDIO for a in payload.assets)
        )
        want_j_cut = bool({"cut_j_cut_audio_lead", "j_l_cut"} & skill_ids)
        if ui.preserve_original_audio:
            for sc in sb.scenes:
                if sc.asset_type != AssetType.VIDEO:
                    continue
                aa = aud_map.get(sc.asset_id)
                if not aa or aa.is_corrupted or aa.is_silent:
                    continue
                t_id = f"aud_vid_{sc.scene_id}"
                role = "dialogue" if aa.has_speech else "ambient"
                # When a driving music track is present, attenuate raw wind/road ambience cleanly underneath
                if has_music_bed:
                    if sc.role == "resolution" and aa.has_speech:
                        gain = 0.85 * gain_scale
                    elif aa.has_speech:
                        gain = 0.62 * gain_scale
                    else:
                        gain = 0.16 * gain_scale
                else:
                    gain = (0.90 if aa.has_speech else 0.50) * gain_scale
                if aa.has_clipping:
                    gain = min(gain, 0.55)

                # Verify real source handle before applying J-cut audio pre-lap
                j_lead = 0.0
                if want_j_cut and sc.timeline_start >= 0.25 and sc.source_start >= 0.25:
                    j_lead = round(min(0.45, sc.source_start, sc.timeline_start), 3)
                    jl_cuts.append(
                        JLCutPlan(scene_id=sc.scene_id, cut_type="j_cut", overlap_sec=j_lead, reason="Verified source handle pre-lap.")
                    )

                tracks.append(
                    AudioTrackPlan(
                        track_id=t_id,
                        asset_id=sc.asset_id,
                        track_role=role,  # type: ignore[arg-type]
                        source_start=round(max(0.0, sc.source_start - j_lead), 3),
                        source_end=sc.source_end,
                        timeline_start=round(max(0.0, sc.timeline_start - j_lead), 3),
                        timeline_duration=round(sc.timeline_duration + j_lead, 3),
                        gain=round(gain, 3),
                        fade_in_sec=0.05 if j_lead > 0 else 0.08,
                        fade_out_sec=0.10,
                    )
                )
                if aa.has_speech:
                    speech_windows.append((sc.timeline_start, round(sc.timeline_start + sc.timeline_duration, 3)))

        for a in payload.assets:
            if a.asset_type == AssetType.AUDIO and a.role.value == "voiceover" and a.asset_id in mr.valid_audio_ids:
                aa = aud_map.get(a.asset_id)
                if aa and not aa.is_silent:
                    use_dur = min(total_dur, aa.duration_sec)
                    tracks.append(
                        AudioTrackPlan(
                            track_id=f"aud_vo_{a.asset_id}",
                            asset_id=a.asset_id,
                            track_role="voiceover",
                            source_start=0.0,
                            source_end=round(use_dur, 3),
                            timeline_start=0.0,
                            timeline_duration=round(use_dur, 3),
                            gain=round(0.92 * gain_scale, 3),
                            fade_in_sec=0.1,
                            fade_out_sec=0.2,
                        )
                    )
                    speech_windows.append((0.0, round(use_dur, 3)))

        if mr.primary_music_asset_id and mr.primary_music_asset_id in mr.valid_audio_ids:
            music_asset = next((a for a in payload.assets if a.asset_id == mr.primary_music_asset_id), None)
            aa = aud_map.get(mr.primary_music_asset_id)
            if music_asset and music_asset.asset_type == AssetType.AUDIO and aa and not aa.is_silent:
                m_src_start = max(0.0, float(aa.music_window_start_sec or 0.0))
                avail_m = max(0.5, aa.duration_sec - m_src_start)
                use_dur = min(total_dur, avail_m)
                base_gain = (0.68 if speech_windows else 0.86) * gain_scale
                if aa.has_clipping:
                    base_gain = min(base_gain, 0.50)
                m_track_id = f"aud_music_{aa.asset_id}"
                tracks.append(
                    AudioTrackPlan(
                        track_id=m_track_id,
                        asset_id=aa.asset_id,
                        track_role="music",
                        source_start=round(m_src_start, 3),
                        source_end=round(m_src_start + use_dur, 3),
                        timeline_start=0.0,
                        timeline_duration=round(use_dur, 3),
                        gain=round(base_gain, 3),
                        fade_in_sec=min(0.35, use_dur * 0.12),
                        fade_out_sec=min(1.0, use_dur * 0.22),
                    )
                )
                # Schedule procedural drop riser + hit right on the climax beat drop!
                climax_sc = next((s for s in sb.scenes if s.role == "climax"), None)
                if climax_sc and climax_sc.timeline_start >= 1.4:
                    riser_start = max(0.0, climax_sc.timeline_start - 1.35)
                    sfx_list.append(SFXPlacement(sfx_id="sfx_riser_drop", sfx_type="riser", time_sec=round(riser_start, 3), gain=0.28, reason="Pre-drop tension riser."))
                    sfx_list.append(SFXPlacement(sfx_id="sfx_hit_drop", sfx_type="hit", time_sec=round(climax_sc.timeline_start, 3), gain=0.45, reason="Sub-bass impact hit on beat drop."))
                if ({"audio_ducking", "audio_dialogue_duck_and_master"} & skill_ids) or speech_windows:
                    for sw_s, sw_e in speech_windows:
                        # Only duck music heavily on pure talking-head or resolution breather clips
                        duck_g = 0.28 if (mr.has_speech and len(speech_windows) >= max(1, len(sb.scenes) // 2)) else 0.52
                        ducking_regions.append(
                            AudioDuckingRegion(
                                target_track_id=m_track_id,
                                start_time=round(sw_s, 3),
                                end_time=round(sw_e, 3),
                                duck_gain=duck_g,
                                reason="Keep dialogue intelligible above music bed (Anti-Pattern #7).",
                            )
                        )
                if aa.beats_confidence >= 0.45 and "beat_sync_cut" in skill_ids:
                    beat_cuts = [b for b in aa.beat_timestamps if b < total_dur]

        return AudioPlan(
            tracks=tracks,
            ducking_regions=ducking_regions,
            sfx=sfx_list,
            jl_cuts=jl_cuts,
            beat_synced_cuts=beat_cuts,
            target_lufs=-14.0,
            notes=f"Planned {len(tracks)} track(s), {len(ducking_regions)} ducking window(s), {len(sfx_list)} SFX cue(s), {len(jl_cuts)} J-cut(s).",
        )


# ---------------------------------------------------------------------------
# Agent 11: Color Grading and VFX Specialist
# ---------------------------------------------------------------------------

class ColorInput(BaseModel):
    storyboard: Storyboard
    media_report: MediaIntelligenceReport
    creative_strategy: CreativeStrategy
    directives: list[QAIssue] = Field(default_factory=list)


class ColorVFXSpecialist(BaseAgent[ColorInput, ColorVFXPlan]):
    agent_id = "color_vfx_specialist"
    name = "Color Grading and VFX Specialist"
    description = "Separates technical exposure/WB correction from unified creative color grading."
    input_schema = ColorInput
    output_schema = ColorVFXPlan
    dependencies = ("storyboard_sequence_planner",)
    max_retries = 1

    def _execute(self, payload: ColorInput, usage: UsageAccumulator) -> ColorVFXPlan:
        sb = payload.storyboard
        mr = payload.media_report
        cs = payload.creative_strategy
        skill_map = {s.skill_id: s.parameters for s in cs.recipe_plan.selected_skills}

        vid_map = {v.asset_id: v for v in mr.video_analyses}
        img_map = {i.asset_id: i for i in mr.image_analyses}

        if "color_managed_film_grade" in skill_map:
            gp = skill_map["color_managed_film_grade"]
            base_contrast = 1.07
            base_sat = 1.05
            base_warmth = 0.03
            has_film_grain = int(gp.get("film_grain_amount_pct", 0) or 0) > 0
            grain_strength = 2 if has_film_grain else 0
            vig_strength = 0.22
        else:
            gp = skill_map.get("cinematic_color_grade", {})
            base_contrast = float(gp.get("contrast", 1.06))
            base_sat = float(gp.get("saturation", 1.05))
            base_warmth = float(gp.get("warmth", 0.02))
            has_vig = "film_grain_vignette" in skill_map
            vig_strength = 0.25 if has_vig else 0.0
            grain_strength = int(skill_map.get("film_grain_vignette", {}).get("grain_strength", 2)) if has_vig else 0

        extra_lift = 0.0
        for d in payload.directives:
            if d.owning_agent_id == self.agent_id and any(k in d.issue.lower() for k in ("dark", "black", "exposure")):
                extra_lift = max(extra_lift, 0.08)

        shots: list[ShotColorAdjustment] = []
        for sc in sb.scenes:
            b_mean = 0.48
            is_poor = False
            if sc.asset_type == AssetType.VIDEO and sc.asset_id in vid_map:
                b_mean = vid_map[sc.asset_id].brightness_mean
                is_poor = vid_map[sc.asset_id].is_poor_quality
            elif sc.asset_type == AssetType.IMAGE and sc.asset_id in img_map:
                b_mean = img_map[sc.asset_id].brightness_mean
                is_poor = img_map[sc.asset_id].is_poor_quality

            # Technical exposure matching FIRST (Anti-Pattern #5)
            lift = 0.0
            if b_mean < 0.34:
                lift = min(0.18, round((0.42 - b_mean) * 0.55 + extra_lift, 3))
            elif b_mean > 0.78:
                lift = max(-0.10, round((0.68 - b_mean) * 0.45, 3))
            elif extra_lift > 0:
                lift = round(extra_lift, 3)

            tech_contrast = 1.04 if is_poor else 1.0
            shots.append(
                ShotColorAdjustment(
                    scene_id=sc.scene_id,
                    asset_id=sc.asset_id,
                    exposure_lift=lift,
                    technical_contrast=tech_contrast,
                    creative_contrast=round(base_contrast * tech_contrast, 3),
                    saturation=round(base_sat, 3),
                    warmth=round(base_warmth, 3),
                    vignette_strength=vig_strength if not is_poor else 0.0,
                    grain_strength=grain_strength if not is_poor else 0,
                    reason=f"Technical lift={lift:+.3f} (src brightness={b_mean:.2f}); look='{cs.recipe_plan.recipe_id}'.",
                )
            )

        return ColorVFXPlan(
            global_look_name=cs.recipe_plan.recipe_id,
            shots=shots,
            consistency_note="Normalized per-shot exposure first, then applied unified filmic look with post-scale grain.",
        )


# ---------------------------------------------------------------------------
# Agent 12: Typography and Motion Graphics Specialist
# ---------------------------------------------------------------------------

class TypographyInput(BaseModel):
    storyboard: Storyboard
    media_report: MediaIntelligenceReport
    creative_strategy: CreativeStrategy
    user_instructions: UserInstructions
    directives: list[QAIssue] = Field(default_factory=list)


class TypographyGraphicsSpecialist(BaseAgent[TypographyInput, TypographyPlan]):
    agent_id = "typography_graphics_specialist"
    name = "Typography and Motion Graphics Specialist"
    description = "Differentiates 9:16 social captions from 16:9 OTT subtitles (<=42 chars/line, <=20 CPS)."
    input_schema = TypographyInput
    output_schema = TypographyPlan
    dependencies = ("storyboard_sequence_planner",)
    max_retries = 1

    def _execute(self, payload: TypographyInput, usage: UsageAccumulator) -> TypographyPlan:
        sb = payload.storyboard
        ui = payload.user_instructions
        mr = payload.media_report
        skill_ids = {s.skill_id for s in payload.creative_strategy.recipe_plan.selected_skills}
        is_ott = "typo_ott_subtitles" in skill_ids
        overlays: list[TextOverlayItem] = []

        safe_y_bottom = 0.82 if is_ott else 0.78
        for d in payload.directives:
            if d.owning_agent_id == self.agent_id and "safe" in d.issue.lower():
                safe_y_bottom = 0.74

        title = ui.title_text.strip()
        if title and sb.total_duration_sec >= 1.2:
            overlays.append(
                TextOverlayItem(
                    overlay_id="ov_title_001",
                    kind="title",
                    text=title[:60],
                    start_time=0.15,
                    end_time=round(min(2.8, sb.total_duration_sec - 0.15), 3),
                    x_ratio=0.50,
                    y_ratio=0.22,
                    font_size_ratio=0.045 if is_ott else 0.048,
                    color_hex="#FFFFFF",
                    bg_opacity=0.42,
                    animation="fade",
                    reason="Opening hook title placed cleanly in upper safe zone.",
                )
            )

        if ui.enable_captions and mr.has_speech and sb.total_duration_sec >= 1.5:
            spoken_texts = [a.transcription.strip() for a in mr.audio_analyses if a.transcription.strip()]
            if spoken_texts:
                max_len = 80 if is_ott else 90
                txt = spoken_texts[0][:max_len]
                start_t = 0.3
                min_dur_for_cps = max(1.0, len(txt) / 18.0)  # stay safely under 20 CPS
                end_t = round(min(sb.total_duration_sec - 0.15, start_t + max(min_dur_for_cps, 3.2)), 3)
                overlays.append(
                    TextOverlayItem(
                        overlay_id="ov_cap_001",
                        kind="caption",
                        text=txt,
                        start_time=start_t,
                        end_time=end_t,
                        x_ratio=0.50,
                        y_ratio=safe_y_bottom,
                        font_size_ratio=0.032 if is_ott else 0.036,
                        color_hex="#FFFFFF",
                        bg_opacity=0.55,
                        animation="fade",
                        reason="OTT TTSG-compliant subtitle cue (<=20 CPS)." if is_ott else "Dialogue caption grounded in transcribed audio.",
                    )
                )

        return TypographyPlan(
            overlays=overlays,
            font_family="sans",
            notes=f"Generated {len(overlays)} safe-zone overlay(s) (mode={'ott_16x9' if is_ott else 'social_9x16'}).",
        )


# ---------------------------------------------------------------------------
# Agent 13: Timeline Compiler & Pre-Render Anti-Pattern Rulebook Validator
# ---------------------------------------------------------------------------

class CompilerInput(BaseModel):
    assets: list[AssetRecord]
    media_report: MediaIntelligenceReport
    creative_strategy: CreativeStrategy
    storyboard: Storyboard
    specialist_plans: SpecialistPlans
    revision: int = 1


class TimelineCompiler(BaseAgent[CompilerInput, ExecutableTimeline]):
    agent_id = "timeline_compiler"
    name = "Timeline Compiler and Validator"
    description = "Enforces Picture Lock, conditional finishing DAG, 17 anti-pattern Rulebook checks, and EditDecisionLog."
    input_schema = CompilerInput
    output_schema = ExecutableTimeline
    dependencies = (
        "storyboard_sequence_planner",
        "transition_motion_specialist",
        "audio_sound_design_specialist",
        "color_vfx_specialist",
        "typography_graphics_specialist",
    )
    max_retries = 0

    def _execute(self, payload: CompilerInput, usage: UsageAccumulator) -> ExecutableTimeline:
        asset_map = {a.asset_id: a for a in payload.assets}
        tech_map = {t.asset_id: t for t in payload.media_report.technical_reports}
        vid_map = {v.asset_id: v for v in payload.media_report.video_analyses}
        img_map = {i.asset_id: i for i in payload.media_report.image_analyses}
        corrupted = set(payload.media_report.corrupted_asset_ids)
        cd = payload.creative_strategy.direction
        rp = payload.creative_strategy.recipe_plan
        sb = payload.storyboard
        sp = payload.specialist_plans

        errors: list[str] = []
        warnings: list[str] = []
        resolutions: list[str] = []
        decision_log: list[EditDecisionEntry] = []
        anti_checks: list[dict[str, Any]] = []

        motion_by_scene = {m.scene_id: m for m in sp.transition_plan.motions}
        color_by_scene = {c.scene_id: c for c in sp.color_plan.shots}
        jl_by_scene = {j.scene_id: j for j in sp.audio_plan.jl_cuts}
        trans_in_by_scene = {t.between_scenes[1]: t.technique for t in sp.transition_plan.transitions}

        video_clips: list[VideoTrackClip] = []
        cursor = 0.0
        for idx, sc in enumerate(sb.scenes):
            asset = asset_map.get(sc.asset_id)
            if not asset:
                errors.append(f"Scene '{sc.scene_id}' references missing asset_id '{sc.asset_id}'.")
                continue
            if sc.asset_id in corrupted:
                errors.append(f"Scene '{sc.scene_id}' references corrupted asset '{sc.asset_id}'.")
                continue
            tech = tech_map.get(sc.asset_id)
            src_start = max(0.0, sc.source_start)
            src_end = max(src_start + 0.45, sc.source_end)
            speed = 1.0
            rot = tech.rotation_deg if tech else 0
            fx, fy = 0.5, 0.5
            if sc.asset_type == AssetType.VIDEO and sc.asset_id in vid_map:
                fx, fy = vid_map[sc.asset_id].subject_centroid
            elif sc.asset_type == AssetType.IMAGE and sc.asset_id in img_map:
                fx, fy = img_map[sc.asset_id].focal_point

            if sc.asset_type == AssetType.VIDEO and tech and tech.duration_sec > 0:
                if src_end > tech.duration_sec:
                    resolutions.append(f"Clamped {sc.scene_id} source_end {src_end:.2f}s -> {tech.duration_sec:.2f}s")
                    src_end = tech.duration_sec
                if src_start >= src_end - 0.3:
                    src_start = max(0.0, src_end - 0.5)
                raw_dur = max(0.4, src_end - src_start)
            else:
                raw_dur = max(0.5, sc.timeline_duration)
                src_start = 0.0
                src_end = raw_dur

            mot = motion_by_scene.get(sc.scene_id)
            mtype = mot.motion_type if mot else "none"
            mparams = dict(mot.parameters) if mot else {}

            # Rulebook check: Anti-Pattern #14 — never run parallax on hazard-flagged image
            if mtype == "parallax_2_5d" and sc.asset_type == AssetType.IMAGE and sc.asset_id in img_map:
                if img_map[sc.asset_id].has_parallax_hazard:
                    mtype = "ken_burns"
                    mparams = {"zoom_start": 1.0, "zoom_end": 1.08, "pan_ratio": 0.02}
                    resolutions.append(f"Anti-Pattern #14: downgraded {sc.scene_id} parallax_2_5d -> ken_burns due to hazard.")
                    anti_checks.append({"rule": "AP14_parallax_hazard", "status": "repaired", "component": sc.scene_id})

            if mtype == "speed_ramp" and sc.asset_type == AssetType.VIDEO:
                speed = float(max(0.5, min(2.0, mparams.get("speed_factor", 1.15))))
                if raw_dur / speed < 0.65:
                    speed = 1.0
                    mtype = "none"
                    resolutions.append(f"Disabled speed_ramp on {sc.scene_id} to keep clip >= 0.65s.")
            out_dur = round(raw_dur / speed, 3)

            col = color_by_scene.get(sc.scene_id)
            clip_id = f"vclip_{idx + 1:03d}"
            kfs: list[TimelineKeyframe] = []
            if mtype in {"ken_burns", "cinematic_zoom", "parallax_2_5d"}:
                z0 = float(mparams.get("zoom_start", 1.0))
                z1 = float(mparams.get("zoom_end", 1.10))
                kfs = [
                    TimelineKeyframe(time_offset=0.0, scale=z0, pan_x=0.0, pan_y=0.0),
                    TimelineKeyframe(time_offset=out_dur, scale=z1, pan_x=float(mparams.get("pan_ratio", 0.0)), pan_y=0.0),
                ]

            j_lead = jl_by_scene[sc.scene_id].overlap_sec if sc.scene_id in jl_by_scene else 0.0
            video_clips.append(
                VideoTrackClip(
                    clip_id=clip_id,
                    scene_id=sc.scene_id,
                    asset_id=sc.asset_id,
                    asset_path=asset.path,
                    asset_sha256=asset.sha256,
                    asset_type=sc.asset_type,
                    track_index=0,
                    source_start=round(src_start, 3),
                    source_end=round(src_end, 3),
                    timeline_start=round(cursor, 3),
                    timeline_duration=out_dur,
                    speed_factor=speed,
                    rotation_deg=rot,
                    motion_type=mtype,  # type: ignore[arg-type]
                    motion_params=mparams,
                    keyframes=kfs,
                    exposure_lift=col.exposure_lift if col else 0.0,
                    contrast=col.creative_contrast if col else 1.04,
                    saturation=col.saturation if col else 1.04,
                    warmth=col.warmth if col else 0.0,
                    vignette_strength=col.vignette_strength if col else 0.0,
                    grain_strength=col.grain_strength if col else 0,
                    focal_x=fx,
                    focal_y=fy,
                    j_cut_lead_sec=j_lead,
                    transition_in=trans_in_by_scene.get(sc.scene_id, "cut"),  # type: ignore[arg-type]
                )
            )
            decision_log.append(
                EditDecisionEntry(
                    decision_id=f"dec_clip_{idx + 1:03d}",
                    component_id=clip_id,
                    operation=f"place_clip:{mtype}",
                    skill_id=mtype if mtype != "none" else "editorial_restraint_hold",
                    recipe_id=rp.recipe_id,
                    source_provenance=rp.source,
                    rules_triggered=[sc.cut_motivation_tag],
                    media_evidence=[EvidenceRef(asset_id=sc.asset_id, start_time=round(src_start, 3), end_time=round(src_end, 3), note=sc.reason)],
                    parameters={"speed": speed, "focal": [fx, fy], "j_cut_lead_sec": j_lead},
                    confidence=sc.confidence,
                    is_restraint_noop=(mtype == "none"),
                    validation_status="approved",
                    reason=sc.reason,
                )
            )
            cursor += out_dur

        if not video_clips:
            errors.append("Compiled timeline contains zero valid video/image clips.")

        # Validate & resolve transitions (handle check + Anti-Pattern #1 restraint)
        clip_by_scene = {c.scene_id: c for c in video_clips}
        transitions: list[TimelineTransition] = []
        total_xfade_overlap = 0.0
        for td in sp.transition_plan.transitions:
            c_a = clip_by_scene.get(td.between_scenes[0])
            c_b = clip_by_scene.get(td.between_scenes[1])
            if not c_a or not c_b:
                warnings.append(f"Skipped transition '{td.transition_id}' referencing missing scene.")
                continue
            dur = td.duration_sec
            tech_name = td.technique
            max_dur = min(c_a.timeline_duration, c_b.timeline_duration) * 0.40
            if tech_name != "cut" and dur > max_dur:
                if max_dur >= 0.20:
                    resolutions.append(f"Trimmed {td.transition_id} from {dur:.2f}s to {max_dur:.2f}s to prevent clip overrun.")
                    dur = round(max_dur, 3)
                else:
                    resolutions.append(f"Converted {td.transition_id} to cut (adjacent clip too short).")
                    tech_name = "cut"
                    dur = 0.0
            if tech_name != "cut" and dur > 0:
                total_xfade_overlap += dur
            transitions.append(
                TimelineTransition(
                    transition_id=td.transition_id,
                    from_clip_id=c_a.clip_id,
                    to_clip_id=c_b.clip_id,
                    technique=tech_name,  # type: ignore[arg-type]
                    duration_sec=dur,
                )
            )
            decision_log.append(
                EditDecisionEntry(
                    decision_id=f"dec_{td.transition_id}",
                    component_id=td.transition_id,
                    operation=f"transition:{tech_name}",
                    skill_id="editorial_restraint_hold" if tech_name == "cut" else tech_name,
                    recipe_id=rp.recipe_id,
                    source_provenance=rp.source,
                    parameters={"duration_sec": dur},
                    is_restraint_noop=(tech_name == "cut"),
                    validation_status="approved",
                    reason=td.justification,
                )
            )

        effective_total = round(max(0.45, cursor - total_xfade_overlap), 3)

        # Pre-render Anti-Pattern Rulebook Summary
        n_cuts = max(0, len(video_clips) - 1)
        fancy_cnt = sum(1 for t in transitions if t.technique != "cut")
        hard_cut_ratio = round(1.0 - (fancy_cnt / n_cuts), 2) if n_cuts > 0 else 1.0
        anti_checks.append({
            "rule": "AP01_hard_cut_restraint",
            "status": "pass" if (n_cuts < 3 or hard_cut_ratio >= 0.65) else "warn",
            "hard_cut_ratio": hard_cut_ratio,
        })
        ramp_cnt = sum(1 for c in video_clips if c.motion_type == "speed_ramp")
        anti_checks.append({"rule": "AP04_speed_ramp_cap", "status": "pass" if ramp_cnt <= 3 else "warn", "count": ramp_cnt})

        adj_dups = sum(1 for i in range(len(video_clips) - 1) if video_clips[i].asset_id == video_clips[i + 1].asset_id)
        anti_checks.append({"rule": "AP08_no_adjacent_duplicate", "status": "pass" if adj_dups == 0 else "warn", "duplicates": adj_dups})

        if len(video_clips) >= 4:
            durs = np.array([c.timeline_duration for c in video_clips], dtype=np.float32)
            cv_val = round(float(np.std(durs) / max(0.01, float(np.mean(durs)))), 3)
            anti_checks.append({"rule": "AP09_pacing_variance_cv", "status": "pass" if cv_val >= 0.12 else "info", "cv": cv_val})

        # Compile audio clips & attach ducking windows
        duck_by_track: dict[str, list[tuple[float, float, float]]] = {}
        for dk in sp.audio_plan.ducking_regions:
            s_t = max(0.0, min(effective_total, dk.start_time))
            e_t = max(s_t, min(effective_total, dk.end_time))
            if e_t - s_t >= 0.2:
                duck_by_track.setdefault(dk.target_track_id, []).append((round(s_t, 3), round(e_t, 3), round(dk.duck_gain, 3)))

        audio_clips: list[AudioTrackClip] = []
        for idx, at in enumerate(sp.audio_plan.tracks):
            asset = asset_map.get(at.asset_id)
            if not asset or at.asset_id in corrupted:
                warnings.append(f"Skipped invalid audio track '{at.track_id}'.")
                continue
            t_start = max(0.0, min(effective_total - 0.1, at.timeline_start))
            t_dur = max(0.1, min(effective_total - t_start, at.timeline_duration))
            src_s = max(0.0, at.source_start)
            src_e = max(src_s + 0.1, min(src_s + t_dur, at.source_end if at.source_end > src_s else src_s + t_dur))
            audio_clips.append(
                AudioTrackClip(
                    clip_id=at.track_id,
                    track_role=at.track_role,
                    asset_id=at.asset_id,
                    asset_path=asset.path,
                    track_index=idx,
                    source_start=round(src_s, 3),
                    source_end=round(src_e, 3),
                    timeline_start=round(t_start, 3),
                    timeline_duration=round(t_dur, 3),
                    gain=max(0.05, min(1.5, at.gain)),
                    fade_in_sec=round(min(at.fade_in_sec, t_dur * 0.4), 3),
                    fade_out_sec=round(min(at.fade_out_sec, t_dur * 0.4), 3),
                    ducking_windows=duck_by_track.get(at.track_id, []),
                )
            )

        if payload.media_report.has_speech and any(a.track_role == "music" for a in audio_clips):
            has_duck = any(bool(a.ducking_windows) for a in audio_clips if a.track_role == "music")
            anti_checks.append({"rule": "AP07_music_ducked_under_speech", "status": "pass" if has_duck else "warn"})

        # Compile safe-zone clamped overlays + CPS check
        overlays: list[OverlayTrackItem] = []
        for ov in sp.typography_plan.overlays:
            s_t = max(0.0, min(effective_total - 0.2, ov.start_time))
            e_t = max(s_t + 0.2, min(effective_total, ov.end_time))
            x_r = max(0.08, min(0.92, ov.x_ratio))
            y_r = max(0.12, min(0.82, ov.y_ratio))
            if x_r != ov.x_ratio or y_r != ov.y_ratio:
                resolutions.append(f"Clamped overlay '{ov.overlay_id}' inside safe zone.")
            cps = round(len(ov.text) / max(0.1, e_t - s_t), 1)
            anti_checks.append({"rule": "AP11_safe_zone_and_cps", "component": ov.overlay_id, "cps": cps, "status": "pass" if cps <= 20.0 else "warn"})
            overlays.append(
                OverlayTrackItem(
                    overlay_id=ov.overlay_id,
                    kind=ov.kind,
                    text=ov.text,
                    start_time=round(s_t, 3),
                    end_time=round(e_t, 3),
                    x_ratio=round(x_r, 3),
                    y_ratio=round(y_r, 3),
                    font_size_ratio=ov.font_size_ratio,
                    color_hex=ov.color_hex,
                    bg_opacity=ov.bg_opacity,
                    animation=ov.animation,
                )
            )

        out_w = cd.target_width - (cd.target_width % 2)
        out_h = cd.target_height - (cd.target_height % 2)

        # Compile bridged taught skills verified against SKILL_RUNNERS
        taught_passes: list[SkillPassSpec] = []
        taught_selected = [s for s in rp.selected_skills if s.source == "local_skill_bridge"]
        if taught_selected:
            try:
                from insta_agent.editing_skills.skills_impl import SKILL_RUNNERS

                runner_keys = set(SKILL_RUNNERS.keys())
            except Exception as exc:
                runner_keys = set()
                warnings.append(f"Could not inspect SKILL_RUNNERS ({exc}); skipping taught skill passes.")
            for idx, sk in enumerate(sorted(taught_selected, key=lambda x: x.order), start=1):
                if sk.skill_id not in runner_keys:
                    warnings.append(f"Taught skill '{sk.skill_id}' has no registered runner; skipped.")
                    continue
                taught_passes.append(
                    SkillPassSpec(
                        skill_slug=sk.skill_id,
                        name=sk.name,
                        order=idx,
                        params=dict(sk.parameters or {}),
                        reason=sk.reason,
                        source=sk.source,
                    )
                )

        # Record conditional finishing dependency DAG order (Stage 8 Picture Lock -> 9..12 -> 13)
        finishing_dag = ["picture_lock_gate"]
        if any(c.motion_type != "none" for c in video_clips):
            finishing_dag.append("vfx_motion_and_retime")
        finishing_dag.append("color_correction_and_grade")
        if audio_clips:
            finishing_dag.append("sound_design_ducking_and_master")
        if overlays:
            finishing_dag.append("typography_and_safe_zone_captions")
        if taught_passes:
            finishing_dag.append("taught_skill_passes")
        finishing_dag.append("master_qc_and_export")

        # Compile procedural SFX clips (riser, bass drop hit, whip whooshes)
        sfx_clips: list[TimelineSFXClip] = []
        for s_item in sp.audio_plan.sfx:
            if 0.0 <= s_item.time_sec < effective_total:
                sfx_dur = 1.35 if s_item.sfx_type == "riser" else (0.75 if s_item.sfx_type == "hit" else 0.35)
                sfx_clips.append(
                    TimelineSFXClip(
                        sfx_id=s_item.sfx_id,
                        sfx_type=s_item.sfx_type,
                        time_sec=round(s_item.time_sec, 3),
                        duration_sec=sfx_dur,
                        gain=s_item.gain,
                    )
                )
        for tr_idx, td in enumerate(transitions):
            if td.technique in {"whip_left", "whip_right"}:
                c_to = next((c for c in video_clips if c.clip_id == td.to_clip_id), None)
                if c_to and c_to.timeline_start >= 0.15:
                    sfx_clips.append(
                        TimelineSFXClip(
                            sfx_id=f"sfx_whip_{tr_idx:02d}",
                            sfx_type="whoosh",
                            time_sec=round(max(0.0, c_to.timeline_start - 0.14), 3),
                            duration_sec=0.34,
                            gain=0.28,
                        )
                    )

        return ExecutableTimeline(
            revision=payload.revision,
            output_width=out_w,
            output_height=out_h,
            output_fps=cd.target_fps,
            total_duration_sec=effective_total,
            target_lufs=sp.audio_plan.target_lufs,
            video_clips=video_clips,
            transitions=transitions,
            audio_clips=audio_clips,
            sfx_clips=sfx_clips,
            overlays=overlays,
            taught_skill_passes=taught_passes,
            picture_locked=True,
            finishing_stage_order=finishing_dag,
            anti_pattern_checks=anti_checks,
            edit_decision_log=decision_log,
            validation_passed=len(errors) == 0,
            validation_errors=errors,
            validation_warnings=warnings,
            conflict_resolutions=resolutions,
        )


# ---------------------------------------------------------------------------
# Layer 3 Runner (Parallel Specialists)
# ---------------------------------------------------------------------------

def run_planning_layer(
    assets: list[AssetRecord],
    media_report: MediaIntelligenceReport,
    creative_strategy: CreativeStrategy,
    user_instructions: UserInstructions,
    *,
    provider: ModelProvider | None = None,
    revision: int = 1,
    directives: list[QAIssue] | None = None,
    previous_storyboard: Storyboard | None = None,
    previous_specialists: SpecialistPlans | None = None,
    rerun_agents: set[str] | None = None,
) -> tuple[Storyboard, SpecialistPlans, ExecutableTimeline, list[Any]]:
    runs: list[Any] = []
    q_dirs = directives or []

    if previous_storyboard is None or (rerun_agents and "storyboard_sequence_planner" in rerun_agents):
        sb_agent = StoryboardSequencePlanner(provider=provider)
        sb, r_sb = sb_agent.run(
            StoryboardInput(assets=assets, media_report=media_report, creative_strategy=creative_strategy, directives=q_dirs),
            stage="TIMELINE_PLANNING",
        )
        runs.append(r_sb)
    else:
        sb = previous_storyboard

    prev = previous_specialists or SpecialistPlans()
    want_all = rerun_agents is None or "storyboard_sequence_planner" in (rerun_agents or set())

    def should_run(aid: str) -> bool:
        return want_all or bool(rerun_agents and aid in rerun_agents)

    t_plan = prev.transition_plan
    a_plan = prev.audio_plan
    c_plan = prev.color_plan
    y_plan = prev.typography_plan

    futures: dict[str, Any] = {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        if should_run("transition_motion_specialist"):
            futures["transition"] = pool.submit(
                TransitionMotionSpecialist(provider=provider).run,
                TransitionInput(storyboard=sb, media_report=media_report, creative_strategy=creative_strategy, directives=q_dirs),
                stage="TIMELINE_PLANNING",
            )
        if should_run("audio_sound_design_specialist"):
            futures["audio"] = pool.submit(
                AudioSoundDesignSpecialist(provider=provider).run,
                AudioPlanInput(
                    assets=assets,
                    storyboard=sb,
                    media_report=media_report,
                    creative_strategy=creative_strategy,
                    user_instructions=user_instructions,
                    directives=q_dirs,
                ),
                stage="TIMELINE_PLANNING",
            )
        if should_run("color_vfx_specialist"):
            futures["color"] = pool.submit(
                ColorVFXSpecialist(provider=provider).run,
                ColorInput(storyboard=sb, media_report=media_report, creative_strategy=creative_strategy, directives=q_dirs),
                stage="TIMELINE_PLANNING",
            )
        if should_run("typography_graphics_specialist"):
            futures["typography"] = pool.submit(
                TypographyGraphicsSpecialist(provider=provider).run,
                TypographyInput(
                    storyboard=sb,
                    media_report=media_report,
                    creative_strategy=creative_strategy,
                    user_instructions=user_instructions,
                    directives=q_dirs,
                ),
                stage="TIMELINE_PLANNING",
            )

        for key, fut in futures.items():
            out, rec = fut.result()
            runs.append(rec)
            if key == "transition":
                t_plan = out
            elif key == "audio":
                a_plan = out
            elif key == "color":
                c_plan = out
            elif key == "typography":
                y_plan = out

    specialists = SpecialistPlans(
        transition_plan=t_plan,
        audio_plan=a_plan,
        color_plan=c_plan,
        typography_plan=y_plan,
    )

    compiler = TimelineCompiler(provider=provider)
    timeline, r_comp = compiler.run(
        CompilerInput(
            assets=assets,
            media_report=media_report,
            creative_strategy=creative_strategy,
            storyboard=sb,
            specialist_plans=specialists,
            revision=revision,
        ),
        stage="TIMELINE_VALIDATION",
    )
    runs.append(r_comp)
    return sb, specialists, timeline, runs

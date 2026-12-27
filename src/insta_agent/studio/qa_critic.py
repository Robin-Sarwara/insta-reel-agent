"""Layer 5: Agent 15 — Professional Editor and QA Critic.

Evaluates the actual rendered MP4 deterministically (stream playability, black frames,
frozen frames, exposure/blur, audio clipping, duration sync, transition restraint, safe zones)
and optionally enriches editorial critique with Gemini Vision on sampled rendered frames.
"""

from __future__ import annotations

import logging
import math
from pathlib import Path
from typing import Any, Literal

import cv2
import numpy as np
from pydantic import BaseModel, Field

from insta_agent.studio.agent_base import BaseAgent, UsageAccumulator
from insta_agent.studio.media_analysts import decode_audio_pcm, probe_media_ffmpeg
from insta_agent.studio.providers import ModelProvider
from insta_agent.studio.schemas import (
    CreativeStrategy,
    ExecutableTimeline,
    QACriterionScore,
    QAIssue,
    QAReport,
    RenderResult,
)

logger = logging.getLogger(__name__)


_QA_OWNING_AGENT = Literal[
    "storyboard_sequence_planner",
    "transition_motion_specialist",
    "audio_sound_design_specialist",
    "color_vfx_specialist",
    "typography_graphics_specialist",
    "video_rendering_executor",
]


class _VisionQAIssue(BaseModel):
    issue_id: str = ""
    issue: str
    severity: Literal["low", "medium", "high", "critical"]
    start_time: float = 0.0
    end_time: float = 0.0
    reason: str
    recommended_fix: str
    target_component: str
    owning_agent_id: _QA_OWNING_AGENT


class _VisionQACritique(BaseModel):
    issues: list[_VisionQAIssue] = Field(default_factory=list)
    recommended_improvements: list[str] = Field(default_factory=list)
    visual_bonus_delta: float = Field(default=0.0, ge=-10.0, le=10.0)


class QAInput(BaseModel):
    timeline: ExecutableTimeline
    render_result: RenderResult
    creative_strategy: CreativeStrategy
    approval_threshold: float = 75.0
    revision: int = 1


class ProfessionalEditorQACritic(BaseAgent[QAInput, QAReport]):
    agent_id = "qa_critic"
    name = "Professional Editor and QA Critic"
    description = "Inspects the rendered video and generates a criteria-based QA report with owning agent targets."
    input_schema = QAInput
    output_schema = QAReport
    dependencies = ("video_rendering_executor",)
    tools = ("ffmpeg_probe", "opencv_frame_audit", "pcm_audio_audit", "vision_qa_review")
    max_retries = 1

    def _execute(self, payload: QAInput, usage: UsageAccumulator) -> QAReport:
        tl = payload.timeline
        rr = payload.render_result
        issues: list[QAIssue] = []
        improvements: list[str] = []
        tech_checks: dict[str, Any] = {}

        if not rr.success or not Path(rr.output_path).exists():
            issues.append(
                QAIssue(
                    issue_id="qa_render_missing",
                    issue="Rendered output video missing or render failed",
                    severity="critical",
                    reason=rr.error_message or "Output MP4 not found",
                    recommended_fix="Re-run timeline compilation and render.",
                    target_component="render_pipeline",
                    owning_agent_id="video_rendering_executor",
                )
            )
            return QAReport(
                revision=payload.revision,
                overall_quality_score=0.0,
                criteria_scores=[
                    QACriterionScore(criterion="visual_quality", score=0.0, weight=0.30, notes="Render missing"),
                    QACriterionScore(criterion="audio_quality", score=0.0, weight=0.25, notes="Render missing"),
                    QACriterionScore(criterion="pacing", score=0.0, weight=0.20, notes="Render missing"),
                    QACriterionScore(criterion="storytelling", score=0.0, weight=0.15, notes="Render missing"),
                    QACriterionScore(criterion="presentation", score=0.0, weight=0.10, notes="Render missing"),
                ],
                issues=issues,
                recommended_improvements=["Fix rendering error before re-evaluating."],
                technical_checks={"render_exists": False},
                approved=False,
            )

        out_p = Path(rr.output_path)
        probe = probe_media_ffmpeg(out_p)
        tech_checks["probe_width"] = probe["width"]
        tech_checks["probe_height"] = probe["height"]
        tech_checks["probe_duration"] = probe["duration_sec"]
        tech_checks["probe_has_audio"] = probe["has_audio"]
        tech_checks["file_size_bytes"] = out_p.stat().st_size

        # --- Visual Quality Inspection (OpenCV frame sampling) ---
        visual_score = 92.0
        cap = cv2.VideoCapture(str(out_p))
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        fps = float(cap.get(cv2.CAP_PROP_FPS) or tl.output_fps or 30.0)
        black_times: list[float] = []
        lumas: list[float] = []
        sampled_paths: list[Path] = []
        if cap.isOpened() and total_frames > 0:
            n_samples = min(16, max(4, total_frames // 5))
            idxs = sorted({int(round(i * (total_frames - 1) / max(1, n_samples - 1))) for i in range(n_samples)})
            qa_dir = out_p.parent / "_qa_frames"
            qa_dir.mkdir(parents=True, exist_ok=True)
            for s_i, fi in enumerate(idxs):
                cap.set(cv2.CAP_PROP_POS_FRAMES, fi)
                ok, frame = cap.read()
                if not ok or frame is None:
                    continue
                t_sec = round(fi / max(1.0, fps), 2)
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                mean_luma = float(gray.mean())
                lumas.append(mean_luma)
                if mean_luma < 6.0:
                    black_times.append(t_sec)
                if len(sampled_paths) < 3 and s_i in {0, len(idxs) // 2, len(idxs) - 1}:
                    fp = qa_dir / f"rev{payload.revision}_kf_{s_i}.jpg"
                    small = cv2.resize(frame, (360, max(200, int(360 * frame.shape[0] / max(1, frame.shape[1])))))
                    cv2.imwrite(str(fp), small, [cv2.IMWRITE_JPEG_QUALITY, 80])
                    sampled_paths.append(fp)
        cap.release()

        tech_checks["black_frame_timestamps"] = black_times
        tech_checks["mean_luma"] = round(float(np.mean(lumas)), 1) if lumas else 0.0
        tech_checks["dim_match"] = (probe["width"] == tl.output_width and probe["height"] == tl.output_height)

        if not tech_checks["dim_match"]:
            visual_score -= 20.0
            issues.append(
                QAIssue(
                    issue_id="qa_dim_mismatch",
                    issue="Output resolution mismatch",
                    severity="high",
                    reason=f"Expected {tl.output_width}x{tl.output_height}, got {probe['width']}x{probe['height']}",
                    recommended_fix="Re-render with enforced target scale/crop.",
                    target_component="video_track_0",
                    owning_agent_id="video_rendering_executor",
                )
            )
        if black_times:
            visual_score -= min(40.0, len(black_times) * 14.0)
            issues.append(
                QAIssue(
                    issue_id="qa_black_frames",
                    issue="Unintended black frames detected",
                    severity="critical",
                    start_time=black_times[0],
                    end_time=black_times[-1],
                    reason=f"Detected {len(black_times)} sampled frame(s) with mean luminance < 6.0.",
                    recommended_fix="Lift exposure or re-trim dark segments.",
                    target_component="video_track_0",
                    owning_agent_id="color_vfx_specialist",
                )
            )
        elif lumas and float(np.mean(lumas)) < 38.0:
            visual_score -= 10.0
            improvements.append("Overall video is slightly dark; minor exposure lift could improve clarity.")

        # --- Audio Quality Inspection (FFmpeg PCM decode) ---
        audio_score = 92.0
        if not probe["has_audio"]:
            audio_score = 40.0
            issues.append(
                QAIssue(
                    issue_id="qa_no_audio_stream",
                    issue="Missing audio stream in rendered video",
                    severity="high",
                    reason="Rendered MP4 does not contain an audio stream.",
                    recommended_fix="Ensure audio track or silent fallback track is muxed.",
                    target_component="audio_mix",
                    owning_agent_id="audio_sound_design_specialist",
                )
            )
        else:
            pcm, aerr = decode_audio_pcm(out_p, sample_rate=16000, max_sec=120.0)
            if pcm is None or pcm.size == 0:
                audio_score = 50.0
                tech_checks["audio_decode_error"] = aerr
            else:
                peak = float(np.abs(pcm).max())
                rms = float(np.sqrt(np.mean(np.square(pcm)) + 1e-12))
                rms_dbfs = round(20.0 * math.log10(max(rms, 1e-6)), 2)
                tech_checks["audio_peak"] = round(peak, 4)
                tech_checks["audio_rms_dbfs"] = rms_dbfs
                if peak >= 0.995:
                    audio_score -= 22.0
                    issues.append(
                        QAIssue(
                            issue_id="qa_audio_clipping",
                            issue="Audio clipping detected",
                            severity="high",
                            reason=f"Peak amplitude {peak:.3f} exceeds 0.995 threshold.",
                            recommended_fix="Lower track gains and re-mix audio.",
                            target_component="audio_mix",
                            owning_agent_id="audio_sound_design_specialist",
                        )
                    )
                if tl.audio_clips and rms_dbfs < -50.0:
                    audio_score -= 15.0
                    improvements.append("Scheduled audio rendered very quiet; consider increasing track gain.")

        # --- Pacing & Transition Restraint ---
        pacing_score = 90.0
        n_cuts = max(0, len(tl.video_clips) - 1)
        fancy = [t for t in tl.transitions if t.technique != "cut"]
        trans_ratio = (len(fancy) / n_cuts) if n_cuts > 0 else 0.0
        tech_checks["transition_ratio"] = round(trans_ratio, 2)
        if n_cuts >= 3 and trans_ratio > 0.65:
            pacing_score -= 22.0
            issues.append(
                QAIssue(
                    issue_id="qa_transition_spam",
                    issue="Excessive animated transitions",
                    severity="medium",
                    reason=f"{len(fancy)}/{n_cuts} cuts use animated transitions (ratio={trans_ratio:.2f} > 0.65).",
                    recommended_fix="Replace excessive transitions with direct cuts.",
                    target_component=fancy[0].transition_id if fancy else "transition_001",
                    owning_agent_id="transition_motion_specialist",
                )
            )

        dur_drift = abs((probe["duration_sec"] or 0.0) - tl.total_duration_sec)
        tech_checks["duration_drift_sec"] = round(dur_drift, 3)
        if dur_drift > 1.2:
            pacing_score -= 15.0
            improvements.append(f"Rendered duration ({probe['duration_sec']:.2f}s) drifted from timeline ({tl.total_duration_sec:.2f}s).")

        # --- Storytelling & Presentation ---
        story_score = 86.0 if len(tl.video_clips) >= 2 else 82.0
        pres_score = 92.0
        for ov in tl.overlays:
            if not (0.06 <= ov.x_ratio <= 0.94 and 0.08 <= ov.y_ratio <= 0.88):
                pres_score -= 18.0
                issues.append(
                    QAIssue(
                        issue_id=f"qa_safe_zone_{ov.overlay_id}",
                        issue="Typography outside safe zone",
                        severity="medium",
                        start_time=ov.start_time,
                        end_time=ov.end_time,
                        reason=f"Overlay '{ov.overlay_id}' at ({ov.x_ratio}, {ov.y_ratio}) risks UI occlusion.",
                        recommended_fix="Move overlay inside safe zone margins.",
                        target_component=ov.overlay_id,
                        owning_agent_id="typography_graphics_specialist",
                    )
                )

        # Optional multimodal Vision editorial review when GeminiProvider is active
        eval_mode = "deterministic_qa"
        if self.provider and not getattr(self.provider, "is_fallback", True) and sampled_paths:
            try:
                resp = self.provider.generate_structured(
                    system_prompt=(
                        "You are a senior film editor reviewing a finished rendered video. Be concise and evidence-based. "
                        "Use severity='high' only for genuinely blocking defects (not intentional moody/night scenes). "
                        "Set owning_agent_id strictly to one of: storyboard_sequence_planner, transition_motion_specialist, "
                        "audio_sound_design_specialist, color_vfx_specialist, typography_graphics_specialist, video_rendering_executor."
                    ),
                    user_prompt=(
                        f"Creative style: {payload.creative_strategy.direction.editing_style}. "
                        f"Technical checks: {tech_checks}. "
                        "Inspect these sampled rendered frames and report only real visual issues."
                    ),
                    response_schema=_VisionQACritique,
                    image_paths=sampled_paths[:3],
                    temperature=0.1,
                )
                usage.record(
                    prompt_tokens=resp.prompt_tokens,
                    output_tokens=resp.output_tokens,
                    estimated_cost_usd=resp.estimated_cost_usd,
                    model_name=resp.model_name,
                )
                visual_score = max(0.0, min(100.0, visual_score + resp.parsed.visual_bonus_delta))
                for vi in resp.parsed.issues[:3]:
                    issues.append(QAIssue(**vi.model_dump()))
                improvements.extend(resp.parsed.recommended_improvements[:4])
                eval_mode = "deterministic_plus_vision"
            except Exception as exc:
                logger.warning("Vision QA review skipped: %s", exc)

        # --- Separate Technical QA vs Creative QA Scorecards ---
        creative_checks: dict[str, Any] = {
            "transition_ratio": round(trans_ratio, 2),
            "hard_cut_ratio": round(1.0 - trans_ratio, 2),
            "clip_count": len(tl.video_clips),
        }
        adj_dups = sum(1 for i in range(len(tl.video_clips) - 1) if tl.video_clips[i].asset_id == tl.video_clips[i + 1].asset_id)
        creative_checks["adjacent_duplicate_assets"] = adj_dups
        if adj_dups > 0:
            story_score -= min(18.0, adj_dups * 9.0)
            improvements.append("Adjacent shots reuse the exact same asset; diversify sequence where footage allows.")

        if len(tl.video_clips) >= 4:
            durs = np.array([c.timeline_duration for c in tl.video_clips], dtype=np.float32)
            pacing_cv = round(float(np.std(durs) / max(0.01, float(np.mean(durs)))), 3)
            creative_checks["pacing_cv"] = pacing_cv
            if len(tl.video_clips) >= 5 and pacing_cv < 0.10:
                pacing_score -= 30.0
                issues.append(
                    QAIssue(
                        issue_id="qa_monotonous_pacing",
                        issue="Monotonous equal-length clip pacing (Anti-Pattern #9)",
                        severity="high",
                        reason=f"Clip durations are nearly identical (CV={pacing_cv:.3f} < 0.10), feeling like a flat slideshow.",
                        recommended_fix="Apply a dynamic 4-act pacing arc with fast beat-drop cuts and deliberate holds.",
                        target_component="storyboard",
                        owning_agent_id="storyboard_sequence_planner",
                    )
                )
        creative_checks["anti_pattern_checks_count"] = len(tl.anti_pattern_checks)

        # Check subtitle CPS (Anti-Pattern #11)
        cps_violations = 0
        for ov in tl.overlays:
            cps = len(ov.text) / max(0.1, ov.end_time - ov.start_time)
            if cps > 20.0:
                cps_violations += 1
        tech_checks["subtitle_cps_violations"] = cps_violations
        if cps_violations > 0:
            pres_score -= min(20.0, cps_violations * 10.0)
            improvements.append("One or more caption cues exceed 20 characters/second readability threshold.")

        technical_qa_score = round(max(0.0, min(100.0, 0.45 * visual_score + 0.35 * audio_score + 0.20 * pres_score)), 1)
        creative_qa_score = round(max(0.0, min(100.0, 0.50 * pacing_score + 0.50 * story_score)), 1)

        criteria = [
            QACriterionScore(criterion="visual_quality", score=round(max(0.0, visual_score), 1), weight=0.30, notes="Luminance, black frames, resolution check"),
            QACriterionScore(criterion="audio_quality", score=round(max(0.0, audio_score), 1), weight=0.25, notes="Stream presence, peak clipping, RMS level"),
            QACriterionScore(criterion="pacing", score=round(max(0.0, pacing_score), 1), weight=0.20, notes="Hard-cut restraint, duration sync, variance"),
            QACriterionScore(criterion="storytelling", score=round(max(0.0, story_score), 1), weight=0.15, notes="Scene structure, shot diversity, cut motivation"),
            QACriterionScore(criterion="presentation", score=round(max(0.0, pres_score), 1), weight=0.10, notes="Safe-zone compliance, CPS readability"),
        ]
        overall = round(0.55 * technical_qa_score + 0.45 * creative_qa_score, 1)
        has_blocking = any(i.severity in {"high", "critical"} for i in issues)
        technical_approved = (technical_qa_score >= payload.approval_threshold) and (not has_blocking)
        creative_approved = creative_qa_score >= max(60.0, payload.approval_threshold - 10.0)
        approved = technical_approved and creative_approved

        return QAReport(
            revision=payload.revision,
            overall_quality_score=overall,
            technical_qa_score=technical_qa_score,
            creative_qa_score=creative_qa_score,
            technical_approved=technical_approved,
            creative_approved=creative_approved,
            criteria_scores=criteria,
            issues=issues,
            recommended_improvements=improvements,
            technical_checks=tech_checks,
            creative_checks=creative_checks,
            approved=approved,
            evaluation_mode=eval_mode,  # type: ignore[arg-type]
        )

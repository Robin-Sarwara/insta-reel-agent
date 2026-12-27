"""Layer 0: Agent 0 — Master Orchestrator controlling the full Multi-Agent AI Video Editing workflow."""

from __future__ import annotations

import logging
import uuid
from pathlib import Path
from typing import Callable

from insta_agent.studio.creative_agents import run_creative_intelligence_layer
from insta_agent.studio.executor import RenderInput, VideoRenderingExecutor
from insta_agent.studio.knowledge import KnowledgeBase
from insta_agent.studio.media_analysts import run_media_intelligence_layer
from insta_agent.studio.planning_agents import run_planning_layer
from insta_agent.studio.project_store import ProjectStore, compute_file_sha256, transition_state
from insta_agent.studio.providers import ModelProvider, build_default_provider
from insta_agent.studio.qa_critic import ProfessionalEditorQACritic, QAInput
from insta_agent.studio.schemas import (
    STAGE_STATUS_LABELS,
    AgentRunRecord,
    AssetRecord,
    AssetRole,
    AssetType,
    OutputSettings,
    ProjectStage,
    ProjectState,
    QAReport,
    RevisionRecord,
    UserInstructions,
)

logger = logging.getLogger(__name__)

ProgressCallback = Callable[[ProjectStage, str, str], None]

_VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v"}
_IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
_AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".aac", ".ogg", ".flac"}


def infer_asset_type(path: Path) -> AssetType:
    ext = path.suffix.lower()
    if ext in _VIDEO_EXTS:
        return AssetType.VIDEO
    if ext in _IMAGE_EXTS:
        return AssetType.IMAGE
    if ext in _AUDIO_EXTS:
        return AssetType.AUDIO
    raise ValueError(f"Unsupported media file extension: '{ext}' ({path.name})")


class MasterOrchestrator:
    """Coordinates Layers 1–5 with explicit state transitions, retries, caching, and targeted QA refinement."""

    def __init__(
        self,
        *,
        provider: ModelProvider | None = None,
        offline: bool = False,
        kb: KnowledgeBase | None = None,
        store: ProjectStore | None = None,
        qa_critic: ProfessionalEditorQACritic | None = None,
        on_progress: ProgressCallback | None = None,
    ) -> None:
        self.provider = provider or build_default_provider(offline=offline)
        self.kb = kb or KnowledgeBase()
        self.store = store or ProjectStore()
        self.qa_critic = qa_critic or ProfessionalEditorQACritic(provider=self.provider)
        self.on_progress = on_progress
        self._cancelled = False

    def cancel(self) -> None:
        self._cancelled = True

    def _emit(self, state: ProjectState, stage: ProjectStage, *, reason: str = "", detail: str = "") -> None:
        transition_state(state, stage, reason=reason, detail=detail, store=self.store)
        if self.on_progress:
            try:
                self.on_progress(stage, STAGE_STATUS_LABELS.get(stage, stage.value), detail)
            except Exception:
                pass

    def _record_runs(self, state: ProjectState, runs: list[AgentRunRecord]) -> None:
        for r in runs:
            state.agent_runs.append(r)
            state.total_prompt_tokens += r.prompt_tokens
            state.total_output_tokens += r.output_tokens
            state.total_cost_usd = round(state.total_cost_usd + r.estimated_cost_usd, 6)

    def _register_assets(
        self,
        media_paths: list[Path],
        music_paths: list[Path] | None = None,
        voiceover_paths: list[Path] | None = None,
    ) -> list[AssetRecord]:
        assets: list[AssetRecord] = []
        v_idx = i_idx = a_idx = 0

        def add_one(p: Path, role: AssetRole) -> None:
            nonlocal v_idx, i_idx, a_idx
            atype = infer_asset_type(p)
            if atype == AssetType.VIDEO:
                v_idx += 1
                aid = f"vid_{v_idx:03d}"
            elif atype == AssetType.IMAGE:
                i_idx += 1
                aid = f"img_{i_idx:03d}"
            else:
                a_idx += 1
                aid = f"aud_{a_idx:03d}"
            exists = p.exists()
            assets.append(
                AssetRecord(
                    asset_id=aid,
                    path=str(p.resolve()) if exists else str(p),
                    filename=p.name,
                    asset_type=atype,
                    role=role,
                    size_bytes=p.stat().st_size if exists else 0,
                    sha256=compute_file_sha256(p) if exists and p.stat().st_size > 0 else "",
                    is_corrupted=not exists or p.stat().st_size == 0,
                    error_reason="" if exists and p.stat().st_size > 0 else "File missing or empty",
                )
            )

        for p in media_paths:
            add_one(Path(p), AssetRole.AUTO)
        for p in (music_paths or []):
            add_one(Path(p), AssetRole.MUSIC)
        for p in (voiceover_paths or []):
            add_one(Path(p), AssetRole.VOICEOVER)
        return assets

    def _check_cancel(self, state: ProjectState) -> None:
        if self._cancelled or state.cancelled:
            state.cancelled = True
            self._emit(state, ProjectStage.FAILED, reason="cancelled", detail="Project cancelled by user.")
            raise RuntimeError("Project cancelled")

    def run_project(
        self,
        *,
        media_paths: list[Path],
        music_paths: list[Path] | None = None,
        voiceover_paths: list[Path] | None = None,
        user_instructions: UserInstructions | None = None,
        output_settings: OutputSettings | None = None,
        project_id: str | None = None,
        reuse_media_report_from: ProjectState | None = None,
    ) -> ProjectState:
        self._cancelled = False
        pid = project_id or f"studio_{uuid.uuid4().hex[:10]}"
        ui = user_instructions or UserInstructions()
        oset = output_settings or OutputSettings()
        state = ProjectState(
            project_id=pid,
            stage=ProjectStage.CREATED,
            user_instructions=ui,
            output_settings=oset,
            parent_project_id=reuse_media_report_from.project_id if reuse_media_report_from else None,
        )
        proj_dir = self.store.project_dir(pid)
        self.store.save_state(state)

        try:
            # --- ASSET_INGESTION ---
            self._emit(state, ProjectStage.ASSET_INGESTION, reason="register_assets")
            if reuse_media_report_from is not None and reuse_media_report_from.media_intelligence_report is not None:
                state.assets = list(reuse_media_report_from.assets)
                state.media_intelligence_report = reuse_media_report_from.media_intelligence_report
                self.store.save_state(state)
            else:
                state.assets = self._register_assets(media_paths, music_paths, voiceover_paths)
                self.store.save_state(state)
                self._check_cancel(state)

                # --- MEDIA_ANALYSIS (Layer 1 Parallel) ---
                self._emit(
                    state,
                    ProjectStage.MEDIA_ANALYSIS,
                    reason="layer_1_parallel",
                    detail=f"{len(state.assets)} asset(s)",
                )
                mr, l1_runs = run_media_intelligence_layer(state.assets, provider=self.provider, store=self.store)
                state.media_intelligence_report = mr
                self._record_runs(state, l1_runs)
                self.store.save_state(state)

            mr = state.media_intelligence_report
            assert mr is not None
            if not mr.valid_video_ids and not mr.valid_image_ids:
                raise ValueError("No valid visual media (video or image) survived technical inspection.")
            self._check_cancel(state)

            # Optional smart music scouting when online and no music track was provided
            if (
                ui.auto_fetch_music
                and not mr.has_music
                and not getattr(self.provider, "is_fallback", True)
                and not (mr.has_speech and sum(1 for a in mr.audio_analyses if a.has_speech) >= max(2, len(mr.valid_video_ids) // 2))
            ):
                from insta_agent.studio.music_scout import scout_music_track
                from insta_agent.studio.schemas import AudioAnalysis

                subj_blob = " ".join(
                    [v.subject for v in mr.video_analyses if v.subject]
                    + [i.subject for i in mr.image_analyses if i.subject]
                    + [ui.prompt]
                )
                scouted_path = proj_dir / "work" / "scouted_music.m4a"
                meta = scout_music_track(
                    scouted_path,
                    subjects_blob=subj_blob,
                    mood_hint=ui.mood_hint,
                    search_hint=ui.music_search_hint,
                    target_duration_sec=oset.target_duration_sec,
                )
                if meta and scouted_path.exists():
                    aid = "aud_music_scout"
                    state.assets.append(
                        AssetRecord(
                            asset_id=aid,
                            path=str(scouted_path.resolve()),
                            filename=f"{meta['artist']} - {meta['title']}.m4a",
                            asset_type=AssetType.AUDIO,
                            role=AssetRole.MUSIC,
                            size_bytes=scouted_path.stat().st_size,
                            sha256=compute_file_sha256(scouted_path),
                        )
                    )
                    mr.audio_analyses.append(
                        AudioAnalysis(
                            asset_id=aid,
                            source_kind="standalone_audio",
                            duration_sec=float(meta["duration_sec"]),
                            sample_rate=44100,
                            channels=2,
                            is_silent=False,
                            is_corrupted=False,
                            rms_dbfs=-11.0,
                            peak_amplitude=0.92,
                            estimated_bpm=meta.get("bpm"),
                            bpm_confidence=float(meta.get("beats_confidence") or 0.0),
                            beat_timestamps=list(meta.get("beat_timestamps") or []),
                            beats_confidence=float(meta.get("beats_confidence") or 0.0),
                            low_confidence=(float(meta.get("beats_confidence") or 0.0) < 0.45),
                            is_likely_music=True,
                            music_window_start_sec=float(meta.get("window_start_sec") or 0.0),
                            music_drop_sec=float(meta.get("drop_offset_sec") or 4.5),
                            audio_quality_score=90.0,
                            sync_opportunities=["beat_sync", "music_transition"],
                        )
                    )
                    mr.valid_audio_ids.append(aid)
                    mr.has_music = True
                    mr.primary_music_asset_id = aid
                    self.store.save_state(state)
                    self._emit(
                        state,
                        ProjectStage.MEDIA_ANALYSIS,
                        reason="music_scouted",
                        detail=f"{meta['title']} by {meta['artist']} (BPM={meta.get('bpm')}, drop@{meta.get('drop_offset_sec')}s)",
                    )

            # --- CREATIVE_ANALYSIS & EDITING_STRATEGY (Layer 2) ---
            self._emit(state, ProjectStage.CREATIVE_ANALYSIS, reason="layer_2_creative")
            strategy, l2_runs = run_creative_intelligence_layer(
                mr, ui, oset, kb=self.kb, provider=self.provider, db_path=self.store.db_path
            )
            state.creative_brief = strategy.brief
            state.creative_strategy = strategy
            state.editing_recipe = strategy.recipe_plan
            self._record_runs(state, l2_runs)
            self._emit(
                state,
                ProjectStage.EDITING_STRATEGY,
                reason="recipe_selected",
                detail=f"{strategy.recipe_plan.recipe_id} ({len(strategy.recipe_plan.selected_skills)} skills)",
            )
            self._check_cancel(state)

            # --- TIMELINE_PLANNING & VALIDATION (Layer 3) ---
            self._emit(state, ProjectStage.TIMELINE_PLANNING, reason="layer_3_parallel_specialists")
            sb, specialists, timeline, l3_runs = run_planning_layer(
                state.assets, mr, strategy, ui, provider=self.provider, revision=1
            )
            state.storyboard = sb
            state.specialist_plans = specialists
            state.timeline = timeline
            state.edit_decision_log = list(timeline.edit_decision_log)
            self._record_runs(state, l3_runs)
            self._emit(
                state,
                ProjectStage.TIMELINE_VALIDATION,
                reason="compiled",
                detail=f"valid={timeline.validation_passed}, clips={len(timeline.video_clips)}, dur={timeline.total_duration_sec:.2f}s",
            )
            if not timeline.validation_passed:
                raise ValueError(f"Timeline validation failed: {'; '.join(timeline.validation_errors)}")
            self._check_cancel(state)

            # --- RENDERING -> QUALITY_REVIEW -> REFINEMENT LOOP ---
            executor = VideoRenderingExecutor(provider=self.provider)
            final_mp4 = proj_dir / "final_export.mp4"
            revision = 1

            while True:
                self._emit(state, ProjectStage.RENDERING, reason=f"render_rev_{revision}", detail=f"revision {revision}")
                rr, r_run = executor.run(
                    RenderInput(timeline=state.timeline, work_dir=str(proj_dir / "work"), output_path=str(final_mp4)),
                    stage="RENDERING",
                )
                state.render_status = rr
                self._record_runs(state, [r_run])
                self.store.save_state(state)
                if not rr.success:
                    raise RuntimeError(f"Render failed: {rr.error_message}")
                self._check_cancel(state)

                self._emit(state, ProjectStage.QUALITY_REVIEW, reason=f"qa_rev_{revision}", detail=f"revision {revision}")
                qa, qa_run = self.qa_critic.run(
                    QAInput(
                        timeline=state.timeline,
                        render_result=rr,
                        creative_strategy=strategy,
                        approval_threshold=oset.approval_threshold,
                        revision=revision,
                    ),
                    stage="QUALITY_REVIEW",
                )
                prev_qa: QAReport | None = state.qa_report
                state.qa_report = qa
                self._record_runs(state, [qa_run])

                if state.revision_history and state.revision_history[-1].qa_score_after is None:
                    state.revision_history[-1].qa_score_after = qa.overall_quality_score
                self.store.save_state(state)

                if qa.approved or (revision - 1) >= oset.max_refinements or not qa.issues:
                    break

                # Targeted refinement: re-run ONLY owning specialist agents
                target_agents = {
                    i.owning_agent_id
                    for i in qa.issues
                    if i.owning_agent_id
                    in {
                        "storyboard_sequence_planner",
                        "transition_motion_specialist",
                        "audio_sound_design_specialist",
                        "color_vfx_specialist",
                        "typography_graphics_specialist",
                    }
                }
                if not target_agents:
                    break

                revision += 1
                self._emit(
                    state,
                    ProjectStage.REFINEMENT,
                    reason=f"targeted_refinement_rev_{revision}",
                    detail=f"re-running: {', '.join(sorted(target_agents))}",
                )
                rev_rec = RevisionRecord(
                    revision=revision,
                    trigger_issues=[i.issue for i in qa.issues],
                    agents_rerun=sorted(target_agents),
                    summary=f"Targeted fix for {len(qa.issues)} issue(s).",
                    qa_score_before=qa.overall_quality_score if prev_qa is None else qa.overall_quality_score,
                )
                state.revision_history.append(rev_rec)

                sb, specialists, timeline, ref_runs = run_planning_layer(
                    state.assets,
                    mr,
                    strategy,
                    ui,
                    provider=self.provider,
                    revision=revision,
                    directives=qa.issues,
                    previous_storyboard=state.storyboard,
                    previous_specialists=state.specialist_plans,
                    rerun_agents=target_agents,
                )
                state.storyboard = sb
                state.specialist_plans = specialists
                state.timeline = timeline
                state.edit_decision_log = list(timeline.edit_decision_log)
                self._record_runs(state, ref_runs)
                self._emit(
                    state,
                    ProjectStage.TIMELINE_VALIDATION,
                    reason=f"recompiled_rev_{revision}",
                    detail=f"valid={timeline.validation_passed}",
                )
                if not timeline.validation_passed:
                    raise ValueError(f"Refined timeline failed validation: {'; '.join(timeline.validation_errors)}")

            self._emit(
                state,
                ProjectStage.COMPLETED,
                reason="pipeline_finished",
                detail=f"score={state.qa_report.overall_quality_score}, approved={state.qa_report.approved}",
            )
            return state
        except Exception as exc:
            logger.exception("Orchestrator project %s failed: %s", pid, exc)
            state.error_message = str(exc)
            if state.stage != ProjectStage.FAILED:
                self._emit(state, ProjectStage.FAILED, reason="exception", detail=str(exc))
            return state

    def run_variation(
        self,
        parent_project_id: str,
        *,
        new_instructions: UserInstructions,
        output_settings: OutputSettings | None = None,
    ) -> ProjectState:
        """Create a new editing variation reusing cached Layer 1 media analysis."""
        parent = self.store.load_state(parent_project_id)
        return self.run_project(
            media_paths=[],
            user_instructions=new_instructions,
            output_settings=output_settings or parent.output_settings,
            reuse_media_report_from=parent,
        )

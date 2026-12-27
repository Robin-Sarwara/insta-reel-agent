"""Strict Pydantic v2 data contracts for the Multi-Agent Video Editing System."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class ProjectStage(str, Enum):
    CREATED = "CREATED"
    ASSET_INGESTION = "ASSET_INGESTION"
    MEDIA_ANALYSIS = "MEDIA_ANALYSIS"
    CREATIVE_ANALYSIS = "CREATIVE_ANALYSIS"
    EDITING_STRATEGY = "EDITING_STRATEGY"
    TIMELINE_PLANNING = "TIMELINE_PLANNING"
    TIMELINE_VALIDATION = "TIMELINE_VALIDATION"
    RENDERING = "RENDERING"
    QUALITY_REVIEW = "QUALITY_REVIEW"
    REFINEMENT = "REFINEMENT"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


STAGE_STATUS_LABELS: dict[ProjectStage, str] = {
    ProjectStage.CREATED: "Project created",
    ProjectStage.ASSET_INGESTION: "Registering uploaded media",
    ProjectStage.MEDIA_ANALYSIS: "Analyzing uploaded videos, images, and audio",
    ProjectStage.CREATIVE_ANALYSIS: "Developing creative direction",
    ProjectStage.EDITING_STRATEGY: "Selecting editing techniques",
    ProjectStage.TIMELINE_PLANNING: "Planning the video sequence and treatments",
    ProjectStage.TIMELINE_VALIDATION: "Compiling and validating timeline",
    ProjectStage.RENDERING: "Rendering",
    ProjectStage.QUALITY_REVIEW: "Reviewing final quality",
    ProjectStage.REFINEMENT: "Refining targeted editing components",
    ProjectStage.COMPLETED: "Completed",
    ProjectStage.FAILED: "Failed",
}


class StageTransition(BaseModel):
    from_stage: ProjectStage | None = None
    to_stage: ProjectStage
    timestamp: str = Field(default_factory=utc_now_iso)
    reason: str = ""
    detail: str = ""


class EvidenceRef(BaseModel):
    asset_id: str | None = None
    start_time: float | None = None
    end_time: float | None = None
    note: str = ""


class AssetType(str, Enum):
    VIDEO = "video"
    IMAGE = "image"
    AUDIO = "audio"


class AssetRole(str, Enum):
    PRIMARY_VISUAL = "primary_visual"
    MUSIC = "music"
    VOICEOVER = "voiceover"
    AUDIO_FX = "audio_fx"
    AUTO = "auto"


class AssetRecord(BaseModel):
    asset_id: str
    path: str
    filename: str
    asset_type: AssetType
    role: AssetRole = AssetRole.AUTO
    size_bytes: int = 0
    sha256: str = ""
    proxy_path: str | None = None
    thumbnail_path: str | None = None
    is_corrupted: bool = False
    error_reason: str = ""


class OutputSettings(BaseModel):
    target_duration_sec: float = Field(default=15.0, ge=2.0, le=300.0)
    aspect_ratio: Literal["9:16", "16:9", "1:1", "4:5"] = "9:16"
    width: int = Field(default=1080, ge=240, le=3840)
    height: int = Field(default=1920, ge=240, le=3840)
    fps: float = Field(default=30.0, ge=12.0, le=60.0)
    platform: Literal["instagram_reel", "youtube_short", "youtube", "tiktok", "general"] = "instagram_reel"
    target_lufs: float = -14.0
    max_refinements: int = Field(default=2, ge=0, le=5)
    approval_threshold: float = Field(default=75.0, ge=40.0, le=99.0)


def resolve_dimensions_for_aspect(aspect_ratio: str, *, fast: bool = False) -> tuple[int, int]:
    if fast:
        mapping = {
            "9:16": (540, 960),
            "16:9": (960, 540),
            "1:1": (720, 720),
            "4:5": (576, 720),
        }
    else:
        mapping = {
            "9:16": (1080, 1920),
            "16:9": (1920, 1080),
            "1:1": (1080, 1080),
            "4:5": (1080, 1350),
        }
    return mapping.get(aspect_ratio, (1080, 1920))


class UserInstructions(BaseModel):
    prompt: str = ""
    preferred_style: str = ""
    title_text: str = ""
    audience: str = "general social viewers"
    mood_hint: str = ""
    preserve_original_audio: bool = True
    enable_captions: bool = True
    requested_skills: list[str] = Field(default_factory=list)
    enable_taught_skills: bool = True
    auto_fetch_music: bool = False
    music_search_hint: str = ""


# ---------------------------------------------------------------------------
# Layer 1: Media Intelligence
# ---------------------------------------------------------------------------

class TechnicalAssetReport(BaseModel):
    asset_id: str
    asset_type: AssetType
    file_type: str = ""
    container: str = ""
    video_codec: str = ""
    audio_codec: str = ""
    width: int = 0
    height: int = 0
    fps: float = 0.0
    duration_sec: float = 0.0
    sample_rate: int = 0
    channels: int = 0
    aspect_ratio: str = ""
    rotation_deg: int = 0
    has_audio: bool = False
    is_vfr: bool = False
    is_corrupted: bool = False
    render_compatible: bool = True
    warnings: list[str] = Field(default_factory=list)
    normalization_notes: list[str] = Field(default_factory=list)
    error_detail: str = ""


class VideoMoment(BaseModel):
    start_time: float
    end_time: float
    label: str
    description: str
    motion_score: float = 0.0
    sharpness_score: float = 0.0
    brightness_mean: float = 0.0
    energy_score: float = 0.0
    confidence: float = 0.8


class VideoEditOpportunity(BaseModel):
    start_time: float
    end_time: float
    opportunity_type: Literal[
        "establishing", "slow_motion", "speed_ramp", "action_cut", "match_cut", "jump_cut", "zoom", "b_roll"
    ]
    reason: str
    confidence: float = 0.7


class VideoAnalysis(BaseModel):
    asset_id: str
    duration_sec: float
    width: int
    height: int
    fps: float
    aspect_ratio: str
    scene_changes: list[float] = Field(default_factory=list)
    shot_boundaries: list[tuple[float, float]] = Field(default_factory=list)
    keyframe_paths: list[str] = Field(default_factory=list)
    subject: str = ""
    objects: list[str] = Field(default_factory=list)
    main_actions: list[str] = Field(default_factory=list)
    camera_movement: str = "unknown"
    subject_movement: str = "unknown"
    camera_angle: str = "eye_level"
    shot_size: str = "medium"
    composition: str = "balanced"
    lighting: str = "neutral"
    brightness_mean: float = 0.5
    contrast_std: float = 0.2
    blur_score: float = 0.0
    shakiness_score: float = 0.0
    motion_score: float = 0.0
    visual_quality_score: float = 50.0
    is_poor_quality: bool = False
    dominant_colors: list[str] = Field(default_factory=list)
    background: str = ""
    environment: str = ""
    emotional_tone: str = "neutral"
    storytelling_value: float = 0.5
    moments: list[VideoMoment] = Field(default_factory=list)
    editing_opportunities: list[VideoEditOpportunity] = Field(default_factory=list)
    subject_centroid: tuple[float, float] = (0.5, 0.5)
    take_cluster_hash: str = ""
    is_high_fps_capable: bool = False
    analysis_mode: Literal["deterministic_cv", "cv_plus_vision"] = "deterministic_cv"


class ImageAnalysis(BaseModel):
    asset_id: str
    width: int
    height: int
    orientation: Literal["portrait", "landscape", "square"]
    aspect_ratio: str
    subject: str = ""
    background: str = ""
    composition: str = "balanced"
    perspective: str = "straight"
    lighting: str = "neutral"
    brightness_mean: float = 0.5
    contrast_std: float = 0.2
    sharpness_score: float = 0.0
    visual_quality_score: float = 50.0
    is_poor_quality: bool = False
    dominant_colors: list[str] = Field(default_factory=list)
    visual_mood: str = "neutral"
    depth_separation_score: float = 0.0
    has_parallax_hazard: bool = False
    parallax_hazard_reasons: list[str] = Field(default_factory=list)
    focal_point: tuple[float, float] = (0.5, 0.5)
    safe_crop_box: tuple[float, float, float, float] = (0.0, 0.0, 1.0, 1.0)
    recommended_animation: Literal["ken_burns", "parallax_2_5d", "cinematic_zoom", "pan", "static"] = "ken_burns"
    suitable_techniques: list[str] = Field(default_factory=list)
    animation_reason: str = ""
    analysis_mode: Literal["deterministic_cv", "cv_plus_vision"] = "deterministic_cv"


class SpeechSegment(BaseModel):
    start_time: float
    end_time: float
    text: str = ""
    speaker: str = "speaker_1"
    confidence: float = 0.5


class SoundEvent(BaseModel):
    time_sec: float
    event_type: Literal["onset_peak", "drop", "impact", "silence_start", "silence_end"]
    intensity: float = 0.5


class MusicSection(BaseModel):
    start_time: float
    end_time: float
    energy_level: Literal["low", "medium", "high"]
    avg_energy: float = 0.0


class AudioAnalysis(BaseModel):
    asset_id: str
    source_kind: Literal["standalone_audio", "video_audio_track"] = "standalone_audio"
    duration_sec: float = 0.0
    sample_rate: int = 0
    channels: int = 0
    is_silent: bool = False
    is_corrupted: bool = False
    rms_dbfs: float = -96.0
    peak_amplitude: float = 0.0
    has_clipping: bool = False
    noise_floor_dbfs: float = -96.0
    estimated_bpm: float | None = None
    bpm_confidence: float = 0.0
    beat_timestamps: list[float] = Field(default_factory=list)
    beats_confidence: float = 0.0
    low_confidence: bool = True
    energy_curve: list[tuple[float, float]] = Field(default_factory=list)
    silence_segments: list[tuple[float, float]] = Field(default_factory=list)
    speech_segments: list[SpeechSegment] = Field(default_factory=list)
    has_speech: bool = False
    transcription: str = ""
    sound_events: list[SoundEvent] = Field(default_factory=list)
    music_sections: list[MusicSection] = Field(default_factory=list)
    emotional_characteristics: str = "unknown"
    is_likely_music: bool = False
    music_window_start_sec: float = 0.0
    music_drop_sec: float | None = None
    audio_quality_score: float = 50.0
    sync_opportunities: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class MediaIntelligenceReport(BaseModel):
    generated_at: str = Field(default_factory=utc_now_iso)
    technical_reports: list[TechnicalAssetReport] = Field(default_factory=list)
    video_analyses: list[VideoAnalysis] = Field(default_factory=list)
    image_analyses: list[ImageAnalysis] = Field(default_factory=list)
    audio_analyses: list[AudioAnalysis] = Field(default_factory=list)
    valid_video_ids: list[str] = Field(default_factory=list)
    valid_image_ids: list[str] = Field(default_factory=list)
    valid_audio_ids: list[str] = Field(default_factory=list)
    corrupted_asset_ids: list[str] = Field(default_factory=list)
    media_profile: str = "mixed_media"
    has_speech: bool = False
    has_music: bool = False
    primary_music_asset_id: str | None = None
    avg_visual_quality: float = 50.0
    min_brightness: float = 0.5
    warnings: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Layer 2: Creative Intelligence
# ---------------------------------------------------------------------------

class CreativeBrief(BaseModel):
    subject: str
    main_narrative: str
    story_structure: str
    is_montage_preferred: bool = False
    important_scenes: list[EvidenceRef] = Field(default_factory=list)
    complementary_groups: list[list[str]] = Field(default_factory=list)
    redundant_asset_ids: list[str] = Field(default_factory=list)
    emotional_progression: list[str] = Field(default_factory=list)
    opening_concept: str = ""
    middle_concept: str = ""
    ending_concept: str = ""
    recommended_pacing: Literal["slow", "balanced", "dynamic", "rapid"] = "balanced"
    storytelling_problems: list[str] = Field(default_factory=list)
    reasoning: str = ""


class CreativeDirection(BaseModel):
    editing_style: str
    visual_identity: str
    cinematic_approach: str
    mood: str
    pacing: Literal["slow", "balanced", "dynamic", "rapid"]
    storytelling_approach: str
    color_direction: str
    transition_philosophy: str
    typography_direction: str
    sound_design_direction: str
    target_duration_sec: float
    target_aspect_ratio: str
    target_width: int
    target_height: int
    target_fps: float
    priority_order: list[str] = Field(
        default_factory=lambda: ["dialogue_clarity", "technical_quality", "story_flow", "music_sync", "stylistic_vfx"]
    )
    rationale: str
    evidence: list[EvidenceRef] = Field(default_factory=list)


class SelectedSkillDecision(BaseModel):
    skill_id: str
    name: str
    category: str
    order: int
    parameters: dict[str, Any] = Field(default_factory=dict)
    reason: str
    source: str = "sample_seed"
    confidence: float = 0.8


class ExcludedSkillDecision(BaseModel):
    skill_id: str
    reason: str


class EditingRecipePlan(BaseModel):
    recipe_id: str
    recipe_name: str
    kb_version: str = "1.0.0"
    executable: bool = True
    source: str = "sample_seed"
    inspiration_catalogue_recipe_id: str | None = None
    candidate_recipes_considered: list[dict[str, Any]] = Field(default_factory=list)
    selected_skills: list[SelectedSkillDecision] = Field(default_factory=list)
    excluded_skills: list[ExcludedSkillDecision] = Field(default_factory=list)
    fallback_substitutions: list[str] = Field(default_factory=list)
    blocked_unresolved_skills: list[str] = Field(default_factory=list)
    decision_matrix_matches: list[str] = Field(default_factory=list)
    compatibility_warnings: list[str] = Field(default_factory=list)
    applied_rules: list[str] = Field(default_factory=list)
    rationale: str = ""


class EditDecisionEntry(BaseModel):
    decision_id: str
    component_id: str
    operation: str
    skill_id: str
    recipe_id: str = ""
    source_provenance: str = ""
    rules_triggered: list[str] = Field(default_factory=list)
    media_evidence: list[EvidenceRef] = Field(default_factory=list)
    parameters: dict[str, Any] = Field(default_factory=dict)
    confidence: float = 0.8
    is_restraint_noop: bool = False
    validation_status: Literal["approved", "fallback", "blocked"] = "approved"
    reason: str = ""


class CreativeStrategy(BaseModel):
    brief: CreativeBrief
    direction: CreativeDirection
    recipe_plan: EditingRecipePlan


# ---------------------------------------------------------------------------
# Layer 3: Storyboard, Specialists, and Executable Timeline
# ---------------------------------------------------------------------------

class StoryboardScene(BaseModel):
    scene_id: str
    asset_id: str
    asset_type: AssetType
    role: Literal["hook", "build", "climax", "detail", "resolution", "outro"]
    source_start: float = 0.0
    source_end: float = 2.0
    timeline_start: float = 0.0
    timeline_duration: float = 2.0
    shot_note: str = ""
    reason: str = ""
    cut_motivation_tag: str = "narrative_progression"
    culling_gate_notes: str = ""
    confidence: float = 0.8


class Storyboard(BaseModel):
    scenes: list[StoryboardScene] = Field(default_factory=list)
    total_duration_sec: float = 0.0
    dropped_asset_ids: list[str] = Field(default_factory=list)
    culling_log: list[str] = Field(default_factory=list)
    pacing_notes: str = ""


class TransitionDecision(BaseModel):
    transition_id: str
    between_scenes: tuple[str, str]
    at_time_sec: float
    duration_sec: float
    technique: Literal["cut", "dissolve", "whip_left", "whip_right", "zoom_punch"]
    parameters: dict[str, Any] = Field(default_factory=dict)
    justification: str = ""
    dependencies: list[str] = Field(default_factory=list)


class MotionDecision(BaseModel):
    scene_id: str
    asset_id: str
    motion_type: Literal["none", "ken_burns", "parallax_2_5d", "cinematic_zoom", "pan", "speed_ramp"]
    parameters: dict[str, Any] = Field(default_factory=dict)
    justification: str = ""


class TransitionPlan(BaseModel):
    transitions: list[TransitionDecision] = Field(default_factory=list)
    motions: list[MotionDecision] = Field(default_factory=list)
    restraint_note: str = ""


class AudioTrackPlan(BaseModel):
    track_id: str
    asset_id: str
    track_role: Literal["music", "dialogue", "voiceover", "ambient", "sfx"]
    source_start: float = 0.0
    source_end: float = 0.0
    timeline_start: float = 0.0
    timeline_duration: float = 0.0
    gain: float = 1.0
    fade_in_sec: float = 0.0
    fade_out_sec: float = 0.0


class AudioDuckingRegion(BaseModel):
    target_track_id: str
    start_time: float
    end_time: float
    duck_gain: float = 0.25
    reason: str = "dialogue_clarity"


class SFXPlacement(BaseModel):
    sfx_id: str
    sfx_type: Literal["whoosh", "riser", "hit", "ambient"]
    time_sec: float
    gain: float = 0.35
    reason: str = ""


class JLCutPlan(BaseModel):
    scene_id: str
    cut_type: Literal["j_cut", "l_cut"]
    overlap_sec: float = 0.25
    reason: str = ""


class AudioPlan(BaseModel):
    tracks: list[AudioTrackPlan] = Field(default_factory=list)
    ducking_regions: list[AudioDuckingRegion] = Field(default_factory=list)
    sfx: list[SFXPlacement] = Field(default_factory=list)
    jl_cuts: list[JLCutPlan] = Field(default_factory=list)
    beat_synced_cuts: list[float] = Field(default_factory=list)
    target_lufs: float = -14.0
    notes: str = ""


class ShotColorAdjustment(BaseModel):
    scene_id: str
    asset_id: str
    # Technical corrections
    exposure_lift: float = 0.0
    technical_contrast: float = 1.0
    # Creative grade
    creative_contrast: float = 1.06
    saturation: float = 1.06
    warmth: float = 0.0
    vignette_strength: float = 0.0
    grain_strength: int = 0
    focal_x: float = 0.5
    focal_y: float = 0.5
    j_cut_lead_sec: float = 0.0
    transition_in: Literal["cut", "dissolve", "whip_left", "whip_right", "zoom_punch"] = "cut"
    glow_strength: float = 0.0
    reason: str = ""


class ColorVFXPlan(BaseModel):
    global_look_name: str = "unified_natural"
    shots: list[ShotColorAdjustment] = Field(default_factory=list)
    consistency_note: str = ""


class TextOverlayItem(BaseModel):
    overlay_id: str
    kind: Literal["title", "caption", "lower_third", "end_card"]
    text: str
    start_time: float
    end_time: float
    x_ratio: float = Field(default=0.5, ge=0.05, le=0.95)
    y_ratio: float = Field(default=0.78, ge=0.08, le=0.88)
    font_size_ratio: float = Field(default=0.042, ge=0.018, le=0.10)
    color_hex: str = "#FFFFFF"
    bg_opacity: float = Field(default=0.45, ge=0.0, le=0.95)
    animation: Literal["fade", "static", "slide_up"] = "fade"
    reason: str = ""


class TypographyPlan(BaseModel):
    overlays: list[TextOverlayItem] = Field(default_factory=list)
    font_family: str = "sans"
    notes: str = ""


class SpecialistPlans(BaseModel):
    transition_plan: TransitionPlan = Field(default_factory=TransitionPlan)
    audio_plan: AudioPlan = Field(default_factory=AudioPlan)
    color_plan: ColorVFXPlan = Field(default_factory=ColorVFXPlan)
    typography_plan: TypographyPlan = Field(default_factory=TypographyPlan)


# ---------------------------------------------------------------------------
# Executable Timeline
# ---------------------------------------------------------------------------

class TimelineKeyframe(BaseModel):
    time_offset: float
    scale: float = 1.0
    pan_x: float = 0.0
    pan_y: float = 0.0
    opacity: float = 1.0


class VideoTrackClip(BaseModel):
    clip_id: str
    scene_id: str
    asset_id: str
    asset_path: str
    asset_sha256: str = ""
    asset_type: AssetType
    track_index: int = 0
    source_start: float = 0.0
    source_end: float = 2.0
    timeline_start: float = 0.0
    timeline_duration: float = 2.0
    speed_factor: float = 1.0
    rotation_deg: int = 0
    motion_type: Literal["none", "ken_burns", "parallax_2_5d", "cinematic_zoom", "pan", "speed_ramp"] = "none"
    motion_params: dict[str, Any] = Field(default_factory=dict)
    keyframes: list[TimelineKeyframe] = Field(default_factory=list)
    exposure_lift: float = 0.0
    contrast: float = 1.06
    saturation: float = 1.06
    warmth: float = 0.0
    vignette_strength: float = 0.0
    grain_strength: int = 0
    focal_x: float = 0.5
    focal_y: float = 0.5
    j_cut_lead_sec: float = 0.0
    transition_in: Literal["cut", "dissolve", "whip_left", "whip_right", "zoom_punch"] = "cut"


class AudioTrackClip(BaseModel):
    clip_id: str
    track_role: Literal["music", "dialogue", "voiceover", "ambient", "sfx"]
    asset_id: str
    asset_path: str
    track_index: int = 0
    source_start: float = 0.0
    source_end: float = 2.0
    timeline_start: float = 0.0
    timeline_duration: float = 2.0
    gain: float = 1.0
    fade_in_sec: float = 0.0
    fade_out_sec: float = 0.0
    ducking_windows: list[tuple[float, float, float]] = Field(default_factory=list)


class TimelineTransition(BaseModel):
    transition_id: str
    from_clip_id: str
    to_clip_id: str
    technique: Literal["cut", "dissolve", "whip_left", "whip_right", "zoom_punch"]
    duration_sec: float = 0.0


class OverlayTrackItem(BaseModel):
    overlay_id: str
    kind: Literal["title", "caption", "lower_third", "end_card"]
    text: str
    start_time: float
    end_time: float
    x_ratio: float
    y_ratio: float
    font_size_ratio: float
    color_hex: str = "#FFFFFF"
    bg_opacity: float = 0.45
    animation: Literal["fade", "static", "slide_up"] = "fade"


class SkillPassSpec(BaseModel):
    skill_slug: str
    name: str = ""
    order: int = 1
    params: dict[str, Any] = Field(default_factory=dict)
    reason: str = ""
    source: str = "local_skill_bridge"


class TimelineSFXClip(BaseModel):
    sfx_id: str
    sfx_type: Literal["whoosh", "riser", "hit", "ambient"]
    time_sec: float
    duration_sec: float = 0.6
    gain: float = 0.35


class ExecutableTimeline(BaseModel):
    timeline_version: str = "1.0.0"
    revision: int = 1
    output_width: int
    output_height: int
    output_fps: float
    total_duration_sec: float
    target_lufs: float = -14.0
    video_clips: list[VideoTrackClip] = Field(default_factory=list)
    transitions: list[TimelineTransition] = Field(default_factory=list)
    audio_clips: list[AudioTrackClip] = Field(default_factory=list)
    sfx_clips: list[TimelineSFXClip] = Field(default_factory=list)
    overlays: list[OverlayTrackItem] = Field(default_factory=list)
    taught_skill_passes: list[SkillPassSpec] = Field(default_factory=list)
    picture_locked: bool = True
    finishing_stage_order: list[str] = Field(default_factory=list)
    anti_pattern_checks: list[dict[str, Any]] = Field(default_factory=list)
    edit_decision_log: list[EditDecisionEntry] = Field(default_factory=list)
    validation_passed: bool = False
    validation_errors: list[str] = Field(default_factory=list)
    validation_warnings: list[str] = Field(default_factory=list)
    conflict_resolutions: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Layer 4 & 5: Rendering, QA, and Revisions
# ---------------------------------------------------------------------------

class RenderOperationLog(BaseModel):
    op_id: str
    operation: str
    component_id: str
    cached: bool = False
    duration_ms: float = 0.0
    status: Literal["ok", "retried", "failed"] = "ok"
    detail: str = ""


class RenderResult(BaseModel):
    success: bool = False
    output_path: str = ""
    file_size_bytes: int = 0
    duration_sec: float = 0.0
    width: int = 0
    height: int = 0
    fps: float = 0.0
    has_audio_stream: bool = False
    segments_cached: int = 0
    segments_rendered: int = 0
    taught_skills_applied: list[str] = Field(default_factory=list)
    operations: list[RenderOperationLog] = Field(default_factory=list)
    error_message: str = ""
    failed_operation: str = ""
    rendered_at: str = Field(default_factory=utc_now_iso)


class QACriterionScore(BaseModel):
    criterion: Literal["storytelling", "visual_quality", "audio_quality", "pacing", "presentation"]
    score: float = Field(ge=0.0, le=100.0)
    weight: float = Field(gt=0.0, le=1.0)
    notes: str = ""


class QAIssue(BaseModel):
    issue_id: str = ""
    issue: str
    severity: Literal["low", "medium", "high", "critical"]
    start_time: float = 0.0
    end_time: float = 0.0
    reason: str
    recommended_fix: str
    target_component: str
    owning_agent_id: str


class QAReport(BaseModel):
    revision: int = 1
    overall_quality_score: float = Field(ge=0.0, le=100.0)
    technical_qa_score: float = Field(default=0.0, ge=0.0, le=100.0)
    creative_qa_score: float = Field(default=0.0, ge=0.0, le=100.0)
    technical_approved: bool = False
    creative_approved: bool = False
    criteria_scores: list[QACriterionScore] = Field(default_factory=list)
    issues: list[QAIssue] = Field(default_factory=list)
    recommended_improvements: list[str] = Field(default_factory=list)
    technical_checks: dict[str, Any] = Field(default_factory=dict)
    creative_checks: dict[str, Any] = Field(default_factory=dict)
    approved: bool = False
    evaluation_mode: Literal["deterministic_qa", "deterministic_plus_vision"] = "deterministic_qa"
    evaluated_at: str = Field(default_factory=utc_now_iso)


class RevisionRecord(BaseModel):
    revision: int
    timestamp: str = Field(default_factory=utc_now_iso)
    trigger_issues: list[str] = Field(default_factory=list)
    agents_rerun: list[str] = Field(default_factory=list)
    summary: str = ""
    qa_score_before: float | None = None
    qa_score_after: float | None = None


class AgentRunRecord(BaseModel):
    agent_id: str
    agent_name: str
    stage: str
    status: Literal["completed", "failed", "retried"]
    attempts: int = 1
    duration_ms: float = 0.0
    prompt_tokens: int = 0
    output_tokens: int = 0
    estimated_cost_usd: float = 0.0
    model_name: str = ""
    error: str = ""
    timestamp: str = Field(default_factory=utc_now_iso)


class ProjectState(BaseModel):
    project_id: str
    stage: ProjectStage = ProjectStage.CREATED
    created_at: str = Field(default_factory=utc_now_iso)
    updated_at: str = Field(default_factory=utc_now_iso)
    user_instructions: UserInstructions = Field(default_factory=UserInstructions)
    output_settings: OutputSettings = Field(default_factory=OutputSettings)
    assets: list[AssetRecord] = Field(default_factory=list)
    media_intelligence_report: MediaIntelligenceReport | None = None
    creative_brief: CreativeBrief | None = None
    creative_strategy: CreativeStrategy | None = None
    editing_recipe: EditingRecipePlan | None = None
    storyboard: Storyboard | None = None
    specialist_plans: SpecialistPlans | None = None
    timeline: ExecutableTimeline | None = None
    render_status: RenderResult | None = None
    qa_report: QAReport | None = None
    edit_decision_log: list[EditDecisionEntry] = Field(default_factory=list)
    revision_history: list[RevisionRecord] = Field(default_factory=list)
    stage_history: list[StageTransition] = Field(default_factory=list)
    agent_runs: list[AgentRunRecord] = Field(default_factory=list)
    total_prompt_tokens: int = 0
    total_output_tokens: int = 0
    total_cost_usd: float = 0.0
    error_message: str = ""
    cancelled: bool = False
    parent_project_id: str | None = None

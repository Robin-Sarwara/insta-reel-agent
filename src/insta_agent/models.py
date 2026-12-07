"""Pydantic v2 domain models for the Instagram Quote-Reel Agent."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

Pillar = Literal["motivational", "emotional", "heartbreak", "nostalgia", "travel", "love", "betrayal", "relatable"]
Language = Literal["en", "hi"]
AccountKey = Literal["en", "hi"]
StylePreset = Literal[
    "dark_minimal",
    "cinematic_film",
    "midnight_glow",
    "whisper_minimal",
    "poetic_serif",
    "golden_editorial",
    "typewriter_indie",
    "diary_handwritten",
]
ReelTemplate = Literal["minimal_single", "scenic_montage", "black_drop", "cinema_letterbox"]
AudioSource = Literal["ig_audio", "local", "synthetic"]
ReelStatus = Literal["IDEATED", "RENDERED", "UPLOADED", "PUBLISHED", "FAILED", "DRY_RUN"]


class AudioTrack(BaseModel):
    """Represents a selected background music or trending audio track."""

    audio_id: str
    source: AudioSource
    title: str
    artist: str = "Unknown"
    duration_ms: int = 8500
    mood_tags: list[str] = Field(default_factory=list)
    download_url: str | None = None
    preview_link: str | None = None
    local_path: str | None = None
    start_sec: float = 0.0
    lyric_snippet: str = ""


class AudioLyricAnalysis(BaseModel):
    """Gemini multimodal audio inspection selecting the best vocal lyric chorus."""

    quote_subject: str = ""
    song_lyric_subject: str = ""
    subject_match: bool = True
    has_singing_vocals: bool
    is_spoken_monologue: bool
    is_studio_or_clean_slowed_edit: bool = True
    is_amateur_cover_or_remix: bool = False
    audio_quality_score: float = 8.0
    mood_fit_score: float
    best_start_sec: float = 0.0
    lyric_snippet: str = ""
    reasoning: str = ""
    approved: bool = False


class TrendBrief(BaseModel):
    """Structured daily synthesis of Instagram and cultural trends."""

    date: str
    trending_themes: list[str] = Field(default_factory=list)
    winning_hook_patterns: list[str] = Field(default_factory=list)
    recommended_visual_vibes: list[str] = Field(default_factory=list)
    trending_audio_ids: list[str] = Field(default_factory=list)
    raw_sources_summary: str = ""


class QuoteCandidate(BaseModel):
    """A single complete Reel quote concept selected from Google-grounded sources."""

    pillar: Pillar
    hook: str = Field(
        description="Complete quote displayed all at once (supports \\n line breaks for couplets; <= 220 chars)"
    )
    payoff: str = Field(
        default="",
        description="Optional author attribution such as '— Jaun Elia' or '' for anonymous quotes (<= 60 chars)",
    )
    visual_prompt: str = Field(
        description="9:16 atmospheric scene prompt with dark center negative space and zero text"
    )
    video_search_query: str = Field(
        default="",
        description="2-3 simple stock-video keywords matching the quote's mood (e.g. 'rain night window')",
    )
    music_search_query: str = Field(
        default="",
        description="1-2 simple keywords to search Instagram /ig_audio matching this quote's mood (e.g. 'lofi', 'sad piano', 'bollywood lofi', 'acoustic')",
    )
    audio_mood: str = Field(description="2-3 word emotional audio mood phrase")
    caption: str = Field(description="Conversational line-1 question to trigger shares/comments")
    hashtags: list[str] = Field(default_factory=list, description="3 to 5 niche hashtags")
    style_preset: StylePreset = "dark_minimal"
    template: ReelTemplate = "minimal_single"


class CandidateBatch(BaseModel):
    """Batch of 3 candidate concepts generated in a single pass."""

    candidates: list[QuoteCandidate]


class CriticScore(BaseModel):
    """Evaluation scores (1-10) assigned by the strict Reels editor pass."""

    candidate_index: int
    scroll_stop: float
    anti_cliche: float
    shareability: float
    audio_visual_fit: float
    overall_score: float
    reasoning: str
    approved: bool


class CriticEvaluation(BaseModel):
    """Structured output from the Ruthless Critic Gate."""

    scores: list[CriticScore]
    best_index: int
    passed: bool


class ReelInsights(BaseModel):
    """Normalized Reel performance metrics fetched from Instagram Insights."""

    media_id: str
    views: int = 0
    reach: int = 0
    likes: int = 0
    shares: int = 0
    saved: int = 0
    avg_watch_time_ms: int = 0
    total_view_time_ms: int = 0
    replay_ratio: float = 0.0
    engagement_score: float = 0.0


class VisualScenePlan(BaseModel):
    """AI-planned sequence of distinct stock-video search queries for one quote Reel."""

    queries: list[str] = Field(
        default_factory=list,
        description="3 distinct 2-3 word English stock-video search queries progressing the quote's mood.",
    )


class VisualClipSelection(BaseModel):
    """AI-curated ranking of the best stock video candidates for a quote Reel."""

    selected_indices: list[int] = Field(
        default_factory=list,
        description="Zero-based candidate indices in exact playback order (Clip 1 -> Clip 2 -> Clip 3).",
    )
    reasoning: str = Field(default="", description="Brief rationale for why these clips fit the quote & song.")


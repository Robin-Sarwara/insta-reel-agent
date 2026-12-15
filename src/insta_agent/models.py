"""Pydantic v2 domain models for the Instagram Quote-Reel Agent."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

Pillar = Literal["motivational", "emotional", "heartbreak", "nostalgia", "travel", "love", "betrayal", "relatable", "sarcasm", "peace", "lyrics"]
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
ReelTemplate = Literal["minimal_single", "scenic_montage", "black_drop", "cinema_letterbox", "rapid_list", "lyric_sync"]
AudioSource = Literal["ig_audio", "itunes", "deezer", "local", "synthetic"]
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


class WordTiming(BaseModel):
    """Exact single-word timestamp within a sung lyric clip."""

    start_sec: float = Field(description="Exact word start in seconds relative to clip start")
    end_sec: float = Field(description="Exact word end in seconds relative to clip start")
    word: str = Field(description="Single Romanized/English word (zero Devanagari)")


class LyricCue(BaseModel):
    """Single timestamped lyric phrase extracted from an audio slice."""

    start_sec: float = Field(description="Start offset in seconds within the sliced audio window (>= 0.0)")
    end_sec: float = Field(description="End offset in seconds within the sliced audio window")
    text: str = Field(description="Short 2-7 word lyric line in Romanized Hinglish or English (zero Devanagari)")
    words: list[WordTiming] = Field(
        default_factory=list,
        description="Exact word-by-word timestamps matching `text`",
    )


class SyncedLyricsPlan(BaseModel):
    """Timestamped sung lyrics + matching scenic visuals extracted from an audio track."""

    intro_pov: str = Field(
        default="",
        description="Optional short aesthetic intro shown during instrumental opening >= 1.8s (e.g. 'Pov: some songs just feel like peace')",
    )
    cues: list[LyricCue] = Field(default_factory=list, description="3 to 7 chronological sung lyric cues")
    visual_mood: str = Field(default="", description="2-4 word aesthetic visual mood")
    video_search_queries: list[str] = Field(
        default_factory=list,
        description="3 to 4 lush nature/aesthetic English stock-video queries matching the song's feel",
    )
    caption: str = Field(default="", description="1-2 line warm aesthetic Instagram caption + save/DM CTA")
    hashtags: list[str] = Field(default_factory=list, description="4 to 5 niche hashtags without '#'")


class SungLyricsDraft(BaseModel):
    """Text-only verbatim lyrics heard in a clip prior to acoustic MMS-300M forced alignment."""

    lines: list[str] = Field(
        default_factory=list,
        description="Exact verbatim sung lyric lines heard in the clip (3-6 words per line, Romanized Hinglish or English, zero Devanagari)",
    )
    visual_mood: str = Field(default="", description="2-4 word serene nature aesthetic visual mood")
    video_search_queries: list[str] = Field(
        default_factory=list,
        description="4 lush nature stock-video queries (zero humans)",
    )
    caption: str = Field(default="", description="1-2 line warm aesthetic Instagram caption + save/tag CTA")
    hashtags: list[str] = Field(default_factory=list, description="4 to 5 niche hashtags without '#'")


class VerbatimLyricsDraft(BaseModel):
    """Full-clip verbatim transcript + clean split lines produced by LyricTranscriberAgent."""

    raw_transcript: str = Field(
        default="",
        description="Complete continuous word-for-word transcript of everything sung from 0.0s to end of clip in Romanized Hinglish or English (zero Devanagari)",
    )
    lines: list[str] = Field(
        default_factory=list,
        description="All sung lyric phrases in chronological order (2-5 words per line, Romanized Hinglish or English, zero Devanagari — include every line sung)",
    )
    visual_mood: str = Field(default="", description="2-4 word aesthetic visual mood")
    video_search_queries: list[str] = Field(
        default_factory=list,
        description="4 atmospheric nature/aesthetic stock-video queries (zero humans/costumes)",
    )
    caption: str = Field(default="", description="1-2 line warm poetic Instagram caption + save/tag CTA")
    hashtags: list[str] = Field(default_factory=list, description="4 to 5 niche hashtags without '#'")



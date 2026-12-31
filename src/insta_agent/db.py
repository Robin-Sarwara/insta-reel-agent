"""SQLite state machine, trend cache, quota tracking, and insights history."""

from __future__ import annotations

import json
import random
import re
import sqlite3
from collections import Counter
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Iterator, Sequence

from insta_agent.models import AudioTrack, Pillar, QuoteCandidate, ReelInsights, ReelStatus, TrendBrief

ALL_PILLARS: tuple[Pillar, ...] = (
    "motivational",
    "emotional",
    "heartbreak",
    "nostalgia",
    "love",
    "travel",
    "betrayal",
    "relatable",
    "sarcasm",
    "peace",
    "lyrics",
)


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class Database:
    """Lightweight SQLite store with WAL mode for the autonomous Reel agent."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path, timeout=30.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS trend_briefs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    brief_json TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS reels (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    pillar TEXT NOT NULL,
                    style_preset TEXT NOT NULL,
                    status TEXT NOT NULL,
                    hook TEXT NOT NULL,
                    payoff TEXT NOT NULL,
                    visual_prompt TEXT NOT NULL,
                    caption TEXT NOT NULL,
                    hashtags_json TEXT NOT NULL,
                    audio_source TEXT,
                    audio_id TEXT,
                    audio_title TEXT,
                    critic_score REAL,
                    video_path TEXT,
                    cover_path TEXT,
                    ig_container_id TEXT,
                    ig_media_id TEXT,
                    is_trial INTEGER NOT NULL DEFAULT 1,
                    error_message TEXT,
                    trend_brief_id INTEGER REFERENCES trend_briefs(id)
                );

                CREATE TABLE IF NOT EXISTS audio_catalog (
                    audio_id TEXT PRIMARY KEY,
                    source TEXT NOT NULL,
                    title TEXT NOT NULL,
                    artist TEXT NOT NULL,
                    duration_ms INTEGER NOT NULL,
                    mood_tags_json TEXT NOT NULL,
                    download_url TEXT,
                    first_seen_at TEXT NOT NULL,
                    last_seen_at TEXT NOT NULL,
                    last_used_at TEXT
                );

                CREATE TABLE IF NOT EXISTS hashtag_queries (
                    hashtag TEXT PRIMARY KEY,
                    ig_hashtag_id TEXT,
                    last_queried_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS pillar_weights (
                    pillar TEXT PRIMARY KEY,
                    weight REAL NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS reel_insights (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    reel_id INTEGER NOT NULL REFERENCES reels(id),
                    ig_media_id TEXT NOT NULL,
                    fetched_at TEXT NOT NULL,
                    views INTEGER NOT NULL,
                    reach INTEGER NOT NULL,
                    shares INTEGER NOT NULL,
                    saved INTEGER NOT NULL,
                    avg_watch_time_ms INTEGER NOT NULL,
                    total_view_time_ms INTEGER NOT NULL,
                    score REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS daily_usage (
                    usage_date TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    count INTEGER NOT NULL DEFAULT 0,
                    PRIMARY KEY (usage_date, provider)
                );

                CREATE TABLE IF NOT EXISTS taste_feedback (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    pillar TEXT NOT NULL,
                    hook TEXT NOT NULL,
                    payoff TEXT NOT NULL DEFAULT '',
                    liked INTEGER NOT NULL
                );

                CREATE TABLE IF NOT EXISTS song_taste_feedback (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    pillar TEXT NOT NULL,
                    audio_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    artist TEXT NOT NULL DEFAULT '',
                    search_query TEXT NOT NULL DEFAULT '',
                    liked INTEGER NOT NULL
                );

                CREATE TABLE IF NOT EXISTS drive_edit_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    folder_id TEXT NOT NULL,
                    folder_name TEXT NOT NULL,
                    category_name TEXT NOT NULL,
                    edit_style TEXT NOT NULL,
                    destination TEXT NOT NULL DEFAULT 'telegram',
                    music_title TEXT NOT NULL DEFAULT '',
                    video_path TEXT NOT NULL DEFAULT ''
                );

                CREATE TABLE IF NOT EXISTS edit_pattern_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    category_name TEXT NOT NULL DEFAULT '',
                    subject_name TEXT NOT NULL DEFAULT '',
                    base_engine TEXT NOT NULL,
                    base_style TEXT NOT NULL,
                    timeline_pattern TEXT NOT NULL,
                    hero_skill TEXT NOT NULL DEFAULT '',
                    polish_skill TEXT NOT NULL DEFAULT '',
                    skills_json TEXT NOT NULL DEFAULT '[]',
                    pattern_signature TEXT NOT NULL,
                    ig_media_id TEXT NOT NULL DEFAULT '',
                    video_path TEXT NOT NULL DEFAULT '',
                    user_rating TEXT NOT NULL DEFAULT '',
                    user_review TEXT NOT NULL DEFAULT '',
                    rated_at TEXT NOT NULL DEFAULT ''
                );

                CREATE TABLE IF NOT EXISTS edit_taste_lessons (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    pattern_id INTEGER,
                    rating TEXT NOT NULL DEFAULT '',
                    category_name TEXT NOT NULL DEFAULT '',
                    base_style TEXT NOT NULL DEFAULT '',
                    hero_skill TEXT NOT NULL DEFAULT '',
                    polish_skill TEXT NOT NULL DEFAULT '',
                    timeline_pattern TEXT NOT NULL DEFAULT '',
                    raw_review TEXT NOT NULL DEFAULT '',
                    distilled_rule TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS learned_edit_recipes (
                    recipe_id TEXT PRIMARY KEY,
                    updated_at TEXT NOT NULL,
                    title TEXT NOT NULL,
                    description TEXT NOT NULL,
                    media_mode TEXT NOT NULL DEFAULT 'photos',
                    subject_types_json TEXT NOT NULL DEFAULT '["car"]',
                    energy_level TEXT NOT NULL DEFAULT 'hype_aggressive',
                    base_engine TEXT NOT NULL DEFAULT 'viral_vfx',
                    base_style TEXT NOT NULL,
                    grade_mode TEXT NOT NULL DEFAULT 'dark_cinema',
                    flutter_intensity TEXT NOT NULL DEFAULT 'medium',
                    preferred_hero_skills_json TEXT NOT NULL DEFAULT '[]',
                    preferred_polish_skills_json TEXT NOT NULL DEFAULT '[]',
                    performance_score REAL NOT NULL DEFAULT 1.0
                );

                CREATE TABLE IF NOT EXISTS studio_projects (
                    project_id TEXT PRIMARY KEY,
                    stage TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    state_path TEXT NOT NULL,
                    output_video_path TEXT NOT NULL DEFAULT '',
                    qa_score REAL,
                    total_cost_usd REAL NOT NULL DEFAULT 0.0,
                    error_message TEXT NOT NULL DEFAULT ''
                );

                CREATE TABLE IF NOT EXISTS studio_stage_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    project_id TEXT NOT NULL,
                    from_stage TEXT,
                    to_stage TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    reason TEXT NOT NULL DEFAULT '',
                    detail TEXT NOT NULL DEFAULT ''
                );

                CREATE TABLE IF NOT EXISTS studio_analysis_cache (
                    cache_key TEXT PRIMARY KEY,
                    sha256 TEXT NOT NULL,
                    analysis_type TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS music_feedback_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    reel_id INTEGER,
                    date_str TEXT NOT NULL DEFAULT '',
                    file_name TEXT NOT NULL DEFAULT '',
                    pillar TEXT NOT NULL DEFAULT '',
                    quote TEXT NOT NULL DEFAULT '',
                    caption TEXT NOT NULL DEFAULT '',
                    mood_hint TEXT NOT NULL DEFAULT '',
                    search_query TEXT NOT NULL DEFAULT '',
                    audio_id TEXT NOT NULL DEFAULT '',
                    audio_title TEXT NOT NULL DEFAULT '',
                    audio_artist TEXT NOT NULL DEFAULT '',
                    audio_source TEXT NOT NULL DEFAULT '',
                    permalink TEXT NOT NULL DEFAULT '',
                    user_rating TEXT NOT NULL DEFAULT '',
                    user_review TEXT NOT NULL DEFAULT '',
                    suggested_song TEXT NOT NULL DEFAULT '',
                    rated_at TEXT NOT NULL DEFAULT ''
                );

                CREATE TABLE IF NOT EXISTS music_taste_lessons (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    feedback_id INTEGER,
                    rating TEXT NOT NULL DEFAULT '',
                    pillar TEXT NOT NULL DEFAULT '',
                    quote_excerpt TEXT NOT NULL DEFAULT '',
                    chosen_song TEXT NOT NULL DEFAULT '',
                    suggested_song TEXT NOT NULL DEFAULT '',
                    raw_review TEXT NOT NULL DEFAULT '',
                    distilled_rule TEXT NOT NULL
                );
                """
            )
            # Idempotent column migrations for existing DBs
            existing_cols = {
                str(r["name"])
                for r in conn.execute("PRAGMA table_info(reels)").fetchall()
            }
            for col_name, col_def in (
                ("has_voice", "INTEGER NOT NULL DEFAULT 0"),
                ("voice_name", "TEXT"),
                ("voice_engine", "TEXT"),
                ("template", "TEXT NOT NULL DEFAULT 'minimal_single'"),
                ("visual_clip_ids_json", "TEXT NOT NULL DEFAULT '[]'"),
            ):
                if col_name not in existing_cols:
                    conn.execute(f"ALTER TABLE reels ADD COLUMN {col_name} {col_def}")

            insight_cols = {
                str(r["name"])
                for r in conn.execute("PRAGMA table_info(reel_insights)").fetchall()
            }
            if "likes" not in insight_cols:
                conn.execute("ALTER TABLE reel_insights ADD COLUMN likes INTEGER NOT NULL DEFAULT 0")

            pat_cols = {
                str(r["name"])
                for r in conn.execute("PRAGMA table_info(edit_pattern_history)").fetchall()
            }
            for col_name, col_def in (
                ("user_rating", "TEXT NOT NULL DEFAULT ''"),
                ("user_review", "TEXT NOT NULL DEFAULT ''"),
                ("rated_at", "TEXT NOT NULL DEFAULT ''"),
            ):
                if col_name not in pat_cols:
                    conn.execute(f"ALTER TABLE edit_pattern_history ADD COLUMN {col_name} {col_def}")

            now = utc_now_iso()
            for pillar in ALL_PILLARS:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO pillar_weights (pillar, weight, updated_at)
                    VALUES (?, ?, ?)
                    """,
                    (pillar, 1.0 / len(ALL_PILLARS), now),
                )

    # --- Trend Briefs ---

    def save_trend_brief(self, brief: TrendBrief) -> int:
        with self._connect() as conn:
            cur = conn.execute(
                "INSERT INTO trend_briefs (created_at, brief_json) VALUES (?, ?)",
                (utc_now_iso(), brief.model_dump_json()),
            )
            return int(cur.lastrowid)

    def get_latest_trend_brief(self) -> tuple[int, TrendBrief] | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT id, brief_json FROM trend_briefs ORDER BY id DESC LIMIT 1"
            ).fetchone()
            if not row:
                return None
            return int(row["id"]), TrendBrief.model_validate_json(row["brief_json"])

    # --- Reels State Machine ---

    def create_reel(
        self,
        candidate: QuoteCandidate,
        audio: AudioTrack,
        critic_score: float,
        is_trial: bool = True,
        trend_brief_id: int | None = None,
        status: ReelStatus = "IDEATED",
        has_voice: bool = False,
        voice_name: str | None = None,
        voice_engine: str | None = None,
    ) -> int:
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO reels (
                    created_at, pillar, style_preset, template, status, hook, payoff,
                    visual_prompt, caption, hashtags_json, audio_source,
                    audio_id, audio_title, critic_score, is_trial, trend_brief_id,
                    has_voice, voice_name, voice_engine
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    utc_now_iso(),
                    candidate.pillar,
                    candidate.style_preset,
                    candidate.template,
                    status,
                    candidate.hook,
                    candidate.payoff,
                    candidate.visual_prompt,
                    candidate.caption,
                    json.dumps(candidate.hashtags),
                    audio.source,
                    audio.audio_id,
                    audio.title,
                    critic_score,
                    1 if is_trial else 0,
                    trend_brief_id,
                    1 if has_voice else 0,
                    voice_name,
                    voice_engine,
                ),
            )
            return int(cur.lastrowid)

    def update_reel(
        self,
        reel_id: int,
        *,
        status: ReelStatus | None = None,
        video_path: str | None = None,
        cover_path: str | None = None,
        ig_container_id: str | None = None,
        ig_media_id: str | None = None,
        is_trial: int | None = None,
        error_message: str | None = None,
        voice_name: str | None = None,
        voice_engine: str | None = None,
        caption: str | None = None,
        hashtags_json: str | None = None,
        visual_clip_ids_json: str | None = None,
    ) -> None:
        fields: list[str] = []
        values: list[object] = []
        updates = {
            "status": status,
            "video_path": video_path,
            "cover_path": cover_path,
            "ig_container_id": ig_container_id,
            "ig_media_id": ig_media_id,
            "is_trial": is_trial,
            "error_message": error_message,
            "voice_name": voice_name,
            "voice_engine": voice_engine,
            "caption": caption,
            "hashtags_json": hashtags_json,
            "visual_clip_ids_json": visual_clip_ids_json,
        }
        for col, val in updates.items():
            if val is not None:
                fields.append(f"{col} = ?")
                values.append(val)
        if not fields:
            return
        values.append(reel_id)
        with self._connect() as conn:
            conn.execute(f"UPDATE reels SET {', '.join(fields)} WHERE id = ?", values)

    def get_reel(self, reel_id: int) -> dict | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM reels WHERE id = ?", (reel_id,)).fetchone()
            return dict(row) if row else None

    def get_recent_reels(self, limit: int = 10) -> list[dict]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM reels ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
            return [dict(r) for r in rows]

    def get_last_quotes(self, limit: int = 50) -> list[tuple[str, str]]:
        """Return (hook, payoff) pairs for non-failed recent reels to prevent repetition."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT hook, payoff FROM reels
                WHERE status != 'FAILED'
                ORDER BY id DESC LIMIT ?
                """,
                (limit,),
            ).fetchall()
            return [(str(r["hook"]), str(r["payoff"])) for r in rows]

    def get_recent_styles_and_templates(self, limit: int = 4) -> tuple[list[str], list[str]]:
        """Return recent `style_preset` and `template` values from non-failed Reels for rotation."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT style_preset, COALESCE(template, 'minimal_single') AS template
                FROM reels
                WHERE status != 'FAILED'
                ORDER BY id DESC LIMIT ?
                """,
                (limit,),
            ).fetchall()
            return (
                [str(r["style_preset"]) for r in rows if r["style_preset"]],
                [str(r["template"]) for r in rows if r["template"]],
            )

    def record_reel_visual_clips(self, reel_id: int, clip_ids: Sequence[str]) -> None:
        """Persist canonical visual clip IDs used to render `reel_id` for anti-repeat tracking."""
        cleaned = [str(cid).strip() for cid in clip_ids if str(cid).strip()]
        self.update_reel(reel_id, visual_clip_ids_json=json.dumps(cleaned))

    def get_recent_video_ids(self, last_n_reels: int = 20) -> set[str]:
        """Return canonical clip IDs used in the last `last_n_reels` non-failed Reels."""
        if last_n_reels <= 0:
            return set()
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT visual_clip_ids_json FROM reels
                WHERE status != 'FAILED'
                  AND COALESCE(visual_clip_ids_json, '[]') != '[]'
                ORDER BY id DESC
                LIMIT ?
                """,
                (last_n_reels,),
            ).fetchall()
        used: set[str] = set()
        for row in rows:
            try:
                items = json.loads(str(row["visual_clip_ids_json"] or "[]"))
                if isinstance(items, list):
                    for item in items:
                        val = str(item).strip()
                        if val:
                            used.add(val)
            except (ValueError, TypeError):
                continue
        return used

    def get_published_reels_since(self, days: int = 14) -> list[dict]:
        cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM reels
                WHERE status = 'PUBLISHED' AND ig_media_id IS NOT NULL AND created_at >= ?
                ORDER BY id DESC
                """,
                (cutoff,),
            ).fetchall()
            return [dict(r) for r in rows]

    def should_use_voice(self, voice_ratio: float = 0.5) -> bool:
        """Balance voiceover vs. music-only Reels cleanly according to `voice_ratio`."""
        if voice_ratio <= 0.0:
            return False
        if voice_ratio >= 1.0:
            return True
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT has_voice FROM reels
                WHERE status != 'FAILED'
                ORDER BY id DESC LIMIT 20
                """
            ).fetchall()
        if not rows:
            return True
        voice_count = sum(1 for r in rows if int(r["has_voice"] or 0) == 1)
        return (voice_count / len(rows)) < voice_ratio

    # --- Daily Free-Tier Safety Quota ---

    def get_daily_usage(self, provider: str) -> int:
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        with self._connect() as conn:
            row = conn.execute(
                "SELECT count FROM daily_usage WHERE usage_date = ? AND provider = ?",
                (today, provider),
            ).fetchone()
            return int(row["count"]) if row else 0

    def increment_daily_usage(self, provider: str) -> int:
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO daily_usage (usage_date, provider, count)
                VALUES (?, ?, 1)
                ON CONFLICT(usage_date, provider) DO UPDATE SET
                    count = daily_usage.count + 1
                """,
                (today, provider),
            )
            row = conn.execute(
                "SELECT count FROM daily_usage WHERE usage_date = ? AND provider = ?",
                (today, provider),
            ).fetchone()
            return int(row["count"]) if row else 1

    # --- Audio Catalog ---

    def upsert_audio_tracks(self, tracks: list[AudioTrack]) -> None:
        now = utc_now_iso()
        with self._connect() as conn:
            for t in tracks:
                conn.execute(
                    """
                    INSERT INTO audio_catalog (
                        audio_id, source, title, artist, duration_ms,
                        mood_tags_json, download_url, first_seen_at, last_seen_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(audio_id) DO UPDATE SET
                        title = excluded.title,
                        artist = excluded.artist,
                        duration_ms = excluded.duration_ms,
                        mood_tags_json = CASE
                            WHEN excluded.mood_tags_json != '[]' THEN excluded.mood_tags_json
                            ELSE audio_catalog.mood_tags_json
                        END,
                        download_url = COALESCE(excluded.download_url, audio_catalog.download_url),
                        last_seen_at = excluded.last_seen_at
                    """,
                    (
                        t.audio_id,
                        t.source,
                        t.title,
                        t.artist,
                        t.duration_ms,
                        json.dumps(t.mood_tags),
                        t.download_url,
                        now,
                        now,
                    ),
                )

    def get_available_audio(self, min_duration_ms: int = 8000, cooldown_days: int = 14) -> list[AudioTrack]:
        cutoff = (datetime.now(timezone.utc) - timedelta(days=cooldown_days)).isoformat()
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM audio_catalog
                WHERE duration_ms >= ?
                  AND (last_used_at IS NULL OR last_used_at < ?)
                ORDER BY first_seen_at DESC, last_seen_at DESC
                LIMIT 30
                """,
                (min_duration_ms, cutoff),
            ).fetchall()
            return [
                AudioTrack(
                    audio_id=str(r["audio_id"]),
                    source=r["source"],
                    title=str(r["title"]),
                    artist=str(r["artist"]),
                    duration_ms=int(r["duration_ms"]),
                    mood_tags=json.loads(r["mood_tags_json"] or "[]"),
                    download_url=r["download_url"],
                )
                for r in rows
            ]

    def mark_audio_used(self, audio_id: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "UPDATE audio_catalog SET last_used_at = ? WHERE audio_id = ?",
                (utc_now_iso(), audio_id),
            )

    def get_recent_audio_ids(self, limit: int = 12) -> set[str]:
        """Return audio_ids used in the most recent non-failed Reels to avoid back-to-back repeats."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT DISTINCT audio_id FROM reels
                WHERE status != 'FAILED' AND audio_id IS NOT NULL AND audio_id != ''
                ORDER BY id DESC LIMIT ?
                """,
                (limit,),
            ).fetchall()
            return {str(r["audio_id"]) for r in rows if r["audio_id"]}

    def get_recent_audio_titles(self, limit: int = 10) -> list[str]:
        """Return audio titles used in the most recent non-failed Reels for song-family dedup."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT audio_title FROM reels
                WHERE status != 'FAILED' AND audio_title IS NOT NULL AND audio_title != ''
                ORDER BY id DESC LIMIT ?
                """,
                (limit,),
            ).fetchall()
            return [str(r["audio_title"]).strip() for r in rows if str(r["audio_title"] or "").strip()]

    # --- Hashtag Quota Guard (30 unique hashtags per rolling 7 days) ---

    def can_query_hashtag(self, hashtag: str, max_per_7_days: int = 30) -> bool:
        tag = hashtag.strip().lstrip("#").lower()
        cutoff = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat()
        with self._connect() as conn:
            existing = conn.execute(
                "SELECT last_queried_at FROM hashtag_queries WHERE hashtag = ?",
                (tag,),
            ).fetchone()
            if existing and str(existing["last_queried_at"]) >= cutoff:
                return True  # Already occupies a slot in current 7-day window
            count_row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM hashtag_queries WHERE last_queried_at >= ?",
                (cutoff,),
            ).fetchone()
            return int(count_row["cnt"]) < max_per_7_days

    def record_hashtag_query(self, hashtag: str, ig_hashtag_id: str | None = None) -> None:
        tag = hashtag.strip().lstrip("#").lower()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO hashtag_queries (hashtag, ig_hashtag_id, last_queried_at)
                VALUES (?, ?, ?)
                ON CONFLICT(hashtag) DO UPDATE SET
                    ig_hashtag_id = COALESCE(excluded.ig_hashtag_id, hashtag_queries.ig_hashtag_id),
                    last_queried_at = excluded.last_queried_at
                """,
                (tag, ig_hashtag_id, utc_now_iso()),
            )

    def get_cached_hashtag_id(self, hashtag: str) -> str | None:
        tag = hashtag.strip().lstrip("#").lower()
        with self._connect() as conn:
            row = conn.execute(
                "SELECT ig_hashtag_id FROM hashtag_queries WHERE hashtag = ?", (tag,)
            ).fetchone()
            return str(row["ig_hashtag_id"]) if row and row["ig_hashtag_id"] else None

    # --- Pillar Weights & Insights ---

    def get_pillar_weights(self) -> dict[Pillar, float]:
        with self._connect() as conn:
            rows = conn.execute("SELECT pillar, weight FROM pillar_weights").fetchall()
            weights: dict[Pillar, float] = {p: 1.0 / len(ALL_PILLARS) for p in ALL_PILLARS}
            for r in rows:
                p = str(r["pillar"])
                if p in ALL_PILLARS:
                    weights[p] = float(r["weight"])  # type: ignore[index]
            return weights

    def update_pillar_weights(self, raw_scores: dict[Pillar, float], min_floor: float = 0.05) -> dict[Pillar, float]:
        """Normalize pillar weights while preserving a strict minimum floor per pillar."""
        n = len(ALL_PILLARS)
        if min_floor * n >= 1.0:
            raise ValueError("min_floor * number of pillars must be < 1.0")

        positive = {p: max(float(raw_scores.get(p, 0.0)), 0.01) for p in ALL_PILLARS}
        total = sum(positive.values())
        distributable = 1.0 - min_floor * n
        normalized: dict[Pillar, float] = {
            p: round(min_floor + distributable * (positive[p] / total), 4) for p in ALL_PILLARS
        }

        now = utc_now_iso()
        with self._connect() as conn:
            for p, w in normalized.items():
                conn.execute(
                    """
                    INSERT INTO pillar_weights (pillar, weight, updated_at)
                    VALUES (?, ?, ?)
                    ON CONFLICT(pillar) DO UPDATE SET
                        weight = excluded.weight,
                        updated_at = excluded.updated_at
                    """,
                    (p, w, now),
                )
        return normalized

    def pick_weighted_pillar(
        self,
        rng: random.Random | None = None,
        allowed_pillars: Sequence[Pillar] | None = None,
    ) -> Pillar:
        weights = self.get_pillar_weights()
        chooser = rng or random
        if allowed_pillars:
            pillars = [p for p in allowed_pillars if p in ALL_PILLARS] or list(ALL_PILLARS)
        else:
            pillars = list(ALL_PILLARS)
        probs = [weights[p] for p in pillars]
        return chooser.choices(pillars, weights=probs, k=1)[0]

    def save_reel_insights(self, reel_id: int, insights: ReelInsights) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO reel_insights (
                    reel_id, ig_media_id, fetched_at, views, reach, likes, shares,
                    saved, avg_watch_time_ms, total_view_time_ms, score
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    reel_id,
                    insights.media_id,
                    utc_now_iso(),
                    insights.views,
                    insights.reach,
                    insights.likes,
                    insights.shares,
                    insights.saved,
                    insights.avg_watch_time_ms,
                    insights.total_view_time_ms,
                    insights.engagement_score,
                ),
            )

    def get_top_winning_quotes(self, min_reach: int = 50, limit: int = 5) -> list[dict]:
        """Return top-performing Reels exceeding min_reach to guide weekly LLM prompts."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT r.id, r.pillar, r.style_preset, r.hook, r.payoff, r.caption,
                       r.audio_title, ri.views, ri.reach, ri.likes, ri.shares, ri.saved, ri.score
                FROM reel_insights ri
                JOIN reels r ON r.id = ri.reel_id
                WHERE ri.reach >= ?
                  AND ri.id IN (
                      SELECT MAX(id) FROM reel_insights GROUP BY reel_id
                  )
                ORDER BY ri.score DESC, ri.views DESC
                LIMIT ?
                """,
                (min_reach, limit),
            ).fetchall()
            return [dict(r) for r in rows]

    def get_top_performing_songs(self, min_reach: int = 50, limit: int = 6) -> list[dict]:
        """Return top-performing Instagram songs ranked by Reel insights score & views."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT r.audio_id, r.audio_title, r.pillar,
                       ri.views, ri.reach, ri.likes, ri.shares, ri.saved, ri.score
                FROM reel_insights ri
                JOIN reels r ON r.id = ri.reel_id
                WHERE ri.reach >= ?
                  AND r.audio_title IS NOT NULL
                  AND r.audio_title != ''
                  AND ri.id IN (
                      SELECT MAX(id) FROM reel_insights GROUP BY reel_id
                  )
                ORDER BY ri.score DESC, ri.views DESC
                LIMIT ?
                """,
                (min_reach, limit),
            ).fetchall()
            return [dict(r) for r in rows]

    # --- 50-Pick Taste Memory ---

    def record_taste_feedback(
        self,
        pillar: Pillar,
        hook: str,
        payoff: str = "",
        *,
        liked: bool = True,
        max_per_bucket: int = 50,
    ) -> None:
        """Persist a liked/rejected quote pick and keep only the newest `max_per_bucket` entries."""
        liked_int = 1 if liked else 0
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO taste_feedback (created_at, pillar, hook, payoff, liked)
                VALUES (?, ?, ?, ?, ?)
                """,
                (utc_now_iso(), pillar, hook.strip(), payoff.strip(), liked_int),
            )
            conn.execute(
                """
                DELETE FROM taste_feedback
                WHERE liked = ? AND id NOT IN (
                    SELECT id FROM taste_feedback
                    WHERE liked = ?
                    ORDER BY id DESC
                    LIMIT ?
                )
                """,
                (liked_int, liked_int, max_per_bucket),
            )

    def get_taste_profile(
        self,
        pillar: Pillar | None = None,
        *,
        liked_limit: int = 8,
        disliked_limit: int = 5,
    ) -> dict[str, list[str]]:
        """Return compact liked/disliked taste examples prioritizing matching pillar."""
        def _fmt(row: sqlite3.Row) -> str:
            h = str(row["hook"]).replace("\n", " ").strip()
            p = str(row["payoff"] or "").replace("\n", " ").strip()
            body = f"{h} -> {p}" if p else h
            return f"[{row['pillar']}] {body}"

        with self._connect() as conn:
            liked_rows = conn.execute(
                "SELECT pillar, hook, payoff FROM taste_feedback WHERE liked = 1 ORDER BY id DESC LIMIT 50"
            ).fetchall()
            disliked_rows = conn.execute(
                "SELECT pillar, hook, payoff FROM taste_feedback WHERE liked = 0 ORDER BY id DESC LIMIT 50"
            ).fetchall()

        if pillar:
            liked_rows.sort(key=lambda r: 0 if str(r["pillar"]) == pillar else 1)
            disliked_rows.sort(key=lambda r: 0 if str(r["pillar"]) == pillar else 1)

        return {
            "liked": [_fmt(r) for r in liked_rows[:liked_limit]],
            "disliked": [_fmt(r) for r in disliked_rows[:disliked_limit]],
        }

    # --- 50-Pick Song Taste Memory ---

    def record_song_taste_feedback(
        self,
        pillar: Pillar,
        audio_id: str,
        title: str,
        artist: str = "",
        search_query: str = "",
        *,
        liked: bool = True,
        max_per_bucket: int = 50,
    ) -> None:
        """Persist a liked/skipped IG song pick and keep only the newest `max_per_bucket` entries."""
        liked_int = 1 if liked else 0
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO song_taste_feedback (created_at, pillar, audio_id, title, artist, search_query, liked)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    utc_now_iso(),
                    pillar,
                    audio_id.strip(),
                    title.strip(),
                    artist.strip(),
                    search_query.strip(),
                    liked_int,
                ),
            )
            conn.execute(
                """
                DELETE FROM song_taste_feedback
                WHERE liked = ? AND id NOT IN (
                    SELECT id FROM song_taste_feedback
                    WHERE liked = ?
                    ORDER BY id DESC
                    LIMIT ?
                )
                """,
                (liked_int, liked_int, max_per_bucket),
            )

    def get_song_taste_profile(
        self,
        pillar: Pillar | None = None,
        *,
        liked_limit: int = 8,
        disliked_limit: int = 5,
    ) -> dict[str, list[str]]:
        """Return compact liked/skipped songs and favorite search queries prioritizing matching pillar."""
        def _fmt(row: sqlite3.Row) -> str:
            title = str(row["title"]).strip()
            artist = str(row["artist"] or "").strip()
            q = str(row["search_query"] or "").strip()
            base = f"[{row['pillar']}] {title}"
            if artist and artist.lower() != "unknown":
                base += f" - {artist}"
            if q:
                base += f" (query: {q})"
            return base

        with self._connect() as conn:
            liked_rows = conn.execute(
                "SELECT id, pillar, title, artist, search_query FROM song_taste_feedback WHERE liked = 1 ORDER BY id DESC LIMIT 50"
            ).fetchall()
            disliked_rows = conn.execute(
                "SELECT id, pillar, title, artist, search_query FROM song_taste_feedback WHERE liked = 0 ORDER BY id DESC LIMIT 50"
            ).fetchall()

        if pillar:
            liked_rows.sort(key=lambda r: (0 if str(r["pillar"]) == pillar else 1, -int(r["id"])))
            disliked_rows.sort(key=lambda r: (0 if str(r["pillar"]) == pillar else 1, -int(r["id"])))

        # Build deduplicated favorite_queries ranked by pillar match, frequency, and recency
        query_counts: Counter[str] = Counter()
        query_best: dict[str, tuple[int, int, str]] = {}
        for row in liked_rows:
            raw_q = str(row["search_query"] or "").strip()
            if not raw_q:
                raw_q = re.sub(r"[^a-zA-Z0-9\s]", "", str(row["title"] or "")).strip()
            words = raw_q.split()
            if not raw_q or len(raw_q) < 3 or len(words) > 5:
                continue
            key = raw_q.lower()
            query_counts[key] += 1
            pillar_score = 1 if (pillar and str(row["pillar"]) == pillar) else 0
            recency = int(row["id"])
            prev = query_best.get(key)
            if prev is None or (pillar_score, recency) > (prev[0], prev[1]):
                query_best[key] = (pillar_score, recency, raw_q)

        ranked_keys = sorted(
            query_best.keys(),
            key=lambda k: (query_best[k][0], query_counts[k], query_best[k][1]),
            reverse=True,
        )
        favorite_queries = [query_best[k][2] for k in ranked_keys[:4]]

        return {
            "liked": [_fmt(r) for r in liked_rows[:liked_limit]],
            "disliked": [_fmt(r) for r in disliked_rows[:disliked_limit]],
            "favorite_queries": favorite_queries,
        }

    # --- Google Drive Edit Queue History ---

    def record_drive_edit(
        self,
        *,
        folder_id: str,
        folder_name: str,
        category_name: str,
        edit_style: str,
        destination: str = "telegram",
        music_title: str = "",
        video_path: str = "",
    ) -> int:
        """Record a rendered Drive subject folder edit to prevent unintended duplicates."""
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO drive_edit_history (
                    created_at, folder_id, folder_name, category_name,
                    edit_style, destination, music_title, video_path
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    utc_now_iso(),
                    folder_id.strip(),
                    folder_name.strip(),
                    category_name.strip(),
                    edit_style.strip(),
                    destination.strip() or "telegram",
                    music_title.strip(),
                    video_path.strip(),
                ),
            )
            return int(cur.lastrowid)

    def get_edited_drive_folder_ids(self) -> set[str]:
        """Return all Drive subject folder IDs that have already been rendered."""
        with self._connect() as conn:
            rows = conn.execute("SELECT DISTINCT folder_id FROM drive_edit_history").fetchall()
        return {str(r["folder_id"]).strip() for r in rows if str(r["folder_id"]).strip()}

    def get_recent_edit_styles(self, limit: int = 8) -> list[str]:
        """Return most recently used viral edit style keys (newest first)."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT edit_style FROM drive_edit_history ORDER BY id DESC LIMIT ?",
                (max(1, int(limit)),),
            ).fetchall()
        return [str(r["edit_style"]).strip() for r in rows if str(r["edit_style"]).strip()]

    def get_recent_drive_categories(self, limit: int = 6) -> list[str]:
        """Return most recently used Drive category names (newest first)."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT category_name FROM drive_edit_history ORDER BY id DESC LIMIT ?",
                (max(1, int(limit)),),
            ).fetchall()
        return [str(r["category_name"]).strip() for r in rows if str(r["category_name"]).strip()]

    def get_drive_category_upload_stats(
        self,
        *,
        prefix: str = "edu_reel:",
        destination: str = "",
    ) -> dict[str, tuple[int, str]]:
        """Return `{stripped_lower_category: (upload_count, last_uploaded_at)}` for Drive history matching `prefix`."""
        sql = (
            "SELECT category_name, COUNT(*) AS cnt, MAX(created_at) AS last_at "
            "FROM drive_edit_history WHERE category_name LIKE ?"
        )
        params: list[object] = [f"{prefix}%"]
        if destination.strip():
            sql += " AND destination = ?"
            params.append(destination.strip())
        sql += " GROUP BY category_name"
        with self._connect() as conn:
            rows = conn.execute(sql, tuple(params)).fetchall()
        out: dict[str, tuple[int, str]] = {}
        for r in rows:
            raw_cat = str(r["category_name"] or "")
            key = raw_cat[len(prefix) :].strip().lower() if raw_cat.startswith(prefix) else raw_cat.strip().lower()
            if key:
                out[key] = (int(r["cnt"] or 0), str(r["last_at"] or ""))
        return out

    # --- Full Smart Vision Edit Pattern & Combo History ---

    def record_edit_pattern(
        self,
        *,
        category_name: str = "",
        subject_name: str = "",
        base_engine: str,
        base_style: str,
        timeline_pattern: str,
        hero_skill: str = "",
        polish_skill: str = "",
        skills: Sequence[str] = (),
        ig_media_id: str = "",
        video_path: str = "",
    ) -> int:
        """Persist the exact `(base_style | timeline_pattern | hero_skill | polish_skill)` pattern."""
        sig = f"{base_style.strip()}|{timeline_pattern.strip()}|{hero_skill.strip()}|{polish_skill.strip()}"
        clean_skills = [str(sk).strip() for sk in skills if str(sk).strip()]
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO edit_pattern_history (
                    created_at, category_name, subject_name, base_engine,
                    base_style, timeline_pattern, hero_skill, polish_skill,
                    skills_json, pattern_signature, ig_media_id, video_path
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    utc_now_iso(),
                    category_name.strip(),
                    subject_name.strip(),
                    base_engine.strip(),
                    base_style.strip(),
                    timeline_pattern.strip(),
                    hero_skill.strip(),
                    polish_skill.strip(),
                    json.dumps(clean_skills),
                    sig,
                    ig_media_id.strip(),
                    video_path.strip(),
                ),
            )
            return int(cur.lastrowid)

    def get_recent_edit_patterns(self, limit: int = 25) -> list[dict]:
        """Return newest-first stored Smart Vision edit patterns with parsed `skills` list."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM edit_pattern_history ORDER BY id DESC LIMIT ?",
                (max(1, int(limit)),),
            ).fetchall()
        out: list[dict] = []
        for r in rows:
            item = dict(r)
            try:
                parsed = json.loads(str(item.get("skills_json") or "[]"))
                item["skills"] = [str(x) for x in parsed] if isinstance(parsed, list) else []
            except (ValueError, TypeError):
                item["skills"] = []
            out.append(item)
        return out

    def get_recent_pattern_signatures(self, limit: int = 25) -> set[str]:
        """Return distinct recent canonical `pattern_signature` strings."""
        return {
            str(r["pattern_signature"]).strip()
            for r in self.get_recent_edit_patterns(limit=limit)
            if str(r.get("pattern_signature") or "").strip()
        }

    def get_edit_pattern(self, pattern_id: int) -> dict | None:
        """Fetch a single `edit_pattern_history` row by primary key."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM edit_pattern_history WHERE id = ?",
                (int(pattern_id),),
            ).fetchone()
        if row is None:
            return None
        item = dict(row)
        try:
            parsed = json.loads(str(item.get("skills_json") or "[]"))
            item["skills"] = [str(x) for x in parsed] if isinstance(parsed, list) else []
        except (ValueError, TypeError):
            item["skills"] = []
        return item

    def save_edit_rating(
        self,
        pattern_id: int,
        *,
        rating: str = "",
        review_text: str = "",
    ) -> dict | None:
        """Persist human rating (`excellent|good|average|worst`) and/or written review on an edit pattern."""
        existing = self.get_edit_pattern(pattern_id)
        if existing is None:
            return None
        clean_rating = (rating or "").strip().lower()
        clean_review = (review_text or "").strip()
        sets: list[str] = ["rated_at = ?"]
        params: list[object] = [utc_now_iso()]
        if clean_rating:
            sets.append("user_rating = ?")
            params.append(clean_rating)
        if clean_review:
            prev_rev = str(existing.get("user_review") or "").strip()
            merged_rev = f"{prev_rev} | {clean_review}".strip(" |") if (prev_rev and clean_review not in prev_rev) else clean_review
            sets.append("user_review = ?")
            params.append(merged_rev[:1200])
        params.append(int(pattern_id))
        with self._connect() as conn:
            conn.execute(
                f"UPDATE edit_pattern_history SET {', '.join(sets)} WHERE id = ?",
                params,
            )
        return self.get_edit_pattern(pattern_id)

    def add_edit_taste_lesson(
        self,
        *,
        pattern_id: int | None,
        rating: str = "",
        category_name: str = "",
        base_style: str = "",
        hero_skill: str = "",
        polish_skill: str = "",
        timeline_pattern: str = "",
        raw_review: str = "",
        distilled_rule: str,
    ) -> int:
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO edit_taste_lessons (
                    created_at, pattern_id, rating, category_name,
                    base_style, hero_skill, polish_skill, timeline_pattern,
                    raw_review, distilled_rule
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    utc_now_iso(),
                    pattern_id,
                    (rating or "").strip().lower(),
                    category_name.strip(),
                    base_style.strip(),
                    hero_skill.strip(),
                    polish_skill.strip(),
                    timeline_pattern.strip(),
                    (raw_review or "").strip()[:1000],
                    distilled_rule.strip()[:300],
                ),
            )
            return int(cur.lastrowid)

    def get_recent_taste_lessons(self, limit: int = 12) -> list[dict]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM edit_taste_lessons ORDER BY id DESC LIMIT ?",
                (max(1, int(limit)),),
            ).fetchall()
        return [dict(r) for r in rows]

    def upsert_learned_edit_recipe(
        self,
        *,
        recipe_id: str,
        title: str,
        description: str,
        media_mode: str = "photos",
        subject_types: Sequence[str] = ("car",),
        energy_level: str = "hype_aggressive",
        base_engine: str = "viral_vfx",
        base_style: str,
        grade_mode: str = "dark_cinema",
        flutter_intensity: str = "medium",
        preferred_hero_skills: Sequence[str] = (),
        preferred_polish_skills: Sequence[str] = (),
        performance_score: float = 1.0,
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO learned_edit_recipes (
                    recipe_id, updated_at, title, description, media_mode,
                    subject_types_json, energy_level, base_engine, base_style,
                    grade_mode, flutter_intensity, preferred_hero_skills_json,
                    preferred_polish_skills_json, performance_score
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(recipe_id) DO UPDATE SET
                    updated_at = excluded.updated_at,
                    title = excluded.title,
                    description = excluded.description,
                    media_mode = excluded.media_mode,
                    subject_types_json = excluded.subject_types_json,
                    energy_level = excluded.energy_level,
                    base_engine = excluded.base_engine,
                    base_style = excluded.base_style,
                    grade_mode = excluded.grade_mode,
                    flutter_intensity = excluded.flutter_intensity,
                    preferred_hero_skills_json = excluded.preferred_hero_skills_json,
                    preferred_polish_skills_json = excluded.preferred_polish_skills_json,
                    performance_score = excluded.performance_score
                """,
                (
                    recipe_id.strip(),
                    utc_now_iso(),
                    title.strip()[:120],
                    description.strip()[:600],
                    media_mode.strip() or "photos",
                    json.dumps([str(s) for s in subject_types]),
                    energy_level.strip() or "hype_aggressive",
                    base_engine.strip() or "viral_vfx",
                    base_style.strip(),
                    grade_mode.strip() or "dark_cinema",
                    flutter_intensity.strip() or "medium",
                    json.dumps([str(s) for s in preferred_hero_skills if str(s).strip()]),
                    json.dumps([str(s) for s in preferred_polish_skills if str(s).strip()]),
                    float(performance_score),
                ),
            )

    def get_learned_edit_recipes(self) -> list[dict]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM learned_edit_recipes ORDER BY updated_at DESC"
            ).fetchall()
        out: list[dict] = []
        for r in rows:
            item = dict(r)
            for jcol, out_key in (
                ("subject_types_json", "subject_types"),
                ("preferred_hero_skills_json", "preferred_hero_skills"),
                ("preferred_polish_skills_json", "preferred_polish_skills"),
            ):
                try:
                    parsed = json.loads(str(item.get(jcol) or "[]"))
                    item[out_key] = [str(x) for x in parsed] if isinstance(parsed, list) else []
                except (ValueError, TypeError):
                    item[out_key] = []
            out.append(item)
        return out

    def get_feedback_profile(self) -> dict[str, object]:
        """Aggregate human ratings & distilled taste lessons for Smart Vision closed-loop learning."""
        with self._connect() as conn:
            all_rows = [
                dict(r)
                for r in conn.execute(
                    "SELECT * FROM edit_pattern_history ORDER BY id DESC LIMIT 200"
                ).fetchall()
            ]

        blocked_signatures: set[str] = set()
        rare_signatures: set[str] = set()
        rating_weights = {
            "worst": -0.50,
            "average": -0.20,
            "good": 0.22,
            "excellent": 0.40,
        }
        style_scores: dict[str, float] = {}
        skill_scores: dict[str, float] = {}
        pattern_scores: dict[str, float] = {}
        style_worst: Counter[str] = Counter()
        style_pos: Counter[str] = Counter()
        skill_worst: Counter[str] = Counter()
        skill_pos: Counter[str] = Counter()

        for idx, row in enumerate(all_rows):
            rating = str(row.get("user_rating") or "").strip().lower()
            if not rating:
                continue
            sig = str(row.get("pattern_signature") or "").strip()
            bs = str(row.get("base_style") or "").strip()
            tp = str(row.get("timeline_pattern") or "").strip()
            hs = str(row.get("hero_skill") or "").strip()
            ps = str(row.get("polish_skill") or "").strip()

            if rating == "worst" and sig:
                blocked_signatures.add(sig)
            elif rating == "average" and sig and idx < 20:
                rare_signatures.add(sig)

            w = rating_weights.get(rating, 0.0)
            if bs:
                style_scores[bs] = max(-0.8, min(0.8, style_scores.get(bs, 0.0) + w))
                if rating == "worst":
                    style_worst[bs] += 1
                elif rating in {"good", "excellent"}:
                    style_pos[bs] += 1
            if tp:
                pattern_scores[tp] = max(-0.8, min(0.8, pattern_scores.get(tp, 0.0) + w))
            for sk in (hs, ps):
                if not sk:
                    continue
                skill_scores[sk] = max(-0.8, min(0.8, skill_scores.get(sk, 0.0) + w))
                if rating == "worst":
                    skill_worst[sk] += 1
                elif rating in {"good", "excellent"}:
                    skill_pos[sk] += 1

        quarantined_styles = {s for s, cnt in style_worst.items() if cnt >= 2 and style_pos.get(s, 0) == 0}
        quarantined_skills = {s for s, cnt in skill_worst.items() if cnt >= 2 and skill_pos.get(s, 0) == 0}
        lessons = [
            str(r["distilled_rule"]).strip()
            for r in self.get_recent_taste_lessons(limit=10)
            if str(r.get("distilled_rule") or "").strip()
        ]
        return {
            "blocked_signatures": blocked_signatures,
            "rare_signatures": rare_signatures,
            "quarantined_styles": quarantined_styles,
            "quarantined_skills": quarantined_skills,
            "style_scores": style_scores,
            "skill_scores": skill_scores,
            "pattern_scores": pattern_scores,
            "taste_lessons": lessons,
        }

    # --- RealSarcastic BG Music Feedback & Self-Improving Taste Memory ---

    def record_music_selection(
        self,
        *,
        reel_id: int | None = None,
        date_str: str = "",
        file_name: str = "",
        pillar: str = "",
        quote: str = "",
        caption: str = "",
        mood_hint: str = "",
        search_query: str = "",
        audio_id: str = "",
        audio_title: str = "",
        audio_artist: str = "",
        audio_source: str = "",
        permalink: str = "",
    ) -> int:
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO music_feedback_history (
                    created_at, reel_id, date_str, file_name, pillar,
                    quote, caption, mood_hint, search_query,
                    audio_id, audio_title, audio_artist, audio_source, permalink
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    utc_now_iso(),
                    reel_id,
                    date_str.strip(),
                    file_name.strip(),
                    pillar.strip().lower(),
                    quote.strip()[:1000],
                    caption.strip()[:1500],
                    mood_hint.strip()[:200],
                    search_query.strip()[:200],
                    audio_id.strip(),
                    audio_title.strip()[:200],
                    audio_artist.strip()[:200],
                    audio_source.strip(),
                    permalink.strip()[:500],
                ),
            )
            return int(cur.lastrowid)

    def get_music_feedback(self, feedback_id: int) -> dict | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM music_feedback_history WHERE id = ?",
                (int(feedback_id),),
            ).fetchone()
        return dict(row) if row is not None else None

    def save_music_rating(
        self,
        feedback_id: int,
        *,
        rating: str = "",
        review_text: str = "",
        suggested_song: str = "",
    ) -> dict | None:
        existing = self.get_music_feedback(feedback_id)
        if existing is None:
            return None
        clean_rating = (rating or "").strip().lower()
        clean_review = (review_text or "").strip()
        clean_song = (suggested_song or "").strip()[:160]
        sets: list[str] = ["rated_at = ?"]
        params: list[object] = [utc_now_iso()]
        if clean_rating:
            sets.append("user_rating = ?")
            params.append(clean_rating)
        if clean_review:
            prev_rev = str(existing.get("user_review") or "").strip()
            merged_rev = (
                f"{prev_rev} | {clean_review}".strip(" |")
                if (prev_rev and clean_review not in prev_rev)
                else clean_review
            )
            sets.append("user_review = ?")
            params.append(merged_rev[:1200])
        if clean_song:
            sets.append("suggested_song = ?")
            params.append(clean_song)
        params.append(int(feedback_id))
        with self._connect() as conn:
            conn.execute(
                f"UPDATE music_feedback_history SET {', '.join(sets)} WHERE id = ?",
                params,
            )
        return self.get_music_feedback(feedback_id)

    def add_music_taste_lesson(
        self,
        *,
        feedback_id: int | None,
        rating: str = "",
        pillar: str = "",
        quote_excerpt: str = "",
        chosen_song: str = "",
        suggested_song: str = "",
        raw_review: str = "",
        distilled_rule: str,
    ) -> int:
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO music_taste_lessons (
                    created_at, feedback_id, rating, pillar,
                    quote_excerpt, chosen_song, suggested_song,
                    raw_review, distilled_rule
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    utc_now_iso(),
                    feedback_id,
                    (rating or "").strip().lower(),
                    pillar.strip().lower(),
                    quote_excerpt.strip()[:240],
                    chosen_song.strip()[:200],
                    suggested_song.strip()[:160],
                    (raw_review or "").strip()[:1000],
                    distilled_rule.strip()[:300],
                ),
            )
            return int(cur.lastrowid)

    def get_recent_music_lessons(self, limit: int = 12, pillar: str | None = None) -> list[dict]:
        with self._connect() as conn:
            rows = [
                dict(r)
                for r in conn.execute(
                    "SELECT * FROM music_taste_lessons ORDER BY id DESC LIMIT 100"
                ).fetchall()
            ]
        if pillar:
            p_low = pillar.strip().lower()
            rows.sort(key=lambda r: (0 if str(r.get("pillar") or "").lower() == p_low else 1, -int(r["id"])))
        return rows[: max(1, int(limit))]

    def get_blocked_music_entries(self, pillar: str | None = None) -> list[dict]:
        """Return currently blocked songs honoring both global (`block_all`) and per-mood (`worst`) rules.

        Newest rating wins if the owner later changes their mind on a song/mood.
        """
        with self._connect() as conn:
            rows = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT * FROM music_feedback_history
                    WHERE user_rating != ''
                    ORDER BY id DESC
                    LIMIT 400
                    """
                ).fetchall()
            ]

        def _key(title: str) -> str:
            return re.sub(r"[^a-z0-9]+", " ", (title or "").lower()).strip()

        target_pillar = (pillar or "").strip().lower()
        latest_global: dict[str, dict] = {}
        latest_mood: dict[tuple[str, str], dict] = {}
        for row in rows:
            t_key = _key(str(row.get("audio_title") or ""))
            if not t_key:
                continue
            r_pillar = str(row.get("pillar") or "").strip().lower()
            if t_key not in latest_global:
                latest_global[t_key] = row
            mk = (t_key, r_pillar)
            if mk not in latest_mood:
                latest_mood[mk] = row

        blocked: list[dict] = []
        seen_global_keys: set[str] = set()
        for t_key, row in latest_global.items():
            if str(row.get("user_rating") or "").strip().lower() == "block_all":
                seen_global_keys.add(t_key)
                blocked.append({**row, "block_scope": "all"})

        for (t_key, r_pillar), row in latest_mood.items():
            if t_key in seen_global_keys:
                continue
            if str(row.get("user_rating") or "").strip().lower() != "worst":
                continue
            if target_pillar and r_pillar != target_pillar:
                continue
            blocked.append({**row, "block_scope": "mood"})
        return blocked

    def get_music_learning_context(self, pillar: str | None = None) -> dict[str, object]:
        """Return compact structured training context for RealSarcastic BG music selection."""
        with self._connect() as conn:
            rows = [
                dict(r)
                for r in conn.execute(
                    "SELECT * FROM music_feedback_history ORDER BY id DESC LIMIT 200"
                ).fetchall()
            ]

        target_pillar = (pillar or "").strip().lower()
        lessons = [
            str(r["distilled_rule"]).strip()
            for r in self.get_recent_music_lessons(limit=12, pillar=target_pillar or None)
            if str(r.get("distilled_rule") or "").strip()
        ]

        blocked_entries = self.get_blocked_music_entries(pillar=target_pillar or None)
        blocked_all: list[str] = []
        blocked_for_mood: list[str] = []
        for be in blocked_entries:
            title = str(be.get("audio_title") or "").strip()
            artist = str(be.get("audio_artist") or "").strip()
            label = f"{title} — {artist}".strip(" —") if artist else title
            if be.get("block_scope") == "all":
                if label and label not in blocked_all:
                    blocked_all.append(label)
            else:
                r_p = str(be.get("pillar") or "").strip().lower()
                mood_label = label if target_pillar else f"[{r_p}] {label}"
                if mood_label and mood_label not in blocked_for_mood:
                    blocked_for_mood.append(mood_label)

        correction_examples: list[dict] = []
        loved_songs: list[str] = []
        rare_songs: list[str] = []
        seen_loved: set[str] = set()
        seen_rare: set[str] = set()

        for row in rows:
            rating = str(row.get("user_rating") or "").strip().lower()
            sugg = str(row.get("suggested_song") or "").strip()
            rev = str(row.get("user_review") or "").strip()
            title = str(row.get("audio_title") or "").strip()
            r_p = str(row.get("pillar") or "").strip().lower()

            if (sugg or (rating in {"worst", "block_all", "average"} and rev)) and len(correction_examples) < 8:
                correction_examples.append(row)

            if sugg:
                lk = f"{r_p}:{sugg.lower()}"
                if lk not in seen_loved and len(loved_songs) < 10:
                    seen_loved.add(lk)
                    loved_songs.append(f"[{r_p}] {sugg} (user suggested)")

            if rating in {"excellent", "good"} and title:
                lk = f"{r_p}:{title.lower()}"
                if lk not in seen_loved and len(loved_songs) < 10:
                    seen_loved.add(lk)
                    loved_songs.append(f"[{r_p}] {title}")
            elif rating == "average" and title:
                rk = f"{r_p}:{title.lower()}"
                if rk not in seen_rare and len(rare_songs) < 6:
                    seen_rare.add(rk)
                    rare_songs.append(f"[{r_p}] {title}")

        last_titles = self.get_recent_audio_titles(limit=1)
        return {
            "lessons": lessons,
            "correction_examples": correction_examples,
            "loved_songs": loved_songs,
            "rare_songs": rare_songs,
            "blocked_for_mood": blocked_for_mood,
            "blocked_all": blocked_all,
            "last_reel_song": last_titles[0] if last_titles else "",
        }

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
                    video_path TEXT NOT NULL DEFAULT ''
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

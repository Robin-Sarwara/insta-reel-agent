"""Persistent project state store and content-hash analysis cache backed by SQLite + JSON snapshots."""

from __future__ import annotations

import hashlib
import json
import logging
import sqlite3
from pathlib import Path
from typing import Any

from insta_agent.studio.schemas import ProjectStage, ProjectState, StageTransition, utc_now_iso

logger = logging.getLogger(__name__)


def compute_file_sha256(path: Path, chunk_size: int = 1024 * 1024) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(chunk_size)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


class ProjectStore:
    """Stores full ProjectState JSON snapshots on disk and indexes metadata/cache in SQLite."""

    def __init__(self, workspace_root: Path | None = None, db_path: Path | None = None) -> None:
        base = Path(workspace_root or Path("output") / "studio_projects")
        self.workspace_root = base
        self.workspace_root.mkdir(parents=True, exist_ok=True)
        self.cache_dir = self.workspace_root / "_cache"
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.db_path = Path(db_path or Path("data") / "agent.db")
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._ensure_tables()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=30.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        return conn

    def _ensure_tables(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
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
                """
            )
            conn.commit()

    def project_dir(self, project_id: str) -> Path:
        p = self.workspace_root / project_id
        p.mkdir(parents=True, exist_ok=True)
        return p

    def state_path(self, project_id: str) -> Path:
        return self.project_dir(project_id) / "project_state.json"

    def save_state(self, state: ProjectState) -> Path:
        state.updated_at = utc_now_iso()
        target = self.state_path(state.project_id)
        target.write_text(state.model_dump_json(indent=2), encoding="utf-8")

        out_video = state.render_status.output_path if state.render_status else ""
        qa_score = state.qa_report.overall_quality_score if state.qa_report else None
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO studio_projects (
                    project_id, stage, created_at, updated_at, state_path,
                    output_video_path, qa_score, total_cost_usd, error_message
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(project_id) DO UPDATE SET
                    stage=excluded.stage,
                    updated_at=excluded.updated_at,
                    state_path=excluded.state_path,
                    output_video_path=excluded.output_video_path,
                    qa_score=excluded.qa_score,
                    total_cost_usd=excluded.total_cost_usd,
                    error_message=excluded.error_message
                """,
                (
                    state.project_id,
                    state.stage.value,
                    state.created_at,
                    state.updated_at,
                    str(target),
                    out_video,
                    qa_score,
                    state.total_cost_usd,
                    state.error_message,
                ),
            )
            conn.commit()
        return target

    def load_state(self, project_id: str) -> ProjectState:
        target = self.state_path(project_id)
        if not target.exists():
            raise FileNotFoundError(f"Studio project '{project_id}' not found at {target}")
        return ProjectState.model_validate_json(target.read_text(encoding="utf-8"))

    def record_transition(self, project_id: str, transition: StageTransition) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO studio_stage_events (project_id, from_stage, to_stage, timestamp, reason, detail)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    project_id,
                    transition.from_stage.value if transition.from_stage else None,
                    transition.to_stage.value,
                    transition.timestamp,
                    transition.reason,
                    transition.detail,
                ),
            )
            conn.commit()

    def list_projects(self, limit: int = 20) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM studio_projects ORDER BY updated_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [dict(r) for r in rows]

    def get_cached_analysis(self, sha256: str, analysis_type: str) -> dict[str, Any] | None:
        if not sha256:
            return None
        key = f"{analysis_type}:{sha256}"
        with self._connect() as conn:
            row = conn.execute(
                "SELECT payload_json FROM studio_analysis_cache WHERE cache_key = ?",
                (key,),
            ).fetchone()
            if not row:
                return None
            return json.loads(str(row["payload_json"]))

    def set_cached_analysis(self, sha256: str, analysis_type: str, payload: dict[str, Any]) -> None:
        if not sha256:
            return
        key = f"{analysis_type}:{sha256}"
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO studio_analysis_cache (cache_key, sha256, analysis_type, payload_json, created_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(cache_key) DO UPDATE SET
                    payload_json=excluded.payload_json,
                    created_at=excluded.created_at
                """,
                (key, sha256, analysis_type, json.dumps(payload), utc_now_iso()),
            )
            conn.commit()

    def get_stage_events(self, project_id: str) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM studio_stage_events WHERE project_id = ? ORDER BY id ASC",
                (project_id,),
            ).fetchall()
            return [dict(r) for r in rows]


def transition_state(
    state: ProjectState,
    to_stage: ProjectStage,
    *,
    reason: str = "",
    detail: str = "",
    store: ProjectStore | None = None,
) -> StageTransition:
    ev = StageTransition(
        from_stage=state.stage,
        to_stage=to_stage,
        reason=reason,
        detail=detail,
    )
    state.stage = to_stage
    state.stage_history.append(ev)
    if store is not None:
        store.record_transition(state.project_id, ev)
        store.save_state(state)
    return ev

"""SQLite persistence for connected TikTok channels, OAuth states, and publishing queue."""

from __future__ import annotations

import json
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS oauth_states (
    state TEXT PRIMARY KEY,
    code_verifier TEXT NOT NULL,
    created_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS tiktok_accounts (
    open_id TEXT PRIMARY KEY,
    username TEXT NOT NULL DEFAULT '',
    display_name TEXT NOT NULL DEFAULT '',
    avatar_url TEXT NOT NULL DEFAULT '',
    follower_count INTEGER NOT NULL DEFAULT 0,
    likes_count INTEGER NOT NULL DEFAULT 0,
    video_count INTEGER NOT NULL DEFAULT 0,
    access_token TEXT NOT NULL,
    refresh_token TEXT NOT NULL,
    token_scope TEXT NOT NULL DEFAULT '',
    expires_at INTEGER NOT NULL,
    refresh_expires_at INTEGER NOT NULL DEFAULT 0,
    updated_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS publish_jobs (
    id TEXT PRIMARY KEY,
    open_id TEXT NOT NULL,
    mode TEXT NOT NULL,
    title TEXT NOT NULL,
    privacy_level TEXT NOT NULL,
    allow_comment INTEGER NOT NULL DEFAULT 0,
    allow_duet INTEGER NOT NULL DEFAULT 0,
    allow_stitch INTEGER NOT NULL DEFAULT 0,
    brand_content_toggle INTEGER NOT NULL DEFAULT 0,
    brand_organic_toggle INTEGER NOT NULL DEFAULT 0,
    video_path TEXT NOT NULL,
    video_size INTEGER NOT NULL DEFAULT 0,
    publish_at INTEGER,
    status TEXT NOT NULL,
    tiktok_publish_id TEXT,
    tiktok_status TEXT,
    error TEXT,
    created_at INTEGER NOT NULL,
    updated_at INTEGER NOT NULL,
    FOREIGN KEY (open_id) REFERENCES tiktok_accounts(open_id) ON DELETE CASCADE
);
"""


class StudioDB:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._conn() as conn:
            conn.executescript(SCHEMA_SQL)

    @contextmanager
    def _conn(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), timeout=30)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def save_oauth_state(self, state: str, code_verifier: str) -> None:
        now = int(time.time())
        with self._conn() as conn:
            conn.execute("DELETE FROM oauth_states WHERE created_at < ?", (now - 900,))
            conn.execute(
                "INSERT OR REPLACE INTO oauth_states (state, code_verifier, created_at) VALUES (?, ?, ?)",
                (state, code_verifier, now),
            )

    def pop_oauth_state(self, state: str) -> str | None:
        now = int(time.time())
        with self._conn() as conn:
            row = conn.execute(
                "SELECT code_verifier, created_at FROM oauth_states WHERE state = ?",
                (state,),
            ).fetchone()
            conn.execute("DELETE FROM oauth_states WHERE state = ?", (state,))
            if not row or (now - int(row["created_at"])) > 900:
                return None
            return str(row["code_verifier"])

    def upsert_account(self, data: dict[str, Any]) -> None:
        now = int(time.time())
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO tiktok_accounts (
                    open_id, username, display_name, avatar_url,
                    follower_count, likes_count, video_count,
                    access_token, refresh_token, token_scope,
                    expires_at, refresh_expires_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(open_id) DO UPDATE SET
                    username = excluded.username,
                    display_name = excluded.display_name,
                    avatar_url = excluded.avatar_url,
                    follower_count = excluded.follower_count,
                    likes_count = excluded.likes_count,
                    video_count = excluded.video_count,
                    access_token = excluded.access_token,
                    refresh_token = excluded.refresh_token,
                    token_scope = excluded.token_scope,
                    expires_at = excluded.expires_at,
                    refresh_expires_at = excluded.refresh_expires_at,
                    updated_at = excluded.updated_at
                """,
                (
                    data["open_id"],
                    data.get("username") or "",
                    data.get("display_name") or "",
                    data.get("avatar_url") or "",
                    int(data.get("follower_count") or 0),
                    int(data.get("likes_count") or 0),
                    int(data.get("video_count") or 0),
                    data["access_token"],
                    data["refresh_token"],
                    data.get("token_scope") or "",
                    int(data["expires_at"]),
                    int(data.get("refresh_expires_at") or 0),
                    now,
                ),
            )

    def list_accounts(self) -> list[dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM tiktok_accounts ORDER BY updated_at DESC"
            ).fetchall()
            return [dict(r) for r in rows]

    def get_account(self, open_id: str) -> dict[str, Any] | None:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM tiktok_accounts WHERE open_id = ?",
                (open_id,),
            ).fetchone()
            return dict(row) if row else None

    def delete_account(self, open_id: str) -> None:
        with self._conn() as conn:
            conn.execute("DELETE FROM tiktok_accounts WHERE open_id = ?", (open_id,))

    def create_job(self, job: dict[str, Any]) -> None:
        now = int(time.time())
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO publish_jobs (
                    id, open_id, mode, title, privacy_level,
                    allow_comment, allow_duet, allow_stitch,
                    brand_content_toggle, brand_organic_toggle,
                    video_path, video_size, publish_at,
                    status, tiktok_publish_id, tiktok_status, error,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    job["id"],
                    job["open_id"],
                    job["mode"],
                    job["title"],
                    job["privacy_level"],
                    int(bool(job.get("allow_comment"))),
                    int(bool(job.get("allow_duet"))),
                    int(bool(job.get("allow_stitch"))),
                    int(bool(job.get("brand_content_toggle"))),
                    int(bool(job.get("brand_organic_toggle"))),
                    job["video_path"],
                    int(job.get("video_size") or 0),
                    job.get("publish_at"),
                    job["status"],
                    job.get("tiktok_publish_id"),
                    job.get("tiktok_status"),
                    job.get("error"),
                    now,
                    now,
                ),
            )

    def update_job(
        self,
        job_id: str,
        *,
        status: str | None = None,
        tiktok_publish_id: str | None = None,
        tiktok_status: str | None = None,
        error: str | None = None,
    ) -> None:
        now = int(time.time())
        fields: list[str] = ["updated_at = ?"]
        vals: list[Any] = [now]
        if status is not None:
            fields.append("status = ?")
            vals.append(status)
        if tiktok_publish_id is not None:
            fields.append("tiktok_publish_id = ?")
            vals.append(tiktok_publish_id)
        if tiktok_status is not None:
            fields.append("tiktok_status = ?")
            vals.append(tiktok_status)
        if error is not None:
            fields.append("error = ?")
            vals.append(error)
        vals.append(job_id)
        with self._conn() as conn:
            conn.execute(f"UPDATE publish_jobs SET {', '.join(fields)} WHERE id = ?", vals)

    def get_job(self, job_id: str) -> dict[str, Any] | None:
        with self._conn() as conn:
            row = conn.execute("SELECT * FROM publish_jobs WHERE id = ?", (job_id,)).fetchone()
            return dict(row) if row else None

    def delete_job(self, job_id: str) -> bool:
        with self._conn() as conn:
            cur = conn.execute("DELETE FROM publish_jobs WHERE id = ?", (job_id,))
            return cur.rowcount > 0

    def list_jobs(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                """
                SELECT j.*, a.username, a.display_name, a.avatar_url
                FROM publish_jobs j
                LEFT JOIN tiktok_accounts a ON a.open_id = j.open_id
                ORDER BY j.created_at DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
            return [dict(r) for r in rows]

    def due_scheduled_jobs(self, now_ts: int) -> list[dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                """
                SELECT * FROM publish_jobs
                WHERE status = 'scheduled' AND publish_at IS NOT NULL AND publish_at <= ?
                ORDER BY publish_at ASC
                """,
                (now_ts,),
            ).fetchall()
            return [dict(r) for r in rows]

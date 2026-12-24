"""SQLite persistence for multi-user Shorts Studio Pro accounts, TikTok channels, and jobs."""

from __future__ import annotations

import hashlib
import hmac
import secrets
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    email TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL DEFAULT '',
    password_hash TEXT NOT NULL,
    plan TEXT NOT NULL DEFAULT 'free',
    created_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS oauth_states (
    state TEXT PRIMARY KEY,
    code_verifier TEXT NOT NULL,
    user_id TEXT NOT NULL DEFAULT '',
    created_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS tiktok_accounts (
    open_id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL DEFAULT '',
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
    user_id TEXT NOT NULL DEFAULT '',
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


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    dk = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=16384, r=8, p=1, dklen=32)
    return f"scrypt${salt.hex()}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    parts = stored_hash.split("$")
    if len(parts) != 3 or parts[0] != "scrypt":
        return False
    try:
        salt = bytes.fromhex(parts[1])
        expected = bytes.fromhex(parts[2])
    except ValueError:
        return False
    actual = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=16384, r=8, p=1, dklen=32)
    return hmac.compare_digest(actual, expected)


class StudioDB:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._conn() as conn:
            conn.executescript(SCHEMA_SQL)
            for stmt in (
                "ALTER TABLE oauth_states ADD COLUMN user_id TEXT NOT NULL DEFAULT ''",
                "ALTER TABLE tiktok_accounts ADD COLUMN user_id TEXT NOT NULL DEFAULT ''",
                "ALTER TABLE publish_jobs ADD COLUMN user_id TEXT NOT NULL DEFAULT ''",
            ):
                try:
                    conn.execute(stmt)
                except sqlite3.OperationalError:
                    pass

    @contextmanager
    def _conn(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), timeout=30)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    # --- Users ---

    def create_user(self, *, email: str, name: str, password: str, plan: str = "free") -> dict[str, Any]:
        norm_email = email.strip().lower()
        uid = f"usr_{secrets.token_hex(8)}"
        now = int(time.time())
        pw_hash = hash_password(password)
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO users (id, email, name, password_hash, plan, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (uid, norm_email, name.strip() or norm_email.split("@")[0], pw_hash, plan, now),
            )
        return self.get_user_by_id(uid) or {"id": uid, "email": norm_email, "name": name, "plan": plan}

    def get_user_by_email(self, email: str) -> dict[str, Any] | None:
        with self._conn() as conn:
            row = conn.execute("SELECT * FROM users WHERE email = ?", (email.strip().lower(),)).fetchone()
            return dict(row) if row else None

    def get_user_by_id(self, user_id: str) -> dict[str, Any] | None:
        with self._conn() as conn:
            row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
            return dict(row) if row else None

    def get_or_create_tiktok_user(self, open_id: str, display_name: str, username: str) -> dict[str, Any]:
        """Find owner of existing TikTok channel or create a new user for TikTok Login Kit sign-in."""
        existing_acc = self.get_account(open_id)
        if existing_acc and existing_acc.get("user_id"):
            owner = self.get_user_by_id(str(existing_acc["user_id"]))
            if owner:
                return owner
        synthetic_email = f"tiktok_{hashlib.sha256(open_id.encode('utf-8')).hexdigest()[:16]}@users.studio.pingbook.co"
        user = self.get_user_by_email(synthetic_email)
        if user:
            return user
        return self.create_user(
            email=synthetic_email,
            name=display_name or username or "TikTok Creator",
            password=secrets.token_urlsafe(24),
            plan="free",
        )

    # --- OAuth State ---

    def save_oauth_state(self, state: str, code_verifier: str, user_id: str = "") -> None:
        now = int(time.time())
        with self._conn() as conn:
            conn.execute("DELETE FROM oauth_states WHERE created_at < ?", (now - 900,))
            conn.execute(
                "INSERT OR REPLACE INTO oauth_states (state, code_verifier, user_id, created_at) VALUES (?, ?, ?, ?)",
                (state, code_verifier, user_id, now),
            )

    def pop_oauth_state(self, state: str) -> tuple[str, str] | None:
        now = int(time.time())
        with self._conn() as conn:
            row = conn.execute(
                "SELECT code_verifier, user_id, created_at FROM oauth_states WHERE state = ?",
                (state,),
            ).fetchone()
            conn.execute("DELETE FROM oauth_states WHERE state = ?", (state,))
            if not row or (now - int(row["created_at"])) > 900:
                return None
            return str(row["code_verifier"]), str(row["user_id"] or "")

    # --- TikTok Accounts ---

    def upsert_account(self, data: dict[str, Any]) -> None:
        now = int(time.time())
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO tiktok_accounts (
                    open_id, user_id, username, display_name, avatar_url,
                    follower_count, likes_count, video_count,
                    access_token, refresh_token, token_scope,
                    expires_at, refresh_expires_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(open_id) DO UPDATE SET
                    user_id = CASE WHEN excluded.user_id != '' THEN excluded.user_id ELSE tiktok_accounts.user_id END,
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
                    data.get("user_id") or "",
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

    def list_accounts(self, user_id: str | None = None) -> list[dict[str, Any]]:
        with self._conn() as conn:
            if user_id is not None:
                rows = conn.execute(
                    "SELECT * FROM tiktok_accounts WHERE user_id = ? ORDER BY updated_at DESC",
                    (user_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM tiktok_accounts ORDER BY updated_at DESC"
                ).fetchall()
            return [dict(r) for r in rows]

    def get_account(self, open_id: str, user_id: str | None = None) -> dict[str, Any] | None:
        with self._conn() as conn:
            if user_id is not None:
                row = conn.execute(
                    "SELECT * FROM tiktok_accounts WHERE open_id = ? AND user_id = ?",
                    (open_id, user_id),
                ).fetchone()
            else:
                row = conn.execute(
                    "SELECT * FROM tiktok_accounts WHERE open_id = ?",
                    (open_id,),
                ).fetchone()
            return dict(row) if row else None

    def delete_account(self, open_id: str, user_id: str | None = None) -> None:
        with self._conn() as conn:
            if user_id is not None:
                conn.execute(
                    "DELETE FROM tiktok_accounts WHERE open_id = ? AND user_id = ?",
                    (open_id, user_id),
                )
            else:
                conn.execute("DELETE FROM tiktok_accounts WHERE open_id = ?", (open_id,))

    # --- Publish Jobs ---

    def create_job(self, job: dict[str, Any]) -> None:
        now = int(time.time())
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO publish_jobs (
                    id, user_id, open_id, mode, title, privacy_level,
                    allow_comment, allow_duet, allow_stitch,
                    brand_content_toggle, brand_organic_toggle,
                    video_path, video_size, publish_at,
                    status, tiktok_publish_id, tiktok_status, error,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    job["id"],
                    job.get("user_id") or "",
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

    def get_job(self, job_id: str, user_id: str | None = None) -> dict[str, Any] | None:
        with self._conn() as conn:
            if user_id is not None:
                row = conn.execute(
                    "SELECT * FROM publish_jobs WHERE id = ? AND user_id = ?",
                    (job_id, user_id),
                ).fetchone()
            else:
                row = conn.execute("SELECT * FROM publish_jobs WHERE id = ?", (job_id,)).fetchone()
            return dict(row) if row else None

    def delete_job(self, job_id: str, user_id: str | None = None) -> bool:
        with self._conn() as conn:
            if user_id is not None:
                cur = conn.execute(
                    "DELETE FROM publish_jobs WHERE id = ? AND user_id = ?",
                    (job_id, user_id),
                )
            else:
                cur = conn.execute("DELETE FROM publish_jobs WHERE id = ?", (job_id,))
            return cur.rowcount > 0

    def list_jobs(self, limit: int = 50, user_id: str | None = None) -> list[dict[str, Any]]:
        with self._conn() as conn:
            if user_id is not None:
                rows = conn.execute(
                    """
                    SELECT j.*, a.username, a.display_name, a.avatar_url
                    FROM publish_jobs j
                    LEFT JOIN tiktok_accounts a ON a.open_id = j.open_id
                    WHERE j.user_id = ?
                    ORDER BY j.created_at DESC
                    LIMIT ?
                    """,
                    (user_id, limit),
                ).fetchall()
            else:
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

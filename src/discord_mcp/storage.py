"""WAL-mode SQLite persistence for discord-mcp telemetry, routing, and approvals."""

from __future__ import annotations

import logging
import os
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

logger = logging.getLogger("discord-mcp.storage")

_SCHEMA = """
CREATE TABLE IF NOT EXISTS analytics_counters (
    key TEXT PRIMARY KEY,
    value REAL NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS analytics_hourly (
    hour_bucket TEXT PRIMARY KEY,
    messages INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS notify_routes (
    route_key TEXT PRIMARY KEY,
    channel_id TEXT NOT NULL,
    label TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS notify_threads (
    dedupe_key TEXT PRIMARY KEY,
    channel_id TEXT NOT NULL,
    thread_id TEXT NOT NULL,
    message_id TEXT NOT NULL,
    hit_count INTEGER NOT NULL DEFAULT 1,
    last_title TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS notify_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    topic TEXT NOT NULL DEFAULT '',
    repo TEXT NOT NULL DEFAULT '',
    severity TEXT NOT NULL DEFAULT 'info',
    title TEXT NOT NULL DEFAULT '',
    channel_id TEXT NOT NULL DEFAULT '',
    message_id TEXT NOT NULL DEFAULT '',
    thread_id TEXT NOT NULL DEFAULT '',
    dedupe_key TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS devcraft_approvals (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    action TEXT NOT NULL,
    details TEXT NOT NULL DEFAULT '',
    channel_id TEXT NOT NULL DEFAULT '',
    message_id TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'pending',
    resolved_by TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    resolved_at TEXT NOT NULL DEFAULT ''
);
"""


def _default_db_path() -> Path:
    env_path = os.getenv("DISCORD_MCP_DB", "").strip()
    if env_path:
        return Path(env_path)
    return Path(__file__).resolve().parents[2] / "data" / "discord_mcp.db"


class DiscordStore:
    """Thread-safe WAL SQLite store for durable discord-mcp state."""

    def __init__(self, db_path: Path | str | None = None) -> None:
        self._explicit_path = Path(db_path) if db_path is not None else None
        self._lock = threading.Lock()
        self._initialized_path: Path | None = None

    @property
    def db_path(self) -> Path:
        return self._explicit_path if self._explicit_path is not None else _default_db_path()

    @contextmanager
    def _connect(self):
        path = self.db_path
        path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(path), timeout=5.0)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA synchronous=NORMAL")
            conn.execute("PRAGMA busy_timeout=5000")
            if self._initialized_path != path:
                conn.executescript(_SCHEMA)
                conn.commit()
                self._initialized_path = path
            yield conn
            conn.commit()
        finally:
            conn.close()

    # ---- Analytics ----

    def load_analytics(self) -> dict[str, Any]:
        with self._lock, self._connect() as conn:
            counters = {
                row["key"]: row["value"] for row in conn.execute("SELECT key, value FROM analytics_counters").fetchall()
            }
            hourly = {
                row["hour_bucket"]: int(row["messages"])
                for row in conn.execute("SELECT hour_bucket, messages FROM analytics_hourly").fetchall()
            }
            return {"counters": counters, "hourly": hourly}

    def increment_counter(self, key: str, delta: float = 1.0) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO analytics_counters (key, value) VALUES (?, ?)
                ON CONFLICT(key) DO UPDATE SET value = value + excluded.value
                """,
                (key, delta),
            )

    def increment_hourly_messages(self, hour_bucket: str, delta: int = 1) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO analytics_hourly (hour_bucket, messages) VALUES (?, ?)
                ON CONFLICT(hour_bucket) DO UPDATE SET messages = messages + excluded.messages
                """,
                (hour_bucket, delta),
            )

    # ---- Notify routes ----

    def upsert_notify_route(self, route_key: str, channel_id: str, label: str = "") -> dict[str, Any]:
        now = datetime.now(UTC).isoformat()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO notify_routes (route_key, channel_id, label, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(route_key) DO UPDATE SET
                    channel_id = excluded.channel_id,
                    label = excluded.label,
                    updated_at = excluded.updated_at
                """,
                (route_key, channel_id, label, now),
            )
        return {"route_key": route_key, "channel_id": channel_id, "label": label, "updated_at": now}

    def delete_notify_route(self, route_key: str) -> bool:
        with self._lock, self._connect() as conn:
            cur = conn.execute("DELETE FROM notify_routes WHERE route_key = ?", (route_key,))
            return cur.rowcount > 0

    def list_notify_routes(self) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT route_key, channel_id, label, updated_at FROM notify_routes ORDER BY route_key"
            ).fetchall()
            return [dict(r) for r in rows]

    def get_notify_route(self, route_key: str) -> str | None:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT channel_id FROM notify_routes WHERE route_key = ?",
                (route_key,),
            ).fetchone()
            return str(row["channel_id"]) if row else None

    # ---- Notify dedupe threads & history ----

    def get_notify_thread(self, dedupe_key: str) -> dict[str, Any] | None:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM notify_threads WHERE dedupe_key = ?",
                (dedupe_key,),
            ).fetchone()
            return dict(row) if row else None

    def upsert_notify_thread(
        self,
        dedupe_key: str,
        channel_id: str,
        thread_id: str,
        message_id: str,
        title: str = "",
    ) -> dict[str, Any]:
        now = datetime.now(UTC).isoformat()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO notify_threads (dedupe_key, channel_id, thread_id, message_id, hit_count, last_title, updated_at)
                VALUES (?, ?, ?, ?, 1, ?, ?)
                ON CONFLICT(dedupe_key) DO UPDATE SET
                    thread_id = excluded.thread_id,
                    message_id = excluded.message_id,
                    hit_count = notify_threads.hit_count + 1,
                    last_title = excluded.last_title,
                    updated_at = excluded.updated_at
                """,
                (dedupe_key, channel_id, thread_id, message_id, title, now),
            )
            row = conn.execute(
                "SELECT * FROM notify_threads WHERE dedupe_key = ?",
                (dedupe_key,),
            ).fetchone()
            return dict(row) if row else {}

    def record_notify_history(
        self,
        *,
        topic: str,
        repo: str,
        severity: str,
        title: str,
        channel_id: str,
        message_id: str = "",
        thread_id: str = "",
        dedupe_key: str = "",
    ) -> None:
        now = datetime.now(UTC).isoformat()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO notify_history
                    (topic, repo, severity, title, channel_id, message_id, thread_id, dedupe_key, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (topic, repo, severity, title, channel_id, message_id, thread_id, dedupe_key, now),
            )

    def list_notify_history(self, limit: int = 50) -> list[dict[str, Any]]:
        clamped = max(1, min(200, int(limit)))
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM notify_history ORDER BY id DESC LIMIT ?",
                (clamped,),
            ).fetchall()
            return [dict(r) for r in rows]

    # ---- DevCraft remote approvals ----

    def create_approval(
        self,
        *,
        title: str,
        action: str,
        details: str = "",
        channel_id: str = "",
        message_id: str = "",
    ) -> dict[str, Any]:
        approval_id = f"apr_{uuid.uuid4().hex[:8]}"
        now = datetime.now(UTC).isoformat()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO devcraft_approvals
                    (id, title, action, details, channel_id, message_id, status, resolved_by, created_at, resolved_at)
                VALUES (?, ?, ?, ?, ?, ?, 'pending', '', ?, '')
                """,
                (approval_id, title, action, details, channel_id, message_id, now),
            )
            row = conn.execute("SELECT * FROM devcraft_approvals WHERE id = ?", (approval_id,)).fetchone()
            return dict(row) if row else {}

    def list_approvals(self, status: str | None = None, limit: int = 50) -> list[dict[str, Any]]:
        clamped = max(1, min(200, int(limit)))
        with self._lock, self._connect() as conn:
            if status:
                rows = conn.execute(
                    "SELECT * FROM devcraft_approvals WHERE status = ? ORDER BY created_at DESC LIMIT ?",
                    (status, clamped),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM devcraft_approvals ORDER BY created_at DESC LIMIT ?",
                    (clamped,),
                ).fetchall()
            return [dict(r) for r in rows]

    def resolve_approval(
        self,
        approval_id: str,
        decision: str,
        resolved_by: str = "discord",
    ) -> dict[str, Any] | None:
        norm = "approved" if decision.lower() in ("approve", "approved", "yes", "true") else "rejected"
        now = datetime.now(UTC).isoformat()
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                """
                UPDATE devcraft_approvals
                SET status = ?, resolved_by = ?, resolved_at = ?
                WHERE id = ? AND status = 'pending'
                """,
                (norm, resolved_by, now, approval_id),
            )
            if cur.rowcount == 0:
                row = conn.execute("SELECT * FROM devcraft_approvals WHERE id = ?", (approval_id,)).fetchone()
                return dict(row) if row else None
            row = conn.execute("SELECT * FROM devcraft_approvals WHERE id = ?", (approval_id,)).fetchone()
            return dict(row) if row else None

    def find_pending_approval_by_message(self, message_id: str) -> dict[str, Any] | None:
        if not message_id:
            return None
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM devcraft_approvals WHERE message_id = ? AND status = 'pending'",
                (message_id,),
            ).fetchone()
            return dict(row) if row else None


store = DiscordStore()

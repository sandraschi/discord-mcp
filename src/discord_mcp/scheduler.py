"""Message scheduler - schedule messages to be sent at a future time."""

import asyncio
import logging
import os
import sqlite3
import threading
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from .rate_limit import check_message_length

logger = logging.getLogger("discord-mcp.scheduler")

_DB_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "scheduler.sqlite3"
_worker_thread: threading.Thread | None = None
_stop_event = threading.Event()

_DIGEST_RETRY_SECONDS = 120.0  # a failed digest is tried again within its hour

_automation_lock = threading.Lock()
_automation_cfg: dict[str, Any] = {
    "digest_enabled": os.getenv("DISCORD_DEVCRAFT_DIGEST_ENABLED", "0").strip().lower() in ("1", "true", "yes"),
    "digest_hour": int(os.getenv("DISCORD_DEVCRAFT_DIGEST_HOUR", "8") or "8"),
    "digest_channel_id": os.getenv("DISCORD_DEVCRAFT_DIGEST_CHANNEL_ID", "").strip(),
    "ci_watch_enabled": os.getenv("DISCORD_DEVCRAFT_CI_WATCH", "0").strip().lower() in ("1", "true", "yes"),
    "ci_interval_minutes": max(5, int(os.getenv("DISCORD_DEVCRAFT_CI_INTERVAL_MIN", "15") or "15")),
    "last_digest_date": "",
    "last_digest_try_ts": 0.0,
    "last_ci_poll_ts": 0.0,
}


def get_devcraft_automation() -> dict[str, Any]:
    with _automation_lock:
        return dict(_automation_cfg)


def configure_devcraft_automation(
    *,
    digest_enabled: bool | None = None,
    digest_hour: int | None = None,
    digest_channel_id: str | None = None,
    ci_watch_enabled: bool | None = None,
    ci_interval_minutes: int | None = None,
) -> dict[str, Any]:
    with _automation_lock:
        if digest_enabled is not None:
            _automation_cfg["digest_enabled"] = bool(digest_enabled)
        if digest_hour is not None:
            _automation_cfg["digest_hour"] = max(0, min(23, int(digest_hour)))
        if digest_channel_id is not None:
            _automation_cfg["digest_channel_id"] = digest_channel_id.strip()
        if ci_watch_enabled is not None:
            _automation_cfg["ci_watch_enabled"] = bool(ci_watch_enabled)
        if ci_interval_minutes is not None:
            _automation_cfg["ci_interval_minutes"] = max(5, min(1440, int(ci_interval_minutes)))
        return dict(_automation_cfg)


def _init_db() -> None:
    _DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(_DB_PATH))
    conn.execute("""
        CREATE TABLE IF NOT EXISTS scheduled_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            guild_id TEXT NOT NULL,
            channel_id TEXT NOT NULL,
            content TEXT NOT NULL,
            scheduled_at TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending',
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            sent_at TEXT
        )
    """)
    conn.commit()
    conn.close()


def _get_conn() -> sqlite3.Connection:
    _init_db()
    return sqlite3.connect(str(_DB_PATH))


# --- CRUD ---


def _to_utc(scheduled_at: str) -> str:
    """Normalize ISO 8601 to UTC 'YYYY-MM-DDTHH:MM:SSZ'. A time without offset is Vienna time."""
    when = datetime.fromisoformat(scheduled_at.strip())
    if when.tzinfo is None:
        when = when.replace(tzinfo=ZoneInfo("Europe/Vienna"))
    return when.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def create_scheduled_message(guild_id: str, channel_id: str, content: str, scheduled_at: str) -> dict:
    if not content.strip():
        return {"success": False, "error": "content cannot be empty"}
    ok, err = check_message_length(content)
    if not ok:
        return {"success": False, "error": err}
    try:
        scheduled_at = _to_utc(scheduled_at)
    except (ValueError, OverflowError) as e:
        return {"success": False, "error": f"scheduled_at must be a valid ISO 8601 time: {e}"}
    conn = _get_conn()
    try:
        cur = conn.execute(
            "INSERT INTO scheduled_messages (guild_id, channel_id, content, scheduled_at) VALUES (?, ?, ?, ?)",
            (guild_id, channel_id, content, scheduled_at),
        )
        conn.commit()
        return {"success": True, "id": cur.lastrowid}
    except Exception as e:
        logger.error("Failed to create scheduled message: %s", e)
        return {"success": False, "error": str(e)}
    finally:
        conn.close()


def list_scheduled_messages(status: str | None = None, limit: int = 50) -> dict:
    conn = _get_conn()
    conn.row_factory = sqlite3.Row
    try:
        if status:
            rows = conn.execute(
                "SELECT * FROM scheduled_messages WHERE status = ? ORDER BY scheduled_at LIMIT ?",
                (status, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM scheduled_messages ORDER BY scheduled_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        messages = [dict(r) for r in rows]
        return {"success": True, "messages": messages, "count": len(messages)}
    except Exception as e:
        return {"success": False, "error": str(e)}
    finally:
        conn.close()


def cancel_scheduled_message(msg_id: int) -> dict:
    conn = _get_conn()
    try:
        cur = conn.execute(
            "UPDATE scheduled_messages SET status = 'cancelled' WHERE id = ? AND status = 'pending'",
            (msg_id,),
        )
        conn.commit()
        if cur.rowcount == 0:
            return {"success": False, "error": "Message not found or already sent/cancelled"}
        return {"success": True, "id": msg_id, "cancelled": True}
    except Exception as e:
        return {"success": False, "error": str(e)}
    finally:
        conn.close()


# --- Worker ---


def _due_messages(conn: sqlite3.Connection) -> list:
    """Pending messages whose time has come. Compares in the format _to_utc stores."""
    return conn.execute(
        "SELECT * FROM scheduled_messages WHERE status = 'pending' "
        "AND scheduled_at <= strftime('%Y-%m-%dT%H:%M:%SZ', 'now') ORDER BY scheduled_at, id"
    ).fetchall()


async def _send_scheduled(conn: sqlite3.Connection, row: sqlite3.Row) -> None:
    """Send one scheduled message; a rate-limited one stays pending for the next tick."""
    from .portmanteau import discord_tool

    msg_id, channel_id, content = row[0], row[2], row[3]
    current = conn.execute("SELECT status FROM scheduled_messages WHERE id = ?", (msg_id,)).fetchone()
    if not current or current[0] != "pending":  # cancelled while earlier messages were being sent
        return
    out = await discord_tool(ctx=None, operation="send_message", channel_id=channel_id, content=content)
    if out.get("success"):
        conn.execute(
            "UPDATE scheduled_messages SET status = 'sent', sent_at = datetime('now') WHERE id = ?",
            (msg_id,),
        )
        logger.info("Scheduled message %d sent", msg_id)
    elif out.get("rate_limited"):
        logger.info("Scheduled message %d rate limited, retrying on the next tick", msg_id)
    else:
        logger.warning("Scheduled message %d failed: %s", msg_id, out.get("error"))
        conn.execute(
            "UPDATE scheduled_messages SET status = 'failed' WHERE id = ?",
            (msg_id,),
        )
    conn.commit()  # per message: a later error must not lose a 'sent' mark and resend


async def _tick_devcraft_automation() -> None:
    """Run scheduled DevCraft morning digest and periodic CI failure watcher when enabled."""
    cfg = get_devcraft_automation()
    if cfg["digest_enabled"]:
        now_vienna = datetime.now(ZoneInfo("Europe/Vienna"))
        today_str = now_vienna.strftime("%Y-%m-%d")
        due = now_vienna.hour == cfg["digest_hour"] and cfg["last_digest_date"] != today_str
        if due and time.time() - float(cfg["last_digest_try_ts"]) >= _DIGEST_RETRY_SECONDS:
            from .devcraft_bridge import post_morning_digest

            with _automation_lock:
                _automation_cfg["last_digest_try_ts"] = time.time()
            res = await post_morning_digest(channel_id=cfg["digest_channel_id"])
            if res.get("success"):
                with _automation_lock:
                    _automation_cfg["last_digest_date"] = today_str
            logger.info("Morning digest: success=%s error=%s", res.get("success"), res.get("error"))

    if cfg["ci_watch_enabled"]:
        now_ts = time.time()
        interval_s = cfg["ci_interval_minutes"] * 60.0
        if now_ts - float(cfg["last_ci_poll_ts"]) >= interval_s:
            from .devcraft_bridge import poll_ci_failures_once

            with _automation_lock:
                _automation_cfg["last_ci_poll_ts"] = now_ts
            res = await poll_ci_failures_once()
            logger.info("Scheduled DevCraft CI poll: dispatched=%s", res.get("dispatched"))


def _worker_loop() -> None:
    """Background thread loop - check every 15s for due messages and DevCraft schedules."""
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    while not _stop_event.is_set():
        try:
            conn = _get_conn()
            try:
                for row in _due_messages(conn):
                    loop.run_until_complete(_send_scheduled(conn, row))
            finally:
                conn.close()
            loop.run_until_complete(_tick_devcraft_automation())
        except Exception as e:
            logger.error("Scheduler worker error: %s", e)
        _stop_event.wait(15)


def start_scheduler() -> None:
    global _worker_thread
    if _worker_thread and _worker_thread.is_alive():
        return
    _init_db()
    _stop_event.clear()
    _worker_thread = threading.Thread(target=_worker_loop, daemon=True, name="msg-scheduler")
    _worker_thread.start()
    logger.info("Message scheduler started")


def stop_scheduler() -> None:
    _stop_event.set()
    logger.info("Message scheduler stopped")

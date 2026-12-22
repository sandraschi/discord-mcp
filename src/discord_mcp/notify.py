"""Universal Fleet Notification Bus for discord-mcp.

Accepts structured notifications from fleet apps (devcraft, aiwatcher, djcraft,
smbcraft, CI, cron jobs), resolves the target Discord channel by repo/topic,
formats rich embeds by severity, and groups repeated alerts into deduplicated
threads via SQLite (`storage.py`).
"""

from __future__ import annotations

import logging
import os
from datetime import UTC, datetime
from typing import Any

import httpx

from .portmanteau import DISCORD_API, _resolve_discord_token
from .rate_limit import check_send_message, record_send_message
from .storage import DiscordStore, store


def _auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bot {token}", "Content-Type": "application/json"}


logger = logging.getLogger("discord-mcp.notify")

SEVERITY_COLORS: dict[str, int] = {
    "info": 0x6366F1,
    "success": 0x22C55E,
    "warning": 0xF59E0B,
    "error": 0xEF4444,
    "critical": 0xDC2626,
}

SEVERITY_TAGS: dict[str, str] = {
    "info": "[INFO]",
    "success": "[OK]",
    "warning": "[WARN]",
    "error": "[ERR]",
    "critical": "[CRIT]",
}


def resolve_notify_channel(
    *,
    channel_id: str = "",
    repo: str = "",
    topic: str = "",
    db: DiscordStore | None = None,
) -> tuple[str | None, str]:
    """Resolve target Discord channel ID with priority: explicit > repo > topic > default > env."""
    target_db = db or store
    if channel_id.strip():
        return channel_id.strip(), "explicit"
    if repo.strip():
        found = target_db.get_notify_route(f"repo:{repo.strip().lower()}")
        if found:
            return found, f"repo:{repo.strip().lower()}"
    if topic.strip():
        found = target_db.get_notify_route(f"topic:{topic.strip().lower()}")
        if found:
            return found, f"topic:{topic.strip().lower()}"
    found = target_db.get_notify_route("default")
    if found:
        return found, "default"
    env_ch = os.getenv("DISCORD_NOTIFY_CHANNEL_ID", "").strip()
    if env_ch:
        return env_ch, "env:DISCORD_NOTIFY_CHANNEL_ID"
    return None, "unresolved"


def build_notify_embed(
    *,
    title: str,
    body: str = "",
    severity: str = "info",
    topic: str = "general",
    repo: str = "",
    fields: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    sev = severity.lower() if severity.lower() in SEVERITY_COLORS else "info"
    tag = SEVERITY_TAGS[sev]
    embed: dict[str, Any] = {
        "title": f"{tag} {title}"[:256],
        "color": SEVERITY_COLORS[sev],
        "timestamp": datetime.now(UTC).isoformat(),
        "footer": {
            "text": " | ".join(part for part in (f"repo:{repo}" if repo else "", f"topic:{topic}") if part)
            or "discord-mcp fleet notify"
        },
    }
    if body:
        embed["description"] = body[:4000]
    if fields:
        embed["fields"] = [
            {
                "name": str(f.get("name", "Field"))[:256],
                "value": str(f.get("value", "-"))[:1024],
                "inline": bool(f.get("inline", True)),
            }
            for f in fields[:25]
        ]
    return embed


async def send_fleet_notification(
    *,
    title: str,
    body: str = "",
    severity: str = "info",
    topic: str = "general",
    repo: str = "",
    fields: list[dict[str, Any]] | None = None,
    dedupe_key: str = "",
    channel_id: str = "",
    dry_run: bool = False,
    db: DiscordStore | None = None,
) -> dict[str, Any]:
    """Dispatch a structured notification into Discord with optional thread deduplication."""
    target_db = db or store
    resolved_channel, route_source = resolve_notify_channel(
        channel_id=channel_id,
        repo=repo,
        topic=topic,
        db=target_db,
    )
    if not resolved_channel:
        return {
            "success": False,
            "error": "No target channel resolved. Provide channel_id, configure a notify route, or set DISCORD_NOTIFY_CHANNEL_ID.",
            "route_source": route_source,
        }

    embed = build_notify_embed(
        title=title,
        body=body,
        severity=severity,
        topic=topic,
        repo=repo,
        fields=fields,
    )

    if dry_run:
        return {
            "success": True,
            "dry_run": True,
            "channel_id": resolved_channel,
            "route_source": route_source,
            "embed": embed,
        }

    token = _resolve_discord_token()
    if not token:
        return {
            "success": False,
            "error": "DISCORD_TOKEN not set",
            "channel_id": resolved_channel,
            "route_source": route_source,
        }

    # Content is embed-only and already truncated by build_notify_embed.
    allowed, rl_reason = await check_send_message(resolved_channel, "")
    if not allowed:
        return {
            "success": False,
            "error": f"Rate limited: {rl_reason}",
            "rate_limited": True,
            "channel_id": resolved_channel,
        }

    headers = _auth_headers(token)
    existing_thread = target_db.get_notify_thread(dedupe_key) if dedupe_key else None
    posted_channel = resolved_channel
    thread_id = ""
    message_id = ""

    async with httpx.AsyncClient(timeout=20.0) as client:
        # If dedupe_key matches an existing thread, post into that thread instead of the parent channel
        if existing_thread and existing_thread.get("thread_id"):
            thread_id = str(existing_thread["thread_id"])
            res = await client.post(
                f"{DISCORD_API}/channels/{thread_id}/messages",
                headers=headers,
                json={"embeds": [embed]},
            )
            if res.status_code in (200, 201):
                data = res.json()
                message_id = str(data.get("id", ""))
                record_send_message(thread_id)
                updated = target_db.upsert_notify_thread(
                    dedupe_key,
                    resolved_channel,
                    thread_id,
                    message_id,
                    title=title,
                )
                target_db.record_notify_history(
                    topic=topic,
                    repo=repo,
                    severity=severity,
                    title=title,
                    channel_id=resolved_channel,
                    message_id=message_id,
                    thread_id=thread_id,
                    dedupe_key=dedupe_key,
                )
                return {
                    "success": True,
                    "deduplicated": True,
                    "hit_count": updated.get("hit_count", 2),
                    "channel_id": resolved_channel,
                    "thread_id": thread_id,
                    "message_id": message_id,
                    "route_source": route_source,
                }
            logger.warning("Existing thread %s unavailable (%s); posting fresh message", thread_id, res.status_code)
            thread_id = ""

        # Fresh message in target channel
        res = await client.post(
            f"{DISCORD_API}/channels/{posted_channel}/messages",
            headers=headers,
            json={"embeds": [embed]},
        )
        if res.status_code not in (200, 201):
            return {
                "success": False,
                "error": f"Discord HTTP {res.status_code}: {res.text[:300]}",
                "channel_id": posted_channel,
            }
        data = res.json()
        message_id = str(data.get("id", ""))
        record_send_message(posted_channel)

        # Open a thread if dedupe_key was requested
        if dedupe_key and message_id:
            thread_name = f"{title[:90]}" or dedupe_key[:90]
            t_res = await client.post(
                f"{DISCORD_API}/channels/{posted_channel}/messages/{message_id}/threads",
                headers=headers,
                json={"name": thread_name, "auto_archive_duration": 1440},
            )
            if t_res.status_code in (200, 201):
                thread_id = str(t_res.json().get("id", ""))
                target_db.upsert_notify_thread(dedupe_key, posted_channel, thread_id, message_id, title=title)
            else:
                logger.debug("Could not open dedupe thread (%s): %s", t_res.status_code, t_res.text[:200])

    target_db.record_notify_history(
        topic=topic,
        repo=repo,
        severity=severity,
        title=title,
        channel_id=posted_channel,
        message_id=message_id,
        thread_id=thread_id,
        dedupe_key=dedupe_key,
    )
    return {
        "success": True,
        "deduplicated": False,
        "channel_id": posted_channel,
        "thread_id": thread_id,
        "message_id": message_id,
        "route_source": route_source,
    }

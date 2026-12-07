"""Extended Discord primitives (Forums, Threads, Reactions) and Fleet MCP tool registration."""

from __future__ import annotations

import urllib.parse
from typing import Annotated, Any, Literal

import httpx
from pydantic import Field

from .devcraft_bridge import get_devcraft_overview, post_morning_digest, post_remote_approval, sync_repo_channel_routes
from .distiller import distill_channel_to_memops, handle_reaction_trigger
from .notify import _auth_headers, send_fleet_notification
from .portmanteau import DISCORD_API, _resolve_discord_token
from .storage import store


async def create_thread(
    *,
    channel_id: str,
    name: str,
    message_id: str = "",
    auto_archive_duration: int = 1440,
    thread_type: int = 11,
) -> dict[str, Any]:
    """Create a thread from a message or standalone inside a text channel."""
    token = _resolve_discord_token()
    if not token:
        return {"success": False, "error": "DISCORD_TOKEN not set"}
    headers = _auth_headers(token)
    if message_id:
        url = f"{DISCORD_API}/channels/{channel_id}/messages/{message_id}/threads"
        payload: dict[str, Any] = {"name": name[:100], "auto_archive_duration": auto_archive_duration}
    else:
        url = f"{DISCORD_API}/channels/{channel_id}/threads"
        payload = {"name": name[:100], "auto_archive_duration": auto_archive_duration, "type": thread_type}
    async with httpx.AsyncClient(timeout=20.0) as client:
        r = await client.post(url, headers=headers, json=payload)
        if r.status_code not in (200, 201):
            return {"success": False, "error": f"Discord HTTP {r.status_code}: {r.text[:300]}"}
        return {"success": True, "thread": r.json()}


async def archive_thread(*, thread_id: str, archived: bool = True, locked: bool = False) -> dict[str, Any]:
    """Archive/unarchive or lock a Discord thread."""
    token = _resolve_discord_token()
    if not token:
        return {"success": False, "error": "DISCORD_TOKEN not set"}
    async with httpx.AsyncClient(timeout=20.0) as client:
        r = await client.patch(
            f"{DISCORD_API}/channels/{thread_id}",
            headers=_auth_headers(token),
            json={"archived": archived, "locked": locked},
        )
        if r.status_code != 200:
            return {"success": False, "error": f"Discord HTTP {r.status_code}: {r.text[:300]}"}
        return {"success": True, "thread": r.json()}


async def create_forum_post(
    *,
    channel_id: str,
    name: str,
    content: str,
    applied_tags: list[str] | None = None,
    auto_archive_duration: int = 1440,
) -> dict[str, Any]:
    """Create a new thread post inside a Discord Forum channel."""
    token = _resolve_discord_token()
    if not token:
        return {"success": False, "error": "DISCORD_TOKEN not set"}
    payload: dict[str, Any] = {
        "name": name[:100],
        "auto_archive_duration": auto_archive_duration,
        "message": {"content": content[:2000]},
    }
    if applied_tags:
        payload["applied_tags"] = applied_tags
    async with httpx.AsyncClient(timeout=20.0) as client:
        r = await client.post(
            f"{DISCORD_API}/channels/{channel_id}/threads",
            headers=_auth_headers(token),
            json=payload,
        )
        if r.status_code not in (200, 201):
            return {"success": False, "error": f"Discord HTTP {r.status_code}: {r.text[:300]}"}
        return {"success": True, "post": r.json()}


async def add_reaction(*, channel_id: str, message_id: str, emoji: str) -> dict[str, Any]:
    """Add an emoji reaction to a Discord message."""
    token = _resolve_discord_token()
    if not token:
        return {"success": False, "error": "DISCORD_TOKEN not set"}
    encoded = urllib.parse.quote(emoji, safe="")
    async with httpx.AsyncClient(timeout=15.0) as client:
        r = await client.put(
            f"{DISCORD_API}/channels/{channel_id}/messages/{message_id}/reactions/{encoded}/@me",
            headers=_auth_headers(token),
        )
        if r.status_code not in (200, 204):
            return {"success": False, "error": f"Discord HTTP {r.status_code}: {r.text[:300]}"}
        return {"success": True, "channel_id": channel_id, "message_id": message_id, "emoji": emoji}


async def list_reactions(*, channel_id: str, message_id: str, emoji: str, limit: int = 25) -> dict[str, Any]:
    """List users who reacted with an emoji on a Discord message."""
    token = _resolve_discord_token()
    if not token:
        return {"success": False, "error": "DISCORD_TOKEN not set"}
    encoded = urllib.parse.quote(emoji, safe="")
    clamped = max(1, min(100, int(limit)))
    async with httpx.AsyncClient(timeout=15.0) as client:
        r = await client.get(
            f"{DISCORD_API}/channels/{channel_id}/messages/{message_id}/reactions/{encoded}?limit={clamped}",
            headers=_auth_headers(token),
        )
        if r.status_code != 200:
            return {"success": False, "error": f"Discord HTTP {r.status_code}: {r.text[:300]}"}
        users = r.json()
        return {"success": True, "count": len(users), "users": users}


async def discord_fleet_tool(
    operation: Annotated[
        Literal[
            "notify_fleet",
            "list_notify_routes",
            "set_notify_route",
            "devcraft_status",
            "devcraft_digest",
            "sync_repo_channels",
            "request_approval",
            "resolve_approval",
            "distill_to_memops",
            "trigger_reaction",
            "create_thread",
            "archive_thread",
            "create_forum_post",
            "add_reaction",
            "list_reactions",
        ],
        Field(description="Fleet/DevCraft/Extended Discord operation to perform."),
    ] = "devcraft_status",
    channel_id: Annotated[str, Field(description="Target Discord channel snowflake ID.")] = "",
    guild_id: Annotated[str, Field(description="Discord guild snowflake ID (for sync_repo_channels).")] = "",
    thread_id: Annotated[str, Field(description="Discord thread ID (for archive_thread).")] = "",
    message_id: Annotated[str, Field(description="Discord message ID (for threads/reactions/approvals).")] = "",
    title: Annotated[str, Field(description="Title for notify_fleet, request_approval, or distill_to_memops.")] = "",
    body: Annotated[
        str, Field(description="Body/content for notify_fleet, create_forum_post, or reaction trigger.")
    ] = "",
    name: Annotated[str, Field(description="Name for create_thread or create_forum_post.")] = "",
    severity: Annotated[str, Field(description="Severity: info|success|warning|error|critical.")] = "info",
    topic: Annotated[str, Field(description="Notification topic (e.g. ci, ops, digest, approvals).")] = "general",
    repo: Annotated[str, Field(description="Fleet repo name for repo-channel routing.")] = "",
    dedupe_key: Annotated[
        str, Field(description="Optional deduplication key to group alerts into a single thread.")
    ] = "",
    route_key: Annotated[
        str, Field(description="Route key for set_notify_route (e.g. topic:ci, repo:calibre-mcp).")
    ] = "",
    action: Annotated[str, Field(description="Action identifier for request_approval.")] = "",
    approval_id: Annotated[str, Field(description="Approval ID for resolve_approval.")] = "",
    decision: Annotated[str, Field(description="Decision for resolve_approval: approved|rejected.")] = "approved",
    emoji: Annotated[str, Field(description="Emoji for add_reaction, list_reactions, or trigger_reaction.")] = "",
    folder: Annotated[str, Field(description="Target Memops folder for distill_to_memops.")] = "discord",
    limit: Annotated[int, Field(description="Max messages/users to fetch (1-100).", ge=1, le=100)] = 30,
    dry_run: Annotated[bool, Field(description="Preview payload without sending external HTTP calls.")] = False,
) -> dict[str, Any]:
    """Fleet control plane, DevCraft bridge, Memops distiller, and extended Discord primitives.

    [RATIONALE] Consolidates 15 fleet-level Discord operations (notification bus, DevCraft
    cooperation, Memops distillation, and Forum/Thread/Reaction primitives) into a single
    portmanteau tool without bloating the core REST portmanteau.

    ## Return Format
    {"success": bool, ...operation-specific fields, "error": str (on failure)}

    ## Examples
    - discord_fleet_tool(operation="notify_fleet", title="Build Failed", repo="calibre-mcp", severity="error", dedupe_key="ci:calibre")
    - discord_fleet_tool(operation="devcraft_digest", dry_run=True)
    - discord_fleet_tool(operation="distill_to_memops", channel_id="123456", folder="discord")
    """
    if operation == "notify_fleet":
        return await send_fleet_notification(
            title=title or "Fleet Notification",
            body=body,
            severity=severity,
            topic=topic,
            repo=repo,
            dedupe_key=dedupe_key,
            channel_id=channel_id,
            dry_run=dry_run,
        )
    if operation == "list_notify_routes":
        return {"success": True, "routes": store.list_notify_routes()}
    if operation == "set_notify_route":
        if not route_key or not channel_id:
            return {"success": False, "error": "route_key and channel_id are required"}
        return {"success": True, "route": store.upsert_notify_route(route_key, channel_id, label=title)}
    if operation == "devcraft_status":
        return await get_devcraft_overview()
    if operation == "devcraft_digest":
        return await post_morning_digest(channel_id=channel_id, dry_run=dry_run)
    if operation == "sync_repo_channels":
        if not guild_id:
            return {"success": False, "error": "guild_id is required"}
        return await sync_repo_channel_routes(guild_id)
    if operation == "request_approval":
        return await post_remote_approval(
            title=title or "Action Approval", action=action or "manual", details=body, channel_id=channel_id
        )
    if operation == "resolve_approval":
        if not approval_id:
            return {"success": False, "error": "approval_id is required"}
        resolved = store.resolve_approval(approval_id, decision, resolved_by="mcp")
        return {"success": resolved is not None, "approval": resolved}
    if operation == "distill_to_memops":
        if not channel_id:
            return {"success": False, "error": "channel_id is required"}
        return await distill_channel_to_memops(
            channel_id=channel_id, title=title, folder=folder, limit=limit, dry_run=dry_run
        )
    if operation == "trigger_reaction":
        return await handle_reaction_trigger(emoji=emoji, channel_id=channel_id, message_id=message_id, content=body)
    if operation == "create_thread":
        return await create_thread(channel_id=channel_id, name=name or title or "Thread", message_id=message_id)
    if operation == "archive_thread":
        return await archive_thread(thread_id=thread_id)
    if operation == "create_forum_post":
        return await create_forum_post(channel_id=channel_id, name=name or title or "Post", content=body)
    if operation == "add_reaction":
        return await add_reaction(channel_id=channel_id, message_id=message_id, emoji=emoji)
    if operation == "list_reactions":
        return await list_reactions(channel_id=channel_id, message_id=message_id, emoji=emoji, limit=limit)
    return {"success": False, "error": f"Unknown operation: {operation}"}


def register_fleet_tools(mcp: Any) -> None:
    """Register the consolidated fleet/DevCraft/extended Discord tool on FastMCP."""
    mcp.tool()(discord_fleet_tool)

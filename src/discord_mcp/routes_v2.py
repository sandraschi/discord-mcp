"""Modular FastAPI v2 router for Fleet Notify Bus, DevCraft Bridge, Memops Distiller, and Extended Discord Ops."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from .devcraft_bridge import (
    get_devcraft_overview,
    poll_ci_failures_once,
    post_morning_digest,
    post_remote_approval,
    sync_repo_channel_routes,
)
from .distiller import distill_channel_to_memops, handle_reaction_trigger
from .notify import send_fleet_notification
from .ops_extended import add_reaction, archive_thread, create_forum_post, create_thread, list_reactions
from .scheduler import configure_devcraft_automation, get_devcraft_automation
from .storage import store

router = APIRouter(prefix="/api/v1", tags=["fleet-v2"])


class NotifyBody(BaseModel):
    title: str
    body: str = ""
    severity: str = "info"
    topic: str = "general"
    repo: str = ""
    fields: list[dict[str, Any]] | None = None
    dedupe_key: str = ""
    channel_id: str = ""
    dry_run: bool = False


class NotifyRouteBody(BaseModel):
    route_key: str
    channel_id: str
    label: str = ""


class DigestBody(BaseModel):
    channel_id: str = ""
    dry_run: bool = False


class SyncChannelsBody(BaseModel):
    guild_id: str
    repos_root: str = r"D:\Dev\repos"


class ApprovalCreateBody(BaseModel):
    title: str
    action: str
    details: str = ""
    channel_id: str = ""


class ApprovalResolveBody(BaseModel):
    decision: str = Field(description="approved or rejected")
    resolved_by: str = "webapp"


class DistillBody(BaseModel):
    channel_id: str
    title: str = ""
    folder: str = "discord"
    limit: int = 30
    tags: list[str] | None = None
    dry_run: bool = False


class ReactionTriggerBody(BaseModel):
    emoji: str
    channel_id: str
    message_id: str = ""
    content: str = ""
    author: str = "webapp"


class CreateThreadBody(BaseModel):
    name: str
    message_id: str = ""
    auto_archive_duration: int = 1440
    thread_type: int = 11


class ArchiveThreadBody(BaseModel):
    archived: bool = True
    locked: bool = False


class CreateForumPostBody(BaseModel):
    name: str
    content: str
    applied_tags: list[str] | None = None


class AddReactionBody(BaseModel):
    emoji: str


# ---- Fleet Notification Bus ----


@router.post("/notify")
async def api_notify(body: NotifyBody):
    return await send_fleet_notification(
        title=body.title,
        body=body.body,
        severity=body.severity,
        topic=body.topic,
        repo=body.repo,
        fields=body.fields,
        dedupe_key=body.dedupe_key,
        channel_id=body.channel_id,
        dry_run=body.dry_run,
    )


@router.get("/notify/routes")
async def api_list_notify_routes():
    return {"success": True, "routes": store.list_notify_routes()}


@router.post("/notify/routes")
async def api_upsert_notify_route(body: NotifyRouteBody):
    if not body.route_key.strip() or not body.channel_id.strip():
        raise HTTPException(status_code=400, detail="route_key and channel_id are required")
    route = store.upsert_notify_route(body.route_key.strip(), body.channel_id.strip(), body.label.strip())
    return {"success": True, "route": route}


@router.delete("/notify/routes/{route_key:path}")
async def api_delete_notify_route(route_key: str):
    deleted = store.delete_notify_route(route_key)
    return {"success": deleted, "route_key": route_key}


@router.get("/notify/history")
async def api_notify_history(limit: int = 50):
    return {"success": True, "history": store.list_notify_history(limit=limit)}


# ---- DevCraft Bridge ----


@router.get("/devcraft/status")
async def api_devcraft_status():
    return await get_devcraft_overview()


@router.post("/devcraft/digest")
async def api_devcraft_digest(body: DigestBody):
    return await post_morning_digest(channel_id=body.channel_id, dry_run=body.dry_run)


class AutomationConfigBody(BaseModel):
    digest_enabled: bool | None = None
    digest_hour: int | None = None
    digest_channel_id: str | None = None
    ci_watch_enabled: bool | None = None
    ci_interval_minutes: int | None = None


@router.get("/devcraft/automation")
async def api_get_devcraft_automation():
    return {"success": True, "automation": get_devcraft_automation()}


@router.post("/devcraft/automation")
async def api_set_devcraft_automation(body: AutomationConfigBody):
    updated = configure_devcraft_automation(
        digest_enabled=body.digest_enabled,
        digest_hour=body.digest_hour,
        digest_channel_id=body.digest_channel_id,
        ci_watch_enabled=body.ci_watch_enabled,
        ci_interval_minutes=body.ci_interval_minutes,
    )
    return {"success": True, "automation": updated}


@router.post("/devcraft/poll-ci")
async def api_poll_devcraft_ci(dry_run: bool = False):
    return await poll_ci_failures_once(dry_run=dry_run)


@router.post("/devcraft/sync-channels")
async def api_devcraft_sync_channels(body: SyncChannelsBody):
    return await sync_repo_channel_routes(body.guild_id, repos_root=body.repos_root)


@router.get("/devcraft/approvals")
async def api_list_approvals(status: str | None = None, limit: int = 50):
    return {"success": True, "approvals": store.list_approvals(status=status, limit=limit)}


@router.post("/devcraft/approvals")
async def api_create_approval(body: ApprovalCreateBody):
    return await post_remote_approval(
        title=body.title,
        action=body.action,
        details=body.details,
        channel_id=body.channel_id,
    )


@router.post("/devcraft/approvals/{approval_id}/resolve")
async def api_resolve_approval(approval_id: str, body: ApprovalResolveBody):
    resolved = store.resolve_approval(approval_id, body.decision, resolved_by=body.resolved_by)
    if not resolved:
        raise HTTPException(status_code=404, detail="Approval not found")
    return {"success": True, "approval": resolved}


# ---- Memops Distiller & Reaction Triggers ----


@router.post("/distill/memops")
async def api_distill_memops(body: DistillBody):
    return await distill_channel_to_memops(
        channel_id=body.channel_id,
        title=body.title,
        folder=body.folder,
        limit=body.limit,
        tags=body.tags,
        dry_run=body.dry_run,
    )


@router.post("/reactions/trigger")
async def api_trigger_reaction(body: ReactionTriggerBody):
    return await handle_reaction_trigger(
        emoji=body.emoji,
        channel_id=body.channel_id,
        message_id=body.message_id,
        content=body.content,
        author=body.author,
    )


# ---- Extended Discord Primitives (Forums, Threads, Reactions) ----


@router.post("/channels/{channel_id}/threads")
async def api_create_thread(channel_id: str, body: CreateThreadBody):
    return await create_thread(
        channel_id=channel_id,
        name=body.name,
        message_id=body.message_id,
        auto_archive_duration=body.auto_archive_duration,
        thread_type=body.thread_type,
    )


@router.patch("/threads/{thread_id}")
async def api_archive_thread(thread_id: str, body: ArchiveThreadBody):
    return await archive_thread(thread_id=thread_id, archived=body.archived, locked=body.locked)


@router.post("/channels/{channel_id}/forum-posts")
async def api_create_forum_post(channel_id: str, body: CreateForumPostBody):
    return await create_forum_post(
        channel_id=channel_id,
        name=body.name,
        content=body.content,
        applied_tags=body.applied_tags,
    )


@router.post("/channels/{channel_id}/messages/{message_id}/reactions")
async def api_add_reaction(channel_id: str, message_id: str, body: AddReactionBody):
    return await add_reaction(channel_id=channel_id, message_id=message_id, emoji=body.emoji)


@router.get("/channels/{channel_id}/messages/{message_id}/reactions/{emoji}")
async def api_list_reactions(channel_id: str, message_id: str, emoji: str, limit: int = 25):
    return await list_reactions(channel_id=channel_id, message_id=message_id, emoji=emoji, limit=limit)

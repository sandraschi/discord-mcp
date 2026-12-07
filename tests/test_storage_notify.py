"""Unit tests for WAL SQLite storage and universal fleet notification bus."""

from __future__ import annotations

import pytest

from discord_mcp.notify import build_notify_embed, resolve_notify_channel, send_fleet_notification
from discord_mcp.storage import DiscordStore


def test_store_analytics_and_routes(tmp_path):
    db = DiscordStore(tmp_path / "test.db")
    db.increment_counter("api_calls_count", 3)
    db.increment_counter("errors_count", 1)
    db.increment_hourly_messages("15:00", 7)

    loaded = db.load_analytics()
    assert loaded["counters"]["api_calls_count"] == 3.0
    assert loaded["counters"]["errors_count"] == 1.0
    assert loaded["hourly"]["15:00"] == 7

    db.upsert_notify_route("repo:calibre-mcp", "111", "calibre")
    db.upsert_notify_route("topic:ci", "222", "ci")
    db.upsert_notify_route("default", "333", "fallback")

    assert resolve_notify_channel(channel_id="999", repo="calibre-mcp", topic="ci", db=db) == ("999", "explicit")
    assert resolve_notify_channel(repo="calibre-mcp", topic="ci", db=db) == ("111", "repo:calibre-mcp")
    assert resolve_notify_channel(repo="unknown", topic="ci", db=db) == ("222", "topic:ci")
    assert resolve_notify_channel(repo="unknown", topic="other", db=db) == ("333", "default")

    assert db.delete_notify_route("default") is True
    assert db.delete_notify_route("default") is False


def test_store_approvals_lifecycle(tmp_path):
    db = DiscordStore(tmp_path / "test.db")
    apr = db.create_approval(
        title="Restart discord-mcp",
        action="devcraft_restart_service",
        details="service=discord-mcp",
        channel_id="555",
        message_id="msg_1",
    )
    assert apr["status"] == "pending"
    found = db.find_pending_approval_by_message("msg_1")
    assert found is not None
    assert found["id"] == apr["id"]

    resolved = db.resolve_approval(apr["id"], "approved", resolved_by="sandra")
    assert resolved is not None
    assert resolved["status"] == "approved"
    assert resolved["resolved_by"] == "sandra"
    assert db.find_pending_approval_by_message("msg_1") is None


@pytest.mark.asyncio
async def test_notify_dry_run_and_embed(tmp_path):
    db = DiscordStore(tmp_path / "test.db")
    db.upsert_notify_route("topic:ops", "777", "ops")

    embed = build_notify_embed(
        title="CI Failed",
        body="ruff failed on main",
        severity="error",
        topic="ops",
        repo="discord-mcp",
        fields=[{"name": "Branch", "value": "main", "inline": True}],
    )
    assert "[ERR] CI Failed" in embed["title"]
    assert embed["color"] == 0xEF4444
    assert embed["fields"][0]["name"] == "Branch"

    out = await send_fleet_notification(
        title="CI Failed",
        body="ruff failed on main",
        severity="error",
        topic="ops",
        repo="discord-mcp",
        dry_run=True,
        db=db,
    )
    assert out["success"] is True
    assert out["dry_run"] is True
    assert out["channel_id"] == "777"
    assert out["route_source"] == "topic:ops"

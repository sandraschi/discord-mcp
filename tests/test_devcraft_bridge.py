"""Unit tests for the DevCraft <-> Discord fleet bridge."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from discord_mcp.devcraft_bridge import (
    handle_discord_devcraft_command,
    post_morning_digest,
    post_remote_approval,
    sync_repo_channel_routes,
)
from discord_mcp.storage import DiscordStore


@pytest.mark.asyncio
async def test_post_morning_digest_dry_run(tmp_path):
    db = DiscordStore(tmp_path / "test.db")
    db.upsert_notify_route("topic:digest", "12345", "#fleet-digest")

    fake_overview = {
        "available": True,
        "binary": "devcraft-mcp.exe",
        "status": {
            "version": "0.5.0",
            "root": "D:\\Dev\\repos",
            "crafts": 97,
            "dirty_worktrees": 12,
            "todos_open": 2,
            "claims": 3,
            "stale_claims": 1,
            "open_issues": 10,
            "open_prs": 4,
            "sync_drift": 1,
            "stale_prs": 0,
            "digest_age_hours": 2,
            "digest_stale": False,
        },
    }
    with patch("discord_mcp.devcraft_bridge.get_devcraft_overview", new=AsyncMock(return_value=fake_overview)):
        out = await post_morning_digest(dry_run=True, db=db)

    assert out["success"] is True
    assert out["channel_id"] == "12345"
    assert "DevCraft Morning Fleet Digest" in out["embed"]["title"]
    assert out["embed"]["color"] == 0xF59E0B  # warning because stale_claims=1


@pytest.mark.asyncio
async def test_sync_repo_channel_routes(tmp_path):
    db = DiscordStore(tmp_path / "test.db")
    repos_dir = tmp_path / "repos"
    (repos_dir / "calibre-mcp").mkdir(parents=True)
    (repos_dir / "devcraft").mkdir(parents=True)

    fake_channels = {
        "success": True,
        "channels": [
            {"id": "1001", "name": "calibre", "type": 0},
            {"id": "1002", "name": "devcraft", "type": 15},
            {"id": "1003", "name": "random-chat", "type": 0},
            {"id": "1004", "name": "voice-room", "type": 2},
        ],
    }
    with patch("discord_mcp.devcraft_bridge.discord_tool", new=AsyncMock(return_value=fake_channels)):
        res = await sync_repo_channel_routes("guild_1", repos_root=repos_dir, db=db)

    assert res["success"] is True
    assert res["matched_count"] == 2
    assert db.get_notify_route("repo:calibre-mcp") == "1001"
    assert db.get_notify_route("repo:devcraft") == "1002"


@pytest.mark.asyncio
async def test_handle_discord_devcraft_command_todo(monkeypatch):
    monkeypatch.setenv("DISCORD_OPERATOR_USER_IDS", "480")
    with (
        patch(
            "discord_mcp.devcraft_bridge.run_devcraft_tool", new=AsyncMock(return_value={"success": True, "data": {}})
        ) as mock_dc,
        patch("discord_mcp.devcraft_bridge.discord_tool", new=AsyncMock(return_value={"success": True})) as mock_send,
    ):
        res = await handle_discord_devcraft_command(
            "chan_1", "!todo ship discord bridge", author="sandra", author_id="480"
        )

    assert res is not None
    assert res["command"] == "!todo"
    mock_dc.assert_awaited_once_with("devcraft_todo_add", ["--title", "ship discord bridge"])
    mock_send.assert_awaited_once()


@pytest.mark.asyncio
async def test_post_remote_approval_records_pending(tmp_path):
    db = DiscordStore(tmp_path / "test.db")
    res = await post_remote_approval(
        title="Restart NSSM",
        action="devcraft_restart_service",
        details="discord-mcp",
        db=db,
    )
    assert res["success"] is True
    assert res["approval"]["status"] == "pending"
    assert len(db.list_approvals(status="pending")) == 1

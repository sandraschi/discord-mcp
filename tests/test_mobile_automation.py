"""Unit tests for Option B: Gateway reaction listener and DevCraft scheduled automation."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from discord_mcp.devcraft_bridge import poll_ci_failures_once
from discord_mcp.message_watcher import _dispatch_reaction_add
from discord_mcp.scheduler import configure_devcraft_automation, get_devcraft_automation
from discord_mcp.server import app
from discord_mcp.storage import DiscordStore

client = TestClient(app)


@pytest.mark.asyncio
async def test_gateway_reaction_ignores_bot_and_dispatches_user(monkeypatch):
    monkeypatch.setenv("DISCORD_OPERATOR_USER_IDS", "480")
    bot_event = {
        "channel_id": "ch_1",
        "message_id": "m_1",
        "emoji": {"name": "✅"},
        "member": {"user": {"username": "mybot", "bot": True}},
    }
    assert await _dispatch_reaction_add(bot_event) is None

    user_event = {
        "user_id": "480",
        "channel_id": "ch_1",
        "message_id": "m_2",
        "emoji": {"name": "✅"},
        "member": {"user": {"username": "sandra", "bot": False}},
    }
    with patch(
        "discord_mcp.distiller.handle_reaction_trigger", new=AsyncMock(return_value={"success": True})
    ) as mock_tr:
        res = await _dispatch_reaction_add(user_event)
    assert res == {"success": True}
    mock_tr.assert_awaited_once_with(
        emoji="✅",
        channel_id="ch_1",
        message_id="m_2",
        content="",
        author="sandra",
    )


@pytest.mark.asyncio
async def test_poll_ci_failures_once_dedupes_to_repo_routes(tmp_path):
    db = DiscordStore(tmp_path / "test.db")
    db.upsert_notify_route("repo:calibre-mcp", "chan_calibre", "#calibre")

    fake_ci = {
        "success": True,
        "data": {
            "failures": [
                {"repo": "calibre-mcp", "workflow": "CI", "branch": "main", "url": "https://github.com/x/y"},
            ]
        },
    }
    with patch("discord_mcp.devcraft_bridge.run_devcraft_tool", new=AsyncMock(return_value=fake_ci)):
        out = await poll_ci_failures_once(dry_run=True, db=db)

    assert out["success"] is True
    assert out["failures_found"] == 1
    assert out["dispatched"] == 1
    assert out["results"][0]["result"]["channel_id"] == "chan_calibre"


def test_devcraft_automation_config_and_routes():
    updated = configure_devcraft_automation(
        digest_enabled=True, digest_hour=9, ci_watch_enabled=True, ci_interval_minutes=20
    )
    assert updated["digest_enabled"] is True
    assert updated["digest_hour"] == 9
    assert updated["ci_interval_minutes"] == 20
    assert get_devcraft_automation()["ci_watch_enabled"] is True

    r = client.get("/api/v1/devcraft/automation")
    assert r.status_code == 200
    assert r.json()["automation"]["digest_hour"] == 9

    # Reset back to safe defaults
    configure_devcraft_automation(digest_enabled=False, ci_watch_enabled=False)

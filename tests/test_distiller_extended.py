"""Unit tests for Memops distiller, reaction triggers, extended ops, and v2 REST routes."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from discord_mcp.distiller import distill_channel_to_memops, handle_reaction_trigger
from discord_mcp.server import app
from discord_mcp.storage import DiscordStore

client = TestClient(app)


@pytest.mark.asyncio
async def test_distill_channel_to_memops_dry_run():
    fake_msgs = {
        "success": True,
        "messages": [
            {"id": "2", "author": "sandra", "content": "Let's use SQLite WAL mode."},
            {"id": "1", "author": "bot", "content": "How should we persist telemetry?"},
        ],
    }
    with (
        patch("discord_mcp.distiller.discord_tool", new=AsyncMock(return_value=fake_msgs)),
        patch(
            "discord_mcp.distiller._summarize_with_local_llm",
            new=AsyncMock(return_value=("## Summary\nUse SQLite WAL.", True)),
        ),
    ):
        res = await distill_channel_to_memops(
            channel_id="ch_42", title="Telemetry Plan", folder="discord", dry_run=True
        )

    assert res["success"] is True
    assert res["dry_run"] is True
    assert res["used_llm"] is True
    assert res["message_count"] == 2
    assert res["payload"]["title"] == "Telemetry Plan"
    assert "Use SQLite WAL." in res["payload"]["content"]


@pytest.mark.asyncio
async def test_reaction_trigger_approvals_and_todo(tmp_path):
    db = DiscordStore(tmp_path / "test.db")
    db.create_approval(title="Deploy", action="deploy", message_id="m_99")

    res = await handle_reaction_trigger(emoji="✅", channel_id="ch_1", message_id="m_99", author="sandra", db=db)
    assert res["success"] is True
    assert res["action"] == "resolve_approval"
    assert res["approval"]["status"] == "approved"

    with patch(
        "discord_mcp.distiller.run_devcraft_tool", new=AsyncMock(return_value={"success": True, "data": {}})
    ) as mock_dc:
        todo_res = await handle_reaction_trigger(
            emoji="📌",
            channel_id="ch_1",
            message_id="m_100",
            content="Check calibre-mcp port",
            db=db,
        )
    assert todo_res["success"] is True
    assert todo_res["action"] == "devcraft_todo_add"
    mock_dc.assert_awaited_once_with("devcraft_todo_add", ["--title", "Check calibre-mcp port"])


def test_v2_routes_mounted():
    r = client.get("/api/v1/notify/routes")
    assert r.status_code == 200
    assert r.json()["success"] is True

    r2 = client.get("/api/v1/devcraft/approvals")
    assert r2.status_code == 200
    assert r2.json()["success"] is True

    r3 = client.post(
        "/api/v1/notify",
        json={"title": "Test", "body": "Hello", "channel_id": "12345", "dry_run": True},
    )
    assert r3.status_code == 200
    assert r3.json()["success"] is True
    assert r3.json()["dry_run"] is True

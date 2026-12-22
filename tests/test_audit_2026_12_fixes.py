"""Regression tests for the 2026-12-22 audit. Each one failed before its fix."""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, patch

import httpx
import pytest

from discord_mcp import message_watcher, notify, rules, scheduler
from discord_mcp.devcraft_bridge import handle_discord_devcraft_command, post_remote_approval
from discord_mcp.portmanteau import _serialize_message, discord_tool
from discord_mcp.storage import DiscordStore
from tests.helpers import discord_response

OPERATOR = "480"


@pytest.fixture
def discord_http(monkeypatch):
    """Route notify's own httpx client to a fake Discord; returns the recorded requests."""
    calls: list[tuple[str, str, dict]] = []
    state = {"status": 200}

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content) if request.content else {}
        calls.append((request.method, request.url.path, body))
        return httpx.Response(state["status"], json={"id": "m1"})

    real_client = httpx.AsyncClient

    def fake_client(**kwargs):
        return real_client(transport=httpx.MockTransport(handler), **kwargs)

    monkeypatch.setattr(notify.httpx, "AsyncClient", fake_client)
    return calls, state


@pytest.fixture
def sched_db(tmp_path, monkeypatch):
    monkeypatch.setattr(scheduler, "_DB_PATH", tmp_path / "sched.sqlite3")


# --- 1. notifications ---


async def test_notification_is_really_sent(tmp_path, discord_http):
    calls, _ = discord_http
    out = await notify.send_fleet_notification(title="Hi", channel_id="c1", db=DiscordStore(tmp_path / "t.db"))
    assert out["success"] is True
    assert out["message_id"] == "m1"
    method, path, body = calls[0]
    assert (method, path) == ("POST", "/api/v10/channels/c1/messages")
    assert "Hi" in body["embeds"][0]["title"]


async def test_notification_respects_rate_limit(tmp_path, discord_http):
    db = DiscordStore(tmp_path / "t.db")
    await notify.send_fleet_notification(title="one", channel_id="c1", db=db)
    out = await notify.send_fleet_notification(title="two", channel_id="c1", db=db)
    assert out["success"] is False
    assert "Rate limit" in out["error"]


# --- 9. approvals ---


async def test_approval_reports_failed_post(tmp_path, discord_http):
    _, state = discord_http
    state["status"] = 403
    db = DiscordStore(tmp_path / "t.db")
    out = await post_remote_approval(title="t", action="a", channel_id="c1", db=db)
    assert out["success"] is False
    assert "403" in out["error"]
    assert db.list_approvals() == []


async def test_approval_posted_is_tracked_by_message(tmp_path, discord_http):
    db = DiscordStore(tmp_path / "t.db")
    out = await post_remote_approval(title="t", action="a", channel_id="c1", db=db)
    assert out["success"] is True
    assert out["posted"] is True
    assert db.find_pending_approval_by_message("m1") is not None


# --- 2. scheduler ---


def _iso(delta: timedelta) -> str:
    return (datetime.now(UTC) + delta).strftime("%Y-%m-%dT%H:%M:%S.000Z")  # what the webapp sends


def test_scheduled_messages_can_be_listed(sched_db):
    scheduler.create_scheduled_message("g", "c", "hi", _iso(timedelta(hours=1)))
    out = scheduler.list_scheduled_messages()
    assert out["success"] is True
    assert out["messages"][0]["content"] == "hi"


def test_due_message_is_due_the_same_day_and_future_is_not(sched_db):
    scheduler.create_scheduled_message("g", "c", "past", _iso(timedelta(minutes=-1)))
    scheduler.create_scheduled_message("g", "c", "future", _iso(timedelta(minutes=2)))
    conn = scheduler._get_conn()
    try:
        assert [row[3] for row in scheduler._due_messages(conn)] == ["past"]
    finally:
        conn.close()


@pytest.mark.parametrize(
    ("given", "stored"),
    [
        ("2026-07-01T10:00:00.000Z", "2026-07-01T10:00:00Z"),
        ("2026-07-01T10:00:00+02:00", "2026-07-01T08:00:00Z"),
        ("2026-07-01T10:00", "2026-07-01T08:00:00Z"),  # no offset: Vienna, summer
        ("2026-12-01T10:00", "2026-12-01T09:00:00Z"),  # no offset: Vienna, winter
    ],
)
def test_scheduled_time_is_stored_as_utc(sched_db, given, stored):
    scheduler.create_scheduled_message("g", "c", "x", given)
    assert scheduler.list_scheduled_messages()["messages"][0]["scheduled_at"] == stored


@pytest.mark.parametrize(
    ("content", "when"),
    [("x", "tomorrow"), ("x" * 2001, "2026-07-01T10:00:00Z")],
    ids=["bad-date", "too-long"],
)
def test_unsendable_schedule_is_refused(sched_db, content, when):
    assert scheduler.create_scheduled_message("g", "c", content, when)["success"] is False


async def test_rate_limited_scheduled_message_stays_pending(sched_db, mock_discord):
    mock_discord.return_value = discord_response(200, json_body={"id": "1"}, method="POST")
    for i in range(2):
        scheduler.create_scheduled_message("g", f"c{i}", f"m{i}", _iso(timedelta(minutes=-1)))
    conn = scheduler._get_conn()
    try:
        for row in scheduler._due_messages(conn):
            await scheduler._send_scheduled(conn, row)
        states = [r[0] for r in conn.execute("SELECT status FROM scheduled_messages ORDER BY id")]
    finally:
        conn.close()
    assert states == ["sent", "pending"]


def test_list_failure_is_an_http_error(client):
    with patch("discord_mcp.server.list_scheduled_messages", return_value={"success": False, "error": "boom"}):
        assert client.get("/api/v1/scheduled-messages").status_code == 500


# --- 3. RAG ---


def _fake_ingest(messages, *, guild_name="", channel_name="", channel_id="", guild_id=""):
    _fake_ingest.seen = (len(messages), guild_name, channel_name, channel_id, guild_id)
    return {"success": True, "ingested": len(messages)}


def test_rag_sync_ingests(client, mock_discord, tmp_path, monkeypatch):
    monkeypatch.setenv("DISCORD_DEPOT_PATH", str(tmp_path))
    mock_discord.return_value = discord_response(200, json_body=[{"id": "1", "content": "x"}])
    with patch("discord_mcp.rag.ingest_messages", _fake_ingest):
        r = client.post("/api/v1/rag/sync", json={"channel_id": "c", "guild_id": "g", "channel_name": "n"})
    assert r.status_code == 200, r.text
    assert _fake_ingest.seen == (1, "", "n", "c", "g")


async def test_watcher_auto_rag_ingests():
    _fake_ingest.seen = None
    raw = {"id": "1", "channel_id": "c", "guild_id": "g", "author": {"username": "a", "id": "1"}, "content": "x"}
    with patch("discord_mcp.rag.ingest_messages", _fake_ingest):
        await message_watcher._dispatch_inbound({"channels": [{"channel_id": "c"}], "auto_rag": True}, raw)
    assert _fake_ingest.seen == (1, "", "", "c", "g")


# --- 4. poll mode answering bots ---


async def test_poll_mode_ignores_bot_authors(monkeypatch):
    def msg(mid: str, bot: bool) -> dict:
        return _serialize_message({"id": mid, "author": {"id": mid, "username": "u", "bot": bot}, "content": "x"})

    batches = [[], [msg("1", bot=False), msg("2", bot=True)]]
    sent: list[str] = []

    async def fake_tool(operation, content="", **_kwargs):
        if operation == "get_messages":
            return {"success": True, "messages": batches.pop(0)}
        sent.append(content)
        return {"success": True}

    async def fake_sleep(_seconds):
        if not batches:
            raise asyncio.CancelledError

    monkeypatch.setattr(message_watcher, "discord_tool", fake_tool)
    monkeypatch.setattr(message_watcher.asyncio, "sleep", fake_sleep)
    with pytest.raises(asyncio.CancelledError):
        await message_watcher._poll_loop({"channels": [{"channel_id": "c"}], "auto_reply": True})
    assert len(sent) == 1


# --- 5. assign_role rules ---


@pytest.mark.parametrize(
    ("value", "guild", "expected"),
    [
        ("555", "g", {"guild_id": "g", "user_id": "u", "role_id": "555"}),
        ("777, 555", "", {"guild_id": "777", "user_id": "u", "role_id": "555"}),
    ],
)
async def test_assign_role_rule(value, guild, expected):
    rule = {"condition_type": "contains", "condition_value": "x", "action_type": "assign_role", "action_value": value}
    message = {"content": "x", "guild_id": guild, "author_id": "u", "channel_id": "c", "author": "a"}
    with (
        patch.object(rules, "_load_rules", return_value=[rule]),
        patch.object(rules, "_assign_role", new=AsyncMock(return_value="ok")) as assign,
    ):
        await rules.evaluate_rules(message)
    assign.assert_awaited_once_with(**expected)


# --- 6. threads ---


async def test_active_threads_come_from_the_guild(mock_discord):
    async def respond(_client, _method, url, **_kwargs):
        if url.endswith("/channels/c1"):
            return discord_response(200, json_body={"id": "c1", "guild_id": "g1"})
        if url.endswith("/guilds/g1/threads/active"):
            threads = [{"id": "t1", "name": "a", "parent_id": "c1"}, {"id": "t2", "name": "b", "parent_id": "c2"}]
            return discord_response(200, json_body={"threads": threads})
        return discord_response(404, json_body={"message": "404: Not Found", "code": 0})

    mock_discord.side_effect = respond
    out = await discord_tool(operation="list_active_threads", channel_id="c1")
    assert [t["id"] for t in out["threads"]] == ["t1"]


async def test_active_threads_reports_errors(mock_discord):
    mock_discord.return_value = discord_response(404, json_body={"message": "Unknown Channel", "code": 10003})
    out = await discord_tool(operation="list_active_threads", channel_id="nope")
    assert out["success"] is False


# --- 7. operator allowlist ---


@pytest.mark.parametrize("command", ["!todo x", "!claim repo", "!release repo"])
@pytest.mark.parametrize(("allowed", "author_id"), [("", OPERATOR), (OPERATOR, "999"), (OPERATOR, "")])
async def test_devcraft_commands_refuse_strangers(monkeypatch, command, allowed, author_id):
    monkeypatch.setenv("DISCORD_OPERATOR_USER_IDS", allowed)
    with (
        patch("discord_mcp.devcraft_bridge.run_devcraft_tool", new=AsyncMock()) as run,
        patch("discord_mcp.devcraft_bridge.discord_tool", new=AsyncMock(return_value={"success": True})),
    ):
        await handle_discord_devcraft_command("c", command, author="sandra", author_id=author_id)
    run.assert_not_awaited()


async def test_watcher_passes_author_id_to_commands(monkeypatch):
    monkeypatch.setenv("DISCORD_OPERATOR_USER_IDS", f"1, {OPERATOR}")
    raw = {"id": "1", "channel_id": "c", "author": {"username": "s", "id": OPERATOR}, "content": "!claim repo"}
    with (
        patch("discord_mcp.devcraft_bridge.run_devcraft_tool", new=AsyncMock(return_value={"success": True})) as run,
        patch("discord_mcp.devcraft_bridge.discord_tool", new=AsyncMock(return_value={"success": True})),
    ):
        await message_watcher._dispatch_inbound({"channels": [{"channel_id": "c"}]}, raw)
    run.assert_awaited_once()


async def test_reactions_from_strangers_are_ignored(monkeypatch):
    monkeypatch.setenv("DISCORD_OPERATOR_USER_IDS", OPERATOR)
    event = {"channel_id": "c", "message_id": "m", "user_id": "999", "emoji": {"name": "brain"}}
    with patch("discord_mcp.distiller.handle_reaction_trigger", new=AsyncMock()) as trigger:
        assert await message_watcher._dispatch_reaction_add(event) is None
    trigger.assert_not_awaited()


# --- Embed Builder ---


def test_send_embed(client, mock_discord):
    mock_discord.return_value = discord_response(200, json_body={"id": "1"}, method="POST")
    embed = {"title": "T", "description": "D", "color": 255}
    r = client.post("/api/v1/channels/c1/messages", json={"content": "", "embeds": [embed]})
    assert r.status_code == 200, r.text
    assert mock_discord.call_args.kwargs["json"] == {"embeds": [embed]}


def test_send_nothing_is_refused(client, mock_discord):
    assert client.post("/api/v1/channels/c1/messages", json={"content": " "}).status_code == 422
    mock_discord.assert_not_awaited()

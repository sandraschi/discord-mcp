"""DevCraft <-> Discord Fleet Control Plane bridge.

Bridges discord-mcp to the local DevCraft Pure-Rust cockpit (`devcraft-mcp.exe`):
- Morning digest push (`devcraft_status` + `devcraft_ci_failures`)
- Per-repo channel auto-router (matches Discord channels to fleet checkouts)
- Mobile chat commands (`!todo`, `!claim`, `!release`, `!status`, `!ci`)
- Remote phone-in-the-loop approvals posted to `#approvals`
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import shutil
import time
from pathlib import Path
from typing import Any

import httpx

from .notify import _auth_headers, resolve_notify_channel, send_fleet_notification
from .portmanteau import DISCORD_API, _resolve_discord_token, discord_tool
from .storage import DiscordStore, store

logger = logging.getLogger("discord-mcp.devcraft")

_KNOWN_DEVCRAFT_PATHS = (
    Path.home() / "AppData" / "Local" / "Programs" / "DevCraft" / "devcraft-mcp.exe",
    Path(r"D:\Dev\repos\devcraft\target\release\devcraft-mcp.exe"),
)


_OPERATOR_COMMANDS = ("!todo", "!claim", "!release")


def is_operator(author_id: str) -> bool:
    """True when this Discord user id is in DISCORD_OPERATOR_USER_IDS. Unset means nobody."""
    allowed = {part.strip() for part in os.getenv("DISCORD_OPERATOR_USER_IDS", "").split(",") if part.strip()}
    return author_id in allowed


def find_devcraft_bin() -> str | None:
    """Resolve the devcraft-mcp executable path."""
    env_bin = os.getenv("DEVCRAFT_MCP_BIN", "").strip()
    if env_bin and Path(env_bin).is_file():
        return env_bin
    on_path = shutil.which("devcraft-mcp")
    if on_path:
        return on_path
    for candidate in _KNOWN_DEVCRAFT_PATHS:
        if candidate.is_file():
            return str(candidate)
    return None


async def run_devcraft_tool(
    tool_name: str,
    options: list[str] | None = None,
    *,
    timeout: float = 15.0,
) -> dict[str, Any]:
    """Execute `devcraft-mcp tool <tool_name> [options]` and return parsed JSON."""
    binary = find_devcraft_bin()
    if not binary:
        return {
            "success": False,
            "error": "devcraft-mcp executable not found. Install DevCraft or set DEVCRAFT_MCP_BIN.",
        }
    cmd = [binary, "tool", tool_name, *(options or [])]
    try:
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout_b, stderr_b = await asyncio.wait_for(proc.communicate(), timeout=timeout)
    except TimeoutError:
        return {"success": False, "error": f"devcraft-mcp tool {tool_name} timed out after {timeout}s"}
    except Exception as exc:
        return {"success": False, "error": f"Failed to run devcraft-mcp: {exc}"}

    stdout = stdout_b.decode("utf-8", errors="replace").strip()
    stderr = stderr_b.decode("utf-8", errors="replace").strip()
    if proc.returncode != 0:
        return {
            "success": False,
            "error": stderr or stdout or f"devcraft-mcp exited with {proc.returncode}",
            "returncode": proc.returncode,
        }
    if not stdout:
        return {"success": True, "data": {}}
    try:
        parsed = json.loads(stdout)
        return {"success": True, "data": parsed}
    except json.JSONDecodeError:
        return {"success": True, "data": {"raw": stdout}}


async def get_devcraft_overview() -> dict[str, Any]:
    """Fetch DevCraft cockpit status and open CI failures."""
    binary = find_devcraft_bin()
    if not binary:
        return {"available": False, "binary": None, "status": None, "error": "devcraft-mcp not found"}
    status_res = await run_devcraft_tool("devcraft_status")
    return {
        "available": status_res.get("success", False),
        "binary": binary,
        "status": status_res.get("data") if status_res.get("success") else None,
        "error": status_res.get("error"),
    }


async def post_morning_digest(
    *,
    channel_id: str = "",
    dry_run: bool = False,
    db: DiscordStore | None = None,
) -> dict[str, Any]:
    """Pull DevCraft morning status and publish a KPI embed to Discord."""
    overview = await get_devcraft_overview()
    if not overview.get("available") or not isinstance(overview.get("status"), dict):
        return {"success": False, "error": overview.get("error") or "DevCraft status unavailable"}

    st = overview["status"]
    fields = [
        {"name": "Crafts", "value": str(st.get("crafts", 0)), "inline": True},
        {"name": "Dirty Worktrees", "value": str(st.get("dirty_worktrees", 0)), "inline": True},
        {"name": "Open Todos", "value": str(st.get("todos_open", 0)), "inline": True},
        {"name": "Claims (Stale)", "value": f"{st.get('claims', 0)} ({st.get('stale_claims', 0)})", "inline": True},
        {"name": "Open Issues / PRs", "value": f"{st.get('open_issues', 0)} / {st.get('open_prs', 0)}", "inline": True},
        {
            "name": "Digest Age",
            "value": f"{st.get('digest_age_hours', '?')}h ({'stale' if st.get('digest_stale') else 'fresh'})",
            "inline": True,
        },
    ]
    severity = "warning" if st.get("digest_stale") or int(st.get("stale_claims", 0)) > 0 else "info"
    body = (
        f"DevCraft v{st.get('version', '?')} workspace `{st.get('root', '')}`.\n"
        f"Sync drift: **{st.get('sync_drift', 0)}** | Stale PRs: **{st.get('stale_prs', 0)}**."
    )
    return await send_fleet_notification(
        title="DevCraft Morning Fleet Digest",
        body=body,
        severity=severity,
        topic="digest",
        fields=fields,
        channel_id=channel_id,
        dry_run=dry_run,
        db=db,
    )


async def sync_repo_channel_routes(
    guild_id: str,
    *,
    repos_root: str | Path = r"D:\Dev\repos",
    db: DiscordStore | None = None,
) -> dict[str, Any]:
    """Match Discord guild text/forum channels to local fleet repo folders and save notify routes."""
    target_db = db or store
    root = Path(repos_root)
    if not root.is_dir():
        return {"success": False, "error": f"Repos root not found: {root}"}

    repo_names = {p.name.lower(): p.name for p in root.iterdir() if p.is_dir() and not p.name.startswith(".")}
    ch_res = await discord_tool(operation="list_channels", guild_id=guild_id)
    if not ch_res.get("success"):
        return {"success": False, "error": ch_res.get("error", "Failed to list guild channels")}

    matched: list[dict[str, str]] = []
    for ch in ch_res.get("channels") or []:
        ch_type = ch.get("type", 0)
        if ch_type not in (0, 5, 15):  # text, announcement, forum
            continue
        raw_name = str(ch.get("name", "")).lower().strip()
        ch_id = str(ch.get("id", ""))
        if not raw_name or not ch_id:
            continue
        short = raw_name.removeprefix("fleet-")
        candidates = (raw_name, f"{raw_name}-mcp", short, f"{short}-mcp")
        repo_match = next((repo_names[c] for c in candidates if c in repo_names), None)
        if repo_match:
            route_key = f"repo:{repo_match.lower()}"
            target_db.upsert_notify_route(route_key, ch_id, label=f"#{raw_name}")
            matched.append({"route_key": route_key, "repo": repo_match, "channel_id": ch_id, "channel": raw_name})

    return {"success": True, "matched_count": len(matched), "matched": matched}


async def post_remote_approval(
    *,
    title: str,
    action: str,
    details: str = "",
    channel_id: str = "",
    db: DiscordStore | None = None,
) -> dict[str, Any]:
    """Post a remote approval card to Discord and track it as pending in SQLite."""
    target_db = db or store
    resolved_ch, route_src = resolve_notify_channel(channel_id=channel_id, topic="approvals", db=target_db)
    message_id = ""

    if resolved_ch:
        res = await send_fleet_notification(
            title=f"Approval Required: {title}",
            body=f"**Action:** `{action}`\n{details}\n\nReact with ✅ to approve or ❌ to reject (or resolve in Webapp).",
            severity="warning",
            topic="approvals",
            channel_id=resolved_ch,
            db=target_db,
        )
        if not res.get("success"):
            # No card, no pending record: the caller can retry without leaving duplicates.
            return {"success": False, "posted": False, "error": res.get("error", "Discord post failed")}
        message_id = str(res.get("message_id", ""))

    # Record first: a card that is live on Discord must be resolvable whatever happens next.
    record = target_db.create_approval(
        title=title,
        action=action,
        details=details,
        channel_id=resolved_ch or "",
        message_id=message_id,
    )

    # Best-effort add reaction buttons for 1-tap mobile response
    token = _resolve_discord_token()
    if token and message_id:
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                for emoji in ("%E2%9C%85", "%E2%9D%8C"):
                    await client.put(
                        f"{DISCORD_API}/channels/{resolved_ch}/messages/{message_id}/reactions/{emoji}/@me",
                        headers=_auth_headers(token),
                    )
        except httpx.HTTPError as exc:
            logger.warning("Could not add reaction buttons to approval %s: %s", message_id, exc)
    # posted=False: no approvals channel is configured, so the card exists only in the webapp.
    return {"success": True, "posted": bool(message_id), "approval": record, "route_source": route_src}


async def handle_discord_devcraft_command(
    channel_id: str,
    content: str,
    author: str = "discord",
    author_id: str = "",
) -> dict[str, Any] | None:
    """Parse and execute mobile DevCraft chat commands (`!todo`, `!claim`, `!release`, `!status`, `!ci`).

    Commands that change something run only for users in DISCORD_OPERATOR_USER_IDS.
    """
    text = (content or "").strip()
    if not text.startswith("!"):
        return None
    parts = text.split(maxsplit=1)
    cmd = parts[0].lower()
    arg = parts[1].strip() if len(parts) > 1 else ""

    reply_text = ""
    if cmd in _OPERATOR_COMMANDS and not is_operator(author_id):
        logger.warning("Refused %s from non-operator %s (%s)", cmd, author, author_id or "no id")
        reply_text = f"`{cmd}` is limited to the operators of this server."
    elif cmd == "!todo" and arg:
        res = await run_devcraft_tool("devcraft_todo_add", ["--title", arg])
        reply_text = (
            f"Added DevCraft todo: **{arg}**" if res.get("success") else f"DevCraft todo failed: {res.get('error')}"
        )
    elif cmd == "!claim" and arg:
        res = await run_devcraft_tool("devcraft_claim", ["--repo", arg, "--holder", f"discord:{author}"])
        reply_text = (
            f"Claimed `{arg}` for `discord:{author}`." if res.get("success") else f"Claim failed: {res.get('error')}"
        )
    elif cmd == "!release" and arg:
        res = await run_devcraft_tool("devcraft_release", ["--repo", arg])
        reply_text = f"Released claim on `{arg}`." if res.get("success") else f"Release failed: {res.get('error')}"
    elif cmd == "!status":
        res = await run_devcraft_tool("devcraft_status")
        if res.get("success") and isinstance(res.get("data"), dict):
            d = res["data"]
            reply_text = (
                f"**DevCraft v{d.get('version', '?')}** | Crafts: {d.get('crafts', 0)} | "
                f"Dirty: {d.get('dirty_worktrees', 0)} | Todos: {d.get('todos_open', 0)} | "
                f"Claims: {d.get('claims', 0)} (stale: {d.get('stale_claims', 0)}) | "
                f"Issues/PRs: {d.get('open_issues', 0)}/{d.get('open_prs', 0)}"
            )
        else:
            reply_text = f"DevCraft status failed: {res.get('error')}"
    elif cmd == "!ci":
        res = await run_devcraft_tool("devcraft_ci_failures")
        if res.get("success"):
            snippet = json.dumps(res.get("data"), ensure_ascii=False)[:1500]
            reply_text = f"**DevCraft CI Failures:**\n```json\n{snippet}\n```"
        else:
            reply_text = f"DevCraft CI check failed: {res.get('error')}"
    else:
        return None

    if channel_id and reply_text:
        await discord_tool(operation="send_message", channel_id=channel_id, content=reply_text)
    return {"command": cmd, "arg": arg, "reply": reply_text}


# A poll waits out the send limits for up to this long; the rest waits for the next poll.
_CI_RETRY_SECONDS = 5.0
_CI_RETRY_BUDGET_SECONDS = 60.0


async def poll_ci_failures_once(
    *,
    dry_run: bool = False,
    db: DiscordStore | None = None,
) -> dict[str, Any]:
    """Poll DevCraft CI failures and dispatch deduplicated alerts to repo/ci channels."""
    res = await run_devcraft_tool("devcraft_ci_failures")
    if not res.get("success"):
        return {"success": False, "error": res.get("error", "devcraft_ci_failures failed"), "dispatched": 0}

    data = res.get("data")
    failures: list[dict[str, Any]] = []
    if isinstance(data, list):
        failures = [item for item in data if isinstance(item, dict)]
    elif isinstance(data, dict):
        raw_list = data.get("failures") or data.get("items") or data.get("runs") or []
        if isinstance(raw_list, list):
            failures = [item for item in raw_list if isinstance(item, dict)]

    def identify(item: dict[str, Any]) -> tuple[str, str]:
        repo = str(item.get("repo") or item.get("repository") or item.get("name") or "").strip()
        workflow = str(item.get("workflow") or item.get("workflow_name") or "CI").strip()
        return repo, workflow

    def already_announced(item: dict[str, Any]) -> bool:
        repo, workflow = identify(item)
        return bool((db or store).get_notify_thread(f"ci:{repo or workflow}"))

    failures.sort(key=already_announced)  # new failures first, in case the time budget runs out
    deadline = time.monotonic() + _CI_RETRY_BUDGET_SECONDS
    results: list[dict[str, Any]] = []
    for item in failures[:15]:
        repo, workflow = identify(item)
        url = str(item.get("url") or item.get("html_url") or "").strip()
        branch = str(item.get("branch") or item.get("head_branch") or "main").strip()
        title = f"CI Failure: {repo or 'fleet'} ({workflow})"
        body = f"Branch `{branch}` failed." + (f"\n{url}" if url else "")
        while True:
            try:
                out = await send_fleet_notification(
                    title=title,
                    body=body,
                    severity="error",
                    topic="ci",
                    repo=repo,
                    dedupe_key=f"ci:{repo or workflow}",
                    dry_run=dry_run,
                    db=db,
                )
            except httpx.HTTPError as exc:
                out = {"success": False, "error": f"Discord request failed: {exc}"}
            if not out.get("rate_limited") or time.monotonic() >= deadline:
                break
            await asyncio.sleep(_CI_RETRY_SECONDS)
        results.append({"repo": repo, "workflow": workflow, "result": out})

    delivered = sum(1 for r in results if r["result"].get("success"))
    return {"success": True, "failures_found": len(failures), "dispatched": delivered, "results": results}

"""Discord-to-Memops (Advanced Memory) thread distiller and reaction trigger engine."""

from __future__ import annotations

import logging
import os
from datetime import UTC, datetime
from typing import Any

import httpx

from .devcraft_bridge import run_devcraft_tool
from .portmanteau import discord_tool
from .rag import ingest_messages
from .storage import DiscordStore, store

logger = logging.getLogger("discord-mcp.distiller")

DEFAULT_MEMOPS_URL = "http://localhost:10705"


async def _summarize_with_local_llm(transcript: str, title: str) -> tuple[str, bool]:
    """Summarize transcript using local OpenAI-compatible Ollama endpoint; fallback cleanly if offline."""
    base_url = os.getenv("DISCORD_SAMPLING_BASE_URL", "http://127.0.0.1:11434/v1").rstrip("/")
    model = os.getenv("DISCORD_SAMPLING_MODEL", "llama3.2").strip() or "llama3.2"
    today = datetime.now(UTC).strftime("%Y-%m-%d")
    prompt = (
        f"Today is {today}. Summarize this Discord discussion titled '{title}' into clean ASCII markdown "
        "(no em-dashes, no smart quotes). Include sections: ## Summary, ## Decisions, ## Action Items.\n\n"
        f"{transcript[:12000]}"
    )
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(
                f"{base_url}/chat/completions",
                json={
                    "model": model,
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.2,
                },
            )
            if resp.status_code == 200:
                choices = resp.json().get("choices") or []
                if choices:
                    content = str(choices[0].get("message", {}).get("content", "")).strip()
                    if content:
                        return content, True
    except Exception as exc:
        logger.debug("Local LLM summary unavailable, falling back to transcript: %s", exc)
    return f"## Raw Transcript ({title})\n\n{transcript[:12000]}", False


async def distill_channel_to_memops(
    *,
    channel_id: str,
    title: str = "",
    folder: str = "discord",
    limit: int = 30,
    tags: list[str] | None = None,
    memops_url: str = "",
    dry_run: bool = False,
) -> dict[str, Any]:
    """Fetch recent messages from a Discord channel/thread, summarize via Ollama, and store in Memops REST API."""
    msg_res = await discord_tool(operation="get_messages", channel_id=channel_id, limit=max(1, min(100, limit)))
    if not msg_res.get("success"):
        return {"success": False, "error": msg_res.get("error", "Failed to fetch Discord messages")}

    msgs = list(reversed(msg_res.get("messages") or []))
    if not msgs:
        return {"success": False, "error": "No messages found in channel to distill"}

    lines: list[str] = []
    for m in msgs:
        author = m.get("author") or "unknown"
        if isinstance(author, dict):
            author = author.get("username") or "unknown"
        content = str(m.get("content") or "").strip()
        if content:
            lines.append(f"- **{author}**: {content}")

    transcript = "\n".join(lines) or "(empty messages)"
    stamp = datetime.now(UTC).strftime("%Y-%m-%d")
    note_title = title.strip() or f"Discord Distill {channel_id} ({stamp})"
    summary_md, used_llm = await _summarize_with_local_llm(transcript, note_title)
    body_md = f"# {note_title}\n\n- Source channel: `{channel_id}`\n- Messages: {len(msgs)}\n- Date: {stamp}\n\n{summary_md}\n"

    payload = {
        "title": note_title,
        "folder": folder or "discord",
        "entity_type": "note",
        "content": body_md,
        "entity_metadata": {"tags": tags or ["discord", "distilled"]},
    }
    if dry_run:
        return {
            "success": True,
            "dry_run": True,
            "used_llm": used_llm,
            "message_count": len(msgs),
            "payload": payload,
        }

    base = (memops_url or os.getenv("MEMOPS_URL", DEFAULT_MEMOPS_URL)).rstrip("/")
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            r = await client.post(f"{base}/api/v1/main/knowledge/entities", json=payload)
            if r.status_code not in (200, 201):
                return {
                    "success": False,
                    "error": f"Memops HTTP {r.status_code}: {r.text[:300]}",
                    "used_llm": used_llm,
                }
            return {
                "success": True,
                "used_llm": used_llm,
                "message_count": len(msgs),
                "title": note_title,
                "memops_response": r.json(),
            }
    except Exception as exc:
        return {"success": False, "error": f"Memops request failed ({base}): {exc}", "used_llm": used_llm}


def _normalize_emoji(emoji: str) -> str:
    e = (emoji or "").strip().lower()
    mapping = {
        "🧠": "brain",
        "brain": "brain",
        "📌": "pushpin",
        "pushpin": "pushpin",
        "🔖": "bookmark",
        "bookmark": "bookmark",
        "✅": "approve",
        "white_check_mark": "approve",
        "❌": "reject",
        "x": "reject",
    }
    return mapping.get(e, e)


async def handle_reaction_trigger(
    *,
    emoji: str,
    channel_id: str,
    message_id: str = "",
    content: str = "",
    author: str = "discord",
    db: DiscordStore | None = None,
) -> dict[str, Any]:
    """Dispatch emoji-driven workflows (approvals, Memops distill, DevCraft todo, RAG bookmark)."""
    target_db = db or store
    norm = _normalize_emoji(emoji)

    if norm in ("approve", "reject") and message_id:
        pending = target_db.find_pending_approval_by_message(message_id)
        if pending:
            decision = "approved" if norm == "approve" else "rejected"
            resolved = target_db.resolve_approval(pending["id"], decision, resolved_by=author)
            return {"success": True, "action": "resolve_approval", "approval": resolved}

    if norm == "brain":
        res = await distill_channel_to_memops(channel_id=channel_id)
        return {"success": bool(res.get("success")), "action": "distill_memops", "result": res}

    if norm == "pushpin":
        title = (content or f"Follow up Discord msg {message_id}").strip()[:140]
        res = await run_devcraft_tool("devcraft_todo_add", ["--title", title])
        return {"success": bool(res.get("success")), "action": "devcraft_todo_add", "title": title, "result": res}

    if norm == "bookmark":
        msg_row = {
            "id": message_id or f"react_{datetime.now(UTC).timestamp()}",
            "author": author,
            "content": content,
            "timestamp": datetime.now(UTC).isoformat(),
        }
        res = ingest_messages([msg_row], channel_id=channel_id)
        return {"success": bool(res.get("success", True)), "action": "rag_bookmark", "result": res}

    return {"success": False, "action": "none", "error": f"No trigger registered for emoji '{emoji}'"}

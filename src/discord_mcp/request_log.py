"""Recent requests this backend actually received (GET /api/v1/request-log).

The installer smoke test (scripts/cua-smoke.py) compares ``count`` before and after it
clicks through the desktop app, to prove that the pages' fetches reach this backend.
``count`` is the running total, so two reads can be compared after the ring buffer wraps.
Same pattern as blender-mcp and browser-mcp.
"""

from __future__ import annotations

import logging
import re
import time
from collections import deque
from typing import Any

from starlette.types import ASGIApp, Message, Receive, Scope, Send

LOG_PATH = "/api/v1/request-log"

_WEBHOOK_TOKEN = re.compile(r"(/webhooks/[^/?\s]+/)[^/?\s]+")


def hide_webhook_token(path: str) -> str:
    """The token is part of the path, and whoever has it can post to the channel."""
    return _WEBHOOK_TOKEN.sub(r"\1***", path)


class HideWebhookTokens(logging.Filter):
    """For uvicorn's access log, whose arguments are (client, method, path, version, status)."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple):
            record.args = tuple(hide_webhook_token(a) if isinstance(a, str) else a for a in record.args)
        return True


class RequestLogMiddleware:
    """Pure ASGI (keeps SSE streaming intact): records method, path, origin and status."""

    def __init__(self, app: ASGIApp, log: RequestLog) -> None:
        self.app = app
        self.log = log

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["path"] == LOG_PATH:
            await self.app(scope, receive, send)
            return
        headers = dict(scope.get("headers", []))
        entry: dict[str, Any] = {
            "ts": time.time(),
            "method": scope["method"],
            "path": hide_webhook_token(scope["path"]),
            "origin": headers.get(b"origin", b"").decode("latin-1"),
            "status": -1,
        }

        async def _send(message: Message) -> None:
            if message["type"] == "http.response.start":
                entry["status"] = message["status"]
            await send(message)

        self.log.add(entry)
        await self.app(scope, receive, _send)


class RequestLog:
    """Total number of requests and the most recent 200."""

    def __init__(self) -> None:
        self.count = 0
        self.entries: deque[dict[str, Any]] = deque(maxlen=200)

    def add(self, entry: dict[str, Any]) -> None:
        self.count += 1
        self.entries.append(entry)

    def snapshot(self) -> dict[str, Any]:
        return {"count": self.count, "requests": list(self.entries)}

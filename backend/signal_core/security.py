"""HTTP hardening: security headers (CSP etc.) and a per-client rate limiter."""

from __future__ import annotations

import time
from collections import deque

from fastapi import HTTPException, Request
from starlette.types import ASGIApp, Message, Receive, Scope, Send

CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; "
    "connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'self'"
)
SECURITY_HEADERS = [
    (b"x-content-type-options", b"nosniff"),
    (b"referrer-policy", b"no-referrer"),
    (b"x-frame-options", b"SAMEORIGIN"),
    (b"permissions-policy", b"camera=(), microphone=(), geolocation=()"),
]


class SecurityHeaders:
    """Pure ASGI middleware (does not buffer the SSE stream). CSP is skipped for the interactive API docs, which load a CDN script."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        docs = scope["path"].startswith(("/docs", "/redoc"))

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                message["headers"] = [*message.get("headers", []), *SECURITY_HEADERS]
                if not docs:
                    message["headers"].append((b"content-security-policy", CSP.encode()))
            await send(message)

        await self.app(scope, receive, send_with_headers)
        return None


class RateLimit:
    """Per-client sliding window for the endpoints that cost LLM calls or market-data fetches (SIGNAL_RATE_LIMIT per minute, 0 = off)."""

    def __init__(self, per_minute: int) -> None:
        self.per_minute = per_minute
        self.hits: dict[str, deque[float]] = {}

    def __call__(self, request: Request) -> None:
        if self.per_minute <= 0:
            return
        now, who = time.monotonic(), request.client.host if request.client else "?"
        q = self.hits.setdefault(who, deque())
        while q and now - q[0] > 60:
            q.popleft()
        if len(q) >= self.per_minute:
            raise HTTPException(429, "too many requests, slow down", headers={"Retry-After": "30"})
        q.append(now)
        if len(self.hits) > 5000:  # forget clients that went quiet
            self.hits = {k: v for k, v in self.hits.items() if v and now - v[-1] <= 60}

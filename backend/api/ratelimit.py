"""Simple in-process rate limiting: a sliding window of N requests per minute per client IP.

Good enough for one API process (demo, single container). Several workers or replicas would each
count separately: use a shared store (e.g. Redis) or the reverse proxy then.
"""

import math
import time
from collections import deque
from collections.abc import Callable, Mapping

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from backend.api.schemas import fail

EXEMPT_PATHS = frozenset({"/health", "/docs", "/redoc", "/openapi.json", "/docs/oauth2-redirect"})


class SlidingWindowLimiter:
    """At most `limit` hits per `window` seconds per key."""

    def __init__(
        self, limit: int, window: float = 60.0, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self.limit = limit
        self.window = window
        self._clock = clock
        self._hits: dict[str, deque[float]] = {}

    def prune(self) -> None:
        """Forget the addresses that no longer count."""
        now = self._clock()
        for key in [k for k, hits in self._hits.items() if now - hits[-1] >= self.window]:
            del self._hits[key]

    def hit(self, key: str) -> float:
        """Record a hit; return 0 if allowed, else the seconds to wait before retrying."""
        now = self._clock()
        if len(self._hits) > 10_000:
            self.prune()
        hits = self._hits.setdefault(key, deque())
        while hits and now - hits[0] >= self.window:
            hits.popleft()
        if len(hits) >= self.limit:
            return self.window - (now - hits[0])
        hits.append(now)
        return 0.0


class RateLimitMiddleware:
    """Pure ASGI middleware (does not buffer SSE streams)."""

    def __init__(
        self,
        app: ASGIApp,
        limiter: SlidingWindowLimiter,
        extra: Mapping[str, SlidingWindowLimiter] | None = None,
    ) -> None:
        self.app = app
        self.limiter = limiter
        self.extra = extra or {}  # path -> a second, slower limit

    def _wait(self, scope: Scope) -> float:
        client = scope.get("client")
        key = client[0] if client else "unknown"
        wait = self.limiter.hit(key)
        extra = self.extra.get(scope["path"])
        return wait or (extra.hit(key) if extra else 0.0)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["path"] in EXEMPT_PATHS:
            await self.app(scope, receive, send)
            return
        wait = self._wait(scope)
        if wait:
            response = JSONResponse(
                fail("rate_limited", "Too many requests. Please wait a moment."),
                status_code=429,
                headers={"Retry-After": str(max(1, math.ceil(wait)))},
            )
            await response(scope, receive, send)
            return
        await self.app(scope, receive, send)

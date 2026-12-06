"""Reject request bodies larger than MAX_BODY_BYTES (413) before FastAPI reads them.

A chat message is at most 2,000 characters; without this guard the whole body would be read into
memory before validation. Bodies with a Content-Length are checked from the header; streamed
(chunked) bodies are read up to the limit and then replayed to the app.
"""

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from backend.api.schemas import fail

MAX_BODY_BYTES = 16_384


def _too_large() -> JSONResponse:
    return JSONResponse(fail("too_large", "The request is too large."), status_code=413)


def _declared_length(scope: Scope) -> int | None:
    for name, value in scope.get("headers", []):
        if name == b"content-length":
            try:
                return int(value)
            except ValueError:
                return None
    return None


class BodySizeLimitMiddleware:
    """Pure ASGI middleware (responses, including SSE streams, are not buffered)."""

    def __init__(self, app: ASGIApp, max_bytes: int = MAX_BODY_BYTES) -> None:
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        declared = _declared_length(scope)
        if declared is not None:
            if declared > self.max_bytes:
                await _too_large()(scope, receive, send)
                return
            await self.app(scope, receive, send)
            return
        messages = await self._read(receive)
        if messages is None:
            await _too_large()(scope, receive, send)
            return
        await self.app(scope, _replay(messages, receive), send)

    async def _read(self, receive: Receive) -> list[Message] | None:
        """The body messages, or None as soon as they exceed the limit."""
        messages: list[Message] = []
        size = 0
        while True:
            message = await receive()
            messages.append(message)
            if message["type"] != "http.request":
                return messages
            size += len(message.get("body", b""))
            if size > self.max_bytes:
                return None
            if not message.get("more_body", False):
                return messages


def _replay(messages: list[Message], receive: Receive) -> Receive:
    pending = list(messages)

    async def replay() -> Message:
        return pending.pop(0) if pending else await receive()

    return replay

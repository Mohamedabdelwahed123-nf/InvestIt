"""Body size limit: declared and streamed bodies over the limit get a 413 envelope."""

import asyncio
import json

from backend.api.bodylimit import MAX_BODY_BYTES, BodySizeLimitMiddleware


async def echo(scope, receive, send) -> None:
    body = b""
    while True:
        message = await receive()
        body += message.get("body", b"")
        if not message.get("more_body"):
            break
    await send({"type": "http.response.start", "status": 200, "headers": []})
    await send({"type": "http.response.body", "body": body})


def call(chunks: list[bytes], headers: list | None = None, scope_type: str = "http"):
    messages = [
        {"type": "http.request", "body": c, "more_body": i < len(chunks) - 1}
        for i, c in enumerate(chunks)
    ]
    sent: list[dict] = []

    async def receive():
        return messages.pop(0) if messages else {"type": "http.disconnect"}

    async def send(message):
        sent.append(message)

    scope = {"type": scope_type, "headers": headers or [], "method": "POST", "path": "/chat"}
    asyncio.run(BodySizeLimitMiddleware(echo, max_bytes=10)(scope, receive, send))
    status = sent[0]["status"]
    return status, b"".join(m.get("body", b"") for m in sent[1:])


def test_small_bodies_pass_through_streamed_or_declared() -> None:
    assert call([b"12345", b"678"]) == (200, b"12345678")
    assert call([b"1234"], [(b"content-length", b"4")]) == (200, b"1234")
    assert call([b"1234"], [(b"content-length", b"oops")]) == (200, b"1234")


def test_large_bodies_get_413() -> None:
    status, body = call([b"x"], [(b"content-length", b"11")])
    assert status == 413
    assert json.loads(body)["error"]["code"] == "too_large"
    assert call([b"123456", b"789012"])[0] == 413


def test_other_scopes_are_untouched() -> None:
    assert call([b"x" * 50], scope_type="websocket")[0] == 200


def test_default_limit_fits_a_chat_message() -> None:
    assert MAX_BODY_BYTES > 4 * 2000

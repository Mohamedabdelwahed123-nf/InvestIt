"""Helpers for the API tests: build the app with fake LLMs and read SSE streams."""

import json
import tempfile
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import httpx
from fastapi import FastAPI

from backend.agents.graph import build_graph
from backend.api.main import create_app
from backend.api.resources import ApiResources
from backend.calculator.service import CalculatorService
from backend.config import Settings

# Never the real price watch.
MARKET_DB = Path(tempfile.mkdtemp(prefix="invesit-test-")) / "market.db"


def settings(**overrides: Any) -> Settings:
    base = {
        "checkpointer": "memory",
        "api_data": "sample",
        "llm_provider": "fake",
        "market_db": MARKET_DB,
    }
    return Settings(_env_file=None, **{**base, **overrides})  # type: ignore[call-arg]


def resources(
    llm, tools, repo, *, cheap=None, checkpointer=None, market=None, bourse=None
) -> ApiResources:
    graph = build_graph(
        strong_llm=llm, cheap_llm=cheap, tools=tools, checkpointer=checkpointer, callbacks=[]
    )
    return ApiResources(
        graph=graph,
        calculator=CalculatorService(repo),
        checkpointer="memory",
        data="sample",
        market=market,
        bourse=bourse,
    )


@asynccontextmanager
async def client(app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    """httpx client on the ASGI app, with the app's lifespan (startup/shutdown) running."""
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=transport, base_url="http://test") as c,
    ):
        yield c


@asynccontextmanager
async def api(res: ApiResources | None = None, **overrides: Any):
    async with client(create_app(settings(**overrides), res)) as c:
        yield c


def parse_sse(text: str) -> list[tuple[str, dict]]:
    """[(event, data), ...] from a text/event-stream body."""
    events = []
    for block in text.strip().split("\n\n"):
        fields = dict(line.split(": ", 1) for line in block.splitlines())
        events.append((fields["event"], json.loads(fields["data"])))
    return events


async def say(c: httpx.AsyncClient, session_id: str, message: str) -> list[tuple[str, dict]]:
    response = await c.post("/chat", json={"session_id": session_id, "message": message})
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("text/event-stream")
    return parse_sse(response.text)


def last(events: list[tuple[str, dict]]) -> tuple[str, dict]:
    event, envelope = events[-1]
    return event, envelope["data"] if envelope["success"] else envelope["error"]

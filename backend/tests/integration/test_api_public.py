"""The API as visitors reach it: hidden exchange, daily limits, forgotten conversations."""

import asyncio

import pytest

from backend.agents.offline import OfflineChatModel
from backend.agents.schemas import IntakeExtraction
from backend.agents.testing import ScriptedChatModel
from backend.api import housekeeping, main
from backend.api.main import create_app
from backend.api.ratelimit import SlidingWindowLimiter
from backend.calculator.schemas import DISCLAIMER
from backend.tests.integration.api_helpers import api, client, last, resources, say, settings

pytestmark = pytest.mark.anyio


async def test_the_exchange_can_be_switched_off() -> None:
    async with api(exchange_enabled=False) as c:
        for path in ("/bourse", "/bourse/index", "/bourse/news"):
            assert (await c.get(path)).status_code == 404
        assert (await c.get("/market")).status_code == 200


async def test_the_technical_pages_are_closed_in_public(tools, sample_repo) -> None:
    app = create_app(
        settings(app_env="prod", api_data="db"),
        resources(OfflineChatModel(), tools, sample_repo),
    )
    async with client(app) as c:
        for path in ("/docs", "/redoc", "/openapi.json"):
            assert (await c.get(path)).status_code == 404
        assert (await c.get("/health")).status_code == 200


async def test_without_ai_a_visitor_reads_a_plain_answer(tools, sample_repo) -> None:
    async with api(resources(OfflineChatModel(reply=""), tools, sample_repo)) as c:
        for message in ("J'ai 1000 TND", "12 mois", "oui"):
            await say(c, "public-session-1", message)
        event, answer = last(await say(c, "public-session-1", "un peu inquiet"))
    assert event == "answer"
    assert "offline" not in answer["answer"]
    assert "1066.962" in answer["answer"]
    assert "pas un conseil" in answer["answer"]
    assert DISCLAIMER not in answer["answer"]  # in the reader's language


async def test_votes_have_a_daily_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(main, "VOTES_PER_DAY", 2)
    async with api(rate_limit_per_minute=100) as c:
        answers = [(await c.post("/market/votes", json={})).status_code for _ in range(3)]
        assert answers == [422, 422, 429]
        assert (await c.get("/market")).status_code == 200


async def test_a_conversation_is_forgotten_after_a_day(tools, sample_repo) -> None:
    llm = ScriptedChatModel(responses=[IntakeExtraction(amount_tnd="1000")])
    res = resources(llm, tools, sample_repo)
    graph = res.graph
    config = {"configurable": {"thread_id": "old-session-1"}}
    async with api(res) as c:
        await say(c, "old-session-1", "I have 1000 TND")
    assert (await graph.aget_state(config)).values
    last_seen = {"old-session-1": 0.0}
    await housekeeping.forget_old_sessions(graph, last_seen, housekeeping.DAY_SECONDS - 1)
    assert (await graph.aget_state(config)).values
    await housekeeping.forget_old_sessions(graph, last_seen, housekeeping.DAY_SECONDS)
    assert not (await graph.aget_state(config)).values
    assert last_seen == {}


async def test_old_addresses_are_forgotten_without_any_visit(tools, sample_repo) -> None:
    now = [0.0]
    limiter = SlidingWindowLimiter(1, window=60, clock=lambda: now[0])
    limiter.hit("1.2.3.4")
    now[0] = 61.0
    graph = resources(OfflineChatModel(), tools, sample_repo).graph
    task = asyncio.create_task(housekeeping.clean_forever(graph, {}, [limiter], every=0.001))
    for _ in range(200):
        await asyncio.sleep(0.005)
        if not limiter._hits:
            break
    task.cancel()
    assert not limiter._hits


async def test_only_so_many_conversations_are_computed_at_once() -> None:
    app = create_app(settings(max_chats=1))
    running, most = 0, 0

    async def turn():
        nonlocal running, most
        running += 1
        most = max(most, running)
        await asyncio.sleep(0.01)
        yield "x"
        running -= 1

    async def read(session: str) -> list[str]:
        return [event async for event in main._release(app, session, turn())]

    async with app.router.lifespan_context(app):
        assert await asyncio.gather(*(read(f"s{i}") for i in range(3))) == [["x"]] * 3
    assert most == 1

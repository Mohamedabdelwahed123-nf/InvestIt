"""Price watch over HTTP, and its answers inside the chat."""

from datetime import date
from pathlib import Path

import pytest

from backend.agents.schemas import IntakeExtraction
from backend.agents.testing import ScriptedChatModel
from backend.market.onagri import MarketPrice
from backend.market.service import MarketService
from backend.market.store import MarketStore
from backend.tests.integration.api_helpers import api, last, resources, say

pytestmark = pytest.mark.anyio

VOTER = "voter-0123456789abcdef"


@pytest.fixture
def market(tmp_path: Path) -> MarketService:
    store = MarketStore(tmp_path / "market.db")
    store.save_report("2026-07", [MarketPrice("tomato", "2026-07", 1100, "https://o/r")])
    return MarketService(store, today=lambda: date(2026, 12, 27))


@pytest.fixture
def res(tools, sample_repo, market):
    llm = ScriptedChatModel(responses=[IntakeExtraction(amount_tnd="1000")] * 3)
    return resources(llm, tools, sample_repo, market=market)


async def test_market_page_data(res) -> None:
    async with api(res) as c:
        body = (await c.get("/market")).json()
    assert body["success"] is True
    tomato = next(p for p in body["data"]["products"] if p["id"] == "tomato")
    assert tomato["price"]["price_tnd"] == "1.100", "money stays a decimal string"
    assert tomato["unit"] == {"fr": "kg", "en": "kg"}


async def test_vote_then_read_it_back(res) -> None:
    async with api(res) as c:
        vote = {"product_id": "milk", "voter_id": VOTER, "vote": "up"}
        assert (await c.post("/market/votes", json=vote)).json()["data"]["up"] == 1
        products = (await c.get("/market")).json()["data"]["products"]
    assert next(p for p in products if p["id"] == "milk")["votes"]["up"] == 1


@pytest.mark.parametrize(
    ("path", "body", "status"),
    [
        ("votes", {"product_id": "unicorn", "voter_id": VOTER, "vote": "up"}, 404),
        ("votes", {"product_id": "milk", "voter_id": "short", "vote": "up"}, 422),
        ("votes", {"product_id": "milk", "voter_id": VOTER, "vote": "explode"}, 422),
        ("votes", {"product_id": "milk", "voter_id": VOTER, "vote": "up", "x": 1}, 422),
        ("suggestions", {"name": "Harissa", "category": "staples", "voter_id": VOTER}, 200),
        ("suggestions", {"name": "Harissa", "category": "nowhere", "voter_id": VOTER}, 404),
        ("suggestions", {"name": "<script>", "category": "staples", "voter_id": VOTER}, 422),
        ("suggestions", {"name": "  a ", "category": "staples", "voter_id": VOTER}, 422),
        ("suggestions", {"name": "a" * 61, "category": "staples", "voter_id": VOTER}, 422),
    ],
)
async def test_input_is_checked(res, path: str, body: dict, status: int) -> None:
    async with api(res) as c:
        response = await c.post(f"/market/{path}", json=body)
    assert response.status_code == status, response.text
    assert response.json()["success"] is (status == 200)


async def test_too_many_suggestions(res, monkeypatch) -> None:
    monkeypatch.setattr("backend.market.store.MAX_PENDING_SUGGESTIONS", 0)
    body = {"name": "Harissa", "category": "staples", "voter_id": VOTER}
    async with api(res) as c:
        assert (await c.post("/market/suggestions", json=body)).status_code == 503


async def test_news_query_is_checked(res) -> None:
    async with api(res) as c:
        assert (await c.get("/market/news")).json()["data"] == []
        assert (await c.get("/market/news?product=unicorn")).status_code == 404
        assert (await c.get("/market/news?direction=sideways")).status_code == 422
        assert (await c.get("/market/news?limit=1000")).status_code == 422


async def test_without_a_price_watch_the_routes_say_so(tools, sample_repo) -> None:
    async with api(resources(ScriptedChatModel(responses=[]), tools, sample_repo)) as c:
        assert (await c.get("/market")).status_code == 503


async def test_a_price_question_leaves_the_pending_question_open(res) -> None:
    async with api(res) as c:
        event, question = last(await say(c, "session-0001", "I have 1000 TND"))
        assert (event, question["field"]) == ("question", "months")
        events = await say(c, "session-0001", "Quel est le prix des tomates ?")
        assert [e for e, _ in events] == ["progress", "answer"]
        answer = last(events)[1]
        assert answer["kind"] == "market"
        assert "1,100 DT/kg" in answer["answer"]
        events = await say(c, "session-0001", "hmm")
        assert events[0][1]["data"]["node"] == "ask", "the message answers the open question"

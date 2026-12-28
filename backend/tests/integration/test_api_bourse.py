"""Exchange pages over HTTP, on the made-up SAMPLE prices."""

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from backend.agents.testing import ScriptedChatModel
from backend.bourse import demo
from backend.bourse.ilboursa import Quote
from backend.bourse.service import BourseService
from backend.bourse.store import BourseStore
from backend.tests.integration.api_helpers import api, resources

pytestmark = pytest.mark.anyio

# The SAMPLE funds end on this day's year: both sides of the comparison need common days.
TODAY = date(2025, 12, 1)


@pytest.fixture
def store(tmp_path: Path) -> BourseStore:
    store = BourseStore(tmp_path / "bourse.db")
    demo.seed(store, TODAY)
    return store


@pytest.fixture
def res(tools, sample_repo, store):
    service = BourseService(store, lambda: sample_repo)
    return resources(ScriptedChatModel(responses=[]), tools, sample_repo, bourse=service)


async def _get(res, path: str) -> dict:
    async with api(res) as c:
        return (await c.get(path)).json()["data"]


async def test_the_session_with_its_moves(res) -> None:
    data = await _get(res, "/bourse")
    assert (data["session"], data["source"]) == ("2025-11-28", "SAMPLE")
    assert isinstance(data["index"]["value"], str), "money stays a decimal string"
    assert len(data["stocks"]) == 3
    assert set(data["up"]).isdisjoint(data["down"])
    assert "PX1" not in {s["ticker"] for s in data["stocks"]}


async def test_the_session_shows_one_year_of_a_longer_index(res, store) -> None:
    store.save_quotes([Quote("PX1", date(2016, 10, 4), Decimal("5360.09"), 0)])
    history = (await _get(res, "/bourse"))["index"]["history"]
    assert date.fromisoformat(history[0]["day"]) >= date(2024, 11, 20)
    assert len(history) > 200


async def test_no_data_yet(tools, sample_repo, tmp_path) -> None:
    service = BourseService(BourseStore(tmp_path / "empty.db"), lambda: sample_repo)
    res = resources(ScriptedChatModel(responses=[]), tools, sample_repo, bourse=service)
    data = await _get(res, "/bourse")
    assert (data["session"], data["index"], data["stocks"]) == (None, None, [])
    async with api(res) as c:
        empty = (await c.post("/bourse/portfolio", json={"orders": []})).json()["data"]
    assert (empty["value"], empty["comparison"]) == ("10000.000", None)


async def test_one_share_next_to_the_bond_funds(res) -> None:
    data = await _get(res, "/bourse/stocks/DEMOB")
    assert float(data["worst_fall_rate"]) < 0
    assert float(data["low"]) <= float(data["stock"]["close"]) <= float(data["high"])
    compared = data["comparison"]
    assert compared["amount"] == "1000"
    assert float(compared["value"]) < 1000 < float(compared["fund_value"])
    assert [n["tickers"] for n in (await _get(res, "/bourse/stocks/DEMOA"))["news"]] == [["DEMOA"]]


async def test_real_and_sample_prices_are_never_compared(res, store) -> None:
    store.save_stocks([], source="IlBoursa")
    assert (await _get(res, "/bourse/stocks/DEMOB"))["comparison"] is None


async def test_no_gain_is_claimed_after_an_unexplained_jump(res, store) -> None:
    store.save_quotes([Quote("DEMOA", date(2025, 11, 28), Decimal("0.5"), 1)])
    data = await _get(res, "/bourse/stocks/DEMOA")
    assert data["stock"]["jump_day"] == "2025-11-28"
    assert (data["stock"]["year_change_rate"], data["comparison"]) == (None, None)


async def test_a_portfolio_is_computed_and_compared(res) -> None:
    history = (await _get(res, "/bourse/stocks/DEMOA"))["history"]
    order = {"ticker": "DEMOA", "side": "buy", "quantity": 100, "day": history[0]["day"]}
    async with api(res) as c:
        data = (await c.post("/bourse/portfolio", json={"orders": [order]})).json()["data"]
    assert data["positions"][0]["quantity"] == 100
    assert data["comparison"]["value"] == data["value"]
    assert data["comparison"]["fund_count"] >= 1


@pytest.mark.parametrize(
    ("change", "status", "message"),
    [
        ({"quantity": 1_000_000}, 409, "not_enough_cash"),
        ({"side": "sell"}, 409, "not_enough_shares"),
        ({"day": "2025-12-05"}, 409, "no_quote"),  # after the last session
        ({"ticker": "PX1"}, 409, "no_quote"),  # the index is not for sale
        ({"ticker": "../etc"}, 422, None),
        ({"quantity": 0}, 422, None),
        ({"side": "short"}, 422, None),
        ({"extra": 1}, 422, None),
    ],
)
async def test_bad_orders(res, change: dict, status: int, message: str | None) -> None:
    order = {"ticker": "DEMOA", "side": "buy", "quantity": 1, "day": "2025-11-28"} | change
    async with api(res) as c:
        response = await c.post("/bourse/portfolio", json={"orders": [order]})
    assert response.status_code == status, response.text
    if message:
        assert response.json()["error"]["message"] == message


async def test_alerts(res) -> None:
    alert = {"ticker": "DEMOB", "side": "below", "price": "1000", "since": "2025-11-26"}
    never = alert | {"price": "0.5"}
    above = alert | {"side": "above", "price": "0.5", "since": "2025-11-28"}
    async with api(res) as c:
        answer = await c.post("/bourse/alerts", json={"alerts": [alert, never, above]})
    reached = [a["reached"] for a in answer.json()["data"]]
    assert reached[0]["day"] == "2025-11-27", "the first close after the alert was set"
    assert reached[1:] == [None, None]


async def test_unknown_share_and_missing_service(res, tools, sample_repo) -> None:
    bare = resources(ScriptedChatModel(responses=[]), tools, sample_repo)
    async with api(res) as c:
        assert (await c.get("/bourse/stocks/NOPE")).status_code == 404
        assert (await c.get("/bourse/stocks/no-pe")).status_code == 422
        assert len((await c.get("/bourse/news?limit=1")).json()["data"]) == 1
    async with api(bare) as c:
        assert (await c.get("/bourse")).status_code == 503


def test_the_demo_needs_a_path(tmp_path) -> None:
    assert demo.main(["--db", str(tmp_path / "d.db")]) == 0
    assert BourseStore(tmp_path / "d.db").source() == "SAMPLE"


# --- Amounts replayed on the past ---
async def _past(res, **change) -> dict:
    async with api(res) as c:
        body = {"amount": "1000", "months": 12} | change
        return (await c.post("/bourse/past", json=body)).json()["data"]


async def test_one_amount_on_the_past_of_the_index(res) -> None:
    data = await _past(res)
    assert (data["source"], data["reason"]) == ("SAMPLE", None)
    rows = {r["key"]: r for r in data["rows"]}
    assert set(rows) == {"index", "index_common", "funds"}
    index = rows["index"]
    assert [o["label"] for o in index["outcomes"]] == ["bad", "average", "good"]
    values = [Decimal(o["final_value"]) for o in (index["worst"], *index["outcomes"])]
    assert values == sorted(values)
    assert 0 < index["losing_count"] < index["window_count"]
    assert Decimal(data["fall"]["rate"]) < 0
    average = Decimal(index["outcomes"][1]["final_value"])
    assert data["fees"]["buy"] == "10.000"
    assert abs(Decimal(data["fees"]["sell"]) - average / 100) < Decimal("0.001")


async def test_funds_and_index_are_compared_on_the_same_periods(res) -> None:
    rows = {r["key"]: r for r in (await _past(res, every_month=True, amount="50"))["rows"]}
    same = ("start", "end", "window_count")
    assert [rows["funds"][k] for k in same] == [rows["index_common"][k] for k in same]
    assert rows["index"]["window_count"] > rows["funds"]["window_count"]
    first = rows["index"]["outcomes"][0]
    assert Decimal(first["final_value"]) - Decimal(first["gain"]) == 600


async def test_long_durations_keep_only_the_index(res) -> None:
    assert [r["key"] for r in (await _past(res, months=60))["rows"]] == ["index"]
    long = await _past(res, months=360)
    assert (long["reason"], long["rows"], long["fees"]) == ("too_short", [], None)


async def test_no_past_without_prices_or_with_mixed_ones(res, store, tools, sample_repo, tmp_path):
    store.save_stocks([], source="IlBoursa")
    mixed = await _past(res)
    assert (mixed["reason"], mixed["rows"]) == ("mixed_data", [])
    service = BourseService(BourseStore(tmp_path / "empty.db"), lambda: sample_repo)
    empty = resources(ScriptedChatModel(responses=[]), tools, sample_repo, bourse=service)
    assert (await _past(empty))["reason"] == "no_data"
    assert (await _get(empty, "/bourse/index"))["points"] == []


@pytest.mark.parametrize(
    "change",
    [
        {"amount": "0"},
        {"amount": "1.2345"},
        {"amount": "NaN"},
        {"months": 0},
        {"months": 361},
        {"x": 1},
    ],
)
async def test_bad_amounts_on_the_past(res, change: dict) -> None:
    async with api(res) as c:
        answer = await c.post("/bourse/past", json={"amount": "1000", "months": 12} | change)
    assert answer.status_code == 422


async def test_the_drawn_curve_is_light_and_ends_today(res) -> None:
    curve = await _get(res, "/bourse/index")
    assert 200 < len(curve["points"]) < 300
    session = (await _get(res, "/bourse"))["session"]
    assert curve["points"][-1]["day"] == session

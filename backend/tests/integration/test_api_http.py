"""GET routes, envelope, errors, CORS, rate limiting and the OpenAPI demo page."""

from typing import Any

import pytest

from backend.agents.testing import ScriptedChatModel
from backend.api.resources import ApiResources
from backend.calculator.service import CalculatorService
from backend.tests.integration.api_helpers import api, resources

pytestmark = pytest.mark.anyio


@pytest.fixture
def res(tools, sample_repo) -> ApiResources:
    return resources(ScriptedChatModel(responses=[]), tools, sample_repo)


async def test_health(res) -> None:
    async with api(res) as c:
        response = await c.get("/health")
    assert response.status_code == 200
    assert response.json() == {
        "success": True,
        "data": {"status": "ok", "checkpointer": "memory", "data": "sample"},
        "error": None,
    }


async def test_list_funds(res, sample_repo) -> None:
    async with api(res) as c:
        body = (await c.get("/funds")).json()
        bonds = (await c.get("/funds", params={"category": "bond_sicav"})).json()
    assert body["success"] is True
    codes = [f["code"] for f in body["data"]]
    assert codes == sorted(codes)
    assert len(codes) == len(sample_repo.list_funds())
    assert {"id", "code", "name", "manager", "category", "currency"} == set(body["data"][0])
    assert bonds["data"]
    assert {f["category"] for f in bonds["data"]} == {"bond_sicav"}


async def test_unknown_category_is_a_validation_error(res) -> None:
    async with api(res) as c:
        response = await c.get("/funds", params={"category": "crypto"})
    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["field"] == "query.category"


async def test_fund_stats_decimals_are_strings(res, sample_repo) -> None:
    fund = sample_repo.list_funds()[0]
    async with api(res) as c:
        response = await c.get(f"/funds/{fund.id}/stats")
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["data_sources"] == ["SAMPLE"]
    stats = data["fund"]
    assert stats["fund"]["code"] == fund.code
    for key in ("total_return", "annualised_return", "annualised_volatility", "max_drawdown"):
        assert isinstance(stats[key], str), f"{key} must not be a float"
    assert data["disclaimer"]


@pytest.mark.parametrize(("path", "status", "code"), [
    ("/funds/9999/stats", 404, "not_found"),
    ("/funds/0/stats", 422, "invalid_request"),
    ("/funds/abc/stats", 422, "invalid_request"),
    ("/nowhere", 404, "not_found"),
])  # fmt: skip
async def test_errors_use_the_envelope(res, path: str, status: int, code: str) -> None:
    async with api(res) as c:
        response = await c.get(path)
    assert response.status_code == status
    body = response.json()
    assert (body["success"], body["data"], body["error"]["code"]) == (False, None, code)


async def test_wrong_method_uses_the_envelope(res) -> None:
    async with api(res) as c:
        response = await c.get("/chat")
    assert response.status_code == 405
    assert response.json()["error"]["code"] == "method_not_allowed"


class BrokenCalculator(CalculatorService):
    def list_funds(self, category: Any = None) -> Any:
        raise RuntimeError("password=hunter2 at /srv/secret.py line 3")


async def test_unexpected_errors_leak_nothing(res, sample_repo) -> None:
    broken = ApiResources(
        graph=res.graph, calculator=BrokenCalculator(sample_repo), checkpointer="memory",
        data="sample",
    )  # fmt: skip
    async with api(broken) as c:
        response = await c.get("/funds")
    assert response.status_code == 500
    assert response.json()["error"] == {
        "code": "internal_error",
        "message": "Sorry, something went wrong. Nothing was computed.",
        "details": None,
    }
    assert "hunter2" not in response.text


async def test_rate_limit_per_client(res) -> None:
    async with api(res, rate_limit_per_minute=2) as c:
        assert (await c.get("/funds")).status_code == 200
        assert (await c.get("/funds")).status_code == 200
        limited = await c.get("/funds")
        assert (await c.get("/health")).status_code == 200, "/health is never limited"
    assert limited.status_code == 429
    assert limited.json()["error"]["code"] == "rate_limited"
    assert 1 <= int(limited.headers["retry-after"]) <= 60


async def test_cors_allows_only_configured_origins(res) -> None:
    preflight = {"Access-Control-Request-Method": "POST"}
    async with api(res, cors_origins=["http://localhost:3000"]) as c:
        allowed = await c.options("/chat", headers={"Origin": "http://localhost:3000", **preflight})
        denied = await c.options("/chat", headers={"Origin": "http://evil.test", **preflight})
    assert allowed.headers["access-control-allow-origin"] == "http://localhost:3000"
    assert "access-control-allow-origin" not in denied.headers


async def test_openapi_docs_describe_the_demo(res) -> None:
    async with api(res) as c:
        docs = await c.get("/docs")
        spec = (await c.get("/openapi.json")).json()
    assert docs.status_code == 200
    assert {"/chat", "/funds", "/funds/{fund_id}/stats", "/health"} <= set(spec["paths"])
    chat = spec["paths"]["/chat"]["post"]
    assert "text/event-stream" in chat["responses"]["200"]["content"]
    assert "demo-session-1" in spec["info"]["description"]
    assert "not advice" in spec["info"]["description"]


async def test_a_too_large_body_is_refused_before_validation(res) -> None:
    async with api(res) as c:
        response = await c.post(
            "/chat",
            content=b'{"session_id": "session-0009", "message": "' + b"x" * 20_000 + b'"}',
            headers={"Content-Type": "application/json"},
        )
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "too_large"

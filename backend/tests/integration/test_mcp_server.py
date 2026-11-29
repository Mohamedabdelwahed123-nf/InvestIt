"""End-to-end tests: start the calculator MCP server and call every tool through an MCP client.

Two transports: in-memory streams (fast, fake/sample repository injected) and a real stdio
subprocess started with `python -m backend.calculator.mcp_server --sample`.
"""

import json
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.shared.memory import create_connected_server_and_client_session

from backend.calculator.mcp_server import TOOL_NAMES, build_server
from backend.calculator.schemas import DISCLAIMER
from backend.db.repository import InMemoryFundRepository

pytestmark = pytest.mark.anyio

SCENARIO = {"amount": "1000", "months": 12, "risk_tolerance": "medium", "has_emergency_fund": True}


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@asynccontextmanager
async def client_for(repo) -> AsyncIterator[ClientSession]:
    async with create_connected_server_and_client_session(build_server(repo)) as session:
        yield session


async def call(session: ClientSession, tool: str, args: dict[str, Any]) -> dict[str, Any]:
    result = await session.call_tool(tool, args)
    assert not result.isError, result.content
    assert result.structuredContent is not None
    return result.structuredContent


async def call_error(session: ClientSession, tool: str, args: dict[str, Any]) -> str:
    result = await session.call_tool(tool, args)
    assert result.isError
    text = " ".join(c.text for c in result.content if c.type == "text")
    assert "Traceback" not in text
    return text


async def test_lists_the_four_tools(sample_repo) -> None:
    async with client_for(sample_repo) as session:
        tools = (await session.list_tools()).tools
    assert sorted(t.name for t in tools) == sorted(TOOL_NAMES)
    for tool in tools:
        assert tool.description
        assert tool.inputSchema["type"] == "object"


async def test_make_plan_end_to_end(sample_repo) -> None:
    async with client_for(sample_repo) as session:
        out = await call(session, "make_plan", SCENARIO)
    cautious = out["plans"][0]
    assert cautious["profile"] == "cautious"
    assert [(a["category"], a["amount_tnd"]) for a in cautious["allocations"]] == [
        ("bond_sicav", "800.000"),
        ("mixed_sicav", "200.000"),
    ]
    assert out["disclaimer"] == DISCLAIMER


async def test_simulate_end_to_end(sample_repo) -> None:
    async with client_for(sample_repo) as session:
        out = await call(session, "simulate", {**SCENARIO, "profile": "growth"})
    (sim,) = out["simulations"]
    values = [o["final_value_tnd"] for o in sim["outcomes"]]
    assert all(isinstance(v, str) for v in values)
    assert [o["label"] for o in sim["outcomes"]] == ["bad", "average", "good"]
    assert out["data_sources"] == ["SAMPLE"]


async def test_fund_stats_end_to_end(sample_repo) -> None:
    fund_id = sample_repo.list_funds()[0].id
    async with client_for(sample_repo) as session:
        one = await call(session, "fund_stats", {"fund_id": fund_id})
        cat = await call(session, "fund_stats", {"category": "bond_sicav"})
    assert one["fund"]["fund"]["id"] == fund_id
    assert isinstance(one["fund"]["annualised_return"], str)
    assert cat["category"]["fund_count"] == 2


async def test_get_nav_history_end_to_end(sample_repo) -> None:
    fund_id = sample_repo.list_funds()[0].id
    args = {"fund_id": fund_id, "start": "2024-03-01", "end": "2024-03-31"}
    async with client_for(sample_repo) as session:
        out = await call(session, "get_nav_history", args)
    assert out["count"] == len(out["points"]) > 0
    assert all(isinstance(p["nav"], str) for p in out["points"])


async def test_invalid_inputs_give_clear_errors(sample_repo) -> None:
    async with client_for(sample_repo) as session:
        too_big = await call_error(session, "make_plan", {**SCENARIO, "amount": "1e12"})
        months = await call_error(session, "make_plan", {**SCENARIO, "months": 999})
        enum = await call_error(session, "simulate", {**SCENARIO, "risk_tolerance": "yolo"})
        both = await call_error(session, "fund_stats", {"fund_id": 1, "category": "bond_sicav"})
    assert "amount" in too_big
    assert "months" in months
    assert "risk_tolerance" in enum
    assert "exactly one" in both


async def test_domain_errors_are_tool_errors(sample_repo) -> None:
    async with client_for(sample_repo) as session:
        long = await call_error(session, "simulate", {**SCENARIO, "months": 60})
        missing = await call_error(session, "get_nav_history", {"fund_id": 999})
    assert "history is too short" in long
    assert "no fund with id 999" in missing


async def test_unexpected_errors_hide_details() -> None:
    class BrokenRepo(InMemoryFundRepository):
        def get_fund(self, fund_id: int):
            raise RuntimeError("secret connection string postgres://user:pw@host")

    async with client_for(BrokenRepo()) as session:
        text = await call_error(session, "get_nav_history", {"fund_id": 1})
    assert "secret" not in text
    assert "internal error" in text


async def test_stdio_server_process_serves_sample_data() -> None:
    params = StdioServerParameters(
        command=sys.executable, args=["-m", "backend.calculator.mcp_server", "--sample"]
    )
    async with stdio_client(params) as (read, write), ClientSession(read, write) as session:
        await session.initialize()
        names = {t.name for t in (await session.list_tools()).tools}
        result = await session.call_tool("make_plan", SCENARIO)
    assert names == set(TOOL_NAMES)
    assert not result.isError
    text = json.loads(result.content[0].text)
    assert text["plans"][1]["profile"] == "growth"

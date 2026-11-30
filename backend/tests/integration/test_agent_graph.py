"""The agent graph (part 1) end to end with a fake LLM and the real calculator MCP server.

The calculator runs in-process over an in-memory MCP session (SAMPLE data, no DB, no API key).
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from decimal import Decimal

import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.types import Command
from mcp.shared.memory import create_connected_server_and_client_session

from backend.agents.graph import build_graph
from backend.agents.nodes.calculate import calculate
from backend.agents.nodes.intake import MAX_QUESTIONS
from backend.agents.schemas import IntakeExtraction
from backend.agents.testing import ScriptedChatModel
from backend.agents.tools import CalculatorToolError, call_tool, tools_from_session
from backend.calculator.mcp_server import build_server
from backend.calculator.schemas import DISCLAIMER

pytestmark = pytest.mark.anyio

COMPLETE = IntakeExtraction(
    amount_tnd="1000",
    horizon_value="12",
    horizon_unit="months",
    has_emergency_fund=True,
    risk_tolerance="medium",
)


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


class SpyTools:
    """In-memory calculator tools provider that counts how many sessions were opened."""

    def __init__(self, repo) -> None:
        self.repo = repo
        self.opened = 0

    @asynccontextmanager
    async def __call__(self) -> AsyncIterator[dict]:
        self.opened += 1
        server = build_server(self.repo)
        async with create_connected_server_and_client_session(server) as session:
            yield await tools_from_session(session)


@pytest.fixture
def tools(sample_repo) -> SpyTools:
    return SpyTools(sample_repo)


def config(thread: str = "t1") -> dict:
    return {"configurable": {"thread_id": thread}}


def start(text: str) -> dict:
    return {"messages": [HumanMessage(text)]}


async def test_missing_info_asks_one_question_and_does_not_calculate(tools) -> None:
    llm = ScriptedChatModel(responses=[IntakeExtraction(amount_tnd="1000")])
    graph = build_graph(strong_llm=llm, tools=tools)
    result = await graph.ainvoke(start("I have 1000 TND"), config())
    (pending,) = result["__interrupt__"]
    assert pending.value["field"] == "months"
    assert pending.value["question"].startswith("How long")
    assert tools.opened == 0
    assert result["missing"] == ["months", "has_emergency_fund", "risk_tolerance"]


async def test_complete_info_calls_the_calculator(tools) -> None:
    graph = build_graph(strong_llm=ScriptedChatModel(responses=[COMPLETE]), tools=tools)
    result = await graph.ainvoke(start("1000 TND, 12 months, ..."), config())
    assert "__interrupt__" not in result
    assert tools.opened == 1
    cautious = result["plan_cautious"]
    assert [(a["category"], a["amount_tnd"]) for a in cautious["allocations"]] == [
        ("bond_sicav", "800.000"),
        ("mixed_sicav", "200.000"),
    ]
    assert result["plan_growth"]["profile"] == "growth"
    outcomes = result["sims"]["cautious"]["outcomes"]
    assert [o["final_value_tnd"] for o in outcomes] == ["1057.332", "1066.962", "1080.360"]
    assert result["data_sources"] == ["SAMPLE"]
    assert result["calc_error"] is None
    assert result["disclaimer"] == DISCLAIMER


async def test_conversation_in_french_until_the_calculation(tools) -> None:
    llm = ScriptedChatModel(
        responses=[
            IntakeExtraction(language="fr", amount_tnd="2000"),
            IntakeExtraction(language="fr", amount_tnd="2000", horizon_value="2",
                             horizon_unit="years"),
            IntakeExtraction(language="fr", amount_tnd="2000", horizon_value="2",
                             horizon_unit="years", has_emergency_fund=False),
            IntakeExtraction(language="fr", amount_tnd="2000", horizon_value="2",
                             horizon_unit="years", has_emergency_fund=False,
                             risk_tolerance="low"),
        ]
    )  # fmt: skip
    graph = build_graph(strong_llm=llm, tools=tools)
    result = await graph.ainvoke(start("J'ai 2000 dinars"), config())
    asked = []
    for answer in ["2 ans", "non", "très inquiet"]:
        asked.append(result["__interrupt__"][0].value["field"])
        assert result["__interrupt__"][0].value["language"] == "fr"
        result = await graph.ainvoke(Command(resume=answer), config())
    assert asked == ["months", "has_emergency_fund", "risk_tolerance"]
    assert result["months"] == 24
    assert result["amount"] == Decimal("2000")  # Decimal survives the checkpointer
    assert result["questions_asked"] == 3
    assert result["plan_cautious"]["allocations"][0]["purpose"] == "emergency"
    assert tools.opened == 1
    assert llm.remaining == 0
    # The model saw each question and answer on the next turn.
    last_prompt = llm.calls[-1]
    assert isinstance(last_prompt[-2], AIMessage) and last_prompt[-2].name == "ask_risk_tolerance"
    assert last_prompt[-1].content == "très inquiet"


async def test_invalid_amount_is_asked_again_with_the_reason(tools) -> None:
    llm = ScriptedChatModel(responses=[COMPLETE.model_copy(update={"amount_tnd": "-50"})])
    graph = build_graph(strong_llm=llm, tools=tools)
    result = await graph.ainvoke(start("-50 TND"), config())
    value = result["__interrupt__"][0].value
    assert value["field"] == "amount"
    assert value["question"].startswith("I could not use that amount")
    assert tools.opened == 0


async def test_gives_up_after_too_many_questions(tools) -> None:
    llm = ScriptedChatModel(responses=[IntakeExtraction()] * (MAX_QUESTIONS + 1))
    graph = build_graph(strong_llm=llm, tools=tools)
    result = await graph.ainvoke(start("hello"), config())
    for _ in range(MAX_QUESTIONS):
        result = await graph.ainvoke(Command(resume="I don't know"), config())
    assert "__interrupt__" not in result
    assert result["final_answer"].startswith("I still need")
    assert tools.opened == 0


async def test_horizon_longer_than_history_keeps_plans_without_simulation(tools) -> None:
    llm = ScriptedChatModel(responses=[COMPLETE.model_copy(update={"horizon_value": "60"})])
    result = await build_graph(strong_llm=llm, tools=tools).ainvoke(start("..."), config())
    assert result["plan_growth"]["months"] == 60
    assert result["sims"] is None
    assert "too short" in result["calc_error"]
    assert result["data_sources"] == []


class RefusingTool:
    async def ainvoke(self, call: dict) -> ToolMessage:
        return ToolMessage(
            [{"type": "text", "text": f"Error executing tool {call['name']}: amount too big"}],
            tool_call_id=call["id"],
            status="error",
        )


@asynccontextmanager
async def refusing_tools() -> AsyncIterator[dict]:
    yield {"make_plan": RefusingTool(), "simulate": RefusingTool()}


async def test_make_plan_refusal_ends_with_a_short_message() -> None:
    state = {"amount": Decimal(1), "months": 12, "risk_tolerance": "low",
             "has_emergency_fund": True, "language": "fr"}  # fmt: skip
    out = await calculate(state, tools=refusing_tools)
    assert out["calc_error"] == "amount too big"
    assert out["final_answer"].startswith("Désolé")


async def test_call_tool_errors() -> None:
    async with refusing_tools() as calc:
        with pytest.raises(CalculatorToolError, match=r"^amount too big$"):
            await call_tool(calc, "simulate", {})

    class NoArtifact:
        async def ainvoke(self, call: dict) -> ToolMessage:
            return ToolMessage("ok", tool_call_id=call["id"])

    with pytest.raises(CalculatorToolError, match="no structured output"):
        await call_tool({"make_plan": NoArtifact()}, "make_plan", {})

"""LLM judge inside the graph: after the rules, rewrite on its issues, fail closed on errors.

Fake LLMs only; the calculator is the real MCP server on SAMPLE data, in memory.
"""

from typing import Any

import pytest
from langchain_core.messages import HumanMessage

from backend.agents.graph import build_graph
from backend.agents.nodes.answer import MAX_REWRITES
from backend.agents.testing import ScriptedChatModel
from backend.calculator.schemas import DISCLAIMER
from backend.safety.llm_judge import JudgeVerdict
from backend.tests.integration.conftest import debaters
from backend.tests.integration.test_agent_debate import GOOD_DRAFT, INVENTED, SCENARIO, USER

pytestmark = pytest.mark.anyio

SUBTLE = (
    "With 1000 TND for 12 months, the growth plan is clearly the smart move for someone like you."
)
FLAG = {"issues": [{"kind": "verdict", "quote": "the smart move", "reason": "Picks a plan."}]}


async def run(drafts: list[str], verdicts: list[Any], tools) -> tuple[dict, ScriptedChatModel]:
    strong = ScriptedChatModel(responses=[SCENARIO, *drafts])
    judge = ScriptedChatModel(responses=verdicts)
    graph = build_graph(strong_llm=strong, cheap_llm=debaters(), tools=tools, judge_llm=judge)
    result = await graph.ainvoke(
        {"messages": [HumanMessage(USER)]}, {"configurable": {"thread_id": "j"}}
    )
    assert strong.remaining == 0 and judge.remaining == 0
    return result, judge


async def test_judge_accepts_a_good_draft(tools) -> None:
    result, judge = await run([GOOD_DRAFT], [JudgeVerdict()], tools)
    assert result["final_answer"] == f"{GOOD_DRAFT}\n\n{DISCLAIMER}"
    assert GOOD_DRAFT in judge.calls[0][1].content


async def test_judge_catches_what_the_rules_miss(tools) -> None:
    result, _ = await run([SUBTLE, GOOD_DRAFT], [FLAG, JudgeVerdict()], tools)
    assert result["rewrites"] == 1
    assert result["final_answer"].startswith(GOOD_DRAFT)


async def test_judge_only_reads_drafts_the_rules_accepted(tools) -> None:
    result, judge = await run([INVENTED, GOOD_DRAFT], [JudgeVerdict()], tools)
    assert result["rewrites"] == 1
    assert len(judge.calls) == 1
    assert INVENTED not in judge.calls[0][1].content


async def test_judge_issues_count_as_rewrites(tools) -> None:
    result, _ = await run([SUBTLE] * (MAX_REWRITES + 1), [FLAG] * (MAX_REWRITES + 1), tools)
    assert result["messages"][-1].name == "safe_template"
    assert "smart move" not in result["final_answer"]


async def test_judge_failure_fails_closed(tools) -> None:
    result, _ = await run([GOOD_DRAFT], [ConnectionError("down")], tools)
    assert result["judge_failed"] is True
    assert result["messages"][-1].name == "safe_template"
    assert result["final_answer"].endswith(DISCLAIMER)

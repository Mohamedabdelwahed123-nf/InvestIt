"""Agents part 2 end to end: debate, moderator, safety check, rewrites, safe template, tracing.

Fake LLMs only (no key); the calculator is the real MCP server on SAMPLE data, in memory.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import pytest
from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage

from backend.agents.facts import tool_facts
from backend.agents.graph import build_graph
from backend.agents.nodes.answer import MAX_REWRITES, safe_template
from backend.agents.schemas import IntakeExtraction
from backend.agents.testing import ScriptedChatModel
from backend.calculator.schemas import DISCLAIMER
from backend.safety.rules import check
from backend.tests.integration.conftest import CAUTIOUS_ARGUMENT, GROWTH_ARGUMENT, debaters

pytestmark = pytest.mark.anyio

USER = "I have 1000 TND for 12 months, I have an emergency fund, a bit worried by losses"
SCENARIO = IntakeExtraction(
    amount_tnd="1000",
    horizon_value="12",
    horizon_unit="months",
    has_emergency_fund=True,
    risk_tolerance="medium",
)
GOOD_DRAFT = (
    "With 1000 TND for 12 months, the cautious plan puts 800.000 TND in bond funds; in the past "
    "it ended between 1057.332 TND (bad case) and 1080.360 TND (good case). The growth plan holds "
    "30.0% equity and ended between 1027.780 TND and 1077.447 TND. The cautious plan was steadier; "
    "the growth plan moved more. It is up to you to weigh this against your situation."
)
INVENTED = "The growth plan could reach 1200 TND next year."
PROMISE = "The cautious plan is guaranteed to end at 1057.332 TND."
VERDICT = "I recommend the cautious plan."


async def run(strong: list[Any], tools, *, cheap=None, callbacks=None, intake=SCENARIO) -> dict:
    llm = ScriptedChatModel(responses=[intake, *strong])
    graph = build_graph(
        strong_llm=llm, cheap_llm=cheap or debaters(), tools=tools, callbacks=callbacks
    )
    result = await graph.ainvoke(
        {"messages": [HumanMessage(USER)]}, {"configurable": {"thread_id": "t"}}
    )
    assert llm.remaining == 0, "the moderator was called fewer times than scripted"
    return {**result, "_llm": llm}


async def test_happy_path_the_1000_tnd_scenario(tools) -> None:
    cheap = debaters()
    result = await run([GOOD_DRAFT], tools, cheap=cheap)
    assert result["arguments"] == {"cautious": CAUTIOUS_ARGUMENT, "growth": GROWTH_ARGUMENT}
    assert result["final_answer"] == f"{GOOD_DRAFT}\n\n{DISCLAIMER}"
    assert result["messages"][-1].name == "moderator"
    assert result.get("rewrites", 0) == 0
    assert result["safety_feedback"] is None
    # Each debater saw only its role and the tool outputs, never the conversation.
    assert len(cheap.calls) == 2
    for prompt in cheap.calls:
        assert [type(m) for m in prompt] == [SystemMessage, HumanMessage]
        assert USER not in prompt[1].content
        assert '"final_value_tnd": "1057.332"' in prompt[1].content
        assert "Write in English." in prompt[1].content
    # The moderator got the tool outputs and both arguments.
    moderator_prompt = result["_llm"].calls[-1]
    assert CAUTIOUS_ARGUMENT in moderator_prompt[1].content
    assert GROWTH_ARGUMENT in moderator_prompt[1].content


async def test_invented_number_is_rewritten(tools) -> None:
    result = await run([INVENTED, GOOD_DRAFT], tools)
    assert result["rewrites"] == 1
    assert result["final_answer"].startswith(GOOD_DRAFT)
    rewrite_prompt = result["_llm"].calls[-1][-1].content
    assert INVENTED in rewrite_prompt
    assert "The number '1200' is not in the calculator outputs." in rewrite_prompt


async def test_promise_is_rewritten(tools) -> None:
    result = await run([PROMISE, GOOD_DRAFT], tools)
    assert result["rewrites"] == 1
    assert "guaranteed" not in result["final_answer"]
    assert "'guaranteed' is a promise" in result["_llm"].calls[-1][-1].content


async def test_rewrite_limit_falls_back_to_the_safe_template(tools) -> None:
    result = await run([INVENTED, PROMISE, VERDICT], tools)  # 1 draft + MAX_REWRITES rewrites
    assert result["rewrites"] == MAX_REWRITES
    answer = result["final_answer"]
    assert result["messages"][-1].name == "safe_template"
    assert answer.startswith("The calculator built two plans for 1000.000 TND over 12 months.")
    assert "800.000 TND in bond funds (SICAV) (80%)" in answer
    assert "bad 1057.332 TND, average 1066.962 TND, good 1080.360 TND" in answer
    assert answer.endswith(DISCLAIMER)
    for bad in ("1200", "guaranteed", "recommend"):
        assert bad not in answer


async def test_safe_template_passes_the_rules_in_french_without_simulation(tools) -> None:
    intake = SCENARIO.model_copy(update={"language": "fr", "horizon_value": "60"})
    result = await run([INVENTED, INVENTED, INVENTED], tools, intake=intake)
    answer = result["final_answer"]
    assert answer.startswith("Le calculateur a construit deux plans pour 1000.000 TND sur 60 mois.")
    assert "Aucune simulation n'a pu être faite" in answer
    state = {k: v for k, v in result.items() if k != "_llm"}
    assert check(safe_template(state), tool_facts(state)).ok


async def test_safe_template_with_simulations_passes_the_rules(tools) -> None:
    result = await run([GOOD_DRAFT], tools)
    state = {k: v for k, v in result.items() if k != "_llm"}
    assert check(safe_template(state), tool_facts(state)).ok


async def test_make_plan_refusal_skips_the_debate() -> None:
    class Refusing:
        async def ainvoke(self, call: dict) -> ToolMessage:
            text = f"Error executing tool {call['name']}: amount too big"
            return ToolMessage([{"type": "text", "text": text}], tool_call_id=call["id"],
                               status="error")  # fmt: skip

    @asynccontextmanager
    async def refusing() -> AsyncIterator[dict]:
        yield {"make_plan": Refusing(), "simulate": Refusing()}

    cheap = debaters()
    result = await run([], refusing, cheap=cheap)
    assert result["final_answer"].endswith("amount too big")
    assert cheap.calls == []


class NodeRecorder(BaseCallbackHandler):
    """Records the graph node of every traced run (what Langfuse would receive)."""

    def __init__(self) -> None:
        self.nodes: set[str] = set()
        self.llm_runs = 0

    def on_chain_start(self, serialized, inputs, *, metadata=None, **kwargs) -> None:
        if metadata and "langgraph_node" in metadata:
            self.nodes.add(metadata["langgraph_node"])

    def on_chat_model_start(self, serialized, messages, **kwargs) -> None:
        self.llm_runs += 1


async def test_callbacks_trace_every_node(tools) -> None:
    recorder = NodeRecorder()
    await run([INVENTED, GOOD_DRAFT], tools, callbacks=[recorder])
    assert recorder.nodes >= {
        "intake", "calculate", "cautious_agent", "growth_agent",
        "moderator_summary", "safety_check", "finalize",
    }  # fmt: skip
    assert recorder.llm_runs == 4  # 2 debaters + 2 moderator drafts (intake is structured)

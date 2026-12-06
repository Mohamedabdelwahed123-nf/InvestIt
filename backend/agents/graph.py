"""LangGraph wiring.

intake -> ask (interrupt) -> intake ... -> calculate -> cautious_agent + growth_agent (parallel)
-> moderator_summary -> safety_check (rules, then optional LLM judge)
-> finalize | moderator_summary (max 2 rewrites) | safe_answer

Dependencies (models, calculator tools, checkpointer, callbacks) are injected, so tests run the
real graph with fake LLMs and an in-memory MCP session.
"""

from functools import partial
from typing import Literal

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.language_models import BaseChatModel
from langchain_core.tools import BaseTool
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from backend.agents.nodes.answer import (
    finalize,
    moderator_summary,
    route_after_safety,
    safe_answer,
    safety_check,
)
from backend.agents.nodes.calculate import calculate
from backend.agents.nodes.debate import debater
from backend.agents.nodes.intake import ask, give_up, intake, route_after_intake
from backend.agents.state import InvesitState
from backend.agents.tools import ToolsProvider
from backend.agents.tracing import langfuse_callbacks

DEBATERS = ["cautious_agent", "growth_agent"]


def route_after_calculate(state: InvesitState) -> list[str] | Literal["__end__"]:
    """Fan out to both debaters, unless the calculator could not build plans."""
    return END if state.get("final_answer") else DEBATERS


def build_graph(
    *,
    strong_llm: BaseChatModel,
    tools: ToolsProvider,
    cheap_llm: BaseChatModel | None = None,
    checkpointer: BaseCheckpointSaver | None = None,
    callbacks: list[BaseCallbackHandler] | None = None,
    retrieve: BaseTool | None = None,
    judge_llm: BaseChatModel | None = None,
) -> CompiledStateGraph:
    """Compile the graph. `cheap_llm` defaults to `strong_llm`; `callbacks` to Langfuse (or none).

    `retrieve` (optional) is the prospectus search tool the moderator may call (RAG).
    `judge_llm` (optional) is the second safety layer, run after the rules (SAFETY_JUDGE).

    A checkpointer is required by `interrupt()`; in-memory by default.
    """
    cheap_llm = cheap_llm or strong_llm
    builder = StateGraph(InvesitState)
    builder.add_node("intake", partial(intake, llm=strong_llm))
    builder.add_node("ask", ask)
    builder.add_node("give_up", give_up)
    builder.add_node("calculate", partial(calculate, tools=tools))
    builder.add_node("cautious_agent", partial(debater, profile="cautious", llm=cheap_llm))
    builder.add_node("growth_agent", partial(debater, profile="growth", llm=cheap_llm))
    builder.add_node(
        "moderator_summary", partial(moderator_summary, llm=strong_llm, retrieve=retrieve)
    )
    builder.add_node("safety_check", partial(safety_check, judge_llm=judge_llm))
    builder.add_node("finalize", finalize)
    builder.add_node("safe_answer", safe_answer)

    builder.add_edge(START, "intake")
    builder.add_conditional_edges("intake", route_after_intake, ["ask", "give_up", "calculate"])
    builder.add_edge("ask", "intake")
    builder.add_edge("give_up", END)
    builder.add_conditional_edges("calculate", route_after_calculate, [*DEBATERS, END])
    builder.add_edge(DEBATERS, "moderator_summary")
    builder.add_edge("moderator_summary", "safety_check")
    builder.add_conditional_edges(
        "safety_check", route_after_safety, ["finalize", "moderator_summary", "safe_answer"]
    )
    builder.add_edge("finalize", END)
    builder.add_edge("safe_answer", END)
    graph = builder.compile(checkpointer=checkpointer or InMemorySaver())
    callbacks = langfuse_callbacks() if callbacks is None else callbacks
    return graph.with_config(callbacks=callbacks) if callbacks else graph

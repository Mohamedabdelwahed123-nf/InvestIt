"""LangGraph wiring (part 1): intake -> ask (interrupt) -> intake ... -> calculate -> END.

Dependencies (models, calculator tools, checkpointer) are injected, so tests run the real graph
with a fake LLM and an in-memory MCP session. Day 7 adds the debate after `calculate`.
"""

from functools import partial

from langchain_core.language_models import BaseChatModel
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from backend.agents.nodes.calculate import calculate
from backend.agents.nodes.intake import ask, give_up, intake, route_after_intake
from backend.agents.state import InvesitState
from backend.agents.tools import ToolsProvider


def build_graph(
    *,
    strong_llm: BaseChatModel,
    tools: ToolsProvider,
    checkpointer: BaseCheckpointSaver | None = None,
) -> CompiledStateGraph:
    """Compile the graph. A checkpointer is required by `interrupt()`; in-memory by default."""
    builder = StateGraph(InvesitState)
    builder.add_node("intake", partial(intake, llm=strong_llm))
    builder.add_node("ask", ask)
    builder.add_node("give_up", give_up)
    builder.add_node("calculate", partial(calculate, tools=tools))

    builder.add_edge(START, "intake")
    builder.add_conditional_edges("intake", route_after_intake, ["ask", "give_up", "calculate"])
    builder.add_edge("ask", "intake")
    builder.add_edge("give_up", END)
    builder.add_edge("calculate", END)
    return builder.compile(checkpointer=checkpointer or InMemorySaver())

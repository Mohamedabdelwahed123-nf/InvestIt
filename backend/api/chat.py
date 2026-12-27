"""One chat turn through the agent graph, as Server-Sent Events.

The LangGraph checkpointer is keyed by `session_id` (thread_id), so the conversation survives
between requests: if the graph is waiting on a question, the message resumes it; otherwise it
starts a new turn. Events, each `data` being an envelope {success, data, error}:

- `progress` {node, step}: a graph node finished (intake, calculate, cautious_agent, ...).
- `question` {field, question, language}: Invesit needs one more answer; send it next.
- `answer` {kind, ...}: `plans`: the checked answer plus the calculator outputs it is
  based on; `market`: published prices, votes and headlines (`links`).
- `error` {code, message}: the turn failed; nothing was computed.

Exactly one of question / answer / error ends every stream.
"""

import asyncio
import json
import logging
from collections.abc import AsyncIterator, Mapping
from datetime import date
from decimal import Decimal
from typing import Any

from langchain_core.messages import HumanMessage
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import Command

from backend.api.errors import INTERNAL_MESSAGE
from backend.api.schemas import fail
from backend.market.answer import is_market_question, market_answer
from backend.market.service import MarketService

log = logging.getLogger(__name__)

STEPS = {
    "intake": "Reading your answers",
    "ask": "Question answered",
    "give_up": "Stopping the questions",
    "calculate": "Calculator: plans and past simulations",
    "cautious_agent": "Cautious view",
    "growth_agent": "Growth view",
    "moderator_summary": "Moderator summary",
    "safety_check": "Safety check",
    "market": "Published prices, votes and news",
    "finalize": "Answer ready",
    "safe_answer": "Answer ready (safe template)",
}

# Per-turn fields cleared when a finished conversation receives a new message.
NEW_TURN_RESET: dict[str, Any] = {
    "final_answer": None,
    "draft": None,
    "safety_feedback": None,
    "rewrites": 0,
    "judge_failed": False,
    "questions_asked": 0,
    "calc_error": None,
    "plan_cautious": None,
    "plan_growth": None,
    "sims": None,
    "sources": [],
}


def _default(value: Any) -> str:
    if isinstance(value, Decimal):
        return str(value)  # money never becomes a float on the wire
    if isinstance(value, date):
        return value.isoformat()
    raise TypeError(f"not JSON serialisable: {type(value).__name__}")


def sse(event: str, payload: Mapping[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(payload, default=_default)}\n\n"


def _ok(event: str, data: Mapping[str, Any]) -> str:
    return sse(event, {"success": True, "data": data, "error": None})


def citations(sources: list[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Prospectus pages retrieved for the answer (document, page), without duplicates."""
    pages = dict.fromkeys((str(s["document"]), int(s["page"])) for s in sources)
    return [{"document": d, "page": p} for d, p in pages]


def answer_payload(values: Mapping[str, Any]) -> dict[str, Any]:
    """The checked answer and the verbatim calculator outputs (the only source of numbers)."""
    cautious, growth = values.get("plan_cautious"), values.get("plan_growth")
    return {
        "answer": values.get("final_answer") or "",
        "language": values.get("language", "en"),
        "kind": "plans",
        "plans": {"cautious": cautious, "growth": growth} if cautious else None,
        "simulations": values.get("sims"),
        "simulation_error": values.get("calc_error"),
        "data_sources": values.get("data_sources", []),
        "sources": citations(values.get("sources") or []),
        "disclaimer": values.get("disclaimer", ""),
    }


async def _turn_input(graph: CompiledStateGraph, config: dict, message: str) -> Any:
    snapshot = await graph.aget_state(config)
    if snapshot.interrupts:
        return Command(resume=message)
    if snapshot.values:
        return {**NEW_TURN_RESET, "messages": [HumanMessage(message)]}
    return {"messages": [HumanMessage(message)]}


def _events(chunk: Mapping[str, Any]) -> list[str]:
    out = []
    for node, update in chunk.items():
        if node == "__interrupt__":
            out.append(_ok("question", dict(update[0].value)))
        else:
            out.append(_ok("progress", {"node": node, "step": STEPS.get(node, node)}))
    return out


async def stream_turn(
    graph: CompiledStateGraph,
    session_id: str,
    message: str,
    market: MarketService | None = None,
) -> AsyncIterator[str]:
    """Run one turn and yield SSE strings. Errors become an `error` event, never a trace.

    A question about everyday prices is answered beside the graph: a question the graph
    is waiting on stays open, and the next message still answers it.
    """
    config = {"configurable": {"thread_id": session_id}}
    try:
        if market is not None and is_market_question(message, market):
            yield _ok("progress", {"node": "market", "step": STEPS["market"]})
            yield _ok("answer", await asyncio.to_thread(market_answer, message, market))
            return
        asked = False
        turn = await _turn_input(graph, config, message)
        async for chunk in graph.astream(turn, config, stream_mode="updates"):
            for event in _events(chunk):
                asked = asked or event.startswith("event: question")
                yield event
        if not asked:
            snapshot = await graph.aget_state(config)
            yield _ok("answer", answer_payload(snapshot.values))
    except Exception:
        log.exception("chat turn failed (session %s)", session_id)
        yield sse("error", fail("internal_error", INTERNAL_MESSAGE))

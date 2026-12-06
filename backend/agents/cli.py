"""Chat with Invesit in the terminal: intake questions, calculator, debate, checked answer.

Run: uv run python -m backend.agents.cli --sample
With LLM_PROVIDER=fake (default) an offline keyword reader replaces the LLM (no debate text).
The plans block is printed verbatim from the calculator tool outputs, then the moderator's
answer that passed the safety check (or the safe template), ending with the disclaimer.
"""

import argparse
import asyncio
import logging
import sys
import uuid
from collections.abc import Callable, Sequence
from typing import Any

from langchain_core.messages import HumanMessage
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import Command

from backend.agents.graph import build_graph
from backend.agents.llm import LLMConfigError, make_judge_llm, make_llm
from backend.agents.tools import stdio_tools_provider
from backend.config import get_settings
from backend.rag.embeddings import EmbeddingConfigError
from backend.rag.retrieve import retrieve_tool_from_settings

Reader = Callable[[str], str]
Writer = Callable[[str], None]

LABELS = {
    "en": {"cautious": "Cautious plan", "growth": "Growth plan", "sim": "Past outcomes",
           "nosim": "No simulation", "welcome": "Invesit - tell me about your savings.",
           "bad": "bad", "average": "average", "good": "good", "months": "months"},
    "fr": {"cautious": "Plan Prudent", "growth": "Plan Croissance", "sim": "Résultats passés",
           "nosim": "Pas de simulation", "welcome": "Invesit - parlez-moi de votre épargne.",
           "bad": "mauvais", "average": "moyen", "good": "bon", "months": "mois"},
}  # fmt: skip


def _plan_lines(plan: dict[str, Any], sim: dict[str, Any] | None, labels: dict) -> list[str]:
    lines = [
        f"{labels[plan['profile']]} ({plan['amount_tnd']} TND, {plan['months']} {labels['months']})"
    ]
    for a in plan["allocations"]:
        lines.append(
            f"  - {a['category']} [{a['purpose']}]: {a['amount_tnd']} TND ({a['percent']}%)"
        )
    if sim:
        outcomes = ", ".join(
            f"{labels[o['label']]} {o['final_value_tnd']} TND" for o in sim["outcomes"]
        )
        lines.append(f"  {labels['sim']} ({sim['window_count']} windows): {outcomes}")
    return lines


def render(state: dict[str, Any]) -> str:
    """Calculator outputs (when there are plans), then the final answer or the disclaimer."""
    if not state.get("plan_cautious"):
        return state.get("final_answer") or ""
    labels = LABELS[state.get("language", "en")]
    sims = state.get("sims") or {}
    lines: list[str] = []
    for key in ("plan_cautious", "plan_growth"):
        plan = state[key]
        lines += _plan_lines(plan, sims.get(plan["profile"]), labels)
    if state.get("calc_error"):
        lines.append(f"{labels['nosim']}: {state['calc_error']}")
    if state.get("data_sources"):
        lines.append("Data: " + ", ".join(state["data_sources"]))
    lines.append("")
    lines.append(state.get("final_answer") or state.get("disclaimer", ""))
    return "\n".join(lines)


async def chat(graph: CompiledStateGraph, read: Reader, write: Writer) -> None:
    """One conversation: first message, then answer each interrupt question until the end."""
    config = {"configurable": {"thread_id": uuid.uuid4().hex}}
    write(LABELS["en"]["welcome"])
    result = await graph.ainvoke({"messages": [HumanMessage(read("> "))]}, config)
    while result.get("__interrupt__"):
        write(result["__interrupt__"][0].value["question"])
        result = await graph.ainvoke(Command(resume=read("> ")), config)
    write(render(result))


def main(argv: Sequence[str] | None = None, read: Reader = input, write: Writer = print) -> int:
    parser = argparse.ArgumentParser(description="Chat with Invesit in the terminal.")
    parser.add_argument("--sample", action="store_true", help="calculator on SAMPLE data, no DB")
    parser.add_argument("--db-url", default=None, help="defaults to DATABASE_URL")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.WARNING, stream=sys.stderr)
    try:
        graph = build_graph(
            strong_llm=make_llm("strong"),
            cheap_llm=make_llm("cheap"),
            tools=stdio_tools_provider(sample=args.sample, db_url=args.db_url),
            retrieve=retrieve_tool_from_settings(get_settings()),
            judge_llm=make_judge_llm(),
        )
        asyncio.run(chat(graph, read, write))
    except (LLMConfigError, EmbeddingConfigError) as exc:
        write(f"Configuration error: {exc}")
        return 2
    except (EOFError, KeyboardInterrupt):
        write("")
    except Exception:
        logging.getLogger(__name__).exception("chat failed")
        write("Sorry, something went wrong. Nothing was computed.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

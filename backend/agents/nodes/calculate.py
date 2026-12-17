"""Calculate: call the calculator MCP tools (no AI) and store plans + simulations in the state.

`make_plan` gives both plans; `simulate` adds bad / average / good outcomes. If the history is
too short for the horizon, the plans are kept and `calc_error` explains why there is no
simulation (the agents must say so). If even `make_plan` fails, the run ends with that message.
"""

from typing import Any

from langchain_core.messages import AIMessage

from backend.agents.disclaimer import disclaimer_for
from backend.agents.state import InvesitState
from backend.agents.tools import CalculatorToolError, ToolsProvider, call_tool

FAILED = {
    "en": "Sorry, the calculator could not build plans for these answers: {reason}",
    "fr": "Désolé, le calculateur n'a pas pu construire de plans avec ces réponses : {reason}",
}


def tool_args(state: InvesitState) -> dict[str, Any]:
    """Calculator inputs from the validated intake fields (amount sent as a string)."""
    return {
        "amount": str(state["amount"]),
        "months": state["months"],
        "risk_tolerance": state["risk_tolerance"],
        "has_emergency_fund": state["has_emergency_fund"],
    }


def _by_profile(items: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {item["profile"]: item for item in items}


async def calculate(state: InvesitState, *, tools: ToolsProvider) -> dict[str, Any]:
    args = tool_args(state)
    async with tools() as calculator:
        try:
            plans = await call_tool(calculator, "make_plan", args)
        except CalculatorToolError as exc:
            text = FAILED[state.get("language", "en")].format(reason=exc)
            return {"calc_error": str(exc), "final_answer": text, "messages": [AIMessage(text)]}
        try:
            sims = await call_tool(calculator, "simulate", args)
        except CalculatorToolError as exc:
            sims = None
            error: str | None = str(exc)
        else:
            error = None
    by_profile = _by_profile(plans["plans"])
    return {
        "plan_cautious": by_profile["cautious"],
        "plan_growth": by_profile["growth"],
        "sims": _by_profile(sims["simulations"]) if sims else None,
        "calc_error": error,
        "data_sources": sims["data_sources"] if sims else [],
        "disclaimer": disclaimer_for(state.get("language")),
    }

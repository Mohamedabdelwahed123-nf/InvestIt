"""The calculator outputs, and only them, as the agents and the safety check see them.

Debaters and the moderator are shown this JSON (never the conversation), and the safety rules
accept a number in the answer only if it appears here.
"""

import json
from typing import Any

from backend.agents.state import InvesitState

LANGUAGE_NAMES = {"fr": "French", "en": "English"}


def tool_facts(state: InvesitState) -> dict[str, Any]:
    """Verbatim tool outputs: both plans, simulations (without the repeated plan), sources."""
    sims = state.get("sims") or {}
    return {
        "plans": {"cautious": state.get("plan_cautious"), "growth": state.get("plan_growth")},
        "simulations": {
            profile: {key: value for key, value in sim.items() if key != "plan"}
            for profile, sim in sims.items()
        }
        or None,
        "simulation_error": state.get("calc_error"),
        "data_sources": state.get("data_sources", []),
    }


def facts_message(state: InvesitState) -> str:
    """User-turn text given to every agent: answer language + the tool outputs as JSON."""
    language = LANGUAGE_NAMES[state.get("language", "en")]
    facts = json.dumps(tool_facts(state), ensure_ascii=False, indent=1)
    return f"Write in {language}.\n\nCalculator outputs (JSON):\n{facts}"

"""Answer nodes in isolation: routing after the safety check, finalize, fakes."""

import asyncio

import pytest

from backend.agents.nodes.answer import MAX_REWRITES, finalize, route_after_safety, safety_check
from backend.agents.nodes.debate import message_text
from backend.agents.testing import KeyedChatModel, ScriptExhaustedError

PLAN = {"profile": "cautious", "amount_tnd": "1000.000", "months": 12, "allocations": []}


@pytest.mark.parametrize(
    ("feedback", "rewrites", "route"),
    [
        (None, 0, "finalize"),
        (None, MAX_REWRITES, "finalize"),
        ("- bad", 0, "moderator_summary"),
        ("- bad", MAX_REWRITES - 1, "moderator_summary"),
        ("- bad", MAX_REWRITES, "safe_answer"),
    ],
)
def test_route_after_safety(feedback, rewrites, route) -> None:
    assert route_after_safety({"safety_feedback": feedback, "rewrites": rewrites}) == route


def test_a_failed_judge_goes_straight_to_the_safe_template() -> None:
    state = {"safety_feedback": "- The safety judge failed.", "judge_failed": True, "rewrites": 0}
    assert route_after_safety(state) == "safe_answer"


def test_safety_check_uses_only_tool_outputs() -> None:
    state = {"plan_cautious": PLAN, "plan_growth": {**PLAN, "profile": "growth"}}

    def run(draft: str) -> dict:
        return asyncio.run(safety_check({**state, "draft": draft}))

    assert run("1000.000 TND over 12 months") == {"safety_feedback": None}
    assert "'1100'" in run("about 1100 TND")["safety_feedback"]
    assert run("  ") == {"safety_feedback": "- The answer is empty."}


def test_finalize_appends_the_disclaimer_from_the_tools() -> None:
    out = finalize({"draft": "Two plans.", "disclaimer": "Not advice."})
    assert out["final_answer"] == "Two plans.\n\nNot advice."
    assert out["messages"][0].name == "moderator"


def test_message_text_handles_content_blocks() -> None:
    assert message_text([{"type": "text", "text": "a"}, "b"]) == "a b"
    assert message_text("  x ") == "x"


def test_keyed_model_fails_loudly_without_a_match() -> None:
    with pytest.raises(ScriptExhaustedError):
        KeyedChatModel(responses={"X": "y"}).invoke("no system prompt match")

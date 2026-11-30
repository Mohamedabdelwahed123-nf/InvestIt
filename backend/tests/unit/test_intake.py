"""Intake helpers: value parsing in code (never by the LLM), merging, routing, question texts."""

from decimal import Decimal

import pytest

from backend.agents.nodes import intake as intake_module
from backend.agents.nodes.intake import (
    MAX_QUESTIONS,
    give_up,
    intake,
    parse_amount,
    parse_months,
    route_after_intake,
)
from backend.agents.prompts import load_prompt, question
from backend.agents.schemas import IntakeExtraction
from backend.agents.testing import ScriptedChatModel

pytestmark = pytest.mark.anyio
INVALID = intake_module._INVALID


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.mark.parametrize(
    ("text", "expected"),
    [(None, None), ("  ", None), ("1000", Decimal("1000")), ("1250.500", Decimal("1250.500")),
     ("0", INVALID), ("-5", INVALID), ("10000001", INVALID), ("1.2345", INVALID),
     ("abc", INVALID), ("NaN", INVALID)],
)  # fmt: skip
def test_parse_amount(text, expected) -> None:
    result = parse_amount(text)
    assert result is expected if expected in (None, INVALID) else result == expected


@pytest.mark.parametrize(
    ("value", "unit", "expected"),
    [(None, None, None), ("18", "months", 18), ("2", "years", 24), ("1.5", "years", 18),
     ("2.3", "years", 28), ("0", "months", INVALID), ("31", "years", INVALID),
     ("soon", "months", INVALID), ("Infinity", "years", INVALID), ("12", None, 12)],
)  # fmt: skip
def test_parse_months(value, unit, expected) -> None:
    assert parse_months(value, unit) == expected


async def test_intake_merges_new_answers_with_the_state() -> None:
    llm = ScriptedChatModel(responses=[IntakeExtraction(language="fr", has_emergency_fund=False)])
    state = {"amount": Decimal(1000), "months": 12, "messages": []}
    update = await intake(state, llm=llm)
    assert update["amount"] == Decimal(1000)
    assert update["months"] == 12
    assert update["has_emergency_fund"] is False
    assert update["missing"] == ["risk_tolerance"]
    assert update["language"] == "fr"
    assert llm.calls[0][0].content == load_prompt("intake_system")


async def test_intake_flags_invalid_values_and_clears_them() -> None:
    llm = ScriptedChatModel(responses=[{"amount_tnd": "-3", "horizon_value": "40",
                                        "horizon_unit": "years"}])  # fmt: skip
    update = await intake({"amount": Decimal(5), "messages": []}, llm=llm)
    assert update["amount"] is None and update["months"] is None
    assert update["invalid"] == ["amount", "months"]
    assert update["missing"][:2] == ["amount", "months"]


def test_routing() -> None:
    assert route_after_intake({"missing": []}) == "calculate"
    assert route_after_intake({"missing": ["amount"]}) == "ask"
    assert route_after_intake({"missing": ["amount"], "questions_asked": MAX_QUESTIONS}) == (
        "give_up"
    )


def test_questions_are_fixed_texts_in_both_languages() -> None:
    assert "TND" in question("amount", "en")
    assert "dinars" in question("amount", "fr")
    assert question("months", "fr", invalid=True).startswith("Je ne peux pas")
    # No "invalid" prefix exists for yes/no answers.
    assert question("has_emergency_fund", "en", invalid=True) == question(
        "has_emergency_fund", "en"
    )


def test_give_up_ends_with_a_message() -> None:
    out = give_up({"language": "fr"})
    assert out["final_answer"].startswith("Il me manque")

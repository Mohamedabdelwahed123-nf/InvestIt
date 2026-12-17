"""Intake: the moderator (strong model) extracts the saver's answers; code validates them.

If a field is missing or invalid, the `ask` node asks ONE question with `interrupt()` and the
graph comes back to `intake` with the answer. Questions are fixed texts (prompts/questions.toml).
"""

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any, Literal

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langgraph.types import interrupt
from pydantic import TypeAdapter, ValidationError

from backend.agents.prompts import give_up_message, load_prompt, question
from backend.agents.schemas import IntakeExtraction
from backend.agents.state import INTAKE_FIELDS, IntakeField, InvesitState
from backend.calculator.schemas import AmountTND, Months

MAX_QUESTIONS = 8
ASK_PREFIX = "ask_"  # AIMessage.name of a question, e.g. "ask_months"

_AMOUNT = TypeAdapter(AmountTND)
_MONTHS = TypeAdapter(Months)
_INVALID = object()  # the user gave a value, but the calculator cannot accept it


def parse_amount(text: str | None) -> Decimal | object | None:
    """TND amount as Decimal, None if not given, `_INVALID` if out of bounds or not a number."""
    if text is None or not text.strip():
        return None
    try:
        return _AMOUNT.validate_python(Decimal(text.strip()))
    except (InvalidOperation, ValidationError):
        return _INVALID


def parse_months(value: str | None, unit: str | None) -> int | object | None:
    """Horizon in whole months (years x 12, rounded half-up), None if not given."""
    if value is None or not value.strip():
        return None
    try:
        number = Decimal(value.strip())
        if not number.is_finite():
            return _INVALID
        if unit == "years":
            number *= 12
        months = int(number.quantize(Decimal(1), rounding=ROUND_HALF_UP))
        return _MONTHS.validate_python(months)
    except (InvalidOperation, ValidationError):
        return _INVALID


def _merge(state: InvesitState, ext: IntakeExtraction) -> dict[str, Any]:
    """New values override old ones; invalid values clear the field and are reported."""
    parsed: dict[IntakeField, Any] = {
        "amount": parse_amount(ext.amount_tnd),
        "months": parse_months(ext.horizon_value, ext.horizon_unit),
        "has_emergency_fund": ext.has_emergency_fund,
        "risk_tolerance": ext.risk_tolerance,
    }
    update: dict[str, Any] = {"language": ext.language, "invalid": []}
    for field, value in parsed.items():
        if value is _INVALID:
            update[field] = None
            update["invalid"].append(field)
        elif value is not None:
            update[field] = value
        else:
            update[field] = state.get(field)
    update["missing"] = [f for f in INTAKE_FIELDS if update[f] is None]
    return update


async def intake(state: InvesitState, *, llm: BaseChatModel) -> dict[str, Any]:
    """Extract the four intake fields from the whole conversation."""
    # Tool calling: local models fill every field far more reliably than in JSON-schema mode.
    extractor = llm.with_structured_output(IntakeExtraction, method="function_calling")
    prompt = [SystemMessage(load_prompt("intake_system")), *state.get("messages", [])]
    raw = await extractor.ainvoke(prompt)
    extraction = raw if isinstance(raw, IntakeExtraction) else IntakeExtraction.model_validate(raw)
    return _merge(state, extraction)


def route_after_intake(state: InvesitState) -> Literal["ask", "give_up", "calculate"]:
    if not state.get("missing"):
        return "calculate"
    if state.get("questions_asked", 0) >= MAX_QUESTIONS:
        return "give_up"
    return "ask"


def ask(state: InvesitState) -> dict[str, Any]:
    """Ask ONE question (the first missing field) and wait for the user's answer."""
    field = state["missing"][0]
    language = state.get("language", "en")
    text = question(field, language, invalid=field in state.get("invalid", []))
    answer = interrupt({"field": field, "question": text, "language": language})
    return {
        "messages": [AIMessage(text, name=f"{ASK_PREFIX}{field}"), HumanMessage(str(answer))],
        "questions_asked": state.get("questions_asked", 0) + 1,
    }


def give_up(state: InvesitState) -> dict[str, Any]:
    text = give_up_message(state.get("language", "en"))
    return {"final_answer": text, "messages": [AIMessage(text, name="intake")]}

"""Graph state shared by every node of the Invesit agent graph.

Money stays `Decimal` (never float). Plans and simulations are stored exactly as the calculator
MCP tools returned them (JSON with Decimal strings), so later nodes can only quote tool outputs.
"""

from decimal import Decimal
from typing import Annotated, Any, Literal, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages

Language = Literal["fr", "en"]
RiskTolerance = Literal["low", "medium", "high"]
IntakeField = Literal["amount", "months", "has_emergency_fund", "risk_tolerance"]

INTAKE_FIELDS: tuple[IntakeField, ...] = (
    "amount",
    "months",
    "has_emergency_fund",
    "risk_tolerance",
)


class InvesitState(TypedDict, total=False):
    # Conversation
    messages: Annotated[list[AnyMessage], add_messages]
    language: Language

    # Intake (filled by the moderator, validated in code)
    amount: Decimal | None
    months: int | None
    has_emergency_fund: bool | None
    risk_tolerance: RiskTolerance | None
    missing: list[IntakeField]
    invalid: list[IntakeField]
    questions_asked: int

    # Calculator outputs (verbatim tool JSON)
    plan_cautious: dict[str, Any] | None
    plan_growth: dict[str, Any] | None
    sims: dict[str, Any] | None
    calc_error: str | None
    data_sources: list[str]
    disclaimer: str

    # Debate and answer (Day 7)
    arguments: dict[str, str]
    draft: str | None
    final_answer: str | None
    rewrites: int

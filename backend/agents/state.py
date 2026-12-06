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

Profile = Literal["cautious", "growth"]
PROFILES: tuple[Profile, ...] = ("cautious", "growth")


def merge_arguments(left: dict[str, str] | None, right: dict[str, str] | None) -> dict[str, str]:
    """Reducer: the two debaters write their argument in parallel, one key each."""
    return {**(left or {}), **(right or {})}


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
    arguments: Annotated[dict[str, str], merge_arguments]  # profile -> argument
    draft: str | None
    safety_feedback: str | None  # why the last draft was refused (None = it passed)
    rewrites: int  # drafts rewritten after a safety refusal (max MAX_REWRITES)
    judge_failed: bool  # the LLM judge could not answer: fail closed (safe template)
    final_answer: str | None

    # RAG (Day 9): prospectus passages the moderator retrieved for this answer
    # (dicts: document, page, chunk_index, text, score), cited as "[document, p. N]".
    sources: list[dict[str, Any]]

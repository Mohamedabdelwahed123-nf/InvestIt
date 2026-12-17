"""Second safety layer: an LLM judge, run only on drafts that already passed the rules.

The rules (`rules.py`) catch invented numbers, promise / verdict phrases and unknown citations.
They miss paraphrases: "the smart move is the growth plan", "your capital is protected",
"inflation will eat the cautious plan". The judge reads the draft next to the calculator outputs
and the retrieved passages and lists such problems; each one sends the draft back to the
moderator, like a rule violation. The judge never writes text shown to the saver.

Configurable with SAFETY_JUDGE (off by default; see `backend.agents.llm.make_judge_llm`).
If the judge call fails, the caller must fail closed (the graph shows the safe template).
"""

import json
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any, Literal

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, ConfigDict, Field, ValidationError

JudgeKind = Literal["advice", "verdict", "promise", "unsupported_claim"]
MAX_ISSUES = 10
_PROMPT = Path(__file__).with_name("judge_system.md")


class JudgeError(RuntimeError):
    """The judge could not give a usable verdict (provider error, malformed output)."""


class JudgeIssue(BaseModel):
    """One problem the judge found in the draft."""

    model_config = ConfigDict(extra="ignore")

    kind: JudgeKind = Field(description="advice, verdict, promise or unsupported_claim.")
    quote: str = Field(max_length=400, description="The exact words from the draft.")
    reason: str = Field(max_length=400, description="Why it is a problem, one short sentence.")


class JudgeVerdict(BaseModel):
    """Problems in the draft; an empty list means the draft is fine."""

    model_config = ConfigDict(extra="ignore")

    issues: list[JudgeIssue] = Field(default_factory=list, max_length=MAX_ISSUES)


@dataclass(frozen=True)
class JudgeResult:
    issues: tuple[JudgeIssue, ...]

    @property
    def ok(self) -> bool:
        return not self.issues

    def feedback(self) -> str:
        """Rewrite instructions, one line per problem (same style as the rules)."""
        return "\n".join(
            f"- Safety judge ({i.kind.replace('_', ' ')}): '{i.quote}'. {i.reason}"
            for i in self.issues
        )


@cache
def judge_prompt() -> str:
    return _PROMPT.read_text(encoding="utf-8").strip()


def judge_input(draft: str, facts: Any, passages: Iterable[Mapping[str, Any]] = ()) -> str:
    sources = [{"document": p["document"], "page": p["page"], "text": p["text"]} for p in passages]
    return (
        f"Calculator outputs (JSON):\n{json.dumps(facts, ensure_ascii=False, default=str)}\n\n"
        f"Retrieved sources (JSON):\n{json.dumps(sources, ensure_ascii=False)}\n\n"
        f"Draft to judge:\n<<<\n{draft}\n>>>"
    )


async def judge(
    draft: str,
    facts: Any,
    llm: BaseChatModel,
    passages: Iterable[Mapping[str, Any]] = (),
) -> JudgeResult:
    """Ask the judge model about one draft. Raises JudgeError if no usable verdict comes back."""
    prompt = [SystemMessage(judge_prompt()), HumanMessage(judge_input(draft, facts, passages))]
    try:
        extractor = llm.with_structured_output(JudgeVerdict, method="function_calling")
        raw = await extractor.ainvoke(prompt)
        verdict = raw if isinstance(raw, JudgeVerdict) else JudgeVerdict.model_validate(raw)
    except ValidationError as exc:
        raise JudgeError("the judge returned a malformed verdict") from exc
    except Exception as exc:  # provider/network errors: the caller fails closed
        raise JudgeError(f"the judge call failed ({type(exc).__name__})") from exc
    return JudgeResult(tuple(verdict.issues))

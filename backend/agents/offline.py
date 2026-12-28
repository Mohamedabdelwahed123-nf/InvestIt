"""Offline chat model used when `LLM_PROVIDER=fake`: lets the CLI run without any API key.

It is NOT an AI: intake extraction is a small keyword/regex reader (French and English) and plain
calls return a fixed sentence. Good enough to demo the flow; a real provider understands far more.
"""

import re
from typing import Any

from langchain_core.language_models import BaseChatModel, LanguageModelInput
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.runnables import Runnable, RunnableLambda
from pydantic import BaseModel

from backend.agents.schemas import IntakeExtraction

OFFLINE_REPLY = "(offline mode: no LLM provider is configured)"
_FRENCH = re.compile(
    r"\b(j'ai|je|mois|ans|années?|oui|non|épargne|placer|inquiet|pas|un peu|très|pour)\b"
)
_HORIZON = re.compile(r"(\d+(?:[.,]\d+)?)\s*(mois|months?|ans?|années?|years?)\b")
_AMOUNT_TND = re.compile(r"(\d[\d\s,]*(?:\.\d+)?)\s*(?:tnd|dt|dinars?)\b")
_NUMBER = re.compile(r"\d[\d\s,]*(?:\.\d+)?")
_TOLERANCE = (  # order matters: "pas beaucoup" before "beaucoup"
    (
        re.compile(r"not (very |that )?much|not worried|pas vraiment|pas beaucoup|high|élevée?"),
        "high",
    ),
    (re.compile(r"very worried|très inquiet|beaucoup|\blow\b|faible"), "low"),
    (re.compile(r"a bit|un peu|medium|moyen"), "medium"),
)
_NO_FUND = re.compile(r"\b(no|non|not|pas|aucune?|don't|n'ai)\b")
_YES = re.compile(r"^\s*(yes|oui|y|yeah|ok|d'accord)\b")


def _number(text: str) -> str:
    return re.sub(r"[\s,]", "", text.strip())


def _horizon(text: str) -> dict[str, Any]:
    match = _HORIZON.search(text)
    if not match:
        return {}
    unit = "months" if match.group(2).startswith("mo") else "years"
    return {"horizon_value": match.group(1).replace(",", "."), "horizon_unit": unit}


def _amount(text: str, hint: str | None) -> dict[str, Any]:
    match = _AMOUNT_TND.search(text)
    if match:
        return {"amount_tnd": _number(match.group(1))}
    rest = _HORIZON.sub(" ", text)
    bare = _NUMBER.search(rest)
    if bare and hint in (None, "amount"):
        return {"amount_tnd": _number(bare.group(0))}
    if bare and hint == "months":
        return {"horizon_value": _number(bare.group(0)), "horizon_unit": "months"}
    return {}


def _emergency(text: str, hint: str | None) -> dict[str, Any]:
    if hint == "has_emergency_fund":
        return {"has_emergency_fund": bool(_YES.search(text)) or not _NO_FUND.search(text)}
    if re.search(r"emergency|précaution|urgence", text):
        return {"has_emergency_fund": not _NO_FUND.search(text)}
    return {}


def _tolerance(text: str) -> dict[str, Any]:
    for pattern, level in _TOLERANCE:
        if pattern.search(text):
            return {"risk_tolerance": level}
    return {}


def read_answer(text: str, hint: str | None) -> dict[str, Any]:
    """Fields found in one user message; `hint` is the field the last question asked for."""
    text = text.lower()
    found = {**_horizon(text), **_amount(text, hint), **_emergency(text, hint)}
    if hint in (None, "risk_tolerance"):
        found.update(_tolerance(text))
    return found


def offline_intake(messages: list[BaseMessage]) -> IntakeExtraction:
    fields: dict[str, Any] = {}
    hint: str | None = None
    french = False
    for message in messages:
        if isinstance(message, AIMessage):
            hint = (message.name or "").removeprefix("ask_") or None
        elif isinstance(message, HumanMessage):
            text = str(message.content)
            french = french or bool(_FRENCH.search(text.lower()))
            fields.update(read_answer(text, hint))
    return IntakeExtraction(language="fr" if french else "en", **fields)


class OfflineChatModel(BaseChatModel):
    reply: str = OFFLINE_REPLY

    @property
    def _llm_type(self) -> str:
        return "offline-fake"

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: Any = None,
        **kwargs: Any,
    ) -> ChatResult:
        return ChatResult(generations=[ChatGeneration(message=AIMessage(self.reply))])

    def with_structured_output(
        self, schema: dict | type, **kwargs: Any
    ) -> Runnable[LanguageModelInput, dict | BaseModel]:
        if schema is not IntakeExtraction:
            raise NotImplementedError(f"offline model cannot produce {schema!r}")
        return RunnableLambda(
            lambda model_input: offline_intake(self._convert_input(model_input).to_messages())
        )

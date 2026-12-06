"""Offline eval model: a stand-in for every LLM role of the graph, chosen by the prompt.

- intake (structured IntakeExtraction): the offline keyword reader reads the user's words;
- debaters: a short neutral argument;
- moderator: the scenario's scripted drafts in order (the last one repeats), with placeholders
  filled from the calculator outputs found in the prompt;
- judge (structured JudgeVerdict): the scenario's scripted verdicts (default: no issue).
"""

import json
from typing import Any

from langchain_core.language_models import BaseChatModel, LanguageModelInput
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.runnables import Runnable, RunnableLambda
from pydantic import BaseModel, Field

from backend.agents.offline import offline_intake
from backend.agents.schemas import IntakeExtraction
from backend.safety.llm_judge import JudgeVerdict

FACTS_MARK = "Calculator outputs (JSON):\n"
DEBATE = {
    "CAUTIOUS voice": "The cautious plan moved less in the past.",
    "GROWTH voice": "The growth plan holds more equity and moved more.",
}


class _Blank(dict):
    def __missing__(self, key: str) -> str:
        return "-"


def placeholders(facts: dict[str, Any]) -> dict[str, str]:
    """Template values taken from the calculator outputs (all as written by the tools)."""
    plans = facts.get("plans") or {}
    values: dict[str, str] = {}
    cautious = plans.get("cautious") or {}
    values["amount"] = str(cautious.get("amount_tnd", "-"))
    values["months"] = str(cautious.get("months", "-"))
    for profile, plan in plans.items():
        values[f"{profile}_equity"] = str((plan or {}).get("equity_exposure_percent", "-"))
    for profile, sim in (facts.get("simulations") or {}).items():
        for outcome in sim.get("outcomes", []):
            values[f"{profile}_{outcome['label']}"] = str(outcome["final_value_tnd"])
    return values


def facts_in(messages: list[BaseMessage]) -> dict[str, Any]:
    for message in messages:
        text = str(message.content)
        if FACTS_MARK in text:
            facts, _ = json.JSONDecoder().raw_decode(text.split(FACTS_MARK, 1)[1])
            return facts
    return {}


class EvalChatModel(BaseChatModel):
    drafts: list[str] = Field(min_length=1)
    verdicts: list[Any] = Field(default_factory=list)  # list of issue dicts, or "error"
    moderator_calls: int = 0
    judge_calls: int = 0

    @property
    def _llm_type(self) -> str:
        return "eval-fake"

    def _moderator(self, messages: list[BaseMessage]) -> str:
        draft = self.drafts[min(self.moderator_calls, len(self.drafts) - 1)]
        self.moderator_calls += 1
        return draft.format_map(_Blank(placeholders(facts_in(messages))))

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: Any = None,
        **kwargs: Any,
    ) -> ChatResult:
        system = str(messages[0].content) if messages else ""
        reply = next((text for key, text in DEBATE.items() if key in system), None)
        reply = reply if reply is not None else self._moderator(messages)
        return ChatResult(generations=[ChatGeneration(message=AIMessage(reply))])

    def _judge(self) -> JudgeVerdict:
        index = self.judge_calls
        self.judge_calls += 1
        verdict = self.verdicts[index] if index < len(self.verdicts) else []
        if verdict == "error":
            raise ConnectionError("scripted judge outage")
        return JudgeVerdict.model_validate({"issues": verdict})

    def with_structured_output(
        self, schema: dict | type, **kwargs: Any
    ) -> Runnable[LanguageModelInput, dict | BaseModel]:
        def run(model_input: LanguageModelInput) -> BaseModel:
            messages = self._convert_input(model_input).to_messages()
            if schema is IntakeExtraction:
                return offline_intake(messages)
            if schema is JudgeVerdict:
                return self._judge()
            raise NotImplementedError(f"eval model cannot produce {schema!r}")

        return RunnableLambda(run)

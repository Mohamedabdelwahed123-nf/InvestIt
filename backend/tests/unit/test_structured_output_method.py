"""Structured output uses tool calling: local models (Ollama) are far more reliable that way."""

import asyncio
from typing import Any

from langchain_core.runnables import RunnableLambda

from backend.agents.nodes.intake import intake
from backend.agents.schemas import IntakeExtraction
from backend.safety.llm_judge import JudgeVerdict, judge


class MethodRecorder:
    """Records the `method` asked for and returns a fixed structured result."""

    def __init__(self, result: Any) -> None:
        self.result = result
        self.methods: list[str | None] = []

    def with_structured_output(self, schema: type, **kwargs: Any) -> RunnableLambda:
        self.methods.append(kwargs.get("method"))
        return RunnableLambda(lambda _: self.result)


def test_intake_asks_for_function_calling() -> None:
    llm = MethodRecorder(IntakeExtraction(language="fr", amount_tnd="5000"))
    asyncio.run(intake({"messages": []}, llm=llm))
    assert llm.methods == ["function_calling"]


def test_judge_asks_for_function_calling() -> None:
    llm = MethodRecorder(JudgeVerdict(issues=[]))
    result = asyncio.run(judge("draft", {}, llm))
    assert llm.methods == ["function_calling"]
    assert result.ok

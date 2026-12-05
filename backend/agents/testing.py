"""Scripted fake chat model for tests and evals (no API key, fully deterministic).

Each call (plain or structured) consumes the next scripted response, in order. A response can be
a string (plain call), an AIMessage (e.g. with tool_calls), a pydantic object or dict (structured
call), or an exception to raise. `bind_tools` records the tools and returns the same model.
Every prompt is recorded in `calls` so tests can check what the model was shown.
"""

from collections.abc import Sequence
from typing import Any

from langchain_core.language_models import BaseChatModel, LanguageModelInput
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.runnables import Runnable, RunnableLambda
from pydantic import BaseModel, Field, PrivateAttr


class ScriptExhaustedError(AssertionError):
    """The graph called the fake model more often than the test scripted."""


class ScriptedChatModel(BaseChatModel):
    responses: list[Any]
    calls: list[list[BaseMessage]] = Field(default_factory=list)
    bound_tools: list[Any] = Field(default_factory=list)
    _index: int = PrivateAttr(default=0)

    @property
    def _llm_type(self) -> str:
        return "scripted-fake"

    @property
    def remaining(self) -> int:
        return len(self.responses) - self._index

    def _next(self, messages: Sequence[BaseMessage]) -> Any:
        self.calls.append(list(messages))
        if self._index >= len(self.responses):
            raise ScriptExhaustedError(f"no scripted response left for call #{len(self.calls)}")
        response = self.responses[self._index]
        self._index += 1
        if isinstance(response, Exception):
            raise response
        return response

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: Any = None,
        **kwargs: Any,
    ) -> ChatResult:
        reply = self._next(messages)
        message = reply if isinstance(reply, AIMessage) else AIMessage(str(reply))
        return ChatResult(generations=[ChatGeneration(message=message)])

    def bind_tools(self, tools: Sequence[Any], **kwargs: Any) -> "ScriptedChatModel":
        self.bound_tools.extend(tools)
        return self

    def with_structured_output(
        self, schema: dict | type, *, include_raw: bool = False, **kwargs: Any
    ) -> Runnable[LanguageModelInput, dict | BaseModel]:
        def run(model_input: LanguageModelInput) -> dict | BaseModel:
            response = self._next(self._convert_input(model_input).to_messages())
            if isinstance(schema, type) and issubclass(schema, BaseModel):
                return response if isinstance(response, schema) else schema.model_validate(response)
            return response

        return RunnableLambda(run)


class KeyedChatModel(BaseChatModel):
    """Replies chosen by a key found in the system prompt, so parallel calls stay deterministic.

    E.g. {"CAUTIOUS": "...", "GROWTH": "..."} for the two debaters running at the same time.
    """

    responses: dict[str, str]
    calls: list[list[BaseMessage]] = Field(default_factory=list)

    @property
    def _llm_type(self) -> str:
        return "keyed-fake"

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: Any = None,
        **kwargs: Any,
    ) -> ChatResult:
        self.calls.append(list(messages))
        system = str(messages[0].content) if messages else ""
        for key, reply in self.responses.items():
            if key in system:
                return ChatResult(generations=[ChatGeneration(message=AIMessage(reply))])
        raise ScriptExhaustedError(f"no keyed response matches call #{len(self.calls)}")

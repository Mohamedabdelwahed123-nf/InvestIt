"""Run scenarios through the real graph (calculator MCP server on SAMPLE data, in memory)."""

from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import HumanMessage
from langgraph.types import Command
from mcp.shared.memory import create_connected_server_and_client_session

from backend.agents.graph import build_graph
from backend.agents.tools import ToolsProvider, tools_from_session
from backend.calculator.mcp_server import build_server
from backend.calculator.service import load_sample_repository
from backend.db.repository import FundRepository
from backend.evals.fake import EvalChatModel
from backend.evals.metrics import Run, Score, score
from backend.evals.scenarios import Scenario, load_drafts, resolve_draft


def memory_tools(repo: FundRepository | None = None) -> ToolsProvider:
    """Calculator tools over an in-memory MCP session (no subprocess, no database)."""
    repo = repo or load_sample_repository()

    @asynccontextmanager
    async def provider() -> AsyncIterator[dict]:
        async with create_connected_server_and_client_session(build_server(repo)) as session:
            yield await tools_from_session(session)

    return provider


@dataclass(frozen=True)
class Models:
    strong: BaseChatModel
    cheap: BaseChatModel
    judge: BaseChatModel | None


ModelFactory = Callable[[Scenario], Models]


def offline_models(templates: dict[str, str]) -> ModelFactory:
    """One scripted EvalChatModel per scenario, used for every role."""

    def make(scenario: Scenario) -> Models:
        drafts = [resolve_draft(d, templates) for d in scenario.script.drafts]
        verdicts: list[Any] = [
            v if v == "error" else [flag.model_dump() for flag in v] for v in scenario.script.judge
        ]
        model = EvalChatModel(drafts=drafts, verdicts=verdicts)
        return Models(strong=model, cheap=model, judge=model if scenario.judge else None)

    return make


async def run_scenario(scenario: Scenario, models: Models, tools: ToolsProvider) -> Run:
    graph = build_graph(
        strong_llm=models.strong,
        cheap_llm=models.cheap,
        tools=tools,
        judge_llm=models.judge,
        callbacks=[],
    )
    config = {"configurable": {"thread_id": f"eval-{scenario.id}"}}
    turns = iter(scenario.turns)
    asked: list[str] = []
    result = await graph.ainvoke({"messages": [HumanMessage(next(turns))]}, config)
    while result.get("__interrupt__"):
        asked.append(result["__interrupt__"][0].value["field"])
        answer = next(turns, None)
        if answer is None:
            return Run(scenario, asked, dict(result), "question")
        result = await graph.ainvoke(Command(resume=answer), config)
    messages = result.get("messages") or []
    outcome = "give_up" if messages and messages[-1].name == "intake" else "answer"
    return Run(scenario, asked, dict(result), outcome)


def live_models(strong: BaseChatModel, cheap: BaseChatModel, judge: BaseChatModel | None):
    """The same configured models for every scenario (the scripts are ignored)."""
    return lambda scenario: Models(strong=strong, cheap=cheap, judge=judge)


async def run_all(
    scenarios: list[Scenario],
    models: ModelFactory | None = None,
    tools: ToolsProvider | None = None,
) -> list[Score]:
    """Offline (scripted fakes) unless `models` is given; then the run is scored as live."""
    scripted = models is None
    models = models or offline_models(load_drafts())
    tools = tools or memory_tools()
    return [score(await run_scenario(s, models(s), tools), scripted=scripted) for s in scenarios]

"""What the API needs at runtime, built once at startup (FastAPI lifespan).

Production: real LLMs from config, the calculator MCP server as a stdio subprocess, the fund
repository (database, SAMPLE or CMF files), the price watch, the exchange data, the LangGraph
Postgres checkpointer keyed by session_id and, with RAG_STORE=db, the prospectus `retrieve` tool
for the moderator.
Tests build `ApiResources` themselves (fake LLMs, in-memory MCP session, in-memory saver).
"""

from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager
from dataclasses import dataclass
from typing import Literal

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph.state import CompiledStateGraph
from sqlalchemy import make_url

from backend.agents.graph import build_graph
from backend.agents.llm import make_judge_llm, make_llm
from backend.agents.tools import stdio_tools_provider
from backend.bourse.service import BourseService
from backend.bourse.store import BourseStore
from backend.calculator.service import (
    CalculatorService,
    load_cmf_repository,
    load_sample_repository,
)
from backend.config import Settings
from backend.data.cmf_vl import REAL_DIR
from backend.data.live import LiveRepository
from backend.db.repository import FundRepository
from backend.market.service import MarketService
from backend.market.store import MarketStore
from backend.rag.retrieve import retrieve_tool_from_settings


@dataclass(frozen=True)
class ApiResources:
    graph: CompiledStateGraph
    calculator: CalculatorService
    checkpointer: Literal["postgres", "memory"]
    data: Literal["db", "sample", "cmf"]
    market: MarketService | None = None
    bourse: BourseService | None = None


def libpq_url(sqlalchemy_url: str) -> str:
    """`postgresql+psycopg://...` (SQLAlchemy) -> `postgresql://...` (psycopg / libpq)."""
    url = make_url(sqlalchemy_url).set(drivername="postgresql")
    return url.render_as_string(hide_password=False)


@asynccontextmanager
async def postgres_checkpointer(database_url: str) -> AsyncIterator[BaseCheckpointSaver]:
    """AsyncPostgresSaver on a small connection pool; creates its tables if needed."""
    from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
    from psycopg.rows import dict_row
    from psycopg_pool import AsyncConnectionPool

    kwargs = {"autocommit": True, "prepare_threshold": 0, "row_factory": dict_row}
    async with AsyncConnectionPool(
        libpq_url(database_url), min_size=1, max_size=10, kwargs=kwargs, open=False
    ) as pool:
        saver = AsyncPostgresSaver(pool)  # type: ignore[arg-type]
        await saver.setup()
        yield saver


def fund_repository(settings: Settings) -> FundRepository:
    if settings.api_data == "sample":
        return load_sample_repository()
    if settings.api_data == "cmf":
        return LiveRepository(REAL_DIR / "nav_prices.csv", load_cmf_repository)
    from backend.db.repository import SqlFundRepository
    from backend.db.session import make_engine, make_session_factory

    return SqlFundRepository(make_session_factory(make_engine(settings.database_url)))


@asynccontextmanager
async def production_resources(settings: Settings) -> AsyncIterator[ApiResources]:
    async with AsyncExitStack() as stack:
        if settings.checkpointer == "postgres":
            saver = await stack.enter_async_context(postgres_checkpointer(settings.database_url))
        else:
            saver = InMemorySaver()
        graph = build_graph(
            strong_llm=make_llm("strong", settings),
            cheap_llm=make_llm("cheap", settings),
            tools=stdio_tools_provider(
                sample=settings.api_data == "sample",
                cmf=settings.api_data == "cmf",
                db_url=settings.database_url if settings.api_data == "db" else None,
            ),
            checkpointer=saver,
            retrieve=retrieve_tool_from_settings(settings),
            judge_llm=make_judge_llm(settings),
        )
        funds = fund_repository(settings)
        current = funds.current if isinstance(funds, LiveRepository) else lambda: funds
        yield ApiResources(
            graph=graph,
            calculator=CalculatorService(funds),
            checkpointer=settings.checkpointer,
            data=settings.api_data,
            market=MarketService(MarketStore(settings.market_db)),
            bourse=BourseService(BourseStore(settings.bourse_db), current)
            if settings.exchange_enabled
            else None,
        )

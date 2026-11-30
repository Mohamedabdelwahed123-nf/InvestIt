"""Integration fixtures.

Postgres: every DB test is skipped (with a reason) when no test database is reachable. Point
TEST_DATABASE_URL at a throwaway database: tables are migrated and wiped by these tests.
Agents: the real calculator MCP server over an in-memory session (SAMPLE data) and fake LLMs.
"""

from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from mcp.shared.memory import create_connected_server_and_client_session
from sqlalchemy import Engine, text
from sqlalchemy.exc import OperationalError

from backend.agents.testing import KeyedChatModel
from backend.agents.tools import tools_from_session
from backend.calculator.mcp_server import build_server
from backend.config import Settings
from backend.db.repository import InMemoryFundRepository, SqlFundRepository
from backend.db.session import make_engine, make_session_factory

ROOT = Path(__file__).resolve().parents[3]


def alembic_config(url: str) -> Config:
    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    cfg.attributes["configure_logger"] = False
    return cfg


@pytest.fixture(scope="session")
def pg_url() -> str:
    url = Settings().test_database_url
    if not url:
        pytest.skip("TEST_DATABASE_URL is not set: Postgres integration tests skipped")
    engine = make_engine(url)
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except OperationalError as e:
        pytest.skip(f"Postgres not reachable at TEST_DATABASE_URL ({type(e).__name__})")
    finally:
        engine.dispose()
    return url


@pytest.fixture(scope="session")
def pg_engine(pg_url: str) -> Iterator[Engine]:
    command.upgrade(alembic_config(pg_url), "head")
    engine = make_engine(pg_url)
    yield engine
    engine.dispose()


@pytest.fixture
def sql_repo(pg_engine: Engine) -> Iterator[SqlFundRepository]:
    yield SqlFundRepository(make_session_factory(pg_engine))
    with pg_engine.begin() as conn:
        conn.execute(text("TRUNCATE data_flags, nav_prices, funds RESTART IDENTITY CASCADE"))


@pytest.fixture(params=["memory", pytest.param("sql", marks=pytest.mark.db)])
def repo(request: pytest.FixtureRequest):
    """The same contract tests run against the fake and against Postgres."""
    if request.param == "memory":
        return InMemoryFundRepository()
    return request.getfixturevalue("sql_repo")


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


class SpyTools:
    """In-memory calculator tools provider that counts how many sessions were opened."""

    def __init__(self, repo) -> None:
        self.repo = repo
        self.opened = 0

    @asynccontextmanager
    async def __call__(self) -> AsyncIterator[dict]:
        self.opened += 1
        server = build_server(self.repo)
        async with create_connected_server_and_client_session(server) as session:
            yield await tools_from_session(session)


@pytest.fixture
def tools(sample_repo) -> SpyTools:
    return SpyTools(sample_repo)


CAUTIOUS_ARGUMENT = "The cautious plan ended at 1057.332 TND in the bad case."
GROWTH_ARGUMENT = "The growth plan holds 30.0% equity and ended at 1077.447 TND in the good case."


def debaters(cautious: str = CAUTIOUS_ARGUMENT, growth: str = GROWTH_ARGUMENT) -> KeyedChatModel:
    """Cheap-model fake: each debater gets its own reply even though they run in parallel."""
    return KeyedChatModel(responses={"CAUTIOUS voice": cautious, "GROWTH voice": growth})

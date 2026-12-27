"""Small API pieces: SSE encoding, answer payload, rate limiter, URLs, settings."""

import json
from datetime import date
from decimal import Decimal

import pytest

from backend.api.chat import answer_payload, sse
from backend.api.ratelimit import SlidingWindowLimiter
from backend.api.resources import libpq_url
from backend.config import Settings


def test_sse_frames_and_decimals_stay_strings() -> None:
    frame = sse("answer", {"amount": Decimal("1057.332"), "day": date(2026, 1, 2)})
    assert frame.startswith("event: answer\ndata: ")
    assert frame.endswith("\n\n")
    payload = json.loads(frame.split("data: ", 1)[1])
    assert payload == {"amount": "1057.332", "day": "2026-01-02"}


def test_sse_refuses_unknown_types() -> None:
    with pytest.raises(TypeError):
        sse("x", {"obj": object()})


def test_answer_payload_without_plans() -> None:
    payload = answer_payload({"final_answer": "Bye", "language": "fr"})
    assert payload == {
        "answer": "Bye",
        "language": "fr",
        "kind": "plans",
        "plans": None,
        "simulations": None,
        "simulation_error": None,
        "data_sources": [],
        "sources": [],
        "disclaimer": "",
    }


def test_answer_payload_lists_each_cited_page_once() -> None:
    sources = [
        {"document": "a.pdf", "page": 2, "chunk_index": 3, "text": "x", "score": 0.5},
        {"document": "a.pdf", "page": 2, "chunk_index": 4, "text": "y", "score": 0.4},
        {"document": "b.pdf", "page": 1, "chunk_index": 0, "text": "z", "score": 0.3},
    ]
    payload = answer_payload({"final_answer": "Hi", "sources": sources})
    assert payload["sources"] == [
        {"document": "a.pdf", "page": 2},
        {"document": "b.pdf", "page": 1},
    ]


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def test_sliding_window() -> None:
    clock = Clock()
    limiter = SlidingWindowLimiter(2, window=60, clock=clock)
    assert limiter.hit("a") == 0
    clock.now += 10
    assert limiter.hit("a") == 0
    assert limiter.hit("a") == pytest.approx(50)
    assert limiter.hit("b") == 0, "keys are counted separately"
    clock.now += 50
    assert limiter.hit("a") == 0, "the oldest hit left the window"


def test_limiter_prunes_idle_clients() -> None:
    clock = Clock()
    limiter = SlidingWindowLimiter(1, window=60, clock=clock)
    for i in range(10_001):
        limiter.hit(f"ip{i}")
    clock.now += 61
    limiter.hit("new")
    assert list(limiter._hits) == ["new"]


def test_libpq_url_drops_the_driver_and_keeps_the_password() -> None:
    url = libpq_url("postgresql+psycopg://u:p%40ss@db:5432/invesit")
    assert url == "postgresql://u:p%40ss@db:5432/invesit"


def test_api_settings_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CORS_ORIGINS", '["http://a.test", "http://b.test"]')
    monkeypatch.setenv("CHECKPOINTER", "memory")
    monkeypatch.setenv("RATE_LIMIT_PER_MINUTE", "5")
    s = Settings(_env_file=None)  # type: ignore[call-arg]
    assert s.cors_origins == ["http://a.test", "http://b.test"]
    assert (s.checkpointer, s.api_data, s.rate_limit_per_minute) == ("memory", "db", 5)


@pytest.mark.anyio
async def test_production_resources_use_postgres_and_the_database(monkeypatch, tmp_path) -> None:
    from contextlib import asynccontextmanager

    from langgraph.checkpoint.memory import InMemorySaver

    from backend.api import resources
    from backend.db.repository import SqlFundRepository

    opened: list[str] = []

    @asynccontextmanager
    async def fake_saver(url: str):
        opened.append(url)
        yield InMemorySaver()

    monkeypatch.setattr(resources, "postgres_checkpointer", fake_saver)
    url = "postgresql+psycopg://u:p@db:5432/invesit"
    market_db = tmp_path / "market.db"
    settings = Settings(  # type: ignore[call-arg]
        _env_file=None, database_url=url, llm_provider="fake", market_db=market_db
    )
    async with resources.production_resources(settings) as res:
        assert (res.checkpointer, res.data) == ("postgres", "db")
        assert res.market is not None and market_db.is_file()
        assert isinstance(res.calculator._repo, SqlFundRepository)  # no connection opened yet
    assert opened == [url]


def test_checkpointer_tables_are_ignored_by_alembic() -> None:
    from pathlib import Path

    path = Path(__file__).resolve().parents[2] / "db" / "migrations" / "env.py"
    source = path.read_text(encoding="utf-8")
    assert "include_name=include_name" in source
    # env.py runs migrations when imported, so the filter is checked in its source.
    for table in ("checkpoints", "checkpoint_blobs", "checkpoint_writes", "checkpoint_migrations"):
        assert f'"{table}"' in source


def test_stdio_provider_keeps_the_database_url_off_the_command_line(monkeypatch) -> None:
    from backend.agents import tools as tools_module

    seen: dict = {}

    class Client:
        def __init__(self, connections: dict) -> None:
            seen.update(connections)

    monkeypatch.setattr(tools_module, "MultiServerMCPClient", Client)
    url = "postgresql+psycopg://u:secret@db:5432/invesit"
    tools_module.stdio_tools_provider(db_url=url)
    connection = seen[tools_module.SERVER]
    assert not any("secret" in arg for arg in connection["args"])
    assert connection["env"] == {"DATABASE_URL": url}
    tools_module.stdio_tools_provider(sample=True)
    assert "--sample" in seen[tools_module.SERVER]["args"]
    assert "env" not in seen[tools_module.SERVER]
    tools_module.stdio_tools_provider(cmf=True)
    assert "--cmf" in seen[tools_module.SERVER]["args"]


def test_a_new_turn_resets_every_per_answer_field() -> None:
    from backend.api.chat import NEW_TURN_RESET

    assert NEW_TURN_RESET["judge_failed"] is False  # one judge outage must not stick
    assert {"draft", "safety_feedback", "rewrites", "sources", "final_answer"} <= set(
        NEW_TURN_RESET
    )

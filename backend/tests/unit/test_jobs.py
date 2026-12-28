"""The evening refresh of a public site, and fund prices replaced while the API runs."""

import os
import subprocess
from datetime import datetime
from pathlib import Path

import pytest
from pydantic import ValidationError

from backend.bourse.refresh import TUNIS
from backend.config import Settings
from backend.data.live import LiveRepository
from backend.db.repository import InMemoryFundRepository
from backend.jobs import modules, next_run, run_all


def _settings(**values) -> Settings:
    return Settings(_env_file=None, **values)


def test_the_exchange_is_not_collected_when_it_is_not_shown() -> None:
    assert "backend.bourse.refresh" in modules(_settings(api_data="cmf"))
    assert modules(_settings(api_data="cmf", exchange_enabled=False)) == [
        "backend.market.refresh",
        "backend.data.cmf_fetch",
        "backend.data.cmf_vl",
    ]


@pytest.mark.parametrize(
    ("now", "expected"),
    [("2026-12-28T18:59", "2026-12-28T19:00"), ("2026-12-28T19:00", "2026-12-29T19:00")],
)
def test_the_next_run_is_the_next_evening(now: str, expected: str) -> None:
    at = datetime.fromisoformat(now).replace(tzinfo=TUNIS)
    assert next_run(at) == datetime.fromisoformat(expected).replace(tzinfo=TUNIS)


def test_a_failing_job_never_stops_the_others() -> None:
    ran = []

    def run(name: str) -> int:
        ran.append(name)
        if name == "slow":
            raise subprocess.TimeoutExpired(name, 1)
        return 1 if name == "broken" else 0

    assert run_all(["slow", "broken", "good"], run) == ["slow", "broken"]
    assert ran == ["slow", "broken", "good"]


def test_fund_prices_are_read_again_only_when_the_file_changes(tmp_path: Path) -> None:
    file, loads = tmp_path / "nav.csv", []
    file.write_text("a", encoding="utf-8")

    def load() -> InMemoryFundRepository:
        loads.append(1)
        return InMemoryFundRepository()

    live = LiveRepository(file, load)
    first = live.current()
    assert live.list_funds() == []
    assert live.current() is first
    os.utime(file, ns=(1, 1))
    assert live.current() is not first
    file.unlink()  # being replaced: keep the last good prices
    live.current()
    assert len(loads) == 2


def test_a_public_site_refuses_made_up_prices() -> None:
    with pytest.raises(ValidationError, match="SAMPLE"):
        _settings(app_env="prod", api_data="sample")
    assert _settings(app_env="prod", api_data="cmf", checkpointer="memory").app_env == "prod"


@pytest.mark.parametrize(
    "values",
    [
        {"checkpointer": "postgres"},
        {"checkpointer": "memory", "langfuse_public_key": "p", "langfuse_secret_key": "s"},
    ],
)
def test_a_public_site_never_records_conversations(values: dict) -> None:
    with pytest.raises(ValidationError, match="conversations"):
        _settings(app_env="prod", api_data="cmf", **values)

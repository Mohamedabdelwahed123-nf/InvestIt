"""Tests for the calculator MCP server entry point (no server is actually started)."""

import pytest

from backend.calculator import mcp_server
from backend.db.repository import InMemoryFundRepository, SqlFundRepository


def test_sample_repository_is_in_memory() -> None:
    repo = mcp_server._repository(sample=True, db_url=None)
    assert isinstance(repo, InMemoryFundRepository)
    assert len(repo.list_funds()) == 10


def test_db_repository_is_lazy() -> None:
    # Building the SQL repository must not connect: nothing runs until a tool is called.
    repo = mcp_server._repository(sample=False, db_url="postgresql+psycopg://u:p@127.0.0.1:1/x")
    assert isinstance(repo, SqlFundRepository)


@pytest.mark.parametrize("transport", ["stdio", "streamable-http"])
def test_main_runs_the_chosen_transport(monkeypatch: pytest.MonkeyPatch, transport: str) -> None:
    calls: list[str] = []
    monkeypatch.setattr(mcp_server.FastMCP, "run", lambda self, transport: calls.append(transport))
    assert mcp_server.main(["--sample", "--transport", transport]) == 0
    assert calls == [transport]


def test_main_rejects_unknown_transport() -> None:
    with pytest.raises(SystemExit):
        mcp_server.main(["--transport", "carrier-pigeon"])

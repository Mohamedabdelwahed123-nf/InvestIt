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


def test_cmf_repository_reads_the_real_price_files(monkeypatch, tmp_path) -> None:
    from backend.data import cmf_vl

    (tmp_path / "funds.csv").write_text(
        "code,name,manager,category,currency\nCMF-A,FUND A,Manager,bond_sicav,TND\n", "utf-8"
    )
    (tmp_path / "nav_prices.csv").write_text(
        "fund_code,date,nav,source\nCMF-A,2026-12-24,101.500,CMF\n", "utf-8"
    )
    monkeypatch.setattr(cmf_vl, "REAL_DIR", tmp_path)
    repo = mcp_server._repository(sample=False, db_url=None, cmf=True)
    assert [f.code for f in repo.list_funds()] == ["CMF-A"]


def test_sample_and_cmf_cannot_be_mixed() -> None:
    with pytest.raises(SystemExit):
        mcp_server.main(["--sample", "--cmf"])

"""Second-source check: gaps above 1% between overlapping NAVs become data flags."""

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from backend.data import crosscheck
from backend.data.crosscheck import DuplicateNavError, find_gaps, relative_gap
from backend.db.domain import Category, DataFlagRecord, FundRecord, NavRecord
from backend.db.repository import InMemoryFundRepository, UnknownFundError

D1, D2, D3 = date(2026, 12, 1), date(2026, 12, 2), date(2026, 12, 3)


def nav(code: str, day: date, value: str, source: str) -> NavRecord:
    return NavRecord(code, day, Decimal(value), source)


PRIMARY = [
    nav("A", D1, "100.000", "cmf"),
    nav("A", D2, "100.000", "cmf"),
    nav("A", D3, "100.000", "cmf"),  # no secondary value: not compared
    nav("B", D1, "200.000", "cmf"),
]
SECONDARY = [
    nav("A", D1, "101.000", "bvmt"),  # exactly 1%: not flagged
    nav("A", D2, "101.001", "bvmt"),  # 1.001%: flagged
    nav("B", D1, "196.000", "bvmt"),  # 2% below: flagged
    nav("C", D1, "5.000", "bvmt"),  # only in the secondary source
]


def test_relative_gap_is_exact_decimal() -> None:
    assert relative_gap(Decimal("100"), Decimal("101.001")) == Decimal("0.010010")
    assert relative_gap(Decimal("200"), Decimal("196")) == Decimal("0.020000")
    with pytest.raises(ValueError, match="> 0"):
        relative_gap(Decimal("0"), Decimal("1"))


def test_only_overlapping_days_above_the_threshold_are_gaps() -> None:
    gaps = find_gaps(PRIMARY, SECONDARY)
    assert [(g.fund_code, g.date, g.relative_gap) for g in gaps] == [
        ("A", D2, Decimal("0.010010")),
        ("B", D1, Decimal("0.020000")),
    ]
    assert gaps[1].issue == "NAV gap 2.00% between sources: cmf=200.000 vs bvmt=196.000"
    assert gaps[1].flag() == DataFlagRecord("B", D1, gaps[1].issue)


def test_threshold_is_configurable_and_validated() -> None:
    assert len(find_gaps(PRIMARY, SECONDARY, Decimal("0.03"))) == 0
    assert len(find_gaps(PRIMARY, SECONDARY, Decimal("0"))) == 3
    with pytest.raises(ValueError):
        find_gaps(PRIMARY, SECONDARY, 0.01)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        find_gaps(PRIMARY, SECONDARY, Decimal("-1"))


def test_a_source_with_two_navs_for_one_day_is_refused() -> None:
    with pytest.raises(DuplicateNavError, match="secondary: two NAVs for A"):
        find_gaps(PRIMARY, [*SECONDARY, nav("A", D1, "1", "x")])


def test_flags_are_stored_once_per_fund_day_and_issue() -> None:
    repo = InMemoryFundRepository()
    repo.upsert_funds(
        [FundRecord(c, c, "M", Category.BOND_SICAV) for c in ("A", "B")]  # no fund C
    )
    flags = [g.flag() for g in find_gaps(PRIMARY, SECONDARY)]
    assert repo.add_data_flags(flags) == 2
    assert repo.add_data_flags(flags) == 0  # idempotent
    assert [f.fund_code for f in repo.list_data_flags()] == ["A", "B"]
    assert repo.list_data_flags("B") == [flags[1]]
    with pytest.raises(UnknownFundError):
        repo.add_data_flags([DataFlagRecord("C", D1, "x")])


def _csv(path: Path, rows: list[NavRecord]) -> Path:
    lines = ["fund_code,date,nav,source"] + [
        f"{r.fund_code},{r.date.isoformat()},{r.nav},{r.source}" for r in rows
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def test_cli_dry_run_prints_gaps(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    a = _csv(tmp_path / "a.csv", PRIMARY)
    b = _csv(tmp_path / "b.csv", SECONDARY)
    assert crosscheck.main([str(a), str(b), "--dry-run"]) == 0
    out = capsys.readouterr().out
    assert "B 2026-12-01: NAV gap 2.00%" in out
    assert "2 gap(s) above 0.01; 0 new flag(s) written." in out


def test_cli_writes_flags_to_the_store(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo = InMemoryFundRepository()
    repo.upsert_funds([FundRecord(c, c, "M", Category.BOND_SICAV) for c in ("A", "B", "C")])
    monkeypatch.setattr(crosscheck, "_store", lambda url: repo)
    a = _csv(tmp_path / "a.csv", PRIMARY)
    b = _csv(tmp_path / "b.csv", SECONDARY)
    assert crosscheck.main([str(a), str(b)]) == 0
    assert len(repo.list_data_flags()) == 2


def test_cli_reports_bad_input(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    a = _csv(tmp_path / "a.csv", PRIMARY)
    bad = tmp_path / "bad.csv"
    bad.write_text("fund_code,date,nav,source\nA,2026-13-01,1,x\n", encoding="utf-8")
    assert crosscheck.main([str(a), str(bad), "--dry-run"]) == 1
    assert "Error:" in capsys.readouterr().err

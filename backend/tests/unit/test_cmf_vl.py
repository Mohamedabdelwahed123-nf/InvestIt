"""CMF daily workbooks -> the loader's CSVs (capitalisation funds with daily NAVs only)."""

from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import openpyxl
import pytest

from backend.data.cmf_vl import (
    REAL_SOURCE,
    VlRow,
    build_dataset,
    category_for,
    parse_rows,
    parse_workbook,
    read_cache,
    write_csvs,
)
from backend.data.load_csv import load
from backend.db.domain import Category
from backend.db.repository import InMemoryFundRepository

OPEN = datetime(2010, 1, 1)
HEADER = ["Dénomination", "Gestionnaire", "Date d'ouverture", "VL au 31/12", "VL antérieure"]


def sheet_rows(nav: dict[str, float | None]) -> list[list[object]]:
    return [
        ["", *HEADER, "Dernière VL"],
        [],
        ["OPCVM DE CAPITALISATION"],
        ["SICAV OBLIGATAIRES"],
        [1, "TUNISIE SICAV", "TVAM", OPEN, 131.359, 139.01, nav.get("bond")],
        ["FCP OBLIGATAIRES - VL HEBDOMADAIRE"],
        [2, "FCP WEEKLY", "X", OPEN, 10.0, 10.1, 10.2],
        ["SICAV MIXTES"],
        [3, "SICAV MIXTE UN", "Y", OPEN, 50.0, 51.0, nav.get("mixed")],
        ["FCP MONETAIRE - VL QUOTIDIENNE"],
        [4, "FCP CASH", "Z", OPEN, 10.0, 10.0, 10.001],
        ["SICAV ACTIONS"],
        [5, "SICAV ACTIONS UN", "W", OPEN, 80.0, 81.0, nav.get("equity")],
        ["OPCVM DE DISTRIBUTION"],
        ["SICAV OBLIGATAIRES"],
        [6, "SICAV DISTRIB", "V", OPEN, OPEN, 5.1, 100.0, 101.0, 101.1],
        ["* La Valeur Liquidative de FCP X a été divisée par quatre"],
    ]


def test_category_for_daily_sections_only() -> None:
    assert category_for("SICAV OBLIGATAIRES") is Category.BOND_SICAV
    assert category_for("FCP OBLIGATAIRES - VL QUOTIDIENNE") is Category.BOND_SICAV
    assert category_for("FCP OBLIGATAIRE - VL HEBDOMADAIRE") is None
    assert category_for("SICAV MIXTES - VL QUOTIDIENNE") is Category.MIXED_SICAV
    assert category_for("FCP MIXTES - VL QUOTIDIENNE") is Category.MIXED_SICAV
    assert category_for("SICAV ACTIONS") is Category.EQUITY_SICAV
    assert category_for("FCP ACTIONS - VL QUOTIDIENNE") is Category.EQUITY_FCP
    assert category_for("FCP MONETAIRE - VL QUOTIDIENNE") is None


def test_parse_rows_keeps_daily_capitalisation_funds_with_the_last_nav() -> None:
    rows = parse_rows(sheet_rows({"bond": 139.03, "mixed": 51.2, "equity": None}))
    assert rows == [
        VlRow("TUNISIE SICAV", "TVAM", Category.BOND_SICAV, Decimal("139.030")),
        VlRow("SICAV MIXTE UN", "Y", Category.MIXED_SICAV, Decimal("51.200")),
        VlRow("SICAV ACTIONS UN", "W", Category.EQUITY_SICAV, Decimal("81.000")),
    ]


def test_parse_rows_ignores_columns_after_the_last_nav() -> None:
    """Some CMF sheets add the day's change or the net assets on the right."""
    rows = sheet_rows({"bond": 139.03, "mixed": 51.2, "equity": 81.5})
    wide = [[*row, *[""] * (7 - len(row)), None, 627892862, "#REF!"] for row in rows]
    assert [r.nav for r in parse_rows(wide)] == [
        Decimal("139.030"),
        Decimal("51.200"),
        Decimal("81.500"),
    ]


def test_parse_rows_never_takes_the_year_end_nav() -> None:
    rows = sheet_rows({"bond": 139.03})
    rows[4] = [1, "CLOSED SICAV", "TVAM", OPEN, 131.359, "En liquidation", "En liquidation"]
    assert "CLOSED SICAV" not in [r.name for r in parse_rows(rows)]


def test_a_sheet_without_the_nav_column_is_refused() -> None:
    with pytest.raises(ValueError, match="Dernière VL"):
        parse_rows(sheet_rows({"bond": 139.03})[1:])


def test_one_fund_spelled_differently_keeps_one_history() -> None:
    names = ("LA GENERALE  OBLIG-SICAV", "GÉNÉRALE OBLIG SICAV")
    by_day = {
        date(2026, 1, 1 + i): [VlRow(n, "CGI", Category.BOND_SICAV, Decimal(100 + i))]
        for i, n in enumerate(names)
    }
    data = build_dataset(by_day)
    assert [f["name"] for f in data.funds] == ["GÉNÉRALE OBLIG SICAV"], "the latest spelling"
    assert len(data.navs) == 2


def write_workbook(path: Path, rows: list[list[object]]) -> None:
    wb = openpyxl.Workbook()
    for values in rows:
        wb.active.append(values)
    wb.save(path)


def test_parse_workbook_and_read_cache(tmp_path: Path) -> None:
    write_workbook(tmp_path / "vl_2026-12-16.xlsx", sheet_rows({"bond": 139.03, "mixed": 51.0}))
    (tmp_path / "vl_2026-12-15.xls").write_bytes(b"old format")
    (tmp_path / "notes.txt").write_text("ignored")
    assert parse_workbook(tmp_path / "vl_2026-12-16.xlsx")[0].nav == Decimal("139.030")
    by_day, skipped = read_cache(tmp_path)
    assert list(by_day) == [date(2026, 12, 16)]
    assert skipped == ["vl_2026-12-15.xls"]


def days(n: int) -> list[date]:
    return [date(2026, 1, 1 + i) for i in range(n)]


def row(name: str, nav: str, category: Category = Category.BOND_SICAV) -> VlRow:
    return VlRow(name, "M", category, Decimal(nav))


def test_build_dataset_filters_gaps_and_jumps() -> None:
    by_day = {}
    for i, day in enumerate(days(28)):
        rows = [row("STEADY FUND", f"{100 + i}.000")]
        if i % 2 == 0:
            rows.append(row("GAPPY FUND", "50.000"))
        rows.append(row("SPLIT FUND", "400.000" if i < 14 else "100.000"))
        by_day[day] = rows
    data = build_dataset(by_day)
    assert [f["name"] for f in data.funds] == ["STEADY FUND"]
    assert data.funds[0]["code"] == "CMF-STEADY-FUND"
    assert len(data.navs) == 28
    assert data.navs[0] == {
        "fund_code": "CMF-STEADY-FUND",
        "date": "2026-01-01",
        "nav": "100.000",
        "source": REAL_SOURCE,
    }
    reasons = dict(data.excluded)
    assert "days" in reasons["GAPPY FUND"]
    assert "one day" in reasons["SPLIT FUND"]


def test_codes_stay_unique_and_short() -> None:
    long_name = "FCP " + "TRES LONG NOM " * 5
    by_day = {d: [row(long_name + "A", "10"), row(long_name + "B", "10")] for d in days(3)}
    codes = [f["code"] for f in build_dataset(by_day).funds]
    assert len(set(codes)) == 2
    assert all(len(c) <= 32 for c in codes)


def test_written_csvs_load_with_the_validated_loader(tmp_path: Path) -> None:
    by_day = {
        d: [row("FUND A", "10.5"), row("FUND B", "20", Category.MIXED_SICAV)] for d in days(5)
    }
    write_csvs(build_dataset(by_day), tmp_path)
    repo = InMemoryFundRepository()
    load(repo, tmp_path / "funds.csv", tmp_path / "nav_prices.csv")
    funds = repo.list_funds()
    assert {f.code for f in funds} == {"CMF-FUND-A", "CMF-FUND-B"}
    history = repo.get_nav_history(funds[0].id, date(2026, 1, 1), date(2026, 1, 31))
    assert len(history) == 5
    assert {p.source for p in history} == {REAL_SOURCE}

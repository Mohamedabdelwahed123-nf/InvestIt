"""CMF bulletin parser against the documented expected format (fixtures, no real bulletin yet)."""

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from backend.data import cmf_parser
from backend.data.cmf_parser import (
    CmfFormatError,
    ParsedNav,
    bulletin_date,
    load_aliases,
    normalize_name,
    parse_bulletin,
    parse_fr_decimal,
    parse_pages,
    resolve,
)
from backend.db.domain import NavRecord
from backend.tests.fixtures.pdf import make_pdf

PAGE_1 = [
    "CONSEIL DU MARCHE FINANCIER - Bulletin officiel",
    "Valeurs liquidatives au 05/12/2026",
    "N  Denomination                 Gestionnaire        Date         VL",
    "1  SICAV EXEMPLE OBLIGATAIRE    Gestion A           05/12/2026   104,123",
    "2  FCP Exemple Actions          Gestion B           1 234,567    1 236,001",
    "Page 1 / 2",
]
PAGE_2 = [
    "3  SICAV EXEMPLE MIXTE          Gestion C           04/12/2026   12,5",
    "4  FONDS INCONNU                Gestion D           05/12/2026   99,000001",
]


@pytest.fixture
def aliases(tmp_path: Path) -> Path:
    path = tmp_path / "fund_aliases.csv"
    path.write_text(
        "name,code\n"
        "SICAV Exemple Obligataire,BOND1\n"
        "fcp exemple actions,EQF1\n"
        "SICAV EXEMPLE MIXTE,MIX1\n",
        encoding="utf-8",
    )
    return path


@pytest.mark.parametrize(
    ("text", "value"),
    [
        ("104,123", Decimal("104.123")),
        ("1 234,567", Decimal("1234.567")),
        ("1.234,567", Decimal("1234.567")),
        ("1\u00a0234\u202f567,5", Decimal("1234567.5")),
        ("12,5", Decimal("12.5")),
    ],
)
def test_french_numbers_become_exact_decimals(text: str, value: Decimal) -> None:
    parsed = parse_fr_decimal(text)
    assert parsed == value
    assert isinstance(parsed, Decimal)


@pytest.mark.parametrize("text", ["0,000", "abc", "1,2,3"])
def test_bad_or_non_positive_navs_are_refused(text: str) -> None:
    with pytest.raises(CmfFormatError):
        parse_fr_decimal(text)


def test_bulletin_date_from_the_header() -> None:
    assert bulletin_date("Bulletin\nValeurs liquidatives au 05/12/2026\n") == date(2026, 12, 5)
    assert bulletin_date("Situation du 01/02/2026") == date(2026, 2, 1)
    assert bulletin_date("no date here") is None
    with pytest.raises(CmfFormatError, match="dd/mm/yyyy"):
        bulletin_date("VL au 31/02/2026")


def test_rows_use_their_own_date_or_the_bulletin_date_and_the_last_nav() -> None:
    rows = parse_pages(["\n".join(PAGE_1), "\n".join(PAGE_2)])
    assert rows == [
        ParsedNav("SICAV EXEMPLE OBLIGATAIRE", date(2026, 12, 5), Decimal("104.123"), 1),
        ParsedNav("FCP Exemple Actions", date(2026, 12, 5), Decimal("1236.001"), 1),
        ParsedNav("SICAV EXEMPLE MIXTE", date(2026, 12, 4), Decimal("12.5"), 2),
        ParsedNav("FONDS INCONNU", date(2026, 12, 5), Decimal("99.000001"), 2),
    ]


def test_row_without_any_date_is_an_error() -> None:
    with pytest.raises(CmfFormatError, match="no bulletin date"):
        parse_pages(["1  SICAV X   Gestion   104,123"])


def test_names_are_matched_without_case_accents_or_extra_spaces(aliases: Path) -> None:
    assert normalize_name("  Sicav  Épargne\u00a0Obligataire ") == "SICAV EPARGNE OBLIGATAIRE"
    table = load_aliases(aliases)
    rows = parse_pages(["\n".join(PAGE_1), "\n".join(PAGE_2)])
    report = resolve(rows, table, "cmf:test")
    assert report.navs == (
        NavRecord("BOND1", date(2026, 12, 5), Decimal("104.123"), "cmf:test"),
        NavRecord("EQF1", date(2026, 12, 5), Decimal("1236.001"), "cmf:test"),
        NavRecord("MIX1", date(2026, 12, 4), Decimal("12.5"), "cmf:test"),
    )
    assert report.unknown_names == ("FONDS INCONNU",)


def test_alias_file_needs_name_and_code(tmp_path: Path) -> None:
    bad = tmp_path / "bad.csv"
    bad.write_text("fund,code\nX,Y\n", encoding="utf-8")
    with pytest.raises(CmfFormatError, match="'name' and 'code'"):
        load_aliases(bad)


def test_parse_a_real_pdf_file(tmp_path: Path, aliases: Path) -> None:
    pdf = make_pdf(tmp_path / "bulletin_2026-12-05.pdf", [PAGE_1, PAGE_2])
    report = parse_bulletin(pdf, load_aliases(aliases))
    assert [n.fund_code for n in report.navs] == ["BOND1", "EQF1", "MIX1"]
    assert {n.source for n in report.navs} == {"cmf:bulletin_2026-12-05"}
    assert report.unknown_names == ("FONDS INCONNU",)


def test_source_label_fits_the_column() -> None:
    assert len(cmf_parser.source_label(Path("x" * 100 + ".pdf"))) == cmf_parser.SOURCE_MAX


def test_cli_dry_run_reports_rows_and_unknown_names(
    tmp_path: Path, aliases: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    pdf = make_pdf(tmp_path / "b.pdf", [PAGE_1, PAGE_2])
    assert cmf_parser.main([str(pdf), "--aliases", str(aliases), "--dry-run"]) == 0
    out = capsys.readouterr()
    assert "3 NAV row(s) from 1 bulletin(s) (dry run)." in out.out
    assert "unknown fund name" in out.err and "FONDS INCONNU" in out.err


def test_cli_writes_through_the_repository(
    tmp_path: Path, aliases: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    written: list[NavRecord] = []
    monkeypatch.setattr(cmf_parser, "_write", lambda navs, url: written.extend(navs))
    pdf = make_pdf(tmp_path / "b.pdf", [PAGE_1])
    assert cmf_parser.main([str(pdf), "--aliases", str(aliases)]) == 0
    assert [n.fund_code for n in written] == ["BOND1", "EQF1"]


def test_cli_without_pdf_or_with_a_bad_alias_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(cmf_parser, "RAW_DIR", tmp_path)
    assert cmf_parser.main([]) == 1
    assert "No bulletin PDF" in capsys.readouterr().err
    pdf = make_pdf(tmp_path / "b.pdf", [PAGE_1])
    assert cmf_parser.main([str(pdf), "--aliases", str(tmp_path / "missing.csv")]) == 1
    assert "Error:" in capsys.readouterr().err


def _nav(code: str, nav: str, source: str = "cmf:a") -> NavRecord:
    return NavRecord(fund_code=code, date=date(2026, 12, 4), nav=Decimal(nav), source=source)


def test_unique_navs_drops_repeats_and_reports_conflicts() -> None:
    navs, conflicts = cmf_parser.unique_navs(
        [_nav("BOND1", "10.5"), _nav("BOND1", "10.50", "cmf:b"), _nav("EQF1", "3")]
    )
    assert [n.fund_code for n in navs] == ["BOND1", "EQF1"] and conflicts == []
    _, conflicts = cmf_parser.unique_navs([_nav("BOND1", "10.5"), _nav("BOND1", "11", "cmf:b")])
    assert conflicts == ["BOND1 2026-12-04: 10.5 (cmf:a) vs 11 (cmf:b)"]


def test_cli_refuses_conflicting_bulletins(
    tmp_path: Path, aliases: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    first = make_pdf(tmp_path / "a.pdf", [PAGE_1])
    again = make_pdf(tmp_path / "b.pdf", [PAGE_1])
    assert cmf_parser.main([str(first), str(again), "--aliases", str(aliases), "--dry-run"]) == 0
    assert "2 NAV row(s)" in capsys.readouterr().out  # same values twice: deduplicated
    page = [line.replace("104,123", "105,123") for line in PAGE_1]
    changed = make_pdf(tmp_path / "c.pdf", [page])
    code = cmf_parser.main([str(first), str(changed), "--aliases", str(aliases), "--dry-run"])
    assert code == 1
    assert "conflicting NAVs, nothing written: BOND1 2026-12-05" in capsys.readouterr().err


@pytest.mark.parametrize(
    "error",
    [
        cmf_parser.UnknownFundError("no fund ZZZ"),
        cmf_parser.SQLAlchemyError("connection refused, password=secret"),
    ],
)
def test_cli_write_errors_are_short_messages(
    tmp_path: Path,
    aliases: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    error: Exception,
) -> None:
    def fail(navs, url) -> None:
        raise error

    monkeypatch.setattr(cmf_parser, "_write", fail)
    pdf = make_pdf(tmp_path / "b.pdf", [PAGE_1])
    assert cmf_parser.main([str(pdf), "--aliases", str(aliases)]) == 1
    err = capsys.readouterr().err
    assert err.startswith("Load failed:") and "secret" not in err


def test_cli_reports_an_unreadable_pdf(
    tmp_path: Path, aliases: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    bad = tmp_path / "bad.pdf"
    bad.write_bytes(b"%PDF-1.4 not really a pdf")
    assert cmf_parser.main([str(bad), "--aliases", str(aliases), "--dry-run"]) == 1
    assert "Error:" in capsys.readouterr().err

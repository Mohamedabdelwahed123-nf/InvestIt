"""Parser for CMF fund bulletins (PDF) -> NAV rows (`NavRecord`), loaded with idempotent upserts.

No real CMF bulletin is in the repository yet, so this parser follows a DOCUMENTED EXPECTED
FORMAT (see `docs/CMF_FORMAT.md`), the text pypdf extracts from the bulletin's OPCVM table:

    Valeurs liquidatives au 05/12/2026                <- bulletin date (optional)
    12 SICAV EXEMPLE OBLIGATAIRE  Gestionnaire  05/12/2026  104,123   <- one fund per line
    13 FCP EXEMPLE ACTIONS        Gestionnaire  1 234,567 1 236,001   <- no date: bulletin date

Rules: an optional row number, the fund name, optional columns (separated from the name by 2+
spaces, e.g. the manager), an optional dd/mm/yyyy date, then one or more NAVs written the French
way ("1 234,567"); the LAST number is the day's NAV.
Names are matched to our fund codes through an alias CSV (`name,code`), compared without accents,
case or extra spaces. Lines whose name is not in the alias file are reported, never guessed.

TODO(owner): put a real bulletin in backend/data/raw/, run with --dry-run, and adjust
`_ROW` / `_HEADER_DATE` to its exact layout (columns, "VL veille / VL du jour", page headers).

Usage: uv run python -m backend.data.cmf_parser [PDF ...] [--aliases CSV] [--dry-run]
"""

import argparse
import csv
import re
import sys
import unicodedata
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

from pypdf.errors import PyPdfError
from sqlalchemy.exc import SQLAlchemyError

from backend.db.domain import NavRecord
from backend.db.repository import UnknownFundError

RAW_DIR = Path(__file__).parent / "raw"
DEFAULT_ALIASES = RAW_DIR / "fund_aliases.csv"
SOURCE_MAX = 64

_DATE = r"\d{2}/\d{2}/\d{4}"
_FR_NUMBER = r"\d{1,3}(?:[ \u00a0\u202f.]\d{3})+,\d{1,6}|\d+,\d{1,6}"
_HEADER_DATE = re.compile(
    rf"(?:valeurs? liquidatives?|situation|vl)\s+(?:du|au|le)\s+({_DATE})", re.IGNORECASE
)
_ROW = re.compile(
    rf"^\s*(?:\d{{1,4}}\s+)?(?P<name>[^\d\s].*?)\s+"
    rf"(?:(?P<date>{_DATE})\s+)?"
    rf"(?P<navs>(?:(?:{_FR_NUMBER})\s+)*(?:{_FR_NUMBER}))\s*$"
)
_NAV_TOKEN = re.compile(_FR_NUMBER)
_COLUMN_GAP = re.compile(r"\s{2,}")  # layout mode separates table columns by 2+ spaces
_SPACES = re.compile(r"[ \u00a0\u202f]+")


class CmfFormatError(ValueError):
    """The bulletin cannot be read with the expected format (e.g. no date anywhere)."""


@dataclass(frozen=True, slots=True)
class ParsedNav:
    """One table row as read from the bulletin (fund still identified by its printed name)."""

    name: str
    date: date
    nav: Decimal
    page: int


@dataclass(frozen=True)
class BulletinReport:
    navs: tuple[NavRecord, ...]
    unknown_names: tuple[str, ...]  # rows whose fund name is not in the alias file


def normalize_name(name: str) -> str:
    """Upper case, no accents, single spaces: the key used to match names to fund codes."""
    plain = unicodedata.normalize("NFKD", name)
    plain = "".join(c for c in plain if not unicodedata.combining(c))
    return _SPACES.sub(" ", plain).strip().upper()


def parse_fr_decimal(text: str) -> Decimal:
    """'1 234,567' / '1.234,567' / '104,123' -> Decimal (never float). Must be > 0."""
    raw = _SPACES.sub("", text).replace(".", "").replace(",", ".")
    try:
        value = Decimal(raw)
    except InvalidOperation:
        raise CmfFormatError(f"unreadable NAV {text!r}") from None
    if not value.is_finite() or value <= 0:
        raise CmfFormatError(f"NAV must be a positive number, got {text!r}")
    return value


def parse_fr_date(text: str) -> date:
    try:
        return datetime.strptime(text, "%d/%m/%Y").date()
    except ValueError:
        raise CmfFormatError(f"unreadable date {text!r} (expected dd/mm/yyyy)") from None


def bulletin_date(text: str) -> date | None:
    """The date printed in the bulletin header ("Valeurs liquidatives au dd/mm/yyyy")."""
    match = _HEADER_DATE.search(text)
    return parse_fr_date(match.group(1)) if match else None


def _row(line: str, page: int, default: date | None) -> ParsedNav | None:
    match = _ROW.match(line)
    if not match:
        return None
    row_date = parse_fr_date(match["date"]) if match["date"] else default
    if row_date is None:
        raise CmfFormatError(f"page {page}: row without a date and no bulletin date: {line!r}")
    nav = parse_fr_decimal(_NAV_TOKEN.findall(match["navs"])[-1])
    name = _COLUMN_GAP.split(match["name"].strip())[0]  # first column only (manager dropped)
    return ParsedNav(name=name, date=row_date, nav=nav, page=page)


def parse_pages(pages: Sequence[str]) -> list[ParsedNav]:
    """Every NAV row of the bulletin text, page by page (pages are 1-based)."""
    default = next((d for d in map(bulletin_date, pages) if d), None)
    rows: list[ParsedNav] = []
    for page_no, text in enumerate(pages, start=1):
        for line in text.splitlines():
            if _HEADER_DATE.search(line):
                continue
            row = _row(line, page_no, default)
            if row is not None:
                rows.append(row)
    return rows


def load_aliases(path: Path) -> dict[str, str]:
    """`name,code` CSV -> {normalized name: fund code}."""
    with path.open(encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames is None or not {"name", "code"} <= set(reader.fieldnames):
            raise CmfFormatError(f"{path.name}: header must contain 'name' and 'code'")
        return {normalize_name(r["name"]): r["code"].strip() for r in reader if r["name"]}


def resolve(rows: Iterable[ParsedNav], aliases: Mapping[str, str], source: str) -> BulletinReport:
    """Map printed names to fund codes. Unknown names are reported, not loaded."""
    navs: list[NavRecord] = []
    unknown: list[str] = []
    for row in rows:
        code = aliases.get(normalize_name(row.name))
        if code is None:
            unknown.append(row.name)
        else:
            navs.append(NavRecord(fund_code=code, date=row.date, nav=row.nav, source=source))
    return BulletinReport(navs=tuple(navs), unknown_names=tuple(dict.fromkeys(unknown)))


def read_pdf_text(path: Path) -> list[str]:
    """Text of each page (pypdf, layout mode keeps one table row per line)."""
    from pypdf import PdfReader

    reader = PdfReader(path)
    return [page.extract_text(extraction_mode="layout") or "" for page in reader.pages]


def source_label(path: Path) -> str:
    return f"cmf:{path.stem}"[:SOURCE_MAX]


def parse_bulletin(path: Path, aliases: Mapping[str, str]) -> BulletinReport:
    return resolve(parse_pages(read_pdf_text(path)), aliases, source_label(path))


def _args(argv: Sequence[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Load NAVs from CMF bulletin PDFs.")
    p.add_argument("pdfs", nargs="*", type=Path, help=f"PDF files (default: all in {RAW_DIR})")
    p.add_argument("--aliases", type=Path, default=DEFAULT_ALIASES, help="name,code CSV")
    p.add_argument("--db-url", default=None, help="SQLAlchemy URL (default: DATABASE_URL)")
    p.add_argument("--dry-run", action="store_true", help="parse and report, write nothing")
    return p.parse_args(argv)


def unique_navs(navs: Iterable[NavRecord]) -> tuple[list[NavRecord], list[str]]:
    """One row per (fund, day): exact repeats are dropped; different values are conflicts."""
    kept: dict[tuple[str, date], NavRecord] = {}
    conflicts: list[str] = []
    for nav in navs:
        key = (nav.fund_code, nav.date)
        first = kept.setdefault(key, nav)
        if first.nav != nav.nav:
            conflicts.append(
                f"{nav.fund_code} {nav.date}: {first.nav} ({first.source}) vs {nav.nav} "
                f"({nav.source})"
            )
    return list(kept.values()), conflicts


def _write(navs: Sequence[NavRecord], db_url: str | None) -> None:
    from backend.db.repository import SqlFundRepository
    from backend.db.session import make_engine, make_session_factory

    engine = make_engine(db_url)
    try:
        SqlFundRepository(make_session_factory(engine)).upsert_nav_prices(navs)
    finally:
        engine.dispose()


def _written(navs: Sequence[NavRecord], db_url: str | None) -> bool:
    try:
        _write(navs, db_url)
    except UnknownFundError as e:
        print(f"Load failed: {e}", file=sys.stderr)
        return False
    except SQLAlchemyError as e:
        print(
            f"Load failed: database error ({type(e).__name__}); check DATABASE_URL and run "
            "`uv run alembic upgrade head`.",
            file=sys.stderr,
        )
        return False
    return True


def main(argv: Sequence[str] | None = None) -> int:
    args = _args(argv)
    pdfs = args.pdfs or sorted(RAW_DIR.glob("*.pdf"))
    if not pdfs:
        print(f"No bulletin PDF found in {RAW_DIR}.", file=sys.stderr)
        return 1
    try:
        aliases = load_aliases(args.aliases)
        reports = [parse_bulletin(pdf, aliases) for pdf in pdfs]
    except (OSError, CmfFormatError, PyPdfError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    navs, conflicts = unique_navs(n for r in reports for n in r.navs)
    for name in sorted({n for r in reports for n in r.unknown_names}):
        print(f"unknown fund name (add it to {args.aliases.name}): {name}", file=sys.stderr)
    for conflict in conflicts:
        print(f"conflicting NAVs, nothing written: {conflict}", file=sys.stderr)
    if conflicts:
        return 1
    if not args.dry_run and not _written(navs, args.db_url):
        return 1
    print(f"{len(navs)} NAV row(s) from {len(pdfs)} bulletin(s){' (dry run)' * args.dry_run}.")
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())

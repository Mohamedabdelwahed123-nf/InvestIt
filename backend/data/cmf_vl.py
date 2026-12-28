"""Turn the cached CMF daily workbooks into the loader's CSVs: real Tunisian fund NAVs.

Each workbook (downloaded by `backend.data.cmf_fetch`) lists every OPCVM with its last NAV,
grouped in sections. Only what the calculator can use honestly is kept:
- capitalisation funds (distribution funds drop on each dividend, which would look like a loss);
- funds valued every business day (weekly FCPs would break the daily windows);
- funds present on at least 97% of the days, with no day-to-day move above 20% (a NAV split,
  like the one the CMF notes for some FCPs, is not a real loss).
Categories: bond = SICAV obligataires + daily FCP obligataires, mixed = SICAV/daily FCP mixtes,
equity = SICAV actions (daily FCP actions go to equity_fcp, which plans do not use).
Run: `uv run python -m backend.data.cmf_vl` -> backend/data/real/{funds,nav_prices}.csv.
"""

import argparse
import csv
import itertools
import logging
import re
import sys
import unicodedata
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

import openpyxl

from backend.data.cmf_fetch import RAW_DIR
from backend.data.load_csv import FUND_COLUMNS, NAV_COLUMNS
from backend.db.domain import Category

logger = logging.getLogger(__name__)

REAL_DIR = Path(__file__).resolve().parent / "real"
REAL_SOURCE = "CMF"
MIN_COVERAGE = Decimal("0.97")
MAX_DAILY_MOVE = Decimal("0.20")
MILLIME = Decimal("0.001")
CODE_PREFIX = "CMF-"
CODE_MAX = 32
NAV_HEADER = "DERNIERE VL"
_FILE = re.compile(r"^vl_(\d{4}-\d{2}-\d{2})\.(xlsx?)$")


@dataclass(frozen=True)
class VlRow:
    name: str
    manager: str
    category: Category
    nav: Decimal


@dataclass(frozen=True)
class Dataset:
    funds: list[dict[str, str]] = field(default_factory=list)
    navs: list[dict[str, str]] = field(default_factory=list)
    excluded: list[tuple[str, str]] = field(default_factory=list)


def _plain(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.upper())
    return " ".join("".join(c for c in text if not unicodedata.combining(c)).split())


def category_for(header: str) -> Category | None:
    """The calculator category of a section header, None when the section is left out."""
    words = _plain(header).replace("-", " ").split()
    if len(words) < 2 or words[0] not in ("SICAV", "FCP"):
        return None
    kind, asset = words[0], words[1]
    if kind == "FCP" and "QUOTIDIENNE" not in words:  # SICAVs are always valued daily
        return None
    if asset.startswith("OBLIGATAIRE"):
        return Category.BOND_SICAV
    if asset.startswith("MIXTE"):
        return Category.MIXED_SICAV
    if asset.startswith("ACTION"):
        return Category.EQUITY_FCP if kind == "FCP" else Category.EQUITY_SICAV
    return None


def _is_number(value: object) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool)


def _nav(value: object) -> Decimal | None:
    if not _is_number(value) or isinstance(value, datetime):
        return None
    try:
        nav = Decimal(str(value))
    except InvalidOperation:
        return None
    return nav.quantize(MILLIME) if nav.is_finite() and nav > 0 else None


def _nav_column(row: Sequence[object]) -> int | None:
    titles = (_plain(v) if isinstance(v, str) else "" for v in row)
    return next((i for i, title in enumerate(titles) if title == NAV_HEADER), None)


def parse_rows(rows: Iterable[Sequence[object]]) -> list[VlRow]:
    """Daily capitalisation funds of one sheet, with their last NAV.

    The NAV is read under "Dernière VL", or just before it ("VL antérieure") when it is empty.
    Some sheets have more columns on the right (net assets, day's change): they are ignored.
    """
    rows = iter(rows)
    column = next((c for row in rows if (c := _nav_column(row)) is not None), None)
    if column is None:
        raise ValueError("no 'Dernière VL' column")
    capitalisation, category, out = False, None, []
    for raw in rows:
        values = [v for v in raw[: column + 1] if v is not None and v != ""]
        if not values:
            continue
        if len(values) == 1 and isinstance(values[0], str):
            title = _plain(values[0])
            if title.startswith("OPCVM DE"):
                capitalisation, category = title == "OPCVM DE CAPITALISATION", None
            elif not title.startswith("*"):
                category = category_for(values[0])
            continue
        if not (capitalisation and category and _is_number(values[0]) and len(values) >= 4):
            continue
        last_two = reversed(raw[column - 1 : column + 1])
        nav = next((n for v in last_two if (n := _nav(v)) is not None), None)
        if nav is not None:
            out.append(VlRow(str(values[1]).strip(), str(values[2]).strip(), category, nav))
    return out


def parse_workbook(path: Path) -> list[VlRow]:
    workbook = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        return parse_rows(workbook.worksheets[0].iter_rows(values_only=True))
    finally:
        workbook.close()


def read_cache(raw_dir: Path) -> tuple[dict[date, list[VlRow]], list[str]]:
    """Every cached `.xlsx` by day; old `.xls` files (not readable here) are listed as skipped."""
    by_day: dict[date, list[VlRow]] = {}
    skipped: list[str] = []
    for path in sorted(raw_dir.glob("vl_*")):
        match = _FILE.match(path.name)
        if not match:
            continue
        if match.group(2) != "xlsx":
            skipped.append(path.name)
            continue
        try:
            by_day[date.fromisoformat(match.group(1))] = parse_workbook(path)
        except Exception as exc:  # a corrupt download must not stop the others
            logger.warning("%s: unreadable (%s)", path.name, type(exc).__name__)
            skipped.append(path.name)
    return by_day, skipped


def _code(name: str, taken: set[str]) -> str:
    slug = re.sub(r"[^A-Z0-9]+", "-", _plain(name)).strip("-")
    base = (CODE_PREFIX + slug)[:CODE_MAX].rstrip("-")
    code, n = base, 2
    while code in taken:
        suffix = f"-{n}"
        code, n = base[: CODE_MAX - len(suffix)] + suffix, n + 1
    return code


def _fund_key(name: str) -> str:
    """Same fund whatever the accents, spaces, hyphens or leading article of that day's sheet."""
    return re.sub(r"[^A-Z0-9]", "", _plain(name).removeprefix("LA "))


def _problem(history: Mapping[date, Decimal], day_count: int) -> str | None:
    if Decimal(len(history)) / Decimal(day_count) < MIN_COVERAGE:
        return f"NAV on {len(history)} of {day_count} days"
    navs = [history[d] for d in sorted(history)]
    for before, after in itertools.pairwise(navs):
        if abs(after / before - 1) > MAX_DAILY_MOVE:
            return f"moved {before} -> {after} in one day (split or error)"
    return None


def build_dataset(by_day: Mapping[date, Sequence[VlRow]]) -> Dataset:
    """Funds that pass the checks, their NAVs, and why the others were left out."""
    meta: dict[str, VlRow] = {}
    histories: dict[str, dict[date, Decimal]] = {}
    for day in sorted(by_day):
        for row in by_day[day]:
            key = _fund_key(row.name)
            meta[key] = row
            histories.setdefault(key, {})[day] = row.nav
    data, taken = Dataset(), set()
    for key in sorted(histories):
        name = " ".join(meta[key].name.split())
        problem = _problem(histories[key], len(by_day))
        if problem:
            data.excluded.append((name, problem))
            continue
        code = _code(name, taken)
        taken.add(code)
        info = meta[key]
        data.funds.append(
            {
                "code": code,
                "name": name,
                "manager": info.manager,
                "category": info.category.value,
                "currency": "TND",
            }
        )
        data.navs.extend(
            {"fund_code": code, "date": d.isoformat(), "nav": str(nav), "source": REAL_SOURCE}
            for d, nav in sorted(histories[key].items())
        )
    return data


def write_csvs(data: Dataset, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, columns, rows in (
        ("funds.csv", FUND_COLUMNS, data.funds),
        ("nav_prices.csv", NAV_COLUMNS, data.navs),
    ):
        partial = out_dir / f"{name}.partial"
        with partial.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=columns, lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        partial.replace(out_dir / name)  # a running API never reads half a file


def main(argv: Sequence[str] | None = None) -> int:  # pragma: no cover - reads the local cache
    parser = argparse.ArgumentParser(description="Build real fund CSVs from the CMF workbooks.")
    parser.add_argument("--raw-dir", type=Path, default=RAW_DIR)
    parser.add_argument("--out-dir", type=Path, default=REAL_DIR)
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.WARNING, stream=sys.stderr)
    by_day, skipped = read_cache(args.raw_dir)
    if not by_day:
        print(f"No workbook in {args.raw_dir}: run python -m backend.data.cmf_fetch first.")
        return 1
    data = build_dataset(by_day)
    write_csvs(data, args.out_dir)
    print(f"{len(by_day)} days ({min(by_day)} -> {max(by_day)}), {len(skipped)} files skipped.")
    for category in Category:
        count = sum(f["category"] == category.value for f in data.funds)
        print(f"  {category.value}: {count} funds")
    print(f"{len(data.excluded)} funds left out (gaps, splits); CSVs in {args.out_dir}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())

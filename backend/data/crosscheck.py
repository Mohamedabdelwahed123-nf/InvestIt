"""Second-source check: compare the NAVs two sources give for the same fund and day.

A relative gap above 1% (|primary - secondary| / primary > 0.01) is written to `data_flags`, so a
bad PDF parse or a stale source is visible before the numbers reach the calculator. Days present
in only one source are not compared (no overlap, nothing to check). All maths in Decimal.

Usage: uv run python -m backend.data.crosscheck PRIMARY_NAVS.csv SECONDARY_NAVS.csv
       [--threshold 0.01] [--db-url URL] [--dry-run]
(CSV columns: fund_code,date,nav,source — the NAV CSV format of load_csv.)
"""

import argparse
import sys
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import TYPE_CHECKING

from backend.db.domain import DataFlagRecord, NavRecord

if TYPE_CHECKING:
    from backend.db.repository import FlagStore

DEFAULT_THRESHOLD = Decimal("0.01")
_GAP_PLACES = Decimal("0.000001")


class DuplicateNavError(ValueError):
    """A source gives two NAVs for the same fund and day."""


@dataclass(frozen=True, slots=True)
class NavGap:
    fund_code: str
    date: date
    primary: NavRecord
    secondary: NavRecord
    relative_gap: Decimal  # fraction, 6 decimals

    @property
    def issue(self) -> str:
        percent = (self.relative_gap * 100).quantize(Decimal("0.01"), ROUND_HALF_UP)
        return (
            f"NAV gap {percent}% between sources: {self.primary.source}={self.primary.nav} "
            f"vs {self.secondary.source}={self.secondary.nav}"
        )

    def flag(self) -> DataFlagRecord:
        return DataFlagRecord(fund_code=self.fund_code, date=self.date, issue=self.issue)


def _index(navs: Iterable[NavRecord], name: str) -> dict[tuple[str, date], NavRecord]:
    out: dict[tuple[str, date], NavRecord] = {}
    for nav in navs:
        key = (nav.fund_code, nav.date)
        if key in out:
            raise DuplicateNavError(f"{name}: two NAVs for {nav.fund_code} on {nav.date}")
        out[key] = nav
    return out


def relative_gap(primary: Decimal, secondary: Decimal) -> Decimal:
    if primary <= 0:
        raise ValueError("primary NAV must be > 0")
    return (abs(primary - secondary) / primary).quantize(_GAP_PLACES, ROUND_HALF_UP)


def find_gaps(
    primary: Iterable[NavRecord],
    secondary: Iterable[NavRecord],
    threshold: Decimal = DEFAULT_THRESHOLD,
) -> list[NavGap]:
    """Overlapping (fund, day) pairs whose relative gap is strictly above `threshold`."""
    if not isinstance(threshold, Decimal) or threshold < 0:
        raise ValueError("threshold must be a non-negative Decimal")
    first, second = _index(primary, "primary"), _index(secondary, "secondary")
    gaps = []
    for key in sorted(first.keys() & second.keys()):
        a, b = first[key], second[key]
        gap = relative_gap(a.nav, b.nav)
        if gap > threshold:
            gaps.append(NavGap(key[0], key[1], a, b, gap))
    return gaps


def _args(argv: Sequence[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Flag NAV gaps between two sources.")
    p.add_argument("primary", type=Path)
    p.add_argument("secondary", type=Path)
    p.add_argument("--threshold", type=Decimal, default=DEFAULT_THRESHOLD)
    p.add_argument("--db-url", default=None, help="SQLAlchemy URL (default: DATABASE_URL)")
    p.add_argument("--dry-run", action="store_true", help="print the gaps, write nothing")
    return p.parse_args(argv)


def _store(db_url: str | None) -> "FlagStore":
    from backend.db.repository import SqlFundRepository
    from backend.db.session import make_engine, make_session_factory

    return SqlFundRepository(make_session_factory(make_engine(db_url)))


def _codes_in(args: argparse.Namespace) -> set[str]:
    """Dry run without a database: accept the fund codes the two files use."""
    import csv

    codes: set[str] = set()
    for path in (args.primary, args.secondary):
        with path.open(newline="", encoding="utf-8-sig") as fh:
            codes |= {(row.get("fund_code") or "").strip() for row in csv.DictReader(fh)}
    return codes


def main(argv: Sequence[str] | None = None) -> int:
    from backend.data.load_csv import CsvValidationError, parse_navs

    args = _args(argv)
    store = None if args.dry_run else _store(args.db_url)
    try:
        codes = {f.code for f in store.list_funds()} if store else _codes_in(args)
        primary = parse_navs(args.primary, codes)
        secondary = parse_navs(args.secondary, codes)
        gaps = find_gaps(primary, secondary, args.threshold)
    except (OSError, CsvValidationError, DuplicateNavError, ValueError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    for gap in gaps:
        print(f"{gap.fund_code} {gap.date}: {gap.issue}")
    added = store.add_data_flags(g.flag() for g in gaps) if store else 0
    print(f"{len(gaps)} gap(s) above {args.threshold}; {added} new flag(s) written.")
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())

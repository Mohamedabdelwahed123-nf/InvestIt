"""Made-up exchange data for the browser tests and offline demos, labelled SAMPLE.

`uv run python -m backend.bourse.demo --db some/file.db`. The path is required, so the real
downloaded prices are never touched by accident.
"""

import argparse
import sys
from collections.abc import Sequence
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from backend.bourse.figures import SAMPLE
from backend.bourse.ilboursa import INDEX, Quote, Stock
from backend.bourse.news import CompanyNews
from backend.bourse.store import BourseStore

DAYS = 370
INDEX_DAYS = 3660
WEEKEND = 5
# ticker, name, first price, change per session, size of the regular up-and-down
SHARES = (
    (INDEX, "Tunindex", "15000", "8", "60"),
    ("DEMOA", "SAMPLE Boissons", "12", "0.010", "0.30"),
    ("DEMOB", "SAMPLE Banque", "90", "-0.050", "1.50"),
    ("DEMOC", "SAMPLE Ciment", "2", "0.001", "0.08"),
)
_WAVE = (0, 1, 2, 1, 0, -1, -2, -1)
_NEWS = (("résultats en hausse", ("DEMOA",)), ("séance calme à la Bourse", ()))


def _quotes(share: tuple[str, ...], days: Sequence[date]) -> list[Quote]:
    ticker, _, first, step, wave = share
    return [
        Quote(ticker, d, Decimal(first) + Decimal(step) * i + Decimal(wave) * _WAVE[i % 8], 100 + i)
        for i, d in enumerate(days)
    ]


def _long_index(days: Sequence[date], first: Decimal) -> list[Quote]:
    """Years before the shares start: long rises and falls, ending near the first index price."""
    count, cycle = len(days), 500
    return [
        Quote(INDEX, d, first - 3 * (count - i) + 5 * abs((count - i) % cycle - cycle // 2), 0)
        for i, d in enumerate(days)
    ]


def seed(store: BourseStore, today: date) -> None:
    calendar = (today - timedelta(days=n) for n in range(DAYS, 0, -1))
    days = [d for d in calendar if d.weekday() < WEEKEND]
    earlier = (today - timedelta(days=n) for n in range(INDEX_DAYS, DAYS, -1))
    before = [d for d in earlier if d.weekday() < WEEKEND]
    store.save_stocks([Stock(s[0], s[1]) for s in SHARES if s[0] != INDEX], source=SAMPLE)
    for share in SHARES:
        store.save_quotes(_quotes(share, days))
    store.save_quotes(_long_index(before, Decimal(SHARES[0][2])))
    store.save_news(
        CompanyNews(f"SAMPLE : {title}", f"https://example.com/b/{n}", days[-n], SAMPLE, tickers)
        for n, (title, tickers) in enumerate(_NEWS, start=1)
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Write SAMPLE exchange data to a file.")
    parser.add_argument("--db", type=Path, required=True)
    seed(BourseStore(parser.parse_args(argv).db), date.today())
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())

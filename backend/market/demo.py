"""Made-up price watch data for the browser tests and offline demos, labelled SAMPLE.

`uv run python -m backend.market.demo --db some/file.db`. The path is required, so the real
collected data is never touched by accident.
"""

import argparse
import sys
from collections.abc import Sequence
from datetime import date, timedelta
from pathlib import Path

from backend.market.news import NewsItem, SourceKind
from backend.market.news_rules import Direction
from backend.market.onagri import MarketPrice
from backend.market.store import MarketStore

SOURCE = "SAMPLE"
URL = "https://example.com/sample"
YEARS = 4


def _seasonal(product: str, base: int, change: int, today: date) -> list[MarketPrice]:
    """This month and the next one, over past years: the price moves by `change` each time."""
    prices = []
    for year in range(today.year - YEARS, today.year):
        after = f"{year + (today.month == 12)}-{today.month % 12 + 1:02d}"
        prices.append(MarketPrice(product, f"{year}-{today.month:02d}", base, URL, SOURCE))
        prices.append(MarketPrice(product, after, base + change, URL, SOURCE))
    return prices


def _headline(n: int, title: str, direction: Direction, today: date, **extra) -> NewsItem:
    return NewsItem(
        title=f"SAMPLE : {title}",
        summary="",
        url=f"{URL}/{n}",
        published=today - timedelta(days=n),
        source=SOURCE,
        kind=SourceKind.PRESS,
        language=extra.get("language", "fr"),
        direction=direction,
        expected=extra.get("expected", False),
        products=extra.get("products", ()),
    )


def seed(store: MarketStore, today: date) -> None:
    prices = _seasonal("tomato", 1000, 240, today) + _seasonal("onion", 900, -150, today)
    store.save_report("sample", prices)
    store.save_news(
        [
            _headline(1, "le prix des tomates augmente", Direction.UP, today, products=("tomato",)),
            _headline(2, "les oignons moins chers", Direction.DOWN, today, products=("onion",)),
            _headline(3, "pénurie de café", Direction.SHORTAGE, today, products=("coffee",)),
            _headline(4, "le lait devrait augmenter", Direction.UP, today, expected=True),
            _headline(5, "أسعار الخضر", Direction.INFO, today, language="ar"),
        ]
    )
    store.set_updated(today)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Write SAMPLE price watch data to a file.")
    parser.add_argument("--db", type=Path, required=True)
    seed(MarketStore(parser.parse_args(argv).db), date.today())
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())

"""Price watch operations: products with their prices, seasons, votes and news.

Every number is read from a published report or counted from votes; percentages are plain
arithmetic on those. Nothing is predicted: `season` only says what past years did.
"""

import csv
import itertools
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from statistics import median

from backend.market.catalog import Catalog, Product, get_catalog
from backend.market.news import NewsItem
from backend.market.news_rules import Direction
from backend.market.onagri import MarketPrice
from backend.market.schemas import (
    CategoryOut,
    MarketOut,
    NameOut,
    NewsOut,
    PriceOut,
    PricePointOut,
    ProductOut,
    SeasonOut,
    VotesOut,
)
from backend.market.store import MarketStore, Vote

OFFICIAL_PATH = Path(__file__).resolve().parent / "official_prices.csv"
VOTE_DAYS = 30
NEWS_DAYS = 60
MILLIME = Decimal("0.001")
TENTH = Decimal("0.1")
SEASON_MIN_YEARS = 3
SEASON_MIN_PERCENT = Decimal(5)


class UnknownProduct(LookupError):
    """No product (or category) with this id."""


@dataclass(frozen=True)
class OfficialPrice:
    price_tnd: Decimal
    checked: date
    source: str
    url: str


@lru_cache(maxsize=1)
def official_prices() -> dict[str, OfficialPrice]:
    """State-set prices, each copied by hand from the official document it links to."""
    with OFFICIAL_PATH.open(encoding="utf-8", newline="") as handle:
        return {
            row["product_id"]: OfficialPrice(
                Decimal(row["price_tnd"]),
                date.fromisoformat(row["checked"]),
                row["source"],
                row["url"],
            )
            for row in csv.DictReader(handle)
        }


def to_tnd(millimes: int) -> Decimal:
    return (Decimal(millimes) / 1000).quantize(MILLIME)


def percent_change(before: int, after: int) -> Decimal:
    return ((Decimal(after) / Decimal(before) - 1) * 100).quantize(TENTH)


def season(history: Sequence[MarketPrice], month: int) -> SeasonOut | None:
    """Usual move from `month` to the next one: at least 3 past years, all in the same
    direction, and a median move of 5% or more. Otherwise there is nothing honest to say."""
    prices = {p.period: p.millimes for p in history}
    to_month = month % 12 + 1
    changes = []
    for period, before in prices.items():
        year, period_month = (int(part) for part in period.split("-"))
        after = prices.get(f"{year + (month == 12)}-{to_month:02d}")
        if period_month == month and after:
            changes.append(percent_change(before, after))
    if len(changes) < SEASON_MIN_YEARS:
        return None
    middle = median(changes).quantize(TENTH)
    is_up, is_down = all(c > 0 for c in changes), all(c < 0 for c in changes)
    if not (is_up or is_down) or abs(middle) < SEASON_MIN_PERCENT:
        return None
    return SeasonOut(
        direction="up" if is_up else "down",
        from_month=month,
        to_month=to_month,
        median_percent=middle,
        years=len(changes),
    )


def _wholesale(history: Sequence[MarketPrice]) -> PriceOut | None:
    if not history:
        return None
    latest = history[-1]
    year, month = latest.period.split("-")
    before = next((p for p in history if p.period == f"{int(year) - 1}-{month}"), None)
    return PriceOut(
        kind="wholesale",
        price_tnd=to_tnd(latest.millimes),
        period=latest.period,
        previous_tnd=to_tnd(before.millimes) if before else None,
        change_percent=percent_change(before.millimes, latest.millimes) if before else None,
        source=latest.source,
        url=latest.url,
    )


def _official(product_id: str) -> PriceOut | None:
    official = official_prices().get(product_id)
    if official is None:
        return None
    return PriceOut(
        kind="official",
        price_tnd=official.price_tnd,
        period=official.checked.strftime("%Y-%m"),
        previous_tnd=None,
        change_percent=None,
        source=official.source,
        url=official.url,
    )


def _votes_out(tally: dict[Vote, int]) -> VotesOut:
    return VotesOut(**{vote.value: n for vote, n in tally.items()})


def _news_out(item: NewsItem) -> NewsOut:
    return NewsOut(
        title=item.title,
        summary=item.summary,
        url=item.url,
        published=item.published,
        source=item.source,
        kind=item.kind,
        language=item.language,
        direction=item.direction,
        expected=item.expected,
        products=list(item.products),
    )


class MarketService:
    def __init__(
        self,
        store: MarketStore,
        catalog: Catalog | None = None,
        today: Callable[[], date] = date.today,
    ) -> None:
        self._store = store
        self.catalog = catalog or get_catalog()
        self._today = today

    def _tallies(self) -> dict[str, dict[Vote, int]]:
        since = self._today() - timedelta(days=VOTE_DAYS)
        return {k: dict(v) for k, v in self._store.tallies(since).items()}

    def _recent_news(self) -> list[NewsItem]:
        return self._store.news(self._today() - timedelta(days=NEWS_DAYS))

    def _product_out(
        self,
        product: Product,
        history: Sequence[MarketPrice],
        tally: dict[Vote, int],
        news_count: int,
    ) -> ProductOut:
        return ProductOut(
            id=product.id,
            category=product.category,
            name=NameOut(fr=product.fr, en=product.en),
            unit=NameOut(fr=product.unit, en=product.unit_en),
            price=_wholesale(history) or _official(product.id),
            history=[PricePointOut(period=p.period, price_tnd=to_tnd(p.millimes)) for p in history],
            season=season(history, self._today().month),
            votes=_votes_out(tally),
            news_count=news_count,
        )

    def market(self) -> MarketOut:
        """Everything the prices page shows, except the headlines."""
        prices, tallies = self._store.prices(), self._tallies()
        counts = Counter(itertools.chain.from_iterable(n.products for n in self._recent_news()))
        return MarketOut(
            updated=self._store.updated(),
            vote_days=VOTE_DAYS,
            news_days=NEWS_DAYS,
            categories=[
                CategoryOut(id=c.id, name=NameOut(fr=c.fr, en=c.en))
                for c in self.catalog.categories
            ],
            products=[
                self._product_out(p, prices.get(p.id, []), tallies.get(p.id, {}), counts[p.id])
                for p in self.catalog.products.values()
            ],
        )

    def news(
        self,
        *,
        direction: Direction | None = None,
        product_id: str | None = None,
        limit: int = 30,
    ) -> list[NewsOut]:
        """Recent headlines, newest first. Raises UnknownProduct for an unknown product."""
        if product_id is not None and product_id not in self.catalog.products:
            raise UnknownProduct(product_id)
        matching = (
            n
            for n in self._recent_news()
            if (direction is None or n.direction is direction)
            and (product_id is None or product_id in n.products)
        )
        return [_news_out(n) for n in itertools.islice(matching, limit)]

    def vote(self, product_id: str, voter_id: str, vote: Vote) -> VotesOut:
        """Record a vote; returns the product's new counts."""
        if product_id not in self.catalog.products:
            raise UnknownProduct(product_id)
        self._store.vote(product_id, voter_id, vote, self._today())
        return _votes_out(self._tallies().get(product_id, {}))

    def suggest(self, name: str, category: str, voter_id: str) -> None:
        """Keep a missing product for the owner to review. It is never shown to other users."""
        if category not in self.catalog.category_ids:
            raise UnknownProduct(category)
        self._store.suggest(name, category, voter_id, self._today())

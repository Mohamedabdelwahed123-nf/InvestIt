"""Small calculations on one share's closing prices, and the comparison with bond funds."""

from collections.abc import Sequence
from datetime import date, timedelta
from decimal import Decimal
from itertools import pairwise

from backend.bourse.ilboursa import Quote
from backend.bourse.portfolio import close_on
from backend.bourse.schemas import ComparisonOut, StockOut
from backend.calculator.core.money import round_rate, round_tnd
from backend.calculator.core.simulate import SimulationError, equal_weight_index
from backend.db.domain import Category
from backend.db.repository import FundRepository

SAMPLE = "SAMPLE"
JUMP = Decimal("0.25")  # far above what the exchange allows in one session
YEAR = timedelta(days=365)


def _rate(now: Decimal, before: Decimal | None) -> Decimal | None:
    return round_rate(now / before - 1) if before else None


def _far(price: Decimal, other: Decimal) -> bool:
    return abs(price / other - 1) > JUMP


def without_misprints(quotes: Sequence[Quote]) -> list[Quote]:
    """Leave out a price far from both neighbours when these agree with each other.

    Seen in the real files: 21.330, then 8.950 for one day, then 22.920.
    """
    return [
        q
        for i, q in enumerate(quotes)
        if not (0 < i < len(quotes) - 1)
        or not _far(q.close, quotes[i - 1].close)
        or not _far(q.close, quotes[i + 1].close)
        or _far(quotes[i + 1].close, quotes[i - 1].close)
    ]


def last_jump(quotes: Sequence[Quote]) -> date | None:
    """Day of the last very large move between two trades.

    It may be a real fall or rise, or a share split or free shares: the price files do not say. The
    gain of someone who held the share is then unknown.
    """
    pairs = pairwise(quotes)
    return max((b.day for a, b in pairs if _far(b.close, a.close)), default=None)


def change(quotes: Sequence[Quote]) -> Decimal | None:
    """Since the previous trading day of this share."""
    return _rate(quotes[-1].close, quotes[-2].close) if len(quotes) > 1 else None


def year_change(quotes: Sequence[Quote]) -> Decimal | None:
    last = quotes[-1]
    return _rate(last.close, close_on(quotes, last.day - YEAR))


def last_year(quotes: Sequence[Quote]) -> list[Quote]:
    """The last year of a longer history, with the close a year ago as its first point."""
    since = quotes[-1].day - YEAR
    at = max((i for i, q in enumerate(quotes) if q.day <= since), default=0)
    return list(quotes[at:])


def worst_fall(quotes: Sequence[Quote]) -> Decimal:
    peak, worst = quotes[0].close, Decimal(0)
    for quote in quotes:
        peak = max(peak, quote.close)
        worst = min(worst, quote.close / peak - 1)
    return round_rate(worst)


def movers(stocks: Sequence[StockOut], session: date, count: int) -> tuple[list[str], list[str]]:
    """(rises, falls), only for shares traded that day: many go several days without a trade."""
    moved = [s for s in stocks if s.day == session and s.change_rate]
    by_change = sorted(moved, key=lambda s: (s.change_rate, s.ticker))
    down = [s.ticker for s in by_change if s.change_rate < 0]
    up = [s.ticker for s in reversed(by_change) if s.change_rate > 0]
    return up[:count], down[:count]


class BondFunds:
    """The average bond fund (SICAV obligataire), as the quiet alternative to shares."""

    def __init__(self, repository: FundRepository) -> None:
        funds = repository.get_category_funds(Category.BOND_SICAV)
        histories = [repository.get_nav_history(f.id) for f in funds]
        try:
            index = equal_weight_index(histories)
        except SimulationError:  # no fund, or no common day
            index = ()
        self._count = len(funds)
        self.points = tuple(index)  # base 100, on the days every fund has a price
        self._series = [Quote("FUND", p.date, p.nav, 0) for p in index]
        self.is_sample = any(p.source == SAMPLE for h in histories for p in h)

    def compare(
        self, amount: Decimal, values: Sequence[Quote], *, is_sample: bool
    ) -> ComparisonOut | None:
        """`values` is what the shares were worth day by day. None when it cannot be fair:
        no common period, or real prices on one side and made-up ones on the other."""
        if not values or not self._series or is_sample is not self.is_sample:
            return None
        start, end = values[0].day, min(values[-1].day, self._series[-1].day)
        before, after = close_on(self._series, start), close_on(self._series, end)
        if before is None or after is None or end <= start:
            return None
        return ComparisonOut(
            start=start,
            end=end,
            amount=amount,
            value=close_on(values, end),
            fund_value=round_tnd(amount * after / before),
            fund_count=self._count,
        )

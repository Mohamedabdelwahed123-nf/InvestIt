"""What one payment, or a payment every month, became over the past periods of one price series.

Same method as `simulate` (rolling windows, 10th / 50th / 90th percentiles, no fees, no
randomness), for a single series: the Tunindex or the average bond fund.
- One payment: made `months` before the end of the window.
- Monthly saving: the same amount at the start of each of the `months` months, so the last one is
  invested for one month only.
Neighbouring windows are nearly the same period: a result needs windows whose ends are spread over
at least `MIN_SPREAD_DAYS`, not only many windows.
"""

from bisect import bisect_right
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from backend.calculator.core.money import round_rate, round_tnd
from backend.calculator.core.simulate import (
    PERCENTILES,
    InsufficientHistoryError,
    Outcome,
    SimulationError,
    outcome,
    validated,
)
from backend.calculator.core.stats import NavLike, PricePoint, Series, months_before

MIN_SPREAD_DAYS = 180
_ZERO = Decimal(0)


@dataclass(frozen=True, slots=True)
class PastResult:
    paid_in: Decimal  # TND, everything the saver paid
    months: int
    window_count: int
    separate_count: int  # how many of these periods fit one after the other
    losing_count: int  # periods that ended below what was paid
    first_start: date
    last_end: date
    worst: Outcome  # the worst period of all
    bad: Outcome
    average: Outcome
    good: Outcome

    @property
    def outcomes(self) -> tuple[Outcome, Outcome, Outcome]:
        return self.bad, self.average, self.good


@dataclass(frozen=True, slots=True)
class Fall:
    rate: Decimal  # negative fraction, from the peak
    peak: date
    low: date
    recovered: date | None  # first day back at the peak; None when still below


def _growth(series: Series, ages: Sequence[int]) -> list[tuple[date, Decimal]]:
    """For each window end: what 1 dinar per payment became. `ages` = months invested."""
    dates = [p.date for p in series]
    oldest = max(ages)
    rows = []
    for point in series:
        if months_before(point.date, oldest) < dates[0]:
            continue
        bases = (months_before(point.date, age) for age in ages)
        shares = sum((1 / series[bisect_right(dates, b) - 1].nav for b in bases), _ZERO)
        rows.append((point.date, shares * point.nav))
    return rows


def _replay(
    payment: Decimal, months: int, points: Iterable[NavLike], ages: Sequence[int]
) -> PastResult:
    series = validated("history", points)
    rows = _growth(series, ages)
    if not rows or (rows[-1][0] - rows[0][0]).days < MIN_SPREAD_DAYS:
        raise InsufficientHistoryError(f"history is too short for {months}-month periods")
    paid = round_tnd(payment * len(ages))
    values = [round_tnd(payment * growth) for _, growth in rows]
    first_start = months_before(rows[0][0], months)
    bad, average, good = (outcome(label, p, values, paid) for label, p in PERCENTILES)
    return PastResult(
        paid_in=paid,
        months=months,
        window_count=len(values),
        separate_count=_months_between(first_start, rows[-1][0]) // months,
        losing_count=sum(v < paid for v in values),
        first_start=first_start,
        last_end=rows[-1][0],
        worst=outcome("worst", 0, values, paid),
        bad=bad,
        average=average,
        good=good,
    )


def _months_between(start: date, end: date) -> int:
    months = (end.year - start.year) * 12 + end.month - start.month
    return months if months_before(end, months) >= start else months - 1


def _check(payment: Decimal, months: int) -> None:
    if not isinstance(months, int) or isinstance(months, bool) or months < 1:
        raise SimulationError("months must be a whole number of at least 1")
    if payment <= 0:
        raise SimulationError("the amount must be positive")


def single(amount: Decimal, months: int, points: Iterable[NavLike]) -> PastResult:
    """One payment, left for `months` months."""
    _check(amount, months)
    return _replay(amount, months, points, (months,))


def monthly(payment: Decimal, months: int, points: Iterable[NavLike]) -> PastResult:
    """The same payment at the start of every month, for `months` months."""
    _check(payment, months)
    return _replay(payment, months, points, range(1, months + 1))


def worst_fall(points: Iterable[NavLike]) -> Fall | None:
    """The deepest fall from a peak, with its dates. None when the price never fell."""
    series = validated("history", points)
    peak, fall, top = series[0], None, series[0]
    for point in series:
        if point.nav >= peak.nav:
            peak = point
        rate = point.nav / peak.nav - 1
        if rate < (fall.rate if fall else _ZERO):
            fall, top = Fall(rate, peak.date, point.date, None), peak
    if fall is None:
        return None
    back = next((p.date for p in series if p.date > fall.low and p.nav >= top.nav), None)
    return Fall(round_rate(fall.rate), fall.peak, fall.low, back)


def common_days(
    first: Iterable[NavLike], second: Iterable[NavLike]
) -> tuple[tuple[PricePoint, ...], tuple[PricePoint, ...]]:
    """Both histories on the days they share, so that their periods are the same."""
    a, b = ({p.date: p.nav for p in points} for points in (first, second))
    days = sorted(a.keys() & b.keys())
    return tuple(PricePoint(d, a[d]) for d in days), tuple(PricePoint(d, b[d]) for d in days)

"""Amounts replayed on the past of the Tunindex and of the average bond fund. No AI, no forecast.

The index has ten years of prices, the funds about three. Their results are only put side by side
on the days both have (`index_common` and `funds`); the ten years (`index`) stand alone.
"""

from collections.abc import Callable, Iterable, Sequence

from backend.bourse.figures import SAMPLE, BondFunds
from backend.bourse.ilboursa import Quote
from backend.bourse.portfolio import FEE_RATE
from backend.bourse.schemas import (
    FallOut,
    FeesOut,
    IndexCurveOut,
    PastIn,
    PastOut,
    PastOutcomeOut,
    PastRowOut,
    PointOut,
)
from backend.calculator.core.money import round_tnd
from backend.calculator.core.past import PastResult, common_days, monthly, single, worst_fall
from backend.calculator.core.simulate import InsufficientHistoryError, Outcome
from backend.calculator.core.stats import NavLike, PricePoint

CURVE_STEP = 10  # trading days between two points of the drawn curve: light for a phone

type Replay = Callable[[Iterable[NavLike]], PastResult]


def _outcome(o: Outcome) -> PastOutcomeOut:
    return PastOutcomeOut(
        label=o.label, final_value=o.final_value, gain=o.gain, return_rate=o.return_rate
    )


def _row(key: str, points: Sequence[PricePoint], replay: Replay) -> PastRowOut | None:
    """None when there are no prices, or not enough of them for this duration."""
    if not points:
        return None
    try:
        done = replay(points)
    except InsufficientHistoryError:
        return None
    return PastRowOut(
        key=key,
        start=done.first_start,
        end=done.last_end,
        window_count=done.window_count,
        separate_count=done.separate_count,
        losing_count=done.losing_count,
        worst=_outcome(done.worst),
        outcomes=[_outcome(o) for o in done.outcomes],
    )


def _fees(row: PastRowOut) -> FeesOut:
    """Buying with everything paid in, then selling the average result, at the assumed rate."""
    average = next(o for o in row.outcomes if o.label == "average")
    buy = round_tnd((average.final_value - average.gain) * FEE_RATE)
    sell = round_tnd(average.final_value * FEE_RATE)
    return FeesOut(rate=FEE_RATE, buy=buy, sell=sell, total=buy + sell)


def replay(body: PastIn, quotes: Sequence[Quote], source: str, funds: BondFunds) -> PastOut:
    """`reason` says why there are no rows: no price, too short, or real and SAMPLE mixed."""
    points = tuple(PricePoint(q.day, q.close) for q in quotes)
    if not points:
        return PastOut(source=source, reason="no_data")
    if funds.points and funds.is_sample is not (source == SAMPLE):
        return PastOut(source=source, reason="mixed_data")

    def run(history: Iterable[NavLike]) -> PastResult:
        return (monthly if body.every_month else single)(body.amount, body.months, history)

    same_index, same_funds = common_days(points, funds.points)
    index = _row("index", points, run)
    if index is None:
        return PastOut(source=source, reason="too_short")
    others = (_row("index_common", same_index, run), _row("funds", same_funds, run))
    fall = worst_fall(points)
    return PastOut(
        source=source,
        paid_in=index.worst.final_value - index.worst.gain,
        rows=[index, *(r for r in others if r)],
        fees=_fees(index),
        fall=FallOut(rate=fall.rate, peak=fall.peak, low=fall.low, recovered=fall.recovered)
        if fall
        else None,
    )


def curve(quotes: Sequence[Quote], source: str) -> IndexCurveOut:
    """The whole index history with one point every `CURVE_STEP` days, the last one included."""
    kept = [q for i, q in enumerate(reversed(quotes)) if i % CURVE_STEP == 0][::-1]
    return IndexCurveOut(source=source, points=[PointOut(day=q.day, value=q.close) for q in kept])

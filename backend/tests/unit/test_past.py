"""Tests for calculator/core/past.py: one payment or monthly payments, replayed on the past."""

from datetime import date, timedelta
from decimal import Decimal

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from backend.calculator.core.past import common_days, monthly, single, worst_fall
from backend.calculator.core.simulate import InsufficientHistoryError, SimulationError
from backend.calculator.core.stats import PricePoint

D = Decimal
START = date(2020, 1, 1)


def daily(values: list[Decimal], start: date = START) -> list[PricePoint]:
    return [PricePoint(start + timedelta(days=i), v) for i, v in enumerate(values)]


def stairs(months: int, factor: str) -> list[PricePoint]:
    """One price on the 1st of each month, multiplied by `factor` every month."""
    days = [date(2020 + i // 12, i % 12 + 1, 1) for i in range(months)]
    return [PricePoint(d, D(100) * D(factor) ** i) for i, d in enumerate(days)]


def test_a_flat_market_gives_back_what_was_paid() -> None:
    points = daily([D(100)] * 700)
    for result, paid in ((single(D(1000), 12, points), 1000), (monthly(D(50), 12, points), 600)):
        assert result.paid_in == paid
        assert [o.final_value for o in result.outcomes] == [paid] * 3
        assert (result.worst.gain, result.losing_count) == (0, 0)


def test_one_payment_by_hand() -> None:
    result = single(D(1000), 12, stairs(24, "1.01"))
    assert result.window_count == 12
    assert result.average.final_value == D("1126.825")  # 1000 x 1.01^12
    assert (result.first_start, result.last_end) == (START, date(2021, 12, 1))
    assert result.separate_count == 1, "twelve periods, but 23 months hold only one full year"


def test_monthly_payments_by_hand() -> None:
    """100 paid at the start of each of 3 months: 100 x (1.1^3 + 1.1^2 + 1.1) = 364.1."""
    result = monthly(D(100), 3, stairs(15, "1.1"))
    assert result.paid_in == D(300)
    assert result.average.final_value == D("364.100")
    assert result.average.gain == D("64.100")
    assert result.average.return_rate == D("0.213667")


def test_periods_that_lost_money_are_counted() -> None:
    values = [D(200) - D("0.1") * i for i in range(400)] + [D(160) + i for i in range(400)]
    result = single(D(1000), 6, daily(values))
    assert 0 < result.losing_count < result.window_count
    assert result.worst.final_value <= result.bad.final_value <= result.average.final_value
    assert result.worst.percentile == 0


@pytest.mark.parametrize("months", [12, 20, 240])
def test_no_result_on_a_short_history(months: int) -> None:
    """500 days hold a few 12-month periods, but all ending within the same five months."""
    with pytest.raises(InsufficientHistoryError):
        single(D(1000), months, daily([D(100)] * 500))


@pytest.mark.parametrize(("amount", "months"), [(0, 12), (-5, 12), (100, 0), (100, True)])
def test_bad_input(amount: int, months: int) -> None:
    with pytest.raises(SimulationError):
        monthly(D(amount), months, daily([D(100)] * 700))


def test_worst_fall_with_its_dates() -> None:
    points = daily([D(v) for v in (100, 120, 90, 60, 100, 119, 121, 110)])
    fall = worst_fall(points)
    assert (fall.rate, fall.peak.day, fall.low.day) == (D("-0.500000"), 2, 4)
    assert fall.recovered == date(2020, 1, 7)
    assert worst_fall(points[:6]).recovered is None
    assert worst_fall(daily([D(1), D(2)])) is None, "it never fell"


def test_two_histories_are_cut_to_their_common_days() -> None:
    long, short = daily([D(1)] * 10), daily([D(2)] * 4, START + timedelta(days=3))
    a, b = common_days(long, short)
    assert [p.date for p in a] == [p.date for p in b] == [p.date for p in short]
    assert common_days(long, daily([D(1)], date(2030, 1, 1))) == ((), ())


@settings(max_examples=25, deadline=None)
@given(
    st.lists(st.integers(50, 150), min_size=430, max_size=430),
    st.integers(1, 5),
    st.integers(1, 10_000),
)
def test_outcomes_are_ordered_and_exact(navs: list[int], months: int, payment: int) -> None:
    result = monthly(D(payment), months, daily([D(n) for n in navs]))
    values = [result.worst, *result.outcomes]
    assert [v.final_value for v in values] == sorted(v.final_value for v in values)
    assert all(v.final_value - v.gain == result.paid_in == payment * months for v in values)
    assert result.losing_count <= result.window_count

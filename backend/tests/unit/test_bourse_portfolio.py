"""Pretend portfolio: exact cash, fees, average cost and refusals."""

from datetime import date
from decimal import Decimal

import pytest
from hypothesis import given
from hypothesis import strategies as st

from backend.bourse.ilboursa import Quote
from backend.bourse.portfolio import START_CASH, Order, OrderError, Side, close_on, replay

D1, D2, D3, D4 = (date(2026, 12, d) for d in (21, 22, 23, 24))
DAYS = [D1, D2, D3, D4]


def series(ticker: str, *prices: tuple[date, str]) -> list[Quote]:
    return [Quote(ticker, day, Decimal(price), 10) for day, price in prices]


QUOTES = {
    "A": series("A", (D1, "10"), (D2, "12"), (D4, "15")),
    "B": series("B", (D1, "100"), (D3, "50")),
}


def buy(ticker: str, quantity: int, day: date) -> Order:
    return Order(ticker, Side.BUY, quantity, day)


def sell(ticker: str, quantity: int, day: date) -> Order:
    return Order(ticker, Side.SELL, quantity, day)


def test_an_empty_portfolio_is_the_starting_cash() -> None:
    p = replay([], QUOTES, DAYS)
    assert (p.cash, p.value, p.gain, p.history) == (START_CASH, START_CASH, 0, ())


def test_buying_costs_the_shares_and_the_fee() -> None:
    p = replay([buy("A", 100, D1)], QUOTES, DAYS)
    assert p.trades[0].fee == Decimal("10")
    assert p.cash == Decimal("8990")
    assert p.value == Decimal("10490")
    [held] = p.positions
    assert (held.average_cost, held.value, held.gain) == (Decimal("10.1"), 1500, 490)
    assert held.gain_rate == Decimal("0.485149")
    assert p.history == ((D1, 9990), (D2, 10190), (D3, 10190), (D4, 10490))


def test_selling_a_part_keeps_the_average_cost_of_the_rest() -> None:
    p = replay([sell("A", 40, D2), buy("A", 100, D1)], QUOTES, DAYS)
    assert p.trades[1].total == Decimal("475.200"), "480 minus 1%"
    [held] = p.positions
    assert (held.quantity, held.average_cost) == (60, Decimal("10.1"))
    assert p.fees == Decimal("14.800")


def test_selling_everything_empties_the_position() -> None:
    p = replay([buy("B", 10, D1), sell("B", 10, D3)], QUOTES, DAYS)
    assert p.positions == ()
    assert p.gain == Decimal("-515"), "500 lost and 15 of fees"
    assert p.value == p.cash


@pytest.mark.parametrize(
    ("orders", "code"),
    [
        ([buy("A", 1000, D1)], "not_enough_cash"),  # 10,000 plus the fee
        ([buy("A", 10, D1), sell("A", 11, D2)], "not_enough_shares"),
        ([sell("A", 1, D1), buy("A", 1, D2)], "not_enough_shares"),
        ([buy("A", 1, date(2026, 12, 25))], "no_quote"),  # not known yet
        ([buy("A", 1, date(2026, 12, 20))], "no_quote"),
        ([buy("UNKNOWN", 1, D1)], "no_quote"),
    ],
)
def test_impossible_orders_are_refused(orders: list[Order], code: str) -> None:
    with pytest.raises(OrderError) as refused:
        replay(orders, QUOTES, DAYS)
    assert refused.value.code == code


def test_an_order_on_a_day_without_a_trade_uses_the_last_price() -> None:
    p = replay([buy("A", 1, D3)], QUOTES, [D1, D4])
    assert p.trades[0].price == 12
    assert p.history == ((D3, Decimal("9999.880")), (D4, Decimal("10002.880")))


def test_a_share_that_stopped_trading_cannot_be_ordered() -> None:
    later = date(2027, 2, 1)
    with pytest.raises(OrderError, match="no_quote"):
        replay([buy("A", 1, later)], QUOTES, [*DAYS, later])


def test_the_money_of_a_sale_can_buy_a_share_that_did_not_trade_that_day() -> None:
    orders = [buy("A", 990, D1), sell("A", 990, D2), buy("B", 100, D2)]
    assert [h.ticker for h in replay(orders, QUOTES, DAYS).positions] == ["B"]


def test_last_price_of_a_share_that_did_not_trade() -> None:
    assert close_on(QUOTES["B"], D2) == 100
    assert close_on(QUOTES["B"], date(2026, 1, 1)) is None


@given(st.lists(st.tuples(st.sampled_from("AB"), st.integers(1, 20)), max_size=4))
def test_money_is_never_created(wanted: list[tuple[str, int]]) -> None:
    """At the prices of the first day, the value is the starting cash minus the fees."""
    first = {t: q[:1] for t, q in QUOTES.items()}
    try:
        p = replay([buy(t, n, D1) for t, n in wanted], first, [D1])
    except OrderError:
        return
    assert p.value + p.fees == START_CASH

"""Pretend portfolio: replays a list of orders at real closing prices. No AI, no real money.

Rules: the user starts with START_CASH, buys whole shares at the last closing price known on the
order's day (a share does not trade every day) and pays FEE_RATE on every order. The average cost
of a share includes its buying fee. Dividends are not counted (their dates are not in the price
files). Everything is Decimal.
"""

from bisect import bisect_right
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from enum import StrEnum

from backend.bourse.ilboursa import Quote
from backend.calculator.core.money import round_rate, round_tnd

START_CASH = Decimal("10000")
# An assumption, shown as such: the exchange's own commission is capped at 0.15% per side and the
# broker's part is negotiable (tunis-stockexchange.com, "Investor fees & Pricing").
STILL_TRADED = timedelta(days=30)  # after that, nobody could really buy or sell
FEE_RATE = Decimal("0.01")
_ZERO = Decimal(0)

type Quotes = Mapping[str, Sequence[Quote]]


class Side(StrEnum):
    BUY = "buy"
    SELL = "sell"


class OrderError(ValueError):
    """An order that cannot be carried out; `code` is stable, for the website."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class Order:
    ticker: str
    side: Side
    quantity: int
    day: date


@dataclass(frozen=True)
class Trade:
    order: Order
    price: Decimal
    fee: Decimal
    total: Decimal  # paid for a purchase, received for a sale


@dataclass(frozen=True)
class Holding:
    quantity: int
    cost: Decimal  # what the shares still held cost, fees included


@dataclass(frozen=True)
class Account:
    cash: Decimal = START_CASH
    holdings: Mapping[str, Holding] = field(default_factory=dict)


@dataclass(frozen=True)
class Position:
    ticker: str
    quantity: int
    average_cost: Decimal
    price: Decimal
    value: Decimal
    gain: Decimal
    gain_rate: Decimal


@dataclass(frozen=True)
class Portfolio:
    cash: Decimal
    value: Decimal
    gain: Decimal
    gain_rate: Decimal
    fees: Decimal
    positions: tuple[Position, ...]
    trades: tuple[Trade, ...]
    history: tuple[tuple[date, Decimal], ...]


def close_on(quotes: Sequence[Quote], day: date) -> Decimal | None:
    """Last closing price on or before a day."""
    at = bisect_right(quotes, day, key=lambda q: q.day)
    return quotes[at - 1].close if at else None


def _trade(order: Order, quotes: Quotes, today: date) -> Trade:
    recent = [q for q in quotes.get(order.ticker, ()) if order.day - q.day <= STILL_TRADED]
    price = close_on(recent, order.day)
    if price is None or order.day > today:
        raise OrderError("no_quote")
    amount = price * order.quantity
    fee = round_tnd(amount * FEE_RATE)
    total = amount + fee if order.side is Side.BUY else amount - fee
    return Trade(order, price, fee, round_tnd(total))


def _apply(account: Account, trade: Trade) -> Account:
    order = trade.order
    held = account.holdings.get(order.ticker, Holding(0, _ZERO))
    if order.side is Side.BUY:
        if trade.total > account.cash:
            raise OrderError("not_enough_cash")
        after = Holding(held.quantity + order.quantity, held.cost + trade.total)
        return Account(account.cash - trade.total, {**account.holdings, order.ticker: after})
    if order.quantity > held.quantity:
        raise OrderError("not_enough_shares")
    left = held.quantity - order.quantity
    others = {t: h for t, h in account.holdings.items() if t != order.ticker}
    kept = {order.ticker: Holding(left, round_tnd(held.cost * left / held.quantity))}
    return Account(account.cash + trade.total, {**others, **(kept if left else {})})


def _value(account: Account, quotes: Quotes, day: date) -> Decimal:
    prices = {t: close_on(quotes[t], day) or _ZERO for t in account.holdings}
    shares = sum((prices[t] * h.quantity for t, h in account.holdings.items()), _ZERO)
    return round_tnd(account.cash + shares)


def _position(ticker: str, held: Holding, price: Decimal) -> Position:
    value = round_tnd(price * held.quantity)
    gain = value - held.cost
    return Position(
        ticker=ticker,
        quantity=held.quantity,
        average_cost=round_tnd(held.cost / held.quantity),
        price=price,
        value=value,
        gain=gain,
        gain_rate=round_rate(gain / held.cost),
    )


def _run(
    trades: Sequence[Trade], quotes: Quotes, days: Sequence[date]
) -> tuple[Account, tuple[tuple[date, Decimal], ...]]:
    """The account after the last order, and its value at every close since the first one."""
    account, done, points = Account(), 0, []
    order_days = {t.order.day for t in trades}
    since = min(order_days, default=date.max)
    for day in sorted({d for d in days if d >= since} | order_days):
        while done < len(trades) and trades[done].order.day == day:
            account = _apply(account, trades[done])
            done += 1
        points.append((day, _value(account, quotes, day)))
    return account, tuple(points)


def replay(orders: Sequence[Order], quotes: Quotes, days: Sequence[date]) -> Portfolio:
    """The portfolio at the latest close. `days` are the trading days.

    Raises OrderError when an order has no price yet, or uses more than what is left.
    """
    in_time = sorted(orders, key=lambda o: o.day)  # stable: same-day orders keep their order
    trades = tuple(_trade(o, quotes, max(days, default=date.min)) for o in in_time)
    account, history = _run(trades, quotes, days)
    positions = tuple(
        _position(t, h, quotes[t][-1].close) for t, h in sorted(account.holdings.items())
    )
    value = round_tnd(account.cash + sum((p.value for p in positions), _ZERO))
    return Portfolio(
        cash=round_tnd(account.cash),
        value=value,
        gain=value - START_CASH,
        gain_rate=round_rate((value - START_CASH) / START_CASH),
        fees=sum((t.fee for t in trades), _ZERO),
        positions=positions,
        trades=trades,
        history=history,
    )

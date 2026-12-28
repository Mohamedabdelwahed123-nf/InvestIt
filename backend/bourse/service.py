"""What the exchange pages show, computed from the local files. No AI, no forecast, no advice."""

from collections.abc import Callable, Iterable, Sequence
from datetime import date
from decimal import Decimal

from backend.bourse import figures, past
from backend.bourse import portfolio as core
from backend.bourse.ilboursa import INDEX, Quote, page_url
from backend.bourse.schemas import (
    AlertIn,
    AlertOut,
    CompanyNewsOut,
    ExchangeOut,
    IndexCurveOut,
    IndexOut,
    OrderIn,
    PastIn,
    PastOut,
    PointOut,
    PortfolioOut,
    PositionOut,
    StockDetailOut,
    StockOut,
    TradeOut,
)
from backend.bourse.store import BourseStore
from backend.calculator.core.money import round_tnd
from backend.db.repository import FundRepository

MOVERS = 5
STOCK_NEWS = 5
WHAT_IF_AMOUNT = Decimal("1000")


class UnknownStock(LookupError):
    """No share with this ticker, or no price for it yet."""


def _points(quotes: Sequence[Quote]) -> list[PointOut]:
    return [PointOut(day=q.day, value=q.close) for q in quotes]


def _index_out(quotes: Sequence[Quote]) -> IndexOut:
    return IndexOut(
        value=quotes[-1].close,
        change_rate=figures.change(quotes),
        year_change_rate=figures.year_change(quotes),
        history=_points(figures.last_year(quotes)),  # ten years are stored
    )


def _stock_out(ticker: str, name: str, quotes: Sequence[Quote]) -> StockOut:
    last, jump = quotes[-1], figures.last_jump(quotes)
    return StockOut(
        ticker=ticker,
        name=name,
        close=last.close,
        day=last.day,
        volume=last.volume,
        change_rate=figures.change(quotes),
        year_change_rate=None if jump else figures.year_change(quotes),
        jump_day=jump,
    )


def _reached(alert: AlertIn, quotes: Sequence[Quote]) -> PointOut | None:
    for q in quotes:
        is_hit = q.close >= alert.price if alert.side == "above" else q.close <= alert.price
        if q.day > alert.since and is_hit:
            return PointOut(day=q.day, value=q.close)
    return None


class BourseService:
    def __init__(self, store: BourseStore, funds: Callable[[], FundRepository]) -> None:
        self._store, self._repository = store, funds
        self._bond_funds: tuple[FundRepository, figures.BondFunds] | None = None

    @property
    def _funds(self) -> figures.BondFunds:
        """Computed on the first comparison, and again when the daily job brings new prices."""
        repository = self._repository()
        if self._bond_funds is None or self._bond_funds[0] is not repository:
            self._bond_funds = (repository, figures.BondFunds(repository))
        return self._bond_funds[1]

    @property
    def _is_sample(self) -> bool:
        return self._store.source() == figures.SAMPLE

    def _quotes(self, tickers: Iterable[str] | None = None) -> dict[str, list[Quote]]:
        quotes = self._store.quotes(tickers)
        return {t: figures.without_misprints(q) for t, q in quotes.items()}

    def exchange(self) -> ExchangeOut:
        quotes = self._quotes()
        index = quotes.get(INDEX)
        names = {s.ticker: s.name for s in self._store.stocks()}
        stocks = [_stock_out(t, name, quotes[t]) for t, name in names.items() if t in quotes]
        session: date | None = index[-1].day if index else None
        up, down = figures.movers(stocks, session, MOVERS) if session else ([], [])
        return ExchangeOut(
            session=session,
            source=self._store.source(),
            start_cash=core.START_CASH,
            fee_rate=core.FEE_RATE,
            index=_index_out(index) if index else None,
            up=up,
            down=down,
            stocks=stocks,
        )

    def stock(self, ticker: str) -> StockDetailOut:
        name = next((s.name for s in self._store.stocks() if s.ticker == ticker), None)
        quotes = self._quotes([ticker]).get(ticker)
        if name is None or not quotes:
            raise UnknownStock(ticker)
        first = quotes[0].close
        what_if = [
            Quote(ticker, q.day, round_tnd(WHAT_IF_AMOUNT * q.close / first), 0) for q in quotes
        ]
        stock = _stock_out(ticker, name, quotes)
        compared = self._funds.compare(WHAT_IF_AMOUNT, what_if, is_sample=self._is_sample)
        return StockDetailOut(
            stock=stock,
            url=page_url(ticker),
            history=_points(quotes),
            low=min(q.close for q in quotes),
            high=max(q.close for q in quotes),
            worst_fall_rate=figures.worst_fall(quotes),
            comparison=None if stock.jump_day else compared,
            news=self.news(STOCK_NEWS, ticker),
        )

    def past(self, body: PastIn) -> PastOut:
        """What an amount, paid once or every month, became over the past periods."""
        index = self._quotes([INDEX]).get(INDEX, [])
        return past.replay(body, index, self._store.source(), self._funds)

    def index_curve(self) -> IndexCurveOut:
        return past.curve(self._quotes([INDEX]).get(INDEX, []), self._store.source())

    def news(self, limit: int, ticker: str | None = None) -> list[CompanyNewsOut]:
        return [CompanyNewsOut(**vars(n)) for n in self._store.news(limit, ticker)]

    def portfolio(self, orders: Sequence[OrderIn]) -> PortfolioOut:
        """Raises OrderError when an order cannot be carried out."""
        listed = {s.ticker for s in self._store.stocks()}  # the index is not for sale
        quotes = self._quotes([INDEX, *(o.ticker for o in orders)])
        done = core.replay(
            [core.Order(o.ticker, o.side, o.quantity, o.day) for o in orders],
            {t: q for t, q in quotes.items() if t in listed},
            [q.day for q in quotes.get(INDEX, ())],
        )
        values = [Quote("PORTFOLIO", day, value, 0) for day, value in done.history]
        return PortfolioOut(
            cash=done.cash,
            value=done.value,
            gain=done.gain,
            gain_rate=done.gain_rate,
            fees=done.fees,
            positions=[PositionOut(**vars(p)) for p in done.positions],
            trades=[
                TradeOut(**vars(t.order), price=t.price, fee=t.fee, total=t.total)
                for t in done.trades
            ],
            history=_points(values),
            comparison=self._funds.compare(core.START_CASH, values, is_sample=self._is_sample),
        )

    def alerts(self, alerts: Sequence[AlertIn]) -> list[AlertOut]:
        quotes = self._quotes(a.ticker for a in alerts)
        return [
            AlertOut(ticker=a.ticker, reached=_reached(a, quotes.get(a.ticker, ()))) for a in alerts
        ]

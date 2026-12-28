"""Shapes of the exchange pages at the HTTP boundary. Money is a decimal string, rates are
fractions ("0.05" = 5%)."""

import datetime as dt
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from backend.bourse.ilboursa import TICKER
from backend.bourse.portfolio import Side
from backend.calculator.schemas import AmountTND, Months

MAX_ORDERS = 150  # a request body holds 16 KB
MAX_ALERTS = 30
Ticker = Annotated[str, Field(pattern=f"^{TICKER}$")]


class PointOut(BaseModel):
    day: dt.date
    value: Decimal


class IndexOut(BaseModel):
    value: Decimal
    change_rate: Decimal | None
    year_change_rate: Decimal | None
    history: list[PointOut]


class StockOut(BaseModel):
    ticker: str
    name: str
    close: Decimal
    day: dt.date = Field(description="Last day this share was traded.")
    volume: int
    change_rate: Decimal | None = Field(description="Since its previous trading day.")
    year_change_rate: Decimal | None
    jump_day: dt.date | None  # last very large move: maybe a split, so no yearly gain


class ExchangeOut(BaseModel):
    session: dt.date | None = Field(description="Latest trading day; null before any download.")
    source: str
    start_cash: Decimal
    fee_rate: Decimal
    index: IndexOut | None
    up: list[str] = Field(description="Tickers with the largest rises of the session.")
    down: list[str]
    stocks: list[StockOut]


class CompanyNewsOut(BaseModel):
    title: str
    url: str
    published: dt.date
    source: str
    tickers: list[str]


class ComparisonOut(BaseModel):
    """The same amount left in the average bond fund (SICAV obligataire) over the same days."""

    start: dt.date
    end: dt.date
    amount: Decimal
    value: Decimal = Field(description="What the shares made of it.")
    fund_value: Decimal
    fund_count: int


class StockDetailOut(BaseModel):
    stock: StockOut
    url: str
    history: list[PointOut]
    low: Decimal
    high: Decimal
    worst_fall_rate: Decimal = Field(description="Largest fall from a peak over the period.")
    comparison: ComparisonOut | None
    news: list[CompanyNewsOut]


class OrderIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ticker: Ticker
    side: Side
    quantity: Annotated[int, Field(ge=1, le=1_000_000)]
    day: dt.date


class PortfolioIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    orders: Annotated[list[OrderIn], Field(max_length=MAX_ORDERS)]


class PositionOut(BaseModel):
    ticker: str
    quantity: int
    average_cost: Decimal
    price: Decimal
    value: Decimal
    gain: Decimal
    gain_rate: Decimal


class TradeOut(BaseModel):
    ticker: str
    side: Side
    quantity: int
    day: dt.date
    price: Decimal
    fee: Decimal
    total: Decimal


class PortfolioOut(BaseModel):
    cash: Decimal
    value: Decimal
    gain: Decimal
    gain_rate: Decimal
    fees: Decimal
    positions: list[PositionOut]
    trades: list[TradeOut]
    history: list[PointOut]
    comparison: ComparisonOut | None


class AlertIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ticker: Ticker
    side: Literal["above", "below"]
    price: Annotated[Decimal, Field(gt=0, le=1_000_000, decimal_places=3)]
    since: dt.date


class AlertsIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    alerts: Annotated[list[AlertIn], Field(max_length=MAX_ALERTS)]


class AlertOut(BaseModel):
    """`reached` is the first close at or beyond the price after `since`, if there was one."""

    ticker: str
    reached: PointOut | None


class PastIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    amount: AmountTND
    months: Months
    every_month: bool = Field(default=False, description="Pay `amount` every month, not once.")


class PastOutcomeOut(BaseModel):
    label: Literal["worst", "bad", "average", "good"]
    final_value: Decimal
    gain: Decimal
    return_rate: Decimal


class PastRowOut(BaseModel):
    """`index`: every price known. `index_common` and `funds`: only the days both have."""

    key: Literal["index", "index_common", "funds"]
    start: dt.date = Field(description="Start of the first period.")
    end: dt.date = Field(description="End of the last period.")
    window_count: int = Field(description="One period per trading day: they overlap.")
    separate_count: int = Field(description="Periods that fit one after the other.")
    losing_count: int = Field(description="Periods that ended below what was paid in.")
    worst: PastOutcomeOut
    outcomes: list[PastOutcomeOut] = Field(description="10th, 50th and 90th percentiles.")


class FeesOut(BaseModel):
    rate: Decimal = Field(description="Assumption, per order.")
    buy: Decimal
    sell: Decimal
    total: Decimal


class FallOut(BaseModel):
    rate: Decimal
    peak: dt.date
    low: dt.date
    recovered: dt.date | None


class PastOut(BaseModel):
    source: str
    reason: Literal["no_data", "too_short", "mixed_data"] | None = None
    paid_in: Decimal | None = None
    rows: list[PastRowOut] = []
    fees: FeesOut | None = None
    fall: FallOut | None = Field(
        default=None, description="Deepest fall of the index over its whole history."
    )


class IndexCurveOut(BaseModel):
    source: str
    points: list[PointOut]

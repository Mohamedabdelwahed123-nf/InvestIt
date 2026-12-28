"""HTTP routes of the exchange pages: prices, news, pretend portfolio and price alerts.

Nothing is stored: the browser sends its orders or alerts, the server computes and answers.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from backend.api.schemas import Envelope, ok
from backend.bourse.portfolio import OrderError
from backend.bourse.schemas import (
    AlertOut,
    AlertsIn,
    CompanyNewsOut,
    ExchangeOut,
    IndexCurveOut,
    PastIn,
    PastOut,
    PortfolioIn,
    PortfolioOut,
    StockDetailOut,
    Ticker,
)
from backend.bourse.service import BourseService, UnknownStock

router = APIRouter(prefix="/bourse", tags=["bourse"])


def _service(request: Request) -> BourseService:
    service: BourseService | None = request.app.state.resources.bourse
    if service is None:
        raise HTTPException(503, "The exchange data is not available.")
    return service


Service = Annotated[BourseService, Depends(_service)]


@router.get("")
def exchange(service: Service) -> Envelope[ExchangeOut]:
    """Latest session: index, largest moves and every listed share."""
    return ok(service.exchange())


@router.get("/index")
def index_curve(service: Service) -> Envelope[IndexCurveOut]:
    """The index over its whole history (up to ten years), thinned to be drawn."""
    return ok(service.index_curve())


@router.post("/past")
def past(body: PastIn, service: Service) -> Envelope[PastOut]:
    """An amount paid once or every month: bad, average and good results of the past periods."""
    return ok(service.past(body))


@router.get("/news")
def news(
    service: Service, limit: Annotated[int, Query(ge=1, le=100)] = 30
) -> Envelope[list[CompanyNewsOut]]:
    """Headlines about listed companies, newest first, with their source and link."""
    return ok(service.news(limit))


@router.get("/stocks/{ticker}")
def stock(ticker: Ticker, service: Service) -> Envelope[StockDetailOut]:
    """One share: price history, worst fall, comparison with bond funds and news."""
    try:
        return ok(service.stock(ticker))
    except UnknownStock as exc:
        raise HTTPException(404, "No such share.") from exc


@router.post("/portfolio")
def portfolio(body: PortfolioIn, service: Service) -> Envelope[PortfolioOut]:
    """Replay pretend orders at real closing prices. 409 when an order cannot be carried out."""
    try:
        return ok(service.portfolio(body.orders))
    except OrderError as exc:
        raise HTTPException(409, exc.code) from exc


@router.post("/alerts")
def alerts(body: AlertsIn, service: Service) -> Envelope[list[AlertOut]]:
    """For each alert, in order: the first close that reached the price, or null."""
    return ok(service.alerts(body.alerts))

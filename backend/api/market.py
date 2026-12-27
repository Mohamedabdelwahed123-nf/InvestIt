"""HTTP routes of the price watch: products and prices, news, votes and suggestions."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from backend.api.schemas import Envelope, ok
from backend.market.news_rules import Direction
from backend.market.schemas import (
    MarketOut,
    NewsOut,
    ProductId,
    SuggestionIn,
    SuggestionOut,
    VoteIn,
    VotesOut,
)
from backend.market.service import MarketService, UnknownProduct
from backend.market.store import SuggestionsFull

router = APIRouter(prefix="/market", tags=["market"])


def _service(request: Request) -> MarketService:
    service: MarketService | None = request.app.state.resources.market
    if service is None:
        raise HTTPException(503, "The price watch is not available.")
    return service


Service = Annotated[MarketService, Depends(_service)]


@router.get("")
def market(service: Service) -> Envelope[MarketOut]:
    """Followed products by category: last published price, history, season and votes."""
    return ok(service.market())


@router.get("/news")
def news(
    service: Service,
    direction: Annotated[Direction | None, Query()] = None,
    product: Annotated[ProductId | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
) -> Envelope[list[NewsOut]]:
    """Recent price headlines, newest first, each with its source and link."""
    try:
        return ok(service.news(direction=direction, product_id=product, limit=limit))
    except UnknownProduct as exc:
        raise HTTPException(404, "No such product.") from exc


@router.post("/votes")
def vote(body: VoteIn, service: Service) -> Envelope[VotesOut]:
    """Say what a price did in your shop. Voting again replaces your vote."""
    try:
        return ok(service.vote(body.product_id, body.voter_id, body.vote))
    except UnknownProduct as exc:
        raise HTTPException(404, "No such product.") from exc


@router.post("/suggestions")
def suggest(body: SuggestionIn, service: Service) -> Envelope[SuggestionOut]:
    """Ask for a missing product. The owner reviews it; it is never shown to other users."""
    try:
        service.suggest(body.name, body.category, body.voter_id)
    except UnknownProduct as exc:
        raise HTTPException(404, "No such category.") from exc
    except SuggestionsFull as exc:
        raise HTTPException(503, "Too many suggestions are waiting. Try later.") from exc
    return ok(SuggestionOut())

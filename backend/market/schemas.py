"""Shapes of the price watch at the HTTP boundary. Money and percents are decimal strings."""

import datetime as dt
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from backend.market.news import SourceKind
from backend.market.news_rules import Direction
from backend.market.store import Vote

VoterId = Annotated[
    str,
    Field(
        pattern=r"^[A-Za-z0-9_-]{16,64}$",
        description="Random id made by the browser (stored hashed): one live vote per product.",
    ),
]
ProductId = Annotated[str, Field(pattern=r"^[a-z_]{2,40}$")]
SuggestedName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=2, max_length=60),
    Field(pattern=r"^[\w' ,.()%/-]+$", description="Letters, digits and simple punctuation."),
]


class NameOut(BaseModel):
    fr: str
    en: str


class CategoryOut(BaseModel):
    id: str
    name: NameOut


class PricePointOut(BaseModel):
    period: str = Field(description="Month, YYYY-MM.")
    price_tnd: Decimal


class PriceOut(BaseModel):
    """`wholesale` = monthly mean at the Bir El Kassaa market; `official` = set by the State."""

    kind: Literal["wholesale", "official"]
    price_tnd: Decimal
    period: str
    previous_tnd: Decimal | None = Field(description="Same month one year earlier.")
    change_percent: Decimal | None
    source: str
    url: str


class SeasonOut(BaseModel):
    """What this product's price did in past years between the current month and the next."""

    direction: Literal["up", "down"]
    from_month: int
    to_month: int
    median_percent: Decimal
    years: int = Field(description="Past years observed; all of them moved this way.")


class VotesOut(BaseModel):
    up: int = 0
    down: int = 0
    same: int = 0
    missing: int = 0


class ProductOut(BaseModel):
    id: str
    category: str
    name: NameOut
    unit: NameOut
    price: PriceOut | None
    history: list[PricePointOut]
    season: SeasonOut | None
    votes: VotesOut
    news_count: int


class MarketOut(BaseModel):
    updated: dt.date | None = Field(description="Day the news were last collected.")
    vote_days: int
    news_days: int
    categories: list[CategoryOut]
    products: list[ProductOut]


class NewsOut(BaseModel):
    title: str
    summary: str
    url: str
    published: dt.date
    source: str
    kind: SourceKind
    language: str
    direction: Direction
    expected: bool
    products: list[str]


class VoteIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    product_id: ProductId
    voter_id: VoterId
    vote: Vote


class SuggestionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: SuggestedName
    category: ProductId
    voter_id: VoterId


class SuggestionOut(BaseModel):
    received: Literal[True] = True

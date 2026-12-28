"""Company news: headlines of public feeds, linked to the listed shares they name.

A short name such as STAR, SAH or ASSAD is also an ordinary word or a person's name, so it only
counts when the headline writes it in capitals.
"""

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date

from backend.bourse.ilboursa import SITE, Stock
from backend.market.news import NewsSource, RawItem, SourceKind
from backend.market.text import any_term, normalise

SOURCES = (
    NewsSource("IlBoursa", SourceKind.PRESS, f"{SITE}/sitemapnews"),
    NewsSource("Tustex", SourceKind.PRESS, "https://www.tustex.com/rss/bourse.xml"),
)
SHORT_NAME = 6
_SUFFIX = re.compile(r"\s*(?:\(.*\)|- SICA[FR]|(?:GROUP )?HOLDING)$")
_MARKET = any_term(
    ("bourse de tunis", "tunindex", "bvmt", "dividende", "dividendes", "introduction en bourse")
)


@dataclass(frozen=True)
class CompanyNews:
    title: str
    url: str
    published: date
    source: str
    tickers: tuple[str, ...] = ()


def _pattern(stock: Stock) -> tuple[re.Pattern[str], bool]:
    """(what to look for, whether capitals matter)."""
    name = _SUFFIX.sub("", stock.name)
    if len(name) <= SHORT_NAME:
        return re.compile(rf"(?<!\w){re.escape(name)}(?!\w)"), True
    return any_term([name]), False


def select(items: Iterable[RawItem], source: str, stocks: Sequence[Stock]) -> list[CompanyNews]:
    """Headlines that name a listed company or the exchange itself."""
    patterns = [(s.ticker, *_pattern(s)) for s in stocks]
    kept = []
    for item in items:
        plain = normalise(item.title)
        tickers = tuple(
            ticker
            for ticker, pattern, is_exact in patterns
            if pattern.search(item.title if is_exact else plain)
        )
        if tickers or _MARKET.search(plain):
            kept.append(CompanyNews(item.title, item.url, item.published, source, tickers))
    return kept

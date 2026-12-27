"""Price news from Tunisian radios, newspapers and the Ministry of Trade.

Only public feeds are read (RSS, Atom, Google News sitemaps), or for a site without any feed the
news pages that its robots.txt allows (`news_page`), and
only the headline, the feed's short summary, the date and the link are kept. `news_rules` sorts
the HEADLINE with fixed word rules. News about another country is dropped: some sites title
foreign news "Tunisie : ...". `expected` marks headlines about something announced or expected:
that is the source's claim, never Invesit's.
"""

import html
import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, date, datetime
from email.utils import parsedate_to_datetime
from enum import StrEnum
from urllib.parse import quote, urlsplit
from xml.etree.ElementTree import Element, ParseError  # types only: parsing is defused

from defusedxml import DefusedXmlException
from defusedxml.ElementTree import fromstring

from backend.market import news_rules
from backend.market.catalog import Catalog
from backend.market.news_rules import Direction
from backend.market.text import has_arabic, normalise

MAX_TITLE = 300
MAX_SUMMARY = 280


class SourceKind(StrEnum):
    GOVERNMENT = "government"
    RADIO = "radio"
    PRESS = "press"


@dataclass(frozen=True)
class NewsSource:
    name: str
    kind: SourceKind
    url: str
    has_pages: bool = False  # WordPress feeds: older items with ?paged=N
    is_web_page: bool = False  # no feed: read by `news_page`


_JAWHARA = "https://www.jawharafm.net/ar/rss/showRss/88/1/"  # its French feeds are abandoned
_DIWAN = "https://diwanfm.net/news/"
_GOV, _RADIO, _PRESS = SourceKind.GOVERNMENT, SourceKind.RADIO, SourceKind.PRESS
SOURCES = (
    NewsSource("Ministère du Commerce", _GOV, "https://www.commerce.gov.tn/feed"),
    NewsSource("Mosaïque FM", _RADIO, "https://www.mosaiquefm.net/fr/google-news.xml"),
    NewsSource("Mosaïque FM", _RADIO, "https://www.mosaiquefm.net/ar/google-news.xml"),
    NewsSource("Express FM", _RADIO, "https://radioexpressfm.com/fr/feed/", True),
    NewsSource("La Presse", _PRESS, "https://www.lapresse.tn/feed/", True),
    NewsSource("Business News", _PRESS, "https://www.businessnews.com.tn/feed/", True),
    NewsSource("Réalités", _PRESS, "https://www.realites.com.tn/feed/", True),
    NewsSource("African Manager", _PRESS, "https://africanmanager.com/feed/", True),
    NewsSource("Webdo", _PRESS, "https://www.webdo.tn/fr/feed/", True),
    NewsSource("Tunisie Numérique", _PRESS, "https://www.tunisienumerique.com/feed/", True),
    NewsSource("Tuniscope", _PRESS, "https://www.tuniscope.com/rss"),
    NewsSource("RTCI", _RADIO, "https://www.rtci.tn/articles/rss"),
    NewsSource("Jawhara FM", _RADIO, _JAWHARA + "2"),  # economy
    NewsSource("Jawhara FM", _RADIO, _JAWHARA + "17"),  # national
    NewsSource("Jawhara FM", _RADIO, _JAWHARA + "43"),  # society
    NewsSource("Diwan FM", _RADIO, _DIWAN + quote("اقتصاد"), is_web_page=True),  # economy
    NewsSource("Diwan FM", _RADIO, _DIWAN + quote("وطنية"), is_web_page=True),  # national
)


@dataclass(frozen=True)
class RawItem:
    title: str
    summary: str
    url: str
    published: date


@dataclass(frozen=True)
class NewsItem:
    title: str
    summary: str
    url: str
    published: date
    source: str
    kind: SourceKind
    language: str
    direction: Direction
    expected: bool
    products: tuple[str, ...]


def classify(raw: RawItem, source: NewsSource, catalog: Catalog) -> NewsItem | None:
    """The item with its products and direction, None when it is not price or supply news."""
    plain = normalise(raw.title)
    products = catalog.mentioned(raw.title)
    if not news_rules.is_price_or_supply_news(plain, names_a_product=bool(products)):
        return None
    if news_rules.is_foreign(plain) or news_rules.is_foreign(normalise(raw.summary)):
        return None
    return NewsItem(
        title=raw.title,
        summary=raw.summary,
        url=raw.url,
        published=raw.published,
        source=source.name,
        kind=source.kind,
        language="ar" if has_arabic(raw.title) else "fr",
        direction=news_rules.direction(plain),
        expected=news_rules.is_expected(plain),
        products=products,
    )


def select(raw: Iterable[RawItem], source: NewsSource, catalog: Catalog) -> list[NewsItem]:
    return [item for r in raw if (item := classify(r, source, catalog))]


def _local(tag: object) -> str:
    return str(tag).rsplit("}", 1)[-1]


def plain_text(value: str, limit: int) -> str:
    text = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", value)).split())
    return text if len(text) <= limit else text[: limit - 1].rsplit(" ", 1)[0] + "…"


def parse_date(value: str) -> date | None:
    try:
        return datetime.fromisoformat(value.strip()).date()
    except ValueError:
        pass
    try:
        return parsedate_to_datetime(value.strip()).date()
    except (ValueError, TypeError):
        return None


def _is_web_url(url: str) -> bool:
    parts = urlsplit(url)
    return parts.scheme in ("http", "https") and bool(parts.netloc)


def _first(fields: dict[str, str], *names: str) -> str:
    return next((fields[n] for n in names if n in fields), "")


def _item(node: Element) -> RawItem | None:
    fields: dict[str, str] = {}
    for child in node.iter():
        name = _local(child.tag)
        value = (child.text or "").strip() or (child.get("href", "") if name == "link" else "")
        if value:
            fields.setdefault(name, value)
    title = plain_text(_first(fields, "title"), MAX_TITLE)
    url = _first(fields, "link", "loc")
    published = parse_date(_first(fields, "pubDate", "publication_date", "published", "updated"))
    if not (title and published and _is_web_url(url)):
        return None
    summary = plain_text(_first(fields, "description", "summary"), MAX_SUMMARY)
    return RawItem(title, summary, url, published)


def parse_feed(content: bytes) -> list[RawItem]:
    """Items of an RSS, Atom or Google News sitemap document. Raises ValueError if unreadable."""
    try:
        root = fromstring(content.lstrip())
    except (ParseError, DefusedXmlException, UnicodeError, LookupError) as exc:
        raise ValueError(f"not a readable feed ({type(exc).__name__})") from exc
    nodes = (n for n in root.iter() if _local(n.tag) in ("item", "entry", "url"))
    today = datetime.now(UTC).date()
    return [i for n in nodes if (i := _item(n)) and (i.published - today).days <= 1]

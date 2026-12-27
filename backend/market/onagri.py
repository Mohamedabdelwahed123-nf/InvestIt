"""Official wholesale prices: ONAGRI's monthly report of the Bir El Kassaa market.

ONAGRI (Ministry of Agriculture) publishes one HTML table per month: for each product, the mean
price in millimes per kg this year and the year before, and the quantities. The table's own year
and month are trusted, never the link's title. A row whose printed change does not match its two
prices is dropped: better no price than a wrong one.
"""

import html
import re
import unicodedata
from dataclasses import dataclass
from decimal import Decimal

from backend.market.catalog import Catalog
from backend.market.text import normalise

SITE = "https://www.onagri.nat.tn"
LISTING_URL = SITE + "/search_3/fr/62?limit=100&page={page}"
SOURCE = "ONAGRI"
_OLD_SITE = re.compile(r"^https?://www\.onagri\.(?:nat\.)?tn/")
CHANGE_TOLERANCE = Decimal("1.5")  # the report rounds the change to a whole percent
ROW_CELLS = 8  # days, price change, price before, price now, qty change, before, now, name

_MONTHS = {
    normalise(name): number
    for names in (
        "جانفي فيفري مارس أفريل ماي جوان جويلية أوت سبتمبر أكتوبر نوفمبر ديسمبر",
        "janvier février mars avril mai juin juillet août septembre octobre novembre décembre",
    )
    for number, name in enumerate(names.split(), start=1)
}
_MONTH_WORD = re.compile("|".join(sorted(_MONTHS, key=len, reverse=True)))
_PARTIAL = re.compile(r"quinzaine|semaine|النصف|يوما|العشريه")
_LINK = re.compile(r'(?is)<a\s[^>]*href="([^"]+)"[^>]*>(.*?)</a>')
_REPORT = re.compile(r'(?i)href="([^"]*/uploads/[^"]*rapp[^"]*\.html)"')
_ROW = re.compile(r"(?is)<tr.*?</tr>")
_CELL = re.compile(r"(?is)<td.*?</td>")
_TAG = re.compile(r"<[^>]+>")
_YEAR = re.compile(r"^20\d\d$")
_PERCENT = re.compile(r"^(-?\d+)\s*%$")


@dataclass(frozen=True)
class ReportLink:
    period: str  # "2026-07", from the title: only used to choose what to download
    url: str


@dataclass(frozen=True)
class MarketPrice:
    product_id: str
    period: str
    millimes: int
    url: str
    source: str = SOURCE


def _clean(fragment: str) -> str:
    text = unicodedata.normalize("NFKC", html.unescape(_TAG.sub("", fragment)))
    return " ".join(text.replace("ـ", "").split())


def _absolute(url: str) -> str | None:
    """https URL on the ONAGRI site (also from its old address), None for a link elsewhere."""
    url = _OLD_SITE.sub(SITE + "/", url.strip())
    url = SITE + url if url.startswith("/") else url
    return url if url.startswith(SITE + "/") else None


def parse_listing(page: str) -> list[ReportLink]:
    """Full-month reports of one listing page, one link per month."""
    links: dict[str, ReportLink] = {}
    for href, label in _LINK.findall(page):
        title = normalise(_clean(label))
        year, month = re.search(r"20\d\d", title), _MONTH_WORD.search(title)
        url = _absolute(href)
        is_report = "bir el kassaa" in title or "الاسعار" in title
        if not (year and month and url and is_report) or _PARTIAL.search(title):
            continue
        period = f"{year.group()}-{_MONTHS[month.group()]:02d}"
        links.setdefault(period, ReportLink(period, url))
    return list(links.values())


def report_url(post_page: str, period: str) -> str | None:
    """The table inside a post page; some posts link several months, so the month must match."""
    urls = list(dict.fromkeys(u for raw in _REPORT.findall(post_page) if (u := _absolute(raw))))
    year, month = period.split("-")
    exact = [u for u in urls if re.search(rf"[-_/]0?{int(month)}[-_]{year}\.html$", u)]
    if exact:
        return exact[0]
    return urls[0] if len(urls) == 1 else None


def _number(cell: str) -> int | None:
    digits = cell.replace(" ", "")
    return int(digits) if digits.isascii() and digits.isdigit() else None


def _period(rows: list[list[str]]) -> tuple[int, int] | None:
    """(year, month) printed at the top of the table."""
    cells = [c for row in rows[:6] for c in row]
    years = [int(c) for c in cells if _YEAR.match(c)]
    months = [m for c in cells if (m := _MONTHS.get(normalise(c)))]
    return (years[0], months[0]) if years and months else None


def _row_prices(cells: list[str]) -> tuple[int, int, str] | None:
    """(last year, this year, name) of a full product row that passes its own check."""
    if len(cells) != ROW_CELLS:
        return None
    change, before, after = _PERCENT.match(cells[1]), _number(cells[2]), _number(cells[3])
    if not (change and before and after):
        return None
    computed = (Decimal(after) / Decimal(before) - 1) * 100
    if abs(computed - Decimal(change.group(1))) > CHANGE_TOLERANCE:
        return None
    return before, after, cells[-1]


def parse_report(page: str, url: str, catalog: Catalog) -> list[MarketPrice]:
    """Prices of known products for the report's month and the same month a year earlier."""
    rows = [
        cells
        for row in _ROW.findall(page)
        if (cells := [c for raw in _CELL.findall(row) if (c := _clean(raw))])
    ]
    when = _period(rows)
    if when is None:
        return []
    year, month = when
    prices: dict[tuple[str, str], MarketPrice] = {}
    for cells in rows:
        parsed = _row_prices(cells)
        product_id = catalog.from_onagri(parsed[2]) if parsed else None
        if parsed is None or product_id is None:
            continue
        before, after, _ = parsed
        for value, y in ((after, year), (before, year - 1)):
            period = f"{y}-{month:02d}"
            prices.setdefault((product_id, period), MarketPrice(product_id, period, value, url))
    return list(prices.values())

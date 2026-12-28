"""Read ilboursa.com: the list of listed shares and its CSV price downloads (closing prices).

The site offers these downloads to its visitors, three months at a time. The files are kept on
this computer only: the prices belong to their publishers, so ask them before a public launch.
"""

import csv
import html
import io
import re
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

SITE = "https://www.ilboursa.com"
STOCKS_URL = f"{SITE}/marches/aaz"
SOURCE = "IlBoursa"
INDEX = "PX1"  # Tunindex
MAX_MONTHS = 3  # calendar months in one download
TICKER = r"[A-Z0-9]{1,10}"

_INDICES = {INDEX, "TBIDX"}  # shares and bonds, listed among the shares
_ROW = re.compile(rf'<a href="(?:/marches/)?cotation_({TICKER})">([^<]+)</a></td>')
_TOKEN = re.compile(r'name="__RequestVerificationToken"[^>]*value="([^"]+)"')
_COLUMNS = ["symbole", "date", "ouverture", "haut", "bas", "cloture", "volume"]


@dataclass(frozen=True)
class Stock:
    ticker: str
    name: str


@dataclass(frozen=True)
class Quote:
    """One trading day of one share. Prices are Decimal dinars (points for the index)."""

    ticker: str
    day: date
    close: Decimal
    volume: int


def download_url(ticker: str) -> str:
    return f"{SITE}/marches/download/{ticker}"


def page_url(ticker: str) -> str:
    return f"{SITE}/marches/cotation_{ticker}"


def parse_stocks(page: str) -> list[Stock]:
    """Shares of the price table. Raises ValueError when the page has another layout."""
    rows = [(t, n) for t, n in _ROW.findall(page) if t not in _INDICES]  # not for sale
    names = {t: " ".join(html.unescape(n).split()) for t, n in rows}
    if not names:
        raise ValueError("no share found on the page")
    return [Stock(ticker, name) for ticker, name in names.items()]


def parse_token(page: str) -> str:
    """The form's one-time code. Raises ValueError when the form has changed."""
    found = _TOKEN.search(page)
    if not found:
        raise ValueError("no download form on the page")
    return html.unescape(found.group(1))


def _number(text: str) -> Decimal:
    return Decimal(text.replace("\xa0", "").replace(" ", "").replace(",", "."))


def _quote(row: dict[str, str], ticker: str) -> Quote | None:
    try:
        day = datetime.strptime(row["date"], "%d/%m/%Y").date()
        close, volume = _number(row["cloture"]), int(_number(row["volume"]))
    except (ValueError, OverflowError, InvalidOperation, TypeError, AttributeError):
        return None
    is_valid = row["symbole"] == ticker and close.is_finite() and close > 0 and volume >= 0
    return Quote(ticker, day, close, volume) if is_valid else None


# The page shown instead of a file when the share was not traded in the period.
_NO_TRADE = b"es disponibles pour les dates choisies"


def parse_csv(content: bytes, ticker: str) -> list[Quote]:
    """Daily prices of one downloaded file; unreadable lines are left out."""
    if _NO_TRADE in content:
        return []
    reader = csv.DictReader(io.StringIO(content.decode("utf-8-sig", "replace")), delimiter=";")
    if reader.fieldnames != _COLUMNS:
        raise ValueError("not a price file")
    return [q for row in reader if (q := _quote(row, ticker))]

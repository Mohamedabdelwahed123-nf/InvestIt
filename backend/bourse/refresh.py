"""Collect the exchange data: `uv run python -m backend.bourse.refresh` (or `make bourse`).

Downloads one year of closing prices the first time (about 20 minutes, a few seconds between two
requests), then only the missing days: running it again the same day asks for nothing. A share
that cannot be read is skipped; several failures in a row stop the run, because the site is then
probably down or refusing. Then ten years of the index alone, once (about 40 files), and the
company headlines.
"""

import argparse
import http.cookiejar
import logging
import sys
import time
import urllib.parse
import urllib.request
from collections.abc import Callable, Iterator, Mapping, Sequence
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Protocol

from backend.bourse import ilboursa, news
from backend.bourse.store import BourseStore
from backend.calculator.core.stats import months_before
from backend.config import get_settings
from backend.market.news import NewsSource, parse_feed

logger = logging.getLogger(__name__)

USER_AGENT = "educational-data-fetcher/0.1 (non-commercial)"
DELAY_SECONDS = 3.0
TIMEOUT_SECONDS = 60
MAX_BYTES = 5_000_000
FIRST_DAYS = 370
INDEX_MONTHS = 120  # long enough to hold bad years, not only the last good one
CLOSED_AT_HOUR = 17  # the market closes in the early afternoon; prices are final by then
MAX_FAILURES = 5
NEWS_DAYS = 90  # a feed can still carry articles that are years old
TUNIS = timezone(timedelta(hours=1))  # no summer time in Tunisia


class Site(Protocol):
    def get(self, url: str) -> bytes: ...

    def post(self, url: str, form: Mapping[str, str]) -> bytes: ...


class PoliteSite:  # pragma: no cover - network
    """One browser-like session (the download form needs its cookie), a pause between requests."""

    def __init__(self, delay: float = DELAY_SECONDS) -> None:
        cookies = urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
        self._opener = urllib.request.build_opener(cookies)
        self._delay, self._last = delay, 0.0

    def _open(self, url: str, data: bytes | None) -> bytes:
        time.sleep(max(0.0, self._delay - (time.monotonic() - self._last)))
        request = urllib.request.Request(url, data, {"User-Agent": USER_AGENT})  # noqa: S310
        try:
            with self._opener.open(request, timeout=TIMEOUT_SECONDS) as response:
                content = response.read(MAX_BYTES + 1)
        finally:
            self._last = time.monotonic()
        if len(content) > MAX_BYTES:
            raise OSError(f"larger than {MAX_BYTES} bytes")
        return content

    def get(self, url: str) -> bytes:
        return self._open(url, None)

    def post(self, url: str, form: Mapping[str, str]) -> bytes:
        return self._open(url, urllib.parse.urlencode(form).encode())


def last_close_day(now: datetime) -> date:
    """The last day whose closing price is final: today after the close, else yesterday."""
    local = now.astimezone(TUNIS)
    return local.date() - timedelta(days=0 if local.hour >= CLOSED_AT_HOUR else 1)


def periods(start: date, end: date) -> Iterator[tuple[date, date]]:
    """Cut a period into downloads the site accepts: at most three calendar months each."""
    while start <= end:
        months = start.year * 12 + start.month - 1 + ilboursa.MAX_MONTHS
        next_start = date(months // 12, months % 12 + 1, 1)
        yield start, min(next_start - timedelta(days=1), end)
        start = next_start


def quarter_start(day: date) -> date:
    return date(day.year, day.month - (day.month - 1) % 3, 1)


def _token(site: Site) -> str:
    form_page = site.get(ilboursa.download_url(ilboursa.INDEX)).decode("utf-8", "replace")
    return ilboursa.parse_token(form_page)


def _download(
    site: Site, store: BourseStore, token: str, ticker: str, since: date, to: date
) -> int:
    form = {
        "dtFrom": since.isoformat(),
        "dtTo": to.isoformat(),
        "__RequestVerificationToken": token,
    }
    content = site.post(ilboursa.download_url(ticker), form)
    return store.save_quotes(ilboursa.parse_csv(content, ticker))


def _refresh_share(
    site: Site, store: BourseStore, token: str, ticker: str, start: date, until: date
) -> int:
    saved = 0
    for since, to in periods(start, until):
        saved += _download(site, store, token, ticker, since, to)
        store.set_checked(ticker, to)
    return saved


def refresh_quotes(site: Site, store: BourseStore, until: date) -> tuple[int, list[str]]:
    """(prices saved, shares not read). The index comes first: it gives the trading days."""
    stocks = ilboursa.parse_stocks(site.get(ilboursa.STOCKS_URL).decode("utf-8", "replace"))
    store.save_stocks(stocks)
    checked = store.checked()
    tickers = [ilboursa.INDEX, *(s.ticker for s in stocks)]
    waiting = [t for t in tickers if checked.get(t, date.min) < until]
    if not waiting:
        return 0, []
    token = _token(site)
    saved, failed, in_a_row = 0, [], 0
    first = until - timedelta(days=FIRST_DAYS)
    for ticker in waiting:
        start = checked[ticker] + timedelta(days=1) if ticker in checked else first
        try:
            saved += _refresh_share(site, store, token, ticker, start, until)
            in_a_row = 0
        except (OSError, ValueError) as exc:
            logger.warning("%s: not read (%s)", ticker, exc)
            failed.append(ticker)
            in_a_row += 1
        if in_a_row >= MAX_FAILURES:
            logger.warning("Too many failures in a row: stopped. Try again later.")
            break
    return saved, failed


def refresh_index_history(site: Site, store: BourseStore, until: date) -> int:
    """Complete the index backwards to ten years, once; prices saved.

    Newest period first: after an interruption the days already read have no hole, and the next
    run goes on from there. Calendar quarters, because the site refuses 90 days or more across
    New Year. Raises OSError or ValueError when the site cannot be read.
    """
    since, wanted = store.index_since(), quarter_start(months_before(until, INDEX_MONTHS))
    if since is None or since <= wanted:
        return 0
    token, saved = _token(site), 0
    for start, end in reversed(list(periods(wanted, since - timedelta(days=1)))):
        saved += _download(site, store, token, ilboursa.INDEX, start, end)
        store.set_index_since(start)
    return saved


def refresh_news(
    get: Callable[[str], bytes],
    store: BourseStore,
    today: date,
    sources: Sequence[NewsSource] = news.SOURCES,
) -> tuple[int, list[str]]:
    """(headlines kept, sources not read). A failing source stops only itself."""
    oldest = today - timedelta(days=NEWS_DAYS)
    stocks, kept, failed = store.stocks(), 0, []
    for source in sources:
        try:
            items = [i for i in parse_feed(get(source.url)) if i.published >= oldest]
        except (OSError, ValueError) as exc:
            logger.warning("%s: not read (%s)", source.name, exc)
            failed.append(source.name)
            continue
        kept += store.save_news(news.select(items, source.name, stocks))
    return kept, failed


def main(argv: Sequence[str] | None = None) -> int:  # pragma: no cover - network
    parser = argparse.ArgumentParser(description="Collect closing prices and company news.")
    parser.add_argument("--db", type=Path, default=None, help="defaults to BOURSE_DB")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s", stream=sys.stderr)
    store, site = BourseStore(args.db or get_settings().bourse_db), PoliteSite()
    until = last_close_day(datetime.now(TUNIS))
    try:
        saved, failed = refresh_quotes(site, store, until)
        print(f"Exchange: {saved} prices saved. Not read: {', '.join(failed) or 'none'}.")
        print(f"Ten years of the index: {refresh_index_history(site, store, until)} days added.")
    except (OSError, ValueError) as exc:
        print(f"IlBoursa could not be read: {exc}")
    kept, failed = refresh_news(site.get, store, datetime.now(TUNIS).date())
    print(f"Company news: {kept} headlines kept. Not read: {', '.join(failed) or 'none'}.")
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())

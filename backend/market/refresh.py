"""Collect the price watch's data: `uv run python -m backend.market.refresh`.

Reads the news feeds, then the ONAGRI monthly reports not stored yet, a few seconds apart. Each
source fails alone: a site that is down is reported and the others are still read. Run it every
few hours (the feeds only hold the latest articles); `--pages 10` also reads older articles.
`--suggestions` lists the products users asked for.
"""

import argparse
import logging
import sys
import urllib.request
from collections.abc import Iterable, Sequence
from datetime import date
from pathlib import Path

from backend.config import get_settings
from backend.data.cmf_fetch import USER_AGENT, Client, PoliteClient
from backend.market import onagri
from backend.market.catalog import Catalog, get_catalog
from backend.market.news import SOURCES, NewsSource, parse_feed, select
from backend.market.news_page import parse_page
from backend.market.store import MarketStore

logger = logging.getLogger(__name__)

NEWS_DELAY_SECONDS = 2.0
REPORT_DELAY_SECONDS = 4.0
TIMEOUT_SECONDS = 120  # the Ministry of Trade's feed is 5 MB on a slow server
MAX_BYTES = 15_000_000
LISTING_PAGES = 2
OLDEST_REPORT = "2021-10"  # earlier reports use another layout


def _open(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})  # noqa: S310
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:  # noqa: S310
        content = response.read(MAX_BYTES + 1)
    if len(content) > MAX_BYTES:
        raise OSError(f"larger than {MAX_BYTES} bytes")
    return content


def _page_urls(source: NewsSource, pages: int) -> Iterable[str]:
    yield source.url
    if source.has_pages:
        yield from (f"{source.url}?paged={n}" for n in range(2, pages + 1))


def refresh_news(
    client: Client,
    store: MarketStore,
    catalog: Catalog,
    sources: Sequence[NewsSource] = SOURCES,
    pages: int = 1,
) -> tuple[int, list[str]]:
    """(headlines kept, sources that could not be read). A failing source stops only itself."""
    kept, failed = 0, []
    for source in sources:
        parse = parse_page if source.is_web_page else parse_feed
        for url in _page_urls(source, pages):
            try:
                items = parse(client.get(url))
            except (OSError, ValueError) as exc:
                logger.warning("%s: not read (%s) %s", source.name, exc, url)
                failed.append(source.name)
                break
            kept += store.save_news(select(items, source, catalog))
    if len(failed) < len(sources):
        store.set_updated(date.today())
    return kept, failed


def _text(client: Client, url: str) -> str:
    return client.get(url).decode("utf-8", "replace")


def _report(client: Client, link: onagri.ReportLink, catalog: Catalog) -> list[onagri.MarketPrice]:
    """Prices of one monthly report, following its post page when the link is one."""
    url: str | None = link.url
    if not link.url.endswith(".html"):
        url = onagri.report_url(_text(client, link.url), link.period)
    return onagri.parse_report(_text(client, url), url, catalog) if url else []


def refresh_prices(
    client: Client, store: MarketStore, catalog: Catalog, since: str = OLDEST_REPORT
) -> int:
    """Store the monthly reports not read yet, newest first. Returns how many had prices."""
    links: dict[str, onagri.ReportLink] = {}
    for page in range(1, LISTING_PAGES + 1):
        for link in onagri.parse_listing(_text(client, onagri.LISTING_URL.format(page=page))):
            links.setdefault(link.period, link)
    known, added = store.report_periods(), 0
    for period in sorted(links.keys() - known, reverse=True):
        if period < since:
            break
        try:
            prices = _report(client, links[period], catalog)
        except OSError as exc:
            logger.warning("ONAGRI %s: not read (%s)", period, exc)
            continue
        if not prices:  # not stored as read: it is tried again next time
            logger.warning("ONAGRI %s: no price table found", period)
            continue
        store.save_report(period, prices)
        added += 1
        logger.info("ONAGRI %s: %d prices", period, len(prices))
    return added


def main(argv: Sequence[str] | None = None) -> int:  # pragma: no cover - network
    parser = argparse.ArgumentParser(description="Collect price news and official market prices.")
    parser.add_argument("--db", type=Path, default=None, help="defaults to MARKET_DB")
    parser.add_argument("--pages", type=int, default=1, help="feed pages to read per site")
    parser.add_argument("--news-only", action="store_true")
    parser.add_argument("--suggestions", action="store_true", help="list products users asked for")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s", stream=sys.stderr)
    store, catalog = MarketStore(args.db or get_settings().market_db), get_catalog()
    if args.suggestions:
        for name, category, count in store.suggestions():
            print(f"{count:4}  {category:12} {name}")
        return 0
    kept, failed = refresh_news(
        PoliteClient(_open, NEWS_DELAY_SECONDS), store, catalog, pages=args.pages
    )
    print(f"News: {kept} headlines kept. Not read: {', '.join(failed) or 'none'}.")
    if not args.news_only:
        try:
            added = refresh_prices(PoliteClient(_open, REPORT_DELAY_SECONDS), store, catalog)
        except OSError as exc:
            print(f"ONAGRI could not be reached: {exc}")
            return 1
        print(f"Market prices: {added} new monthly reports.")
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())

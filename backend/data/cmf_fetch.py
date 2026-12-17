"""Download the CMF daily NAV workbooks ("valeurs liquidatives des titres OPCVM"), politely.

The Conseil du Marché Financier publishes one Excel workbook per business day on
https://www.cmf.tn/?q=valeurs-liquidatives-des-titres-opcvm (paged listing, newest first).
This module walks the listing back to a start date and saves each workbook once in a local cache
(`backend/data/raw/cmf_vl/`, git-ignored), waiting the 10 seconds the site's robots.txt asks
for between requests. Run: `uv run python -m backend.data.cmf_fetch --since 2023-12-01`.
Reading the workbooks is `backend/data/cmf_vl.py`.
"""

import argparse
import html
import logging
import re
import sys
import time
import urllib.request
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Protocol

logger = logging.getLogger(__name__)

LISTING_URL = "https://www.cmf.tn/?q=valeurs-liquidatives-des-titres-opcvm&page={page}"
CRAWL_DELAY_SECONDS = 10.0  # Crawl-delay in https://www.cmf.tn/robots.txt
USER_AGENT = "invesit-data-fetcher/0.1 (educational, non-commercial)"
RAW_DIR = Path(__file__).resolve().parent / "raw" / "cmf_vl"
MAX_PAGES = 400
DEFAULT_YEARS = 3

MONTHS = {
    "janvier": 1, "fevrier": 2, "mars": 3, "avril": 4, "mai": 5, "juin": 6, "juillet": 7,
    "aout": 8, "septembre": 9, "octobre": 10, "novembre": 11, "decembre": 12,
}  # fmt: skip
_ACCENTS = str.maketrans("éèêëàâäîïôöûüç", "eeeeaaaiioouuc")
_TITLE = re.compile(r"Valeurs liquidatives du\s+(\d{1,2})\s+([^\s<]+)\s+(\d{4})", re.I)
_WORKBOOK = re.compile(r"""href=["']?(https?://[^\s"'>]+\.xlsx?)(?=[\s"'>])""", re.I)


@dataclass(frozen=True)
class DailyFile:
    day: date
    url: str

    @property
    def filename(self) -> str:
        suffix = ".xlsx" if self.url.lower().endswith(".xlsx") else ".xls"
        return f"vl_{self.day.isoformat()}{suffix}"


class Client(Protocol):
    def get(self, url: str) -> bytes: ...


def _month(word: str) -> int | None:
    return MONTHS.get(word.lower().translate(_ACCENTS))


def parse_listing(page_html: str) -> list[DailyFile]:
    """Daily entries of one listing page, newest first; entries without a workbook are skipped."""
    text = html.unescape(page_html)
    titles = list(_TITLE.finditer(text))
    files = []
    for i, title in enumerate(titles):
        end = titles[i + 1].start() if i + 1 < len(titles) else len(text)
        link = _WORKBOOK.search(text, title.end(), end)
        month = _month(title.group(2))
        if link is None or month is None:
            continue
        try:
            day = date(int(title.group(3)), month, int(title.group(1)))
        except ValueError:
            continue
        files.append(DailyFile(day, link.group(1)))
    return files


def _urlopen(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})  # noqa: S310
    with urllib.request.urlopen(request, timeout=60) as response:  # noqa: S310 (https only)
        return response.read()


class PoliteClient:
    """GET with at least `delay` seconds between two requests."""

    def __init__(
        self,
        opener: Callable[[str], bytes] = _urlopen,
        delay: float = CRAWL_DELAY_SECONDS,
        monotonic: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._opener, self._delay = opener, delay
        self._monotonic, self._sleep = monotonic, sleep
        self._last: float | None = None

    def get(self, url: str) -> bytes:
        if self._last is not None:
            wait = self._delay - (self._monotonic() - self._last)
            if wait > 0:
                self._sleep(wait)
        try:
            return self._opener(url)
        finally:
            self._last = self._monotonic()


def discover(client: Client, since: date, max_pages: int = MAX_PAGES) -> list[DailyFile]:
    """Every daily workbook from today back to `since` (newest first)."""
    found: list[DailyFile] = []
    for page in range(max_pages):
        entries = parse_listing(
            client.get(LISTING_URL.format(page=page)).decode("utf-8", "replace")
        )
        if not entries:
            break
        found += [e for e in entries if e.day >= since]
        logger.info("listing page %d: down to %s", page, entries[-1].day)
        if entries[-1].day <= since:
            break
    return found


def download(client: Client, files: Sequence[DailyFile], raw_dir: Path) -> tuple[int, int]:
    """Save each workbook not cached yet. Returns (downloaded, already cached)."""
    raw_dir.mkdir(parents=True, exist_ok=True)
    got = skipped = 0
    for daily in files:
        target = raw_dir / daily.filename
        if target.exists():
            skipped += 1
            continue
        try:
            content = client.get(daily.url)
        except OSError as exc:
            logger.warning("%s: not downloaded (%s)", daily.day, exc)
            continue
        target.write_bytes(content)
        got += 1
        logger.info("%s: saved %s", daily.day, target.name)
    return got, skipped


def main(argv: Sequence[str] | None = None) -> int:  # pragma: no cover - network
    parser = argparse.ArgumentParser(description="Download the CMF daily NAV workbooks.")
    default_since = date.today() - timedelta(days=365 * DEFAULT_YEARS)
    parser.add_argument("--since", type=date.fromisoformat, default=default_since)
    parser.add_argument("--raw-dir", type=Path, default=RAW_DIR)
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s", stream=sys.stdout)
    client = PoliteClient()
    try:
        files = discover(client, args.since)
    except OSError as exc:
        print(f"The CMF site could not be reached: {exc}")
        return 1
    got, skipped = download(client, files, args.raw_dir)
    print(f"{len(files)} daily files since {args.since}: {got} downloaded, {skipped} cached.")
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())

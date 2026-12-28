"""Local storage of the exchange data: one SQLite file with public prices and headlines only.

Nothing about the users is stored: a pretend portfolio lives in its owner's browser.
"""

import sqlite3
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from datetime import date
from decimal import Decimal
from pathlib import Path

from backend.bourse.ilboursa import INDEX, SOURCE, Quote, Stock
from backend.bourse.news import CompanyNews

_SCHEMA = """
CREATE TABLE IF NOT EXISTS stocks (ticker TEXT PRIMARY KEY, name TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS quotes (
    ticker TEXT NOT NULL, day TEXT NOT NULL, close TEXT NOT NULL, volume INTEGER NOT NULL,
    PRIMARY KEY (ticker, day));
CREATE TABLE IF NOT EXISTS checked (ticker TEXT PRIMARY KEY, day TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS news (
    url TEXT PRIMARY KEY, title TEXT NOT NULL, published TEXT NOT NULL, source TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS news_tickers (
    url TEXT NOT NULL, ticker TEXT NOT NULL, PRIMARY KEY (url, ticker));
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""
_ALL_NEWS = "SELECT * FROM news ORDER BY published DESC, url LIMIT ?"
_ONE_COMPANY = (
    "SELECT n.* FROM news n JOIN news_tickers t ON t.url = n.url AND t.ticker = ? "
    "ORDER BY n.published DESC, n.url LIMIT ?"
)


def _quote(row: sqlite3.Row) -> Quote:
    day, close = date.fromisoformat(row["day"]), Decimal(row["close"])
    return Quote(row["ticker"], day, close, row["volume"])


class BourseStore:
    def __init__(self, path: Path) -> None:
        self._path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self._open() as db:
            db.executescript(_SCHEMA)

    @contextmanager
    def _open(self) -> Iterator[sqlite3.Connection]:
        """One short connection per operation: safe with threads and with the collector."""
        db = sqlite3.connect(self._path, timeout=15)
        db.row_factory = sqlite3.Row
        try:
            with db:  # commit, or roll back on error
                yield db
        finally:
            db.close()

    # --- Shares and prices ---
    def save_stocks(self, stocks: Iterable[Stock], source: str = SOURCE) -> None:
        with self._open() as db:
            rows = [(s.ticker, s.name) for s in stocks]
            db.executemany("INSERT OR REPLACE INTO stocks VALUES (?, ?)", rows)
            db.execute("INSERT OR REPLACE INTO meta VALUES ('source', ?)", (source,))

    def stocks(self) -> list[Stock]:
        with self._open() as db:
            rows = db.execute("SELECT * FROM stocks ORDER BY name")
            return [Stock(r["ticker"], r["name"]) for r in rows]

    def source(self) -> str:
        with self._open() as db:
            row = db.execute("SELECT value FROM meta WHERE key = 'source'").fetchone()
        return row["value"] if row else SOURCE

    def save_quotes(self, quotes: Iterable[Quote]) -> int:
        rows = [(q.ticker, q.day.isoformat(), str(q.close), q.volume) for q in quotes]
        with self._open() as db:
            db.executemany("INSERT OR REPLACE INTO quotes VALUES (?, ?, ?, ?)", rows)
        return len(rows)

    def quotes(self, tickers: Iterable[str] | None = None) -> dict[str, list[Quote]]:
        """Price history by share, oldest day first; every share when `tickers` is None."""
        out: dict[str, list[Quote]] = {}
        with self._open() as db:
            if tickers is None:
                rows = [_quote(r) for r in db.execute("SELECT * FROM quotes ORDER BY ticker, day")]
            else:
                one = "SELECT * FROM quotes WHERE ticker = ? ORDER BY day"
                rows = [_quote(r) for t in sorted(set(tickers)) for r in db.execute(one, (t,))]
        for quote in rows:
            out.setdefault(quote.ticker, []).append(quote)
        return out

    # --- What was already downloaded ---
    def checked(self) -> dict[str, date]:
        """Last day covered by a download, by share."""
        with self._open() as db:
            rows = db.execute("SELECT * FROM checked")
            return {r["ticker"]: date.fromisoformat(r["day"]) for r in rows}

    def set_checked(self, ticker: str, day: date) -> None:
        with self._open() as db:
            db.execute("INSERT OR REPLACE INTO checked VALUES (?, ?)", (ticker, day.isoformat()))

    def index_since(self) -> date | None:
        """First day already asked for the index; its first price before any longer download."""
        with self._open() as db:
            row = db.execute("SELECT value FROM meta WHERE key = 'index_since'").fetchone()
            if row is None:
                query = "SELECT MIN(day) AS value FROM quotes WHERE ticker = ?"
                row = db.execute(query, (INDEX,)).fetchone()
        return date.fromisoformat(row["value"]) if row["value"] else None

    def set_index_since(self, day: date) -> None:
        with self._open() as db:
            db.execute("INSERT OR REPLACE INTO meta VALUES ('index_since', ?)", (day.isoformat(),))

    # --- News ---
    def save_news(self, items: Iterable[CompanyNews]) -> int:
        items = list(items)
        with self._open() as db:
            for i in items:
                row = (i.url, i.title, i.published.isoformat(), i.source)
                db.execute("INSERT OR REPLACE INTO news VALUES (?, ?, ?, ?)", row)
                db.execute("DELETE FROM news_tickers WHERE url = ?", (i.url,))
                links = [(i.url, t) for t in i.tickers]
                db.executemany("INSERT INTO news_tickers VALUES (?, ?)", links)
        return len(items)

    def news(self, limit: int, ticker: str | None = None) -> list[CompanyNews]:
        """Headlines, newest first; only those naming one company when `ticker` is given."""
        links: dict[str, list[str]] = {}
        with self._open() as db:
            for r in db.execute("SELECT * FROM news_tickers ORDER BY ticker"):
                links.setdefault(r["url"], []).append(r["ticker"])
            query = (_ALL_NEWS, (limit,)) if ticker is None else (_ONE_COMPANY, (ticker, limit))
            rows = db.execute(*query).fetchall()
        return [
            CompanyNews(
                title=r["title"],
                url=r["url"],
                published=date.fromisoformat(r["published"]),
                source=r["source"],
                tickers=tuple(links.get(r["url"], ())),
            )
            for r in rows
        ]

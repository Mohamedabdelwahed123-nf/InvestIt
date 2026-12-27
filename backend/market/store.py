"""Local storage of the price watch: one SQLite file, no server and no Docker needed.

Holds public prices and headlines, plus votes. A vote is anonymous: only a hash of the random id
the browser made up is stored, never a name, an address or an IP.
"""

import hashlib
import json
import sqlite3
from collections.abc import Iterable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from datetime import date
from enum import StrEnum
from pathlib import Path

from backend.market.news import NewsItem, SourceKind
from backend.market.news_rules import Direction
from backend.market.onagri import MarketPrice

MAX_PENDING_SUGGESTIONS = 1000

_SCHEMA = """
CREATE TABLE IF NOT EXISTS prices (
    product_id TEXT NOT NULL, period TEXT NOT NULL, millimes INTEGER NOT NULL,
    source TEXT NOT NULL, url TEXT NOT NULL, PRIMARY KEY (product_id, period));
CREATE TABLE IF NOT EXISTS reports (period TEXT PRIMARY KEY, price_count INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS news (
    url TEXT PRIMARY KEY, title TEXT NOT NULL, summary TEXT NOT NULL, published TEXT NOT NULL,
    source TEXT NOT NULL, kind TEXT NOT NULL, language TEXT NOT NULL, direction TEXT NOT NULL,
    expected INTEGER NOT NULL, products TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS news_published ON news (published DESC);
CREATE TABLE IF NOT EXISTS votes (
    product_id TEXT NOT NULL, voter TEXT NOT NULL, vote TEXT NOT NULL, day TEXT NOT NULL,
    PRIMARY KEY (product_id, voter));
CREATE TABLE IF NOT EXISTS suggestions (
    name TEXT NOT NULL, category TEXT NOT NULL, voter TEXT NOT NULL, day TEXT NOT NULL,
    PRIMARY KEY (name, voter));
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""


class Vote(StrEnum):
    UP = "up"
    DOWN = "down"
    SAME = "same"
    MISSING = "missing"  # not found in the shops


class SuggestionsFull(RuntimeError):
    """Too many suggestions wait for a review; new ones are refused."""


def _anonymous(voter_id: str) -> str:
    return hashlib.sha256(voter_id.encode()).hexdigest()


def _news_item(row: sqlite3.Row) -> NewsItem:
    return NewsItem(
        title=row["title"],
        summary=row["summary"],
        url=row["url"],
        published=date.fromisoformat(row["published"]),
        source=row["source"],
        kind=SourceKind(row["kind"]),
        language=row["language"],
        direction=Direction(row["direction"]),
        expected=bool(row["expected"]),
        products=tuple(json.loads(row["products"])),
    )


class MarketStore:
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

    # --- Prices ---
    def save_report(self, period: str, prices: Iterable[MarketPrice]) -> int:
        """Store one monthly report. A price already known is kept (first writer wins)."""
        rows = [(p.product_id, p.period, p.millimes, p.source, p.url) for p in prices]
        with self._open() as db:
            db.executemany("INSERT OR IGNORE INTO prices VALUES (?, ?, ?, ?, ?)", rows)
            db.execute("INSERT OR REPLACE INTO reports VALUES (?, ?)", (period, len(rows)))
        return len(rows)

    def report_periods(self) -> set[str]:
        with self._open() as db:
            return {r["period"] for r in db.execute("SELECT period FROM reports")}

    def prices(self) -> dict[str, list[MarketPrice]]:
        """Price history by product, oldest month first."""
        out: dict[str, list[MarketPrice]] = {}
        with self._open() as db:
            for r in db.execute("SELECT * FROM prices ORDER BY product_id, period"):
                price = MarketPrice(
                    r["product_id"], r["period"], r["millimes"], r["url"], r["source"]
                )
                out.setdefault(price.product_id, []).append(price)
        return out

    # --- News ---
    def save_news(self, items: Iterable[NewsItem]) -> int:
        """Insert or re-classify headlines (the link is the key). Returns how many were given."""
        rows = [
            (
                i.url,
                i.title,
                i.summary,
                i.published.isoformat(),
                i.source,
                i.kind.value,
                i.language,
                i.direction.value,
                int(i.expected),
                json.dumps(i.products),
            )
            for i in items
        ]
        with self._open() as db:
            db.executemany(
                "INSERT OR REPLACE INTO news VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", rows
            )
        return len(rows)

    def news(self, since: date) -> list[NewsItem]:
        """Headlines since a day, newest first."""
        query = "SELECT * FROM news WHERE published >= ? ORDER BY published DESC, url"
        with self._open() as db:
            return [_news_item(r) for r in db.execute(query, (since.isoformat(),))]

    # --- Votes and suggestions ---
    def vote(self, product_id: str, voter_id: str, vote: Vote, day: date) -> None:
        """One live vote per voter and product: voting again replaces it."""
        row = (product_id, _anonymous(voter_id), vote.value, day.isoformat())
        with self._open() as db:
            db.execute("INSERT OR REPLACE INTO votes VALUES (?, ?, ?, ?)", row)

    def tallies(self, since: date) -> Mapping[str, Mapping[Vote, int]]:
        query = (
            "SELECT product_id, vote, COUNT(*) AS n FROM votes WHERE day >= ? "
            "GROUP BY product_id, vote"
        )
        out: dict[str, dict[Vote, int]] = {}
        with self._open() as db:
            for r in db.execute(query, (since.isoformat(),)):
                out.setdefault(r["product_id"], {})[Vote(r["vote"])] = r["n"]
        return out

    def suggest(self, name: str, category: str, voter_id: str, day: date) -> None:
        row = (name, category, _anonymous(voter_id), day.isoformat())
        with self._open() as db:
            count = db.execute("SELECT COUNT(*) AS n FROM suggestions").fetchone()["n"]
            if count >= MAX_PENDING_SUGGESTIONS:
                raise SuggestionsFull
            db.execute("INSERT OR IGNORE INTO suggestions VALUES (?, ?, ?, ?)", row)

    def suggestions(self) -> Sequence[tuple[str, str, int]]:
        """(name, category, how many people asked), most wanted first. For the owner only."""
        query = (
            "SELECT name, category, COUNT(*) AS n FROM suggestions "
            "GROUP BY name, category ORDER BY n DESC, name"
        )
        with self._open() as db:
            return [(r["name"], r["category"], r["n"]) for r in db.execute(query)]

    # --- When the news were last collected ---
    def set_updated(self, day: date) -> None:
        with self._open() as db:
            db.execute("INSERT OR REPLACE INTO meta VALUES ('news_updated', ?)", (day.isoformat(),))

    def updated(self) -> date | None:
        with self._open() as db:
            row = db.execute("SELECT value FROM meta WHERE key = 'news_updated'").fetchone()
        return date.fromisoformat(row["value"]) if row else None

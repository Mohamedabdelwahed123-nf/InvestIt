"""Copy the price watch, votes included, to a file: `python -m backend.market.backup > copy.db`.

The copy is made in memory from a consistent read, so the site can keep running and nothing is
left on the server's disk.
"""

import sqlite3
import sys
from contextlib import closing
from pathlib import Path

from backend.config import get_settings


def snapshot(db: Path) -> bytes:
    """The whole database, as the bytes of a SQLite file."""
    if not db.is_file():
        raise FileNotFoundError(f"no database at {db}")
    with closing(sqlite3.connect(db)) as source, closing(sqlite3.connect(":memory:")) as copy:
        source.backup(copy)
        return copy.serialize()


if __name__ == "__main__":  # pragma: no cover
    sys.stdout.buffer.write(snapshot(get_settings().market_db))

"""The copy of the votes can be opened again."""

import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from backend.market.backup import snapshot


def test_the_copy_holds_the_same_rows_while_the_site_uses_the_original(tmp_path: Path) -> None:
    original, copy = tmp_path / "market.db", tmp_path / "copy.db"
    with closing(sqlite3.connect(original)) as db:
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("CREATE TABLE votes (product TEXT)")
        db.execute("INSERT INTO votes VALUES ('tomate')")
        db.commit()
        copy.write_bytes(snapshot(original))
    with closing(sqlite3.connect(copy)) as db:
        assert db.execute("SELECT product FROM votes").fetchall() == [("tomate",)]


def test_a_missing_database_is_an_error_not_an_empty_copy(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        snapshot(tmp_path / "missing.db")
    assert not (tmp_path / "missing.db").exists()

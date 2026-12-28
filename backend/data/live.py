"""Fund prices read from files that a daily job replaces while the API is running."""

from collections.abc import Callable
from datetime import date
from pathlib import Path

from backend.db.domain import Category, Fund, NavPoint
from backend.db.repository import FundRepository


class LiveRepository:
    """A `FundRepository` that loads its files again once they have changed."""

    def __init__(self, watched: Path, load: Callable[[], FundRepository]) -> None:
        self._watched, self._load = watched, load
        self._version = self._changed_at()
        self._current = load()

    def _changed_at(self) -> int | None:
        try:
            return self._watched.stat().st_mtime_ns
        except FileNotFoundError:
            return None

    def current(self) -> FundRepository:
        version = self._changed_at()
        if version is not None and version != self._version:
            self._current, self._version = self._load(), version
        return self._current

    def list_funds(self) -> list[Fund]:
        return self.current().list_funds()

    def get_fund(self, fund_id: int) -> Fund | None:
        return self.current().get_fund(fund_id)

    def get_nav_history(
        self, fund_id: int, start: date | None = None, end: date | None = None
    ) -> list[NavPoint]:
        return self.current().get_nav_history(fund_id, start, end)

    def get_category_funds(self, category: Category) -> list[Fund]:
        return self.current().get_category_funds(category)

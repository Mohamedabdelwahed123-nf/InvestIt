"""The products Invesit follows, their categories, and which ones a text talks about.

`catalog.csv` is the list to edit: `terms` are the words that name the product in a headline or a
chat message, `onagri` its name(s) in the ONAGRI wholesale report (empty: no market price).
"""

import csv
import re
from collections.abc import Mapping
from dataclasses import dataclass
from functools import cached_property, lru_cache
from pathlib import Path

from backend.market.text import any_term, normalise

CATALOG_PATH = Path(__file__).resolve().parent / "catalog.csv"


@dataclass(frozen=True)
class MarketCategory:
    id: str
    fr: str
    en: str


CATEGORIES = (
    MarketCategory("vegetables", "Légumes", "Vegetables"),
    MarketCategory("fruit", "Fruits", "Fruit"),
    MarketCategory("fish", "Poissons", "Fish"),
    MarketCategory("meat", "Viandes et œufs", "Meat and eggs"),
    MarketCategory("dairy", "Lait et dérivés", "Milk and dairy"),
    MarketCategory("staples", "Épicerie de base", "Basic groceries"),
    MarketCategory("drinks", "Boissons", "Drinks"),
    MarketCategory("fuel", "Carburant et gaz", "Fuel and gas"),
    MarketCategory("tobacco", "Cigarettes et tabac", "Cigarettes and tobacco"),
    MarketCategory("household", "Maison et bébé", "Home and baby"),
)


# Units as written in the CSV (French), in English; kg and L are the same in both.
UNITS_EN = {
    "bouteille": "bottle",
    "paquet": "pack",
    "plateau": "tray",
    "pièce": "piece",
    "boîte": "tin",
    "1,5 L": "1.5 L",
}


@dataclass(frozen=True)
class Product:
    id: str
    category: str
    fr: str
    en: str
    unit: str
    terms: tuple[str, ...]
    onagri: tuple[str, ...] = ()

    @property
    def unit_en(self) -> str:
        return UNITS_EN.get(self.unit, self.unit)


class Catalog:
    def __init__(self, categories: tuple[MarketCategory, ...], products: tuple[Product, ...]):
        self.categories = categories
        self.products: Mapping[str, Product] = {p.id: p for p in products}
        self.category_ids = frozenset(c.id for c in categories)
        if len(self.products) != len(products):
            raise ValueError("two products share an id")
        if unknown := {p.category for p in products} - self.category_ids:
            raise ValueError(f"unknown categories: {sorted(unknown)}")

    @cached_property
    def _patterns(self) -> list[tuple[str, re.Pattern[str]]]:
        return [(p.id, any_term(p.terms)) for p in self.products.values()]

    @cached_property
    def _by_onagri_name(self) -> Mapping[str, str]:
        return {normalise(name): p.id for p in self.products.values() for name in p.onagri}

    def from_onagri(self, name: str) -> str | None:
        return self._by_onagri_name.get(normalise(name))

    def mentioned(self, text: str) -> tuple[str, ...]:
        """Products named in `text`, in order. A name inside a longer one is not counted:
        "pomme de terre" is not "pomme", "lait infantile" is not "lait"."""
        plain = normalise(text)
        found = [
            (match.start(), match.end(), product_id)
            for product_id, pattern in self._patterns
            for match in pattern.finditer(plain)
        ]
        kept = [
            (start, product_id)
            for start, end, product_id in found
            if not any(s <= start and end <= e and e - s > end - start for s, e, _ in found)
        ]
        return tuple(dict.fromkeys(product_id for _, product_id in sorted(kept)))


def _split(cell: str) -> tuple[str, ...]:
    return tuple(part for part in cell.split("|") if part)


@lru_cache(maxsize=1)
def get_catalog() -> Catalog:
    with CATALOG_PATH.open(encoding="utf-8", newline="") as handle:
        products = tuple(
            Product(
                id=row["id"],
                category=row["category"],
                fr=row["fr"],
                en=row["en"],
                unit=row["unit"],
                terms=_split(row["terms"]),
                onagri=_split(row["onagri"]),
            )
            for row in csv.DictReader(handle)
        )
    return Catalog(CATEGORIES, products)

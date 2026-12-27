"""Chat answers about everyday prices, written from stored facts only (no AI, no prediction).

A question is recognised by its words. The answer quotes the last published price, what past
years did at this season, the users' votes and the matching headlines, each with its source.
"""

import re
from decimal import Decimal
from typing import Any

from backend.market import news_rules
from backend.market.news_rules import Direction
from backend.market.schemas import NewsOut, ProductOut
from backend.market.service import MarketService
from backend.market.text import any_term, normalise

MAX_PRODUCTS = 3
MAX_HEADLINES = 4
MAX_MOVERS = 5


def _terms(words: str) -> re.Pattern[str]:
    return any_term(w.strip() for w in words.split(","))


# The saver is talking about investing: the plans conversation answers, not the price watch.
_INVESTING = _terms(
    "placer, place, placement, investir, investis, epargne, epargner, sicav, fonds, "
    "emprunt national, invest, investing, investment, savings, fund, funds"
)
# "J'ai 5000 TND ..." opens the plans conversation too, whatever follows.
_HAS_MONEY = re.compile(r"(?<!\w)(?:j'ai|i have|i've got|عندي)\s(?:\S+\s)?\d")
_ASKS = _terms(
    "combien, quel, quels, quelle, quelles, est-ce, pourquoi, quand, ou trouver, actualite, "
    "actualites, nouvelles, how much, what, which, when, why, news, "
    "قداش, بقداش, وقتاش, علاش, شنوه, وين, هل, كم"
)
# Everyday shopping in general, without naming a product.
_SHOPPING = _terms(
    "produits de base, prix des produits, les courses, cout de la vie, groceries, food prices, "
    "cost of living, shortage, shortages, penurie, penuries, legumes, fruits, poissons, "
    "vegetables, الاسعار, اسعار, المواد الغذائيه, خضر, غلال"
)
_PRODUCTS = _terms("produit, produits, product, products, prix, prices")
_UP = _terms(
    "monter, montent, monte, augmenter, augmentent, augmente, hausse, hausses, cher, chers, "
    "going up, go up, rise, rising, increase, expensive, غلاء, تغلى"
)
_DOWN = _terms(
    "baisser, baissent, baisse, baisses, moins cher, moins chers, promotion, promotions, "
    "going down, go down, falling, fall, drop, cheaper, تخفيض, تخفيضات, ترخص"
)
_MISSING = _terms(
    "manquer, manquent, manque, introuvable, introuvables, disponible, disponibles, penurie, "
    "penuries, shortage, shortages, missing, available, out of stock, نقص, مفقود"
)
_ENGLISH = _terms(
    "is, are, what, which, how, when, why, of, price, prices, cost, going, there, do, does, will"
)

_FRENCH_MONTHS = (
    "janvier février mars avril mai juin juillet août septembre octobre novembre décembre"
)
_ENGLISH_MONTHS = (
    "January February March April May June July August September October November December"
)
_MONTHS = {
    "fr": _FRENCH_MONTHS.split(),
    "en": _ENGLISH_MONTHS.split(),
}
_TEXT = {
    "fr": {
        "wholesale": "prix de gros moyen {price} DT/{unit} en {when} (Bir El Kassaa, {source})",
        "official": "prix officiel {price} DT/{unit}, vérifié en {when} ({source})",
        "no_price": "pas de prix officiel publié que nous ayons pu vérifier",
        "change": ", soit {change} % sur un an",
        "season_up": "Les {years} dernières années observées, le prix a monté entre {a} et {b} "
        "(médiane {change} %).",
        "season_down": "Les {years} dernières années observées, le prix a baissé entre {a} et {b} "
        "(médiane {change} %).",
        "votes": "Votes des utilisateurs sur 30 jours : {up} en hausse, {down} en baisse, "
        "{same} stable, {missing} introuvable.",
        "no_news": "Aucun article récent trouvé sur ce sujet.",
        "movers_up": "Plus fortes hausses sur un an, prix de gros en {when} (Bir El Kassaa) :",
        "movers_down": "Plus fortes baisses sur un an, prix de gros en {when} (Bir El Kassaa) :",
        "mover_item": "- {name} : {change} % ({price} DT/{unit})",
        "seasons_up": "Prix qui ont monté entre {a} et {b} chaque année observée :",
        "seasons_down": "Prix qui ont baissé entre {a} et {b} chaque année observée :",
        "season_item": "- {name} : {change} % (médiane de {n} ans)",
        "missing": "Produits que des utilisateurs disent introuvables (votes sur 30 jours) :",
        "disclaimer": "Informations publiées par les sources citées : ni une prévision, "
        "ni un conseil.",
    },
    "en": {
        "wholesale": "mean wholesale price {price} TND/{unit} in {when} (Bir El Kassaa, {source})",
        "official": "official price {price} TND/{unit}, checked in {when} ({source})",
        "no_price": "no published official price that we could verify",
        "change": ", {change}% over one year",
        "season_up": "In the last {years} years observed, the price rose between {a} and {b} "
        "(median {change}%).",
        "season_down": "In the last {years} years observed, the price fell between {a} and {b} "
        "(median {change}%).",
        "votes": "User votes over 30 days: {up} up, {down} down, {same} same, {missing} not found.",
        "no_news": "No recent article found on this subject.",
        "movers_up": "Largest rises over one year, wholesale prices in {when} (Bir El Kassaa):",
        "movers_down": "Largest falls over one year, wholesale prices in {when} (Bir El Kassaa):",
        "mover_item": "- {name}: {change}% ({price} TND/{unit})",
        "seasons_up": "Prices that rose between {a} and {b} in every year observed:",
        "seasons_down": "Prices that fell between {a} and {b} in every year observed:",
        "season_item": "- {name}: {change}% (median of {n} years)",
        "missing": "Products that users say they cannot find (votes over 30 days):",
        "disclaimer": "Information published by the sources cited: not a forecast, not advice.",
    },
}


def _asked(plain: str) -> Direction | None:
    """What a general question is about: shortages, falls or rises (None: everything)."""
    if _MISSING.search(plain):
        return Direction.SHORTAGE
    if _DOWN.search(plain):  # before rises: "moins cher" contains "cher"
        return Direction.DOWN
    return Direction.UP if _UP.search(plain) else None


def is_market_question(message: str, service: MarketService) -> bool:
    """True for a question about the price or supply of everyday products."""
    plain = normalise(message)
    if _INVESTING.search(plain) or _HAS_MONEY.search(plain):
        return False
    products = service.catalog.mentioned(message)
    asks = "?" in message or "؟" in message or bool(_ASKS.search(plain))
    if products:
        return asks or news_rules.is_price_or_supply_news(plain, names_a_product=True)
    general = _SHOPPING.search(plain) or (_PRODUCTS.search(plain) and _asked(plain))
    return asks and bool(general)


def _number(value: Decimal, language: str, *, signed: bool = False) -> str:
    text = f"{value:+}" if signed else str(value)
    return text.replace(".", ",") if language == "fr" else text


def _when(period: str, language: str) -> str:
    year, month = period.split("-")
    return f"{_MONTHS[language][int(month) - 1]} {year}"


def _price_line(product: ProductOut, language: str) -> str:
    t, price = _TEXT[language], product.price
    name = getattr(product.name, language)
    if price is None:
        return f"{name} : {t['no_price']}." if language == "fr" else f"{name}: {t['no_price']}."
    line = t[price.kind].format(
        price=_number(price.price_tnd, language),
        unit=getattr(product.unit, language),
        when=_when(price.period, language),
        source=price.source,
    )
    if price.change_percent is not None:
        line += t["change"].format(change=_number(price.change_percent, language, signed=True))
    return f"{name} : {line}." if language == "fr" else f"{name}: {line}."


def _product_lines(product: ProductOut, language: str) -> list[str]:
    t, lines = _TEXT[language], [_price_line(product, language)]
    if season := product.season:
        lines.append(
            t[f"season_{season.direction}"].format(
                years=season.years,
                a=_MONTHS[language][season.from_month - 1],
                b=_MONTHS[language][season.to_month - 1],
                change=_number(season.median_percent, language, signed=True),
            )
        )
    votes = product.votes.model_dump()
    if any(votes.values()):
        lines.append(t["votes"].format(**votes))
    return lines


def _season_lines(products: list[ProductOut], way: str, language: str) -> list[str]:
    """Products whose price moved this way, every past year observed, at this season."""
    moves = [(abs(s.median_percent), p, s) for p in products if (s := p.season)]
    moves = sorted((m for m in moves if m[2].direction == way), key=lambda m: m[0], reverse=True)
    if not moves:
        return []
    first = moves[0][2]
    months = {"a": _MONTHS[language][first.from_month - 1]}
    months["b"] = _MONTHS[language][first.to_month - 1]
    lines = [_TEXT[language][f"seasons_{way}"].format(**months)]
    for _, product, season in moves[:MAX_MOVERS]:
        change = _number(season.median_percent, language, signed=True)
        name = getattr(product.name, language)
        lines.append(
            _TEXT[language]["season_item"].format(name=name, change=change, n=season.years)
        )
    return lines


def _mover_lines(products: list[ProductOut], way: str, language: str) -> list[str]:
    """The largest one-year moves, among products of the last published month only."""
    priced = [(p, p.price, p.price.change_percent or Decimal(0)) for p in products if p.price]
    priced = [m for m in priced if m[1].kind == "wholesale"]
    if not priced:
        return []
    last = max(price.period for _, price, _ in priced)
    sign = 1 if way == "up" else -1
    moves = [m for m in priced if m[1].period == last and m[2] * sign > 0]
    if not moves:
        return []
    lines = [_TEXT[language][f"movers_{way}"].format(when=_when(last, language))]
    for product, price, change in sorted(moves, key=lambda m: m[2] * sign, reverse=True):
        lines.append(
            _TEXT[language]["mover_item"].format(
                name=getattr(product.name, language),
                change=_number(change, language, signed=True),
                price=_number(price.price_tnd, language),
                unit=getattr(product.unit, language),
            )
        )
    return lines[: MAX_MOVERS + 1]


def _missing_lines(products: list[ProductOut], language: str) -> list[str]:
    """Products that users could not find, most reported first."""
    reported = sorted((p for p in products if p.votes.missing), key=lambda p: -p.votes.missing)
    if not reported:
        return []
    items = [f"- {getattr(p.name, language)} ({p.votes.missing})" for p in reported[:MAX_MOVERS]]
    return [_TEXT[language]["missing"], *items]


def _general_lines(products: list[ProductOut], asked: Direction | None, language: str) -> list[str]:
    if asked is Direction.SHORTAGE:
        return _missing_lines(products, language)
    ways = [asked.value] if asked else ["up", "down"]
    return [
        line
        for way in ways
        for line in _season_lines(products, way, language) + _mover_lines(products, way, language)
    ]


def _headlines(
    service: MarketService, products: tuple[str, ...], asked: Direction | None
) -> list[NewsOut]:
    if products:
        found = {
            n.url: n for p in products for n in service.news(product_id=p, limit=MAX_HEADLINES)
        }
        return sorted(found.values(), key=lambda n: n.published, reverse=True)[:MAX_HEADLINES]
    if asked:
        return service.news(direction=asked, limit=MAX_HEADLINES)
    return [n for n in service.news(limit=100) if n.direction != Direction.INFO][:MAX_HEADLINES]


def market_answer(message: str, service: MarketService) -> dict[str, Any]:
    """An `answer` event payload: no plan, no simulation, the articles in `links`."""
    plain = normalise(message)
    language, asked = "en" if _ENGLISH.search(plain) else "fr", _asked(plain)
    wanted = service.catalog.mentioned(message)[:MAX_PRODUCTS]
    products = {p.id: p for p in service.market().products}
    if wanted:
        lines = [line for p in wanted for line in _product_lines(products[p], language)]
    else:
        lines = _general_lines(list(products.values()), asked, language)
    news = _headlines(service, wanted, asked)
    disclaimer = _TEXT[language]["disclaimer"]
    # The articles travel in `links`: the text only says when there are none.
    no_news = "" if news else _TEXT[language]["no_news"]
    blocks = ["\n".join(lines), no_news, disclaimer]
    return {
        "answer": "\n\n".join(b for b in blocks if b),
        "language": language,
        "kind": "market",
        "plans": None,
        "simulations": None,
        "simulation_error": None,
        "data_sources": sorted(
            {p.source for w in wanted if (p := products[w].price)} | {n.source for n in news}
        ),
        "sources": [],
        "links": [
            {"title": n.title, "url": n.url, "source": n.source, "published": n.published}
            for n in news
        ],
        "disclaimer": disclaimer,
    }

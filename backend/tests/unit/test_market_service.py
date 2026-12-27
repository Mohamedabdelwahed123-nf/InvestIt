"""Price watch: storage, votes, seasons, collection and chat answers (no network, no AI)."""

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from backend.market import demo, onagri, refresh, store
from backend.market.answer import is_market_question, market_answer
from backend.market.catalog import get_catalog
from backend.market.news import NewsItem, NewsSource, SourceKind
from backend.market.news_rules import Direction
from backend.market.onagri import MarketPrice
from backend.market.service import MarketService, UnknownProduct, season
from backend.market.store import MarketStore, SuggestionsFull, Vote

TODAY = date(2026, 12, 27)
CATALOG = get_catalog()


def price(product: str, period: str, millimes: int) -> MarketPrice:
    return MarketPrice(product, period, millimes, "https://onagri.example/r")


def headline(url: str, direction: Direction = Direction.UP, **changes) -> NewsItem:
    values = {
        "title": f"Titre {url[-1]}",
        "summary": "",
        "url": url,
        "published": date(2026, 12, 20),
        "source": "La Presse",
        "kind": SourceKind.PRESS,
        "language": "fr",
        "direction": direction,
        "expected": False,
        "products": ("tomato",),
    }
    return NewsItem(**{**values, **changes})


@pytest.fixture
def market_store(tmp_path: Path) -> MarketStore:
    return MarketStore(tmp_path / "sub" / "market.db")


@pytest.fixture
def service(market_store: MarketStore) -> MarketService:
    return MarketService(market_store, today=lambda: TODAY)


# --- Seasons ---
def years(product: str, *pairs: tuple[int, int, int]) -> list[MarketPrice]:
    """December of `year` then January of the next one."""
    return [
        p
        for year, before, after in pairs
        for p in (price(product, f"{year}-12", before), price(product, f"{year + 1}-01", after))
    ]


def test_season_needs_three_years_that_agree() -> None:
    rising = years("tomato", (2022, 1000, 1100), (2023, 1000, 1200), (2024, 1000, 1300))
    found = season(rising, 12)
    assert found is not None
    assert (found.direction, found.to_month, found.years) == ("up", 1, 3)
    assert found.median_percent == Decimal("20.0")
    assert season(rising[:4], 12) is None, "two years are not enough"
    mixed = years("tomato", (2022, 1000, 1100), (2023, 1000, 900), (2024, 1000, 1300))
    assert season(mixed, 12) is None, "years that disagree say nothing"
    flat = years("tomato", (2022, 1000, 1010), (2023, 1000, 1020), (2024, 1000, 1030))
    assert season(flat, 12) is None, "a small move is not worth a word"


# --- Market view ---
def test_market_shows_the_last_price_and_the_change_over_one_year(service, market_store) -> None:
    market_store.save_report(
        "2026-07", [price("tomato", "2026-07", 1100), price("tomato", "2025-07", 1000)]
    )
    market_store.save_news([headline("https://a.tn/1")])
    products = {p.id: p for p in service.market().products}
    tomato = products["tomato"]
    assert tomato.price is not None
    assert (tomato.price.kind, tomato.price.price_tnd) == ("wholesale", Decimal("1.100"))
    assert tomato.price.change_percent == Decimal("10.0")
    assert [p.period for p in tomato.history] == ["2025-07", "2026-07"]
    assert tomato.news_count == 1
    petrol = products["petrol"].price
    assert petrol is not None
    assert (petrol.kind, petrol.price_tnd) == ("official", Decimal("2.525"))
    assert products["bread"].price is None, "no verified price: none is shown"


def test_the_first_published_price_is_kept(market_store) -> None:
    market_store.save_report("2026-07", [price("tomato", "2025-07", 1000)])
    market_store.save_report("2025-07", [price("tomato", "2025-07", 999)])
    assert market_store.prices()["tomato"][0].millimes == 1000
    assert market_store.report_periods() == {"2026-07", "2025-07"}


# --- Votes and suggestions ---
def test_voting_again_replaces_the_vote_and_old_votes_expire(service, market_store) -> None:
    service.vote("milk", "a" * 16, Vote.UP)
    assert service.vote("milk", "a" * 16, Vote.MISSING).model_dump() == {
        "up": 0,
        "down": 0,
        "same": 0,
        "missing": 1,
    }
    assert service.vote("milk", "b" * 16, Vote.UP).up == 1
    market_store.vote("milk", "c" * 16, Vote.UP, date(2026, 10, 1))
    milk = next(p for p in service.market().products if p.id == "milk")
    assert milk.votes.up == 1
    with pytest.raises(UnknownProduct):
        service.vote("unicorn", "a" * 16, Vote.UP)


def test_voter_ids_are_stored_hashed(service, tmp_path) -> None:
    service.vote("milk", "my-secret-voter-id", Vote.UP)
    assert b"my-secret-voter-id" not in (tmp_path / "sub" / "market.db").read_bytes()


def test_suggestions_wait_for_the_owner(service, market_store, monkeypatch) -> None:
    service.suggest("Harissa", "staples", "a" * 16)
    service.suggest("Harissa", "staples", "a" * 16)
    service.suggest("Harissa", "staples", "b" * 16)
    assert market_store.suggestions() == [("Harissa", "staples", 2)]
    with pytest.raises(UnknownProduct):
        service.suggest("Harissa", "nowhere", "a" * 16)
    monkeypatch.setattr(store, "MAX_PENDING_SUGGESTIONS", 2)
    with pytest.raises(SuggestionsFull):
        service.suggest("Thon", "staples", "a" * 16)


# --- News ---
def test_news_filters(service, market_store) -> None:
    market_store.save_news(
        [
            headline("https://a.tn/1", published=date(2026, 12, 1)),
            headline("https://a.tn/2", Direction.DOWN, products=("milk",)),
            headline("https://a.tn/3", published=date(2026, 8, 1)),
        ]
    )
    assert [n.url[-1] for n in service.news()] == ["2", "1"], "newest first, old ones left out"
    assert [n.url[-1] for n in service.news(direction=Direction.UP)] == ["1"]
    assert [n.url[-1] for n in service.news(product_id="milk")] == ["2"]
    with pytest.raises(UnknownProduct):
        service.news(product_id="unicorn")


# --- Chat ---
@pytest.mark.parametrize(
    "message",
    [
        "Quel est le prix des tomates ?",
        "le prix du lait va augmenter",
        "Quels produits vont augmenter ?",
        "Which products will go up?",
        "Is there a milk shortage?",
        "قداش سوم البطاطا",
    ],
)
def test_market_questions_are_recognised(service, message: str) -> None:
    assert is_market_question(message, service)


@pytest.mark.parametrize(
    "message",
    [
        "J'ai 5000 TND, quels produits pour gagner ?",
        "J'ai 1000 DT à placer",
        "Je veux investir dans l'huile d'olive, quel prix ?",
        "12 mois",
        "oui",
        "un peu inquiet",
        "Quel produit est le meilleur pour moi ?",
        "I have 1000 TND",
    ],
)
def test_the_plans_conversation_is_not_hijacked(service, message: str) -> None:
    assert not is_market_question(message, service)


def test_answer_about_a_product_quotes_only_stored_facts(service, market_store) -> None:
    history = years("tomato", (2022, 1000, 1100), (2023, 1000, 1200), (2024, 1000, 1300))
    latest = [price("tomato", "2026-07", 1100), price("tomato", "2025-07", 1000)]
    market_store.save_report("2026-07", history + latest)
    market_store.save_news([headline("https://a.tn/1")])
    service.vote("tomato", "a" * 16, Vote.UP)
    out = market_answer("Quel est le prix des tomates ?", service)
    assert (out["kind"], out["language"], out["plans"]) == ("market", "fr", None)
    assert "1,100 DT/kg en juillet 2026" in out["answer"]
    assert "+10,0 % sur un an" in out["answer"]
    assert "a monté entre décembre et janvier (médiane +20,0 %)" in out["answer"]
    assert "1 en hausse" in out["answer"]
    assert "Titre 1" not in out["answer"], "articles are only in the links"
    assert out["answer"].endswith(out["disclaimer"])
    assert out["links"][0]["url"] == "https://a.tn/1"
    assert out["data_sources"] == ["La Presse", "ONAGRI"]


def test_answer_in_english_without_a_price(service) -> None:
    out = market_answer("What is the price of bread?", service)
    assert out["language"] == "en"
    assert "no published official price" in out["answer"]
    assert "No recent article" in out["answer"]


def test_general_answer_lists_the_largest_moves(service, market_store) -> None:
    market_store.save_report(
        "2026-07",
        [
            price("tomato", "2026-07", 1500),
            price("tomato", "2025-07", 1000),
            price("apple", "2026-07", 500),
            price("apple", "2025-07", 1000),
            price("peas", "2026-03", 9000),  # an older month is not compared with July
            price("peas", "2025-03", 1000),
        ],
    )
    market_store.save_news([headline("https://a.tn/1"), headline("https://a.tn/2", Direction.INFO)])
    rises = market_answer("Which products will go up?", service)
    assert "- Tomatoes: +50.0% (1.500 TND/kg)" in rises["answer"]
    assert "Apples" not in rises["answer"], "only rises were asked for"
    assert "Peas" not in rises["answer"]
    assert [n["url"] for n in rises["links"]] == ["https://a.tn/1"]
    falls = market_answer("Quels produits vont baisser ?", service)
    assert "- Pommes : -50,0 % (0,500 DT/kg)" in falls["answer"]
    assert falls["links"] == []
    both = market_answer("Quels sont les prix des légumes ?", service)
    assert "Tomates" in both["answer"] and "Pommes" in both["answer"]
    assert [n["url"] for n in both["links"]] == ["https://a.tn/1"], "unclear headlines left out"


def test_general_answer_gives_the_usual_move_of_the_season(service, market_store) -> None:
    history = years("tomato", (2022, 1000, 1100), (2023, 1000, 1200), (2024, 1000, 1300))
    market_store.save_report("2025-01", history)
    out = market_answer("Quels produits vont augmenter ?", service)
    assert "entre décembre et janvier chaque année observée" in out["answer"]
    assert "- Tomates : +20,0 % (médiane de 3 ans)" in out["answer"]


def test_shortage_question_quotes_votes_and_shortage_news(service, market_store) -> None:
    market_store.save_news(
        [headline("https://a.tn/1"), headline("https://a.tn/2", Direction.SHORTAGE)]
    )
    service.vote("milk", "a" * 16, Vote.MISSING)
    out = market_answer("Quels produits sont introuvables ?", service)
    assert "- Lait demi-écrémé (1)" in out["answer"]
    assert [n["url"] for n in out["links"]] == ["https://a.tn/2"]


def test_general_answer_with_no_data_at_all(service) -> None:
    out = market_answer("Quels produits vont augmenter ?", service)
    assert out["answer"].startswith("Aucun article récent")


# --- Collection ---
class FakeClient:
    def __init__(self, pages: dict[str, str]) -> None:
        self.pages = pages
        self.asked: list[str] = []

    def get(self, url: str) -> bytes:
        self.asked.append(url)
        if url not in self.pages:
            raise OSError("down")
        return self.pages[url].encode()


ITEM = (
    "<rss><item><title>{title}</title><link>{url}</link>"
    "<pubDate>Sat, 26 Dec 2026 10:00:00 +0100</pubDate></item></rss>"
)


def test_one_failing_source_does_not_stop_the_others(market_store) -> None:
    sources = [
        NewsSource("Down", SourceKind.PRESS, "https://down.tn/feed"),
        NewsSource("Broken", SourceKind.PRESS, "https://broken.tn/feed"),
        NewsSource("Up", SourceKind.RADIO, "https://up.tn/feed", has_pages=True),
    ]
    client = FakeClient(
        {
            "https://broken.tn/feed": "<html>",
            "https://up.tn/feed": ITEM.format(title="Hausse du prix du lait", url="https://u/1"),
            "https://up.tn/feed?paged=2": ITEM.format(title="Football", url="https://u/2"),
        }
    )
    kept, failed = refresh.refresh_news(client, market_store, CATALOG, sources, pages=2)
    assert (kept, failed) == (1, ["Down", "Broken"])
    assert market_store.updated() is not None


def test_a_source_without_a_feed_is_read_as_a_page(market_store) -> None:
    url = "https://diwanfm.net/news/eco"
    page = (
        '<div class="article-box"><img src="/photos/posts/2026/12/20/a.jpg">'
        f'<h4><a href="{url}/1">ارتفاع أسعار الطماطم</a></h4></div>'
    )
    source = NewsSource("Diwan FM", SourceKind.RADIO, url, is_web_page=True)
    result = refresh.refresh_news(FakeClient({url: page}), market_store, CATALOG, [source])
    assert result == (1, [])


def test_a_total_failure_does_not_look_like_an_update(market_store) -> None:
    source = NewsSource("Down", SourceKind.PRESS, "https://down.tn/feed")
    assert refresh.refresh_news(FakeClient({}), market_store, CATALOG, [source]) == (0, ["Down"])
    assert market_store.updated() is None


def _report(month: str) -> str:
    cells = ["26", "10%", "1 000", "1 100", "0%", "1", "1", "طماطم"]
    row = "".join(f"<td>{c}</td>" for c in cells)
    return f"<tr><td>2026</td></tr><tr><td>{month}</td></tr><tr>{row}</tr>"


def test_only_new_reports_are_downloaded(market_store) -> None:
    site = onagri.SITE
    listing = (
        '<a href="/uploads/7.html">Mercuriale Bir El Kassaa Juillet 2026</a>'
        '<a href="/post/fr/6">Mercuriale Bir El Kassaa Juin 2026</a>'
        '<a href="/uploads/5.html">Mercuriale Bir El Kassaa Mai 2026</a>'
        '<a href="/uploads/4.html">Mercuriale Bir El Kassaa Avril 2026</a>'
        '<a href="/uploads/1.html">Mercuriale Bir El Kassaa Mars 2019</a>'
    )
    pages = {
        onagri.LISTING_URL.format(page=1): listing,
        onagri.LISTING_URL.format(page=2): "",
        f"{site}/uploads/7.html": _report("جويلية"),
        f"{site}/post/fr/6": '<a href="/uploads/rapp-6_2026.html">x</a>',
        f"{site}/uploads/rapp-6_2026.html": _report("جوان"),
        f"{site}/uploads/5.html": "<p>empty</p>",  # April is down: both are tried again later
    }
    assert refresh.refresh_prices(FakeClient(pages), market_store, CATALOG) == 2
    assert market_store.report_periods() == {"2026-07", "2026-06"}
    again = FakeClient(pages)
    assert refresh.refresh_prices(again, market_store, CATALOG) == 0
    assert f"{site}/uploads/7.html" not in again.asked


def test_demo_data_is_labelled_sample_and_fills_every_section(tmp_path) -> None:
    path = tmp_path / "demo.db"
    assert demo.main(["--db", str(path)]) == 0
    demo_service = MarketService(MarketStore(path))
    seasons = {p.id: p.season.direction for p in demo_service.market().products if p.season}
    assert seasons == {"tomato": "up", "onion": "down"}
    assert all(n.title.startswith("SAMPLE") for n in demo_service.news())
    assert demo_service.news(direction=Direction.SHORTAGE)

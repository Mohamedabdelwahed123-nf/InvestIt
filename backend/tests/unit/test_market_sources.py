"""Price watch, reading side: product list, ONAGRI tables, feeds and the headline word rules."""

from datetime import UTC, date, datetime, timedelta

import pytest

from backend.market import onagri
from backend.market.catalog import CATEGORIES, Catalog, Product, get_catalog
from backend.market.news import SOURCES, NewsItem, RawItem, classify, parse_feed
from backend.market.news_page import parse_page
from backend.market.news_rules import Direction
from backend.market.service import official_prices
from backend.market.text import any_term, normalise

CATALOG = get_catalog()


def read(title: str, summary: str = "") -> NewsItem | None:
    raw = RawItem(title, summary, "https://example.tn/a", date(2026, 12, 20))
    return classify(raw, SOURCES[4], CATALOG)


# --- Product list ---
def test_every_category_has_products_and_official_prices_are_known_products() -> None:
    assert {p.category for p in CATALOG.products.values()} == {c.id for c in CATEGORIES}
    assert official_prices().keys() <= CATALOG.products.keys()


def test_catalog_refuses_duplicates_and_unknown_categories() -> None:
    milk = Product("milk", "dairy", "Lait", "Milk", "L", ("lait",))
    with pytest.raises(ValueError, match="share an id"):
        Catalog(CATEGORIES, (milk, milk))
    with pytest.raises(ValueError, match="unknown categories"):
        Catalog(CATEGORIES[:1], (milk,))


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Le prix des pommes de terre", ("potato",)),
        ("Pommes et bananes", ("apple", "banana")),
        ("Huile d\u2019olive : les olives", ("olive_oil",)),
        ("Pénurie de lait infantile", ("infant_formula",)),
        ("أسعار البطاطا والطماطم", ("potato", "tomato")),
        ("Cessez-le-feu à Gaza", ()),
        ("Des compagnons de route", ()),
    ],
)
def test_products_named_in_a_text(text: str, expected: tuple[str, ...]) -> None:
    assert CATALOG.mentioned(text) == expected


def test_normalise_and_whole_words() -> None:
    assert normalise("  L\u2019ŒUF  Été ") == "l'oeuf ete"
    assert normalise("الأسعـــار") == normalise("الاسعار")
    assert any_term(["thé vert"]).search("du the  vert") is not None
    assert any_term(["riz"]).search("rizerie") is None


# --- Headline rules (real headlines) ---
@pytest.mark.parametrize(
    ("title", "direction", "expected"),
    [
        ("Hausse des prix des fourrages : les éleveurs étranglés", Direction.UP, False),
        ("Les prix des tomates devraient augmenter", Direction.UP, True),
        ("Bir El Kassaâ : les prix devraient baisser", Direction.DOWN, True),
        ("Réductions exceptionnelles sur les viandes rouges", Direction.DOWN, False),
        ("Pénurie de café : les raisons", Direction.SHORTAGE, False),
        ("Eau embouteillée : vers un été 2027 sans pénurie ?", Direction.INFO, False),
        ("Le ministère dément toute hausse du prix du sucre", Direction.STABLE, False),
        ("Carburants : pas de hausse des prix", Direction.STABLE, False),
        ("L'huile d'olive extra vierge à 9,800 DT/L", Direction.INFO, False),
        ("تخفيضات في أسعار اللحوم", Direction.DOWN, False),
        ("Des agriculteurs réclament une hausse du prix des tomates !", Direction.INFO, False),
        ("Depuis 2022, l'inflation recule, l'habit résiste", Direction.INFO, False),
        ("دبّوزة الماء موش باش تغلى! سعر البيع", Direction.STABLE, True),
    ],
)
def test_headline_direction(title: str, direction: Direction, expected: bool) -> None:
    item = read(title)
    assert item is not None
    assert (item.direction, item.expected) == (direction, expected)


@pytest.mark.parametrize(
    ("title", "summary"),
    [
        ("Une huile d'olive tunisienne remporte le premier prix à Tokyo", ""),
        ("Égypte : les prix des carburants augmentent de 10 %", ""),
        ("Les prix des carburants augmentent de 10 %", "Le gouvernement égyptien, en Égypte."),
        ("Le prix du pétrole recule à Londres", ""),
        ("Météo : températures en baisse", ""),
        ("Taux de sucre dans le sang : les conseils", ""),
    ],
)
def test_other_news_is_dropped(title: str, summary: str) -> None:
    assert read(title, summary) is None


# --- Feeds ---
RSS = """<rss version="2.0"><channel><title>Site</title>
<item><title>Prix du lait</title><link>https://a.tn/1</link>
<pubDate>Sat, 26 Dec 2026 10:00:00 +0100</pubDate>
<description>&lt;b&gt;Le&lt;/b&gt; lait</description></item>
<item><title>Lien douteux</title><link>javascript:alert(1)</link>
<pubDate>Sat, 26 Dec 2026 10:00:00 +0100</pubDate></item>
<item><title>Sans date</title><link>https://a.tn/2</link></item>
<item><title>Date fausse</title><link>https://a.tn/3</link><pubDate>hier</pubDate></item>
</channel></rss>"""


def test_rss_keeps_complete_items_with_a_web_link() -> None:
    assert parse_feed(RSS.encode()) == [
        RawItem("Prix du lait", "Le lait", "https://a.tn/1", date(2026, 12, 26))
    ]


def test_atom_and_google_news_sitemap() -> None:
    atom = """<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Prix</title>
      <link href="https://c.tn/1"/><updated>2026-09-14T14:26:21+00:00</updated>
      <summary>Texte</summary></entry></feed>"""
    sitemap = """<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"
      xmlns:n="http://www.google.com/schemas/sitemap-news/0.9"><url><loc>https://m.tn/1</loc>
      <n:news><n:publication_date>2026-12-27T08:00:00+01:00</n:publication_date>
      <n:title>Prix du pain</n:title></n:news></url></urlset>"""
    assert parse_feed(atom.encode())[0].url == "https://c.tn/1"
    assert parse_feed(sitemap.encode())[0].published == date(2026, 12, 27)


def test_items_dated_in_the_future_are_ignored() -> None:
    later = (datetime.now(UTC) + timedelta(days=5)).isoformat()
    feed = (
        f"<rss><item><title>Prix</title><link>https://a.tn/1</link>"
        f"<pubDate>{later}</pubDate></item></rss>"
    )
    assert parse_feed(feed.encode()) == []


@pytest.mark.parametrize(
    "content",
    [
        b"<rss><item>",
        b"not xml",
        b'<!DOCTYPE a [<!ENTITY x "y">]><rss><item><title>&x;</title></item></rss>',
    ],
)
def test_unreadable_or_dangerous_feeds_raise_value_error(content: bytes) -> None:
    with pytest.raises(ValueError, match="not a readable feed"):
        parse_feed(content)


# --- ONAGRI ---
def _table(rows: list[list[str]], year: str = "2026", month: str = "جويلية") -> str:
    head = [[year, "لشهر"], [month]]
    return "".join(
        "<tr>" + "".join(f"<td><b>{c}</b></td>" for c in row) + "</tr>" for row in head + rows
    )


def test_report_gives_this_year_and_last_year() -> None:
    page = _table(
        [
            ["26", "43%", "2 967", "4 235", "-3%", "10", "9", "خـــوخ"],
            ["26", "90%", "1 000", "1 100", "-3%", "10", "9", "طماطم"],  # its % does not match
            ["26", "10%", "1 000", "1 100", "-3%", "10", "9", "منتوج مجهول"],
            ["10%", "1 000", "1 100", "غلال أخرى"],
        ]
    )
    prices = onagri.parse_report(page, "https://x", CATALOG)
    assert [(p.product_id, p.period, p.millimes) for p in prices] == [
        ("peach", "2026-07", 4235),
        ("peach", "2025-07", 2967),
    ]


def test_report_without_a_month_gives_nothing() -> None:
    assert onagri.parse_report("<table></table>", "https://x", CATALOG) == []


def test_listing_keeps_full_months_on_the_official_site() -> None:
    page = """
      <a href="/uploads/99.html">Mercuriale Bir El Kassaa Juillet 2026</a>
      <a href="/uploads/98.html">Mercuriale Bir El Kassaa 1ère quinzaine Août 2026</a>
      <a href="/post/fr/54802">تطور التزويد والأسعار لشهر ديسمبر 2025</a>
      <a href="https://evil.example/1">Mercuriale Bir El Kassaa Juin 2026</a>
      <a href="/post/fr/1">Rapport annuel 2025</a>"""
    assert onagri.parse_listing(page) == [
        onagri.ReportLink("2026-07", "https://www.onagri.nat.tn/uploads/99.html"),
        onagri.ReportLink("2025-12", "https://www.onagri.nat.tn/post/fr/54802"),
    ]


def test_report_url_matches_the_month_when_a_post_links_several() -> None:
    page = """<a href="http://www.onagri.nat.tn/uploads/rapp-6_2025.html">a</a>
              <a href="http://www.onagri.nat.tn/uploads/rapp-7_2025.html">b</a>"""
    assert onagri.report_url(page, "2025-07") == (
        "https://www.onagri.nat.tn/uploads/rapp-7_2025.html"
    )
    assert onagri.report_url(page, "2025-08") is None
    single = '<a href="/uploads/rapport-mensuel-decembre-2021.html">a</a>'
    assert onagri.report_url(single, "2021-12") is not None


@pytest.mark.parametrize(
    "href", [" /uploads/x/rapp-9_2024.html", "https://www.onagri.tn/uploads/x/rapp-9_2024.html"]
)
def test_report_url_accepts_stray_spaces_and_the_old_address(href: str) -> None:
    page = f'<a href="{href}">a</a>'
    expected = "https://www.onagri.nat.tn/uploads/x/rapp-9_2024.html"
    assert onagri.report_url(page, "2024-09") == expected


def test_report_url_never_leaves_the_official_site() -> None:
    page = '<a href="https://www.onagri.tn.evil.example/uploads/rapp-9_2024.html">a</a>'
    assert onagri.report_url(page, "2024-09") is None


# --- News pages (a radio without a feed) ---
def _box(title: str, photo: str, url: str = "https://diwanfm.net/news/x/1") -> str:
    return (
        f'<div class="article-box "><a href="{url}"><img src="https://diwanfm.net{photo}"/></a>'
        f'<h4><a href="{url}">\n {title} </a></h4><p> ملخص &quot;قصير&quot; </p></div>'
    )


def test_articles_of_a_news_page_are_dated_by_their_photo() -> None:
    page = (
        _box("ارتفاع أسعار الطماطم", "/photos/posts/2026/12/27/300x169-a.jpg")
        + _box("بلا تاريخ", "/logo.png")
        + _box("موقع آخر", "/photos/posts/2026/12/27/b.jpg", "https://evil.tn/news/1")
        + _box("تاريخ خاطئ", "/photos/posts/2026/13/45/c.jpg")
    )
    assert parse_page(page.encode()) == [
        RawItem(
            "ارتفاع أسعار الطماطم",
            'ملخص "قصير"',
            "https://diwanfm.net/news/x/1",
            date(2026, 12, 27),
        )
    ]


def test_a_news_page_with_a_new_layout_is_an_error() -> None:
    with pytest.raises(ValueError, match="no article"):
        parse_page(b"<html><article>new layout</article></html>")


def test_only_one_source_per_address_and_web_pages_are_flagged() -> None:
    assert len({s.url for s in SOURCES}) == len(SOURCES)
    assert {s.name for s in SOURCES if s.is_web_page} == {"Diwan FM"}

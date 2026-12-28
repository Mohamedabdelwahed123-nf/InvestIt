"""Tunis exchange, reading side: share list, price files, headlines, storage and collection."""

from datetime import UTC, date, datetime
from decimal import Decimal
from itertools import pairwise
from pathlib import Path

import pytest

from backend.bourse import figures, ilboursa, news, refresh
from backend.bourse.ilboursa import INDEX, Quote, Stock
from backend.bourse.store import BourseStore
from backend.market.news import NewsSource, RawItem, SourceKind

HEAD = "symbole;date;ouverture;haut;bas;cloture;volume\r\n"
TABLE = (
    '<td class="allf"><a href="cotation_SFBT">SFBT</a></td>'
    '<td class="allf"><a href="cotation_PX1">TUNINDEX</a></td>'
    '<td class="allf"><a href="cotation_LNDOR">LAND&#x27;OR</a></td>'
)
FORM = '<input name="__RequestVerificationToken" type="hidden" value="tok&#x2B;1" />'
UNTIL = date(2026, 12, 25)


@pytest.fixture
def store(tmp_path: Path) -> BourseStore:
    return BourseStore(tmp_path / "bourse.db")


class FakeSite:
    """Answers downloads with one price on the first day asked; `down` tickers fail."""

    def __init__(self, *down: str) -> None:
        self.down, self.forms = down, []

    def get(self, url: str) -> bytes:
        return (TABLE if url == ilboursa.STOCKS_URL else FORM).encode()

    def post(self, url: str, form) -> bytes:
        ticker = url.rsplit("/", 1)[1]
        self.forms.append((ticker, form["dtFrom"], form["dtTo"]))
        assert form["__RequestVerificationToken"] == "tok+1"
        if ticker in self.down:
            return b"<html>La limite est de 3 mois"
        day = date.fromisoformat(form["dtFrom"]).strftime("%d/%m/%Y")
        return f"{HEAD}{ticker};{day};1;1;1;13,99;250\r\n".encode()


def test_shares_are_read_from_the_table() -> None:
    assert ilboursa.parse_stocks(TABLE) == [Stock("SFBT", "SFBT"), Stock("LNDOR", "LAND'OR")]
    with pytest.raises(ValueError, match="no share"):
        ilboursa.parse_stocks("<html></html>")
    with pytest.raises(ValueError, match="no download form"):
        ilboursa.parse_token("<html></html>")


def test_prices_are_exact_and_bad_lines_are_left_out() -> None:
    lines = [
        "SFBT;25/12/2026;13,9;14;13,7;13,99;470717",
        "SFBT;26/12/2026;1;1;1;0;5",
        "SFBT;32/12/2026;1;1;1;1;5",
        "SFBT;24/12/2026;1;1;1;NaN;5",
        "SFBT;24/12/2026;1;1;1;1;Infinity",
        "OTHER;24/12/2026;1;1;1;1;5",
        "SFBT;24/12/2026",
    ]
    quotes = ilboursa.parse_csv((HEAD + "\r\n".join(lines)).encode(), "SFBT")
    assert quotes == [Quote("SFBT", UNTIL, Decimal("13.99"), 470717)]
    untraded = "<p>Pas de données disponibles pour les dates choisies</p>"
    assert ilboursa.parse_csv(untraded.encode(), "SFBT") == []
    with pytest.raises(ValueError, match="not a price file"):
        ilboursa.parse_csv(b"<html>", "SFBT")


@pytest.mark.parametrize(
    ("closes", "kept"),
    [
        (["21.33", "8.95", "22.92"], ["21.33", "22.92"]),  # one wrong day
        (["10", "5", "5.1"], ["10", "5", "5.1"]),  # a real fall stays
        (["10", "10.5", "10"], ["10", "10.5", "10"]),
        (["10", "4"], ["10", "4"]),  # the last price cannot be checked yet
        ([], []),
    ],
)
def test_a_misprinted_price_is_left_out(closes: list[str], kept: list[str]) -> None:
    quotes = [Quote("A", date(2026, 4, i + 1), Decimal(c), 1) for i, c in enumerate(closes)]
    assert [str(q.close) for q in figures.without_misprints(quotes)] == kept


def test_a_very_large_move_is_reported() -> None:
    days = [date(2026, 9, d) for d in (10, 11, 15)]
    closes = ["14.10", "14.19", "10.20"]
    quotes = [Quote("A", d, Decimal(c), 1) for d, c in zip(days, closes, strict=True)]
    assert figures.last_jump(quotes) == days[2]
    assert figures.last_jump(quotes[:2]) is None


def test_downloads_never_span_more_than_three_calendar_months() -> None:
    cut = list(refresh.periods(date(2025, 12, 20), date(2026, 6, 10)))
    assert cut == [
        (date(2025, 12, 20), date(2026, 2, 28)),
        (date(2026, 3, 1), date(2026, 5, 31)),
        (date(2026, 6, 1), date(2026, 6, 10)),
    ]
    assert list(refresh.periods(date(2026, 1, 2), date(2026, 1, 1))) == []


def test_today_counts_only_after_the_close() -> None:
    assert refresh.last_close_day(datetime(2026, 12, 28, 12, tzinfo=UTC)) == date(2026, 12, 27)
    assert refresh.last_close_day(datetime(2026, 12, 28, 16, tzinfo=UTC)) == date(2026, 12, 28)


def test_the_first_run_reads_a_year_then_only_what_is_missing(store) -> None:
    site = FakeSite()
    saved, failed = refresh.refresh_quotes(site, store, UNTIL)
    assert (saved, failed) == (15, [])
    assert site.forms[0] == (INDEX, "2025-12-20", "2026-02-28"), "the index comes first"
    assert refresh.refresh_quotes(site, store, UNTIL) == (0, [])
    again = FakeSite()
    refresh.refresh_quotes(again, store, date(2026, 12, 28))
    assert again.forms[1] == ("SFBT", "2026-12-26", "2026-12-28")
    assert [s.ticker for s in store.stocks()] == ["LNDOR", "SFBT"]


def test_one_unreadable_share_does_not_stop_the_others(store) -> None:
    saved, failed = refresh.refresh_quotes(FakeSite("SFBT"), store, UNTIL)
    assert (saved, failed) == (10, ["SFBT"])
    assert "SFBT" not in store.checked(), "it is tried again next time"


def test_a_refusing_site_is_left_alone(store, monkeypatch) -> None:
    monkeypatch.setattr(refresh, "MAX_FAILURES", 2)
    site = FakeSite(INDEX, "SFBT", "LNDOR")
    assert refresh.refresh_quotes(site, store, UNTIL) == (0, [INDEX, "SFBT"])
    assert len(site.forms) == 2


def test_the_index_goes_back_ten_years_once(store) -> None:
    refresh.refresh_quotes(FakeSite(), store, UNTIL)
    site = FakeSite()
    saved = refresh.refresh_index_history(site, store, UNTIL)
    assert {ticker for ticker, _, _ in site.forms} == {INDEX}, "shares stay at one year"
    assert site.forms[0][2] == "2025-12-19", "newest first, up to the day before the known year"
    assert site.forms[-1][1] == "2016-10-01", "whole quarters, at least ten years"
    assert all(a[:4] == b[:4] for _, a, b in site.forms), "the site refuses some across New Year"
    assert saved == len(site.forms) <= 40
    again = FakeSite()
    assert refresh.refresh_index_history(again, store, UNTIL) == 0
    assert refresh.refresh_index_history(again, store, date(2026, 12, 28)) == 0
    assert again.forms == []
    assert store.checked()[INDEX] == UNTIL, "the daily download is not disturbed"


def test_an_interrupted_history_starts_again_where_it_stopped(store) -> None:
    class Tired(FakeSite):
        def post(self, url: str, form) -> bytes:
            if len(self.forms) == 3:
                raise OSError("timed out")
            return super().post(url, form)

    refresh.refresh_quotes(FakeSite(), store, UNTIL)
    first, second = Tired(), FakeSite()
    with pytest.raises(OSError, match="timed out"):
        refresh.refresh_index_history(first, store, UNTIL)
    refresh.refresh_index_history(second, store, UNTIL)
    assert second.forms[0][2] < first.forms[-1][1], "nothing is asked twice"
    asked = [(date.fromisoformat(a), date.fromisoformat(b)) for _, a, b in first.forms]
    asked += [(date.fromisoformat(a), date.fromisoformat(b)) for _, a, b in second.forms]
    assert all((late[0] - early[1]).days == 1 for late, early in pairwise(asked)), "no hole"


def test_no_history_before_the_first_daily_download(store) -> None:
    site = FakeSite()
    assert refresh.refresh_index_history(site, store, UNTIL) == 0
    assert site.forms == []


def test_quotes_are_read_back_exactly(store) -> None:
    store.save_quotes([Quote("A", UNTIL, Decimal("0.42"), 7), Quote("B", UNTIL, Decimal(2), 1)])
    assert store.quotes(["A"]) == {"A": [Quote("A", UNTIL, Decimal("0.42"), 7)]}
    assert set(store.quotes()) == {"A", "B"}


# --- Headlines ---
STOCKS = [Stock("STAR", "STAR"), Stock("PGH", "POULINA GROUP HOLDING"), Stock("BTE", "BTE (ADP)")]


@pytest.mark.parametrize(
    ("title", "tickers"),
    [
        ("STAR : bénéfice en hausse", ("STAR",)),
        ("Une star du football à Tunis", None),
        ("Poulina investit au Maroc", ("PGH",)),
        ("La BTE et la STAR signent un accord", ("STAR", "BTE")),
        ("Le Tunindex recule", ()),
        ("Météo du jour", None),
    ],
)
def test_headlines_are_linked_to_companies(title: str, tickers) -> None:
    kept = news.select([RawItem(title, "", "https://x.tn/1", UNTIL)], "S", STOCKS)
    assert (kept[0].tickers if kept else None) == tickers


def test_news_are_stored_and_a_failing_source_is_reported(store) -> None:
    store.save_stocks(STOCKS)
    feed = (
        "<rss><item><title>STAR : dividende</title><link>https://x.tn/1</link>"
        "<pubDate>Fri, 25 Dec 2026 10:00:00 +0100</pubDate></item>"
        "<item><title>STAR : vieux dividende</title><link>https://x.tn/2</link>"
        "<pubDate>Thu, 18 Apr 2019 10:00:00 +0100</pubDate></item></rss>"
    )
    answers = {"https://up.tn": feed.encode(), "https://down.tn": b"<html>"}
    sources = [NewsSource(n, SourceKind.PRESS, f"https://{n}.tn") for n in ("down", "up")]
    assert refresh.refresh_news(answers.__getitem__, store, UNTIL, sources) == (1, ["down"])
    refresh.refresh_news(answers.__getitem__, store, UNTIL, sources)
    assert [n.tickers for n in store.news(10)] == [("STAR",)], "read twice, stored once"
    assert len(store.news(10, "STAR")) == 1
    assert store.news(10, "PGH") == []

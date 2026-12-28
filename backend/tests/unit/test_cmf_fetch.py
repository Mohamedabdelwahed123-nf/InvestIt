"""Polite download of the CMF daily NAV workbooks: listing parsing, crawl delay, cache."""

from datetime import date
from pathlib import Path

from backend.data import cmf_fetch
from backend.data.cmf_fetch import DailyFile, PoliteClient, discover, download, parse_listing

ENTRY = (
    "<h2>Valeurs liquidatives du {d} {m} {y}</h2></div></div></div>  </div>"
    '<div class="group-right"><a href=https://www.cmf.tn/sites/default/files/pdfs/epargne/vl/'
    "{f}><a href=https://www.cmf.tn/x/{f}>file</a></div>"
)


def listing(*entries: tuple[int, str, int, str]) -> str:
    body = "".join(ENTRY.format(d=d, m=m, y=y, f=f) for d, m, y, f in entries)
    return f"<html>{body}</html>"


def test_parse_listing_reads_dates_and_workbook_links() -> None:
    html = listing(
        (16, "Décembre", 2026, "vl_du_16_decembre_2026.xlsx"),
        (2, "F&eacute;vrier", 2025, "vl_du_02_fevrier_2025.xls"),
    )
    base = "https://www.cmf.tn/sites/default/files/pdfs/epargne/vl/"
    files = parse_listing(html)
    assert files == [
        DailyFile(date(2026, 12, 16), base + "vl_du_16_decembre_2026.xlsx"),
        DailyFile(date(2025, 2, 2), base + "vl_du_02_fevrier_2025.xls"),
    ]
    assert files[0].filename == "vl_2026-12-16.xlsx"
    assert files[1].filename == "vl_2025-02-02.xls"


def test_parse_listing_skips_entries_without_a_workbook_or_with_an_unknown_month() -> None:
    html = listing((1, "Brumaire", 2026, "a.xlsx"), (3, "Mars", 2026, "report.pdf"))
    assert parse_listing(html) == []


class FakeClock:
    def __init__(self) -> None:
        self.now = 0.0
        self.sleeps: list[float] = []

    def monotonic(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


def test_client_waits_the_crawl_delay_between_requests() -> None:
    clock = FakeClock()
    calls: list[str] = []

    def opener(url: str) -> bytes:
        calls.append(url)
        return b"ok"

    client = PoliteClient(opener=opener, delay=10, monotonic=clock.monotonic, sleep=clock.sleep)
    assert client.get("https://a") == b"ok"
    clock.now += 3
    client.get("https://b")
    assert calls == ["https://a", "https://b"]
    assert clock.sleeps == [7]


def test_discover_walks_pages_until_the_start_date() -> None:
    pages = {
        0: listing((16, "Décembre", 2026, "a.xlsx"), (15, "Décembre", 2026, "b.xlsx")),
        1: listing((14, "Décembre", 2026, "c.xlsx"), (13, "Décembre", 2026, "d.xlsx")),
        2: listing((12, "Décembre", 2026, "e.xlsx")),
    }
    seen: list[int] = []

    class Client:
        def get(self, url: str) -> bytes:
            page = int(url.rsplit("=", 1)[1])
            seen.append(page)
            return pages.get(page, "<html></html>").encode()

    files = discover(Client(), since=date(2026, 12, 14))
    assert [f.day.day for f in files] == [16, 15, 14]
    assert seen == [0, 1]


def test_discover_stops_on_an_empty_page() -> None:
    class Client:
        def get(self, url: str) -> bytes:
            return b"<html></html>"

    assert discover(Client(), since=date(2020, 1, 1)) == []


def test_download_skips_cached_files(tmp_path: Path) -> None:
    (tmp_path / "vl_2026-12-16.xlsx").write_bytes(b"cached")
    files = [
        DailyFile(date(2026, 12, 16), "https://x/a.xlsx"),
        DailyFile(date(2026, 12, 15), "https://x/b.xlsx"),
    ]
    fetched: list[str] = []

    class Client:
        def get(self, url: str) -> bytes:
            fetched.append(url)
            return b"PK-new"

    assert download(Client(), files, tmp_path) == (1, 1)
    assert fetched == ["https://x/b.xlsx"]
    assert (tmp_path / "vl_2026-12-15.xlsx").read_bytes() == b"PK-new"
    assert (tmp_path / "vl_2026-12-16.xlsx").read_bytes() == b"cached"


def test_download_keeps_going_after_a_failed_file(tmp_path: Path) -> None:
    files = [
        DailyFile(date(2026, 12, 16), "https://x/bad.xlsx"),
        DailyFile(date(2026, 12, 15), "https://x/ok.xlsx"),
    ]

    class Client:
        def get(self, url: str) -> bytes:
            if "bad" in url:
                raise OSError("HTTP 404")
            return b"PK"

    assert download(Client(), files, tmp_path) == (1, 0)
    assert not (tmp_path / "vl_2026-12-16.xlsx").exists()


def test_user_agent_is_generic() -> None:
    assert "invesit" not in cmf_fetch.USER_AGENT.lower(), "the project stays unnamed"
    assert "@" not in cmf_fetch.USER_AGENT

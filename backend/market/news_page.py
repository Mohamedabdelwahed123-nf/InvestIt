"""Diwan FM has no feed: its news pages are read instead (allowed by the site's robots.txt).

Each article is an "article-box": a linked title, a photo filed under its day, a summary. The
page itself often gives only a relative time ("3 hours ago"), so the date is the photo's day; a
box without one is left out. A page without any article raises, so that a new layout is reported
as "not read" instead of looking like a day without news.
"""

import re

from backend.market.news import MAX_SUMMARY, MAX_TITLE, RawItem, parse_date, plain_text

SITE = "https://diwanfm.net"
_BOX = re.compile(r'<div class="article-box')
_TITLE = re.compile(
    r'<h4>\s*<a href="(' + re.escape(SITE) + r'/news/[^"\s]+)"[^>]*>(.*?)</a>', re.S
)
_DAY = re.compile(r"/photos/posts/(\d{4})/(\d{2})/(\d{2})/")
_SUMMARY = re.compile(r"<p>(.*?)</p>", re.S)


def _article(box: str) -> RawItem | None:
    title, day, summary = _TITLE.search(box), _DAY.search(box), _SUMMARY.search(box)
    published = parse_date("-".join(day.groups())) if day else None
    if not (title and published):
        return None
    text = plain_text(title.group(2), MAX_TITLE)
    about = plain_text(summary.group(1), MAX_SUMMARY) if summary else ""
    return RawItem(text, about, title.group(1), published) if text else None


def parse_page(content: bytes) -> list[RawItem]:
    """Articles of a Diwan FM news page. Raises ValueError when there is none."""
    boxes = _BOX.split(content.decode("utf-8", "replace"))[1:]
    items = [item for box in boxes if (item := _article(box))]
    if not items:
        raise ValueError("no article found on the page")
    return items

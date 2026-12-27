"""Text helpers shared by the news filter, the market report parser and the chat."""

import re
import unicodedata
from collections.abc import Iterable

# NFKD already turns every alef into the bare one; these are the other variants.
_ARABIC_LETTERS = str.maketrans({"ى": "ي", "ة": "\u0647", "ـ": None})
_ARABIC = re.compile(r"[\u0600-\u06ff]")
# One-letter words glued to the next one (and, then, with, for, like), then the article.
_ARABIC_PREFIX = "(?:[وفبكل]?ال|لل|[وفبكل])?"


def has_arabic(text: str) -> bool:
    return bool(_ARABIC.search(text))


def normalise(text: str) -> str:
    """Lower case, no accents, straight apostrophes, one spelling per Arabic letter."""
    text = text.lower().replace("œ", "oe")
    text = text.replace("\u2019", "'").replace("\u02bc", "'")
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    return " ".join(text.translate(_ARABIC_LETTERS).split())


def _word(term: str) -> str:
    words = [re.escape(w) for w in normalise(term).split()]
    if has_arabic(term):
        return _ARABIC_PREFIX + rf"\s+{_ARABIC_PREFIX}".join(words)
    return r"\s+".join(words)


def any_term(terms: Iterable[str]) -> re.Pattern[str]:
    """Whole-word pattern for any of `terms`, to search in normalised text."""
    longest_first = sorted({_word(t) for t in terms}, key=len, reverse=True)
    return re.compile(rf"(?<!\w)(?:{'|'.join(longest_first)})(?!\w)")

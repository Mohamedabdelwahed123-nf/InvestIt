"""Split document pages into overlapping chunks that never cross a page (exact citations).

Whitespace is normalised; a chunk ends on a sentence end when one is close, otherwise on a word
boundary, so words are never cut. `overlap` characters are repeated at the start of the next chunk
(also cut on a word boundary) so a definition split between two chunks is still found.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass

DEFAULT_SIZE = 800
DEFAULT_OVERLAP = 150
_SPACES = re.compile(r"\s+")
_SENTENCE_END = re.compile(r"[.!?;:](?=\s)")


@dataclass(frozen=True, slots=True)
class Chunk:
    document: str
    page: int  # 1-based page number in the document
    index: int  # position of the chunk in the whole document (0-based)
    text: str


def _cut(text: str, size: int) -> int:
    """End of the next chunk in `text` (at most `size` characters)."""
    if len(text) <= size:
        return len(text)
    window = text[: size + 1]
    ends = [m.end() for m in _SENTENCE_END.finditer(window) if m.end() >= size // 2]
    if ends:
        return ends[-1]
    space = window.rfind(" ")
    return space if space > 0 else size  # one giant "word": hard cut


def _overlap_start(text: str, end: int, overlap: int) -> int:
    start = max(0, end - overlap)
    if start == 0:
        return 0
    space = text.find(" ", start, end)
    return space + 1 if space != -1 else end


def split_text(text: str, size: int = DEFAULT_SIZE, overlap: int = DEFAULT_OVERLAP) -> list[str]:
    if size < 50 or not 0 <= overlap < size // 2:
        raise ValueError("need size >= 50 and 0 <= overlap < size / 2")
    text = _SPACES.sub(" ", text).strip()
    parts: list[str] = []
    start = 0
    while start < len(text):
        end = start + _cut(text[start:], size)
        parts.append(text[start:end].strip())
        if end >= len(text):
            break
        start = _overlap_start(text, end, overlap) if overlap else end
    return [p for p in parts if p]


def chunk_pages(
    document: str,
    pages: Sequence[str],
    size: int = DEFAULT_SIZE,
    overlap: int = DEFAULT_OVERLAP,
) -> list[Chunk]:
    """Chunks of every page, numbered across the document. Empty pages give no chunk."""
    chunks: list[Chunk] = []
    for page_no, text in enumerate(pages, start=1):
        for part in split_text(text, size, overlap):
            chunks.append(Chunk(document, page_no, len(chunks), part))
    return chunks

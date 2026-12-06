"""Ingest prospectus PDFs into the chunk store: read pages -> chunk -> embed -> replace document.

Re-running is safe: each document's chunks are replaced for the current embedding model.
The document name stored (and cited) is the PDF file name.

Usage: uv run python -m backend.rag.ingest [PDF ...] [--db-url URL]
       (default: every PDF in backend/data/prospectuses/)
"""

import argparse
import re
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from langchain_core.embeddings import Embeddings

from backend.rag.chunking import DEFAULT_OVERLAP, DEFAULT_SIZE, chunk_pages
from backend.rag.store import ChunkStore

PROSPECTUS_DIR = Path(__file__).resolve().parents[1] / "data" / "prospectuses"
_SAFE_NAME = re.compile(r"^[^\[\],]{1,200}$")  # names are cited as "[name, p. N]"


class IngestError(ValueError):
    """A PDF cannot be ingested (unreadable, no text, or a name that cannot be cited)."""


@dataclass(frozen=True, slots=True)
class IngestReport:
    document: str
    pages: int
    chunks: int


def read_pdf_pages(path: Path) -> list[str]:
    from pypdf import PdfReader
    from pypdf.errors import PdfReadError

    try:
        return [page.extract_text() or "" for page in PdfReader(path).pages]
    except (PdfReadError, OSError) as e:
        raise IngestError(f"{path.name}: unreadable PDF ({type(e).__name__})") from None


def ingest_pages(
    document: str,
    pages: Sequence[str],
    store: ChunkStore,
    embedder: Embeddings,
    model: str,
    *,
    size: int = DEFAULT_SIZE,
    overlap: int = DEFAULT_OVERLAP,
) -> IngestReport:
    if not _SAFE_NAME.match(document):
        raise IngestError(f"document name {document!r} must not contain '[', ']' or ','")
    chunks = chunk_pages(document, pages, size, overlap)
    if not chunks:
        raise IngestError(f"{document}: no text found (scanned PDF? OCR it first)")
    vectors = embedder.embed_documents([c.text for c in chunks])
    store.replace_document(model, chunks, vectors)
    return IngestReport(document=document, pages=len(pages), chunks=len(chunks))


def ingest_pdf(path: Path, store: ChunkStore, embedder: Embeddings, model: str) -> IngestReport:
    return ingest_pages(path.name, read_pdf_pages(path), store, embedder, model)


def _args(argv: Sequence[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Ingest prospectus PDFs into pgvector.")
    p.add_argument("pdfs", nargs="*", type=Path, help=f"default: all PDFs in {PROSPECTUS_DIR}")
    p.add_argument("--db-url", default=None, help="SQLAlchemy URL (default: DATABASE_URL)")
    return p.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    from backend.config import get_settings
    from backend.db.session import make_engine, make_session_factory
    from backend.rag.embeddings import EmbeddingConfigError, embedding_model_name, make_embeddings
    from backend.rag.store import PgVectorChunkStore

    args = _args(argv)
    pdfs = args.pdfs or sorted(PROSPECTUS_DIR.glob("*.pdf"))
    if not pdfs:
        print(f"No prospectus PDF found in {PROSPECTUS_DIR}.", file=sys.stderr)
        return 1
    settings = get_settings()
    try:
        embedder = make_embeddings(settings)
    except EmbeddingConfigError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    engine = make_engine(args.db_url)
    store = PgVectorChunkStore(make_session_factory(engine))
    failed = 0
    try:
        for pdf in pdfs:
            try:
                r = ingest_pdf(pdf, store, embedder, embedding_model_name(settings))
                print(f"{r.document}: {r.pages} page(s), {r.chunks} chunk(s)")
            except IngestError as e:
                failed += 1
                print(f"Error: {e}", file=sys.stderr)
    finally:
        engine.dispose()
    return 1 if failed else 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())

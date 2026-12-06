"""Where prospectus chunks and their embeddings live: pgvector (production) or memory (tests).

Both stores keep vectors per `embedding_model`, replace a whole document on re-ingestion
(idempotent) and return `Passage`s with a cosine similarity score (higher = closer).
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session, sessionmaker

from backend.db.models import ProspectusChunkRow
from backend.rag.chunking import Chunk


@dataclass(frozen=True, slots=True)
class Passage:
    document: str
    page: int
    chunk_index: int
    text: str
    score: float

    @property
    def citation(self) -> str:
        return f"[{self.document}, p. {self.page}]"


class ChunkStore(Protocol):
    def replace_document(
        self, model: str, chunks: Sequence[Chunk], vectors: Sequence[Sequence[float]]
    ) -> int: ...

    def search(self, model: str, vector: Sequence[float], k: int) -> list[Passage]: ...

    def documents(self, model: str) -> list[str]: ...


def _check(chunks: Sequence[Chunk], vectors: Sequence[Sequence[float]]) -> str:
    if len(chunks) != len(vectors):
        raise ValueError("one vector per chunk is required")
    names = {c.document for c in chunks}
    if len(names) != 1:
        raise ValueError("replace_document takes the chunks of exactly one document")
    return names.pop()


def cosine(a: Sequence[float], b: Sequence[float]) -> float:
    if len(a) != len(b):
        raise ValueError("vectors of different dimensions")
    na, nb = math.sqrt(sum(x * x for x in a)), math.sqrt(sum(y * y for y in b))
    if not na or not nb:
        return 0.0
    return sum(x * y for x, y in zip(a, b, strict=True)) / (na * nb)


def _similarity(distance: float | None) -> float:
    """pgvector cosine distance -> similarity; NaN/NULL (zero vector) -> 0."""
    if distance is None or math.isnan(distance):
        return 0.0
    return 1.0 - float(distance)


class InMemoryChunkStore:
    def __init__(self) -> None:
        self._rows: dict[tuple[str, str], list[tuple[Chunk, tuple[float, ...]]]] = {}

    def replace_document(
        self, model: str, chunks: Sequence[Chunk], vectors: Sequence[Sequence[float]]
    ) -> int:
        document = _check(chunks, vectors)
        self._rows[(model, document)] = [
            (c, tuple(v)) for c, v in zip(chunks, vectors, strict=True)
        ]
        return len(chunks)

    def search(self, model: str, vector: Sequence[float], k: int) -> list[Passage]:
        scored = [
            Passage(c.document, c.page, c.index, c.text, cosine(vector, v))
            for (m, _), rows in self._rows.items()
            if m == model
            for c, v in rows
        ]
        scored.sort(key=lambda p: (-p.score, p.document, p.chunk_index))
        return scored[:k]

    def documents(self, model: str) -> list[str]:
        return sorted(doc for m, doc in self._rows if m == model)


class PgVectorChunkStore:
    """Postgres + pgvector: exact cosine search (`<=>`) over one embedding model's chunks."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def replace_document(
        self, model: str, chunks: Sequence[Chunk], vectors: Sequence[Sequence[float]]
    ) -> int:
        document = _check(chunks, vectors)
        rows = [
            ProspectusChunkRow(
                document=c.document,
                page=c.page,
                chunk_index=c.index,
                text=c.text,
                embedding_model=model,
                embedding=list(v),
            )
            for c, v in zip(chunks, vectors, strict=True)
        ]
        with self._session_factory.begin() as s:
            s.execute(
                delete(ProspectusChunkRow).where(
                    ProspectusChunkRow.embedding_model == model,
                    ProspectusChunkRow.document == document,
                )
            )
            s.add_all(rows)
        return len(rows)

    def search(self, model: str, vector: Sequence[float], k: int) -> list[Passage]:
        distance = ProspectusChunkRow.embedding.cosine_distance(vector)
        stmt = (
            select(
                ProspectusChunkRow.document,
                ProspectusChunkRow.page,
                ProspectusChunkRow.chunk_index,
                ProspectusChunkRow.text,
                distance.label("distance"),
            )
            .where(ProspectusChunkRow.embedding_model == model)
            .order_by(distance, ProspectusChunkRow.document, ProspectusChunkRow.chunk_index)
            .limit(k)
        )
        with self._session_factory() as s:
            return [
                Passage(doc, page, idx, text, _similarity(dist))
                for doc, page, idx, text, dist in s.execute(stmt)
            ]

    def documents(self, model: str) -> list[str]:
        stmt = (
            select(ProspectusChunkRow.document)
            .where(ProspectusChunkRow.embedding_model == model)
            .group_by(ProspectusChunkRow.document)
            .order_by(func.min(ProspectusChunkRow.document))
        )
        with self._session_factory() as s:
            return list(s.scalars(stmt))

"""Retrieval with citations, and the `retrieve` tool the moderator may call.

The tool returns passages as text, each prefixed by its citation "[document, p. N]", plus the
passages themselves as the tool artifact so the graph can keep them for the safety check.
"""

import asyncio
from dataclasses import asdict, dataclass

from langchain_core.embeddings import Embeddings
from langchain_core.tools import BaseTool, StructuredTool
from pydantic import BaseModel, Field

from backend.config import Settings
from backend.rag.store import ChunkStore, Passage

RETRIEVE_TOOL = "retrieve"
NO_PASSAGE = "No passage found in the prospectuses."
DEFAULT_MIN_SCORE = 0.0  # scores differ by model: tune once the provider is chosen


class RetrieveInput(BaseModel):
    query: str = Field(
        min_length=2,
        max_length=300,
        description="What to look up, e.g. 'definition of a bond SICAV' or 'entry fees'.",
    )


@dataclass(frozen=True)
class Retriever:
    store: ChunkStore
    embedder: Embeddings
    model: str
    k: int = 4
    min_score: float = DEFAULT_MIN_SCORE

    def retrieve(self, query: str) -> list[Passage]:
        """Top-k passages for `query`, most similar first; weak matches are dropped."""
        query = RetrieveInput(query=query).query.strip()
        vector = self.embedder.embed_query(query)
        return [
            p for p in self.store.search(self.model, vector, self.k) if p.score >= self.min_score
        ]

    async def aretrieve(self, query: str) -> list[Passage]:
        return await asyncio.to_thread(self.retrieve, query)


def format_passages(passages: list[Passage]) -> str:
    if not passages:
        return NO_PASSAGE
    return "\n\n".join(f"{p.citation} {p.text}" for p in passages)


def passage_dict(passage: Passage) -> dict:
    return asdict(passage)


def make_retrieve_tool(retriever: Retriever) -> BaseTool:
    """LangChain tool: content = cited passages, artifact = the passages as dicts."""

    async def run(query: str) -> tuple[str, list[dict]]:
        passages = await retriever.aretrieve(query)
        return format_passages(passages), [passage_dict(p) for p in passages]

    return StructuredTool.from_function(
        coroutine=run,
        name=RETRIEVE_TOOL,
        description=(
            "Search the fund prospectuses for a definition or a rule (fees, lock-up, what a "
            "SICAV/FCP is). Returns passages, each starting with its citation [document, p. N]. "
            "Cite that exact citation after any sentence that uses the passage."
        ),
        args_schema=RetrieveInput,
        response_format="content_and_artifact",
    )


def retrieve_tool_from_settings(settings: Settings) -> BaseTool | None:
    """The moderator's retrieve tool for RAG_STORE=db (pgvector), or None when RAG is off."""
    if settings.rag_store == "none":
        return None
    from backend.db.session import make_engine, make_session_factory
    from backend.rag.embeddings import embedding_model_name, make_embeddings
    from backend.rag.store import PgVectorChunkStore

    store = PgVectorChunkStore(make_session_factory(make_engine(settings.database_url)))
    retriever = Retriever(
        store=store,
        embedder=make_embeddings(settings),
        model=embedding_model_name(settings),
        k=settings.rag_top_k,
    )
    return make_retrieve_tool(retriever)

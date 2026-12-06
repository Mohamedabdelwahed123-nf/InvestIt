"""pgvector chunk store and SQL data_flags on a real Postgres 16 + pgvector (skipped if none)."""

from collections.abc import Iterator
from datetime import date
from pathlib import Path

import pytest
from sqlalchemy import Engine, text

from backend.db.domain import Category, DataFlagRecord, FundRecord
from backend.db.repository import SqlFundRepository, UnknownFundError
from backend.db.session import make_session_factory
from backend.rag import ingest
from backend.rag.chunking import Chunk
from backend.rag.embeddings import FAKE_MODEL, HashingEmbeddings
from backend.rag.ingest import ingest_pages
from backend.rag.retrieve import Retriever
from backend.rag.store import InMemoryChunkStore, PgVectorChunkStore
from backend.tests.fixtures.pdf import make_pdf

pytestmark = pytest.mark.db

BOND = "Une SICAV obligataire investit en obligations. Frais de gestion: 1,5 % par an."
EQUITY = "Un FCP actions investit en actions cotees a la Bourse de Tunis. Duree conseillee: 5 ans."


@pytest.fixture
def pg_store(pg_engine: Engine) -> Iterator[PgVectorChunkStore]:
    yield PgVectorChunkStore(make_session_factory(pg_engine))
    with pg_engine.begin() as conn:
        conn.execute(text("TRUNCATE prospectus_chunks RESTART IDENTITY"))


def _load(store) -> None:
    ingest_pages("bond.pdf", [BOND], store, HashingEmbeddings(), FAKE_MODEL)
    ingest_pages("equity.pdf", ["Sommaire", EQUITY], store, HashingEmbeddings(), FAKE_MODEL)


def test_pgvector_search_matches_the_in_memory_store(pg_store: PgVectorChunkStore) -> None:
    memory = InMemoryChunkStore()
    _load(pg_store)
    _load(memory)
    query = HashingEmbeddings().embed_query("frais de gestion obligations")
    from_pg = pg_store.search(FAKE_MODEL, query, 3)
    from_memory = memory.search(FAKE_MODEL, query, 3)
    assert [(p.document, p.page, p.chunk_index) for p in from_pg] == [
        (p.document, p.page, p.chunk_index) for p in from_memory
    ]
    for a, b in zip(from_pg, from_memory, strict=True):
        assert a.score == pytest.approx(b.score, abs=1e-6)
    assert from_pg[0].citation == "[bond.pdf, p. 1]"


def test_pgvector_replaces_documents_and_separates_models(pg_store: PgVectorChunkStore) -> None:
    _load(pg_store)
    _load(pg_store)  # idempotent
    assert pg_store.documents(FAKE_MODEL) == ["bond.pdf", "equity.pdf"]
    pg_store.replace_document("other", [Chunk("x.pdf", 1, 0, "autre")], [[1.0, 0.0, 0.0]])
    assert pg_store.documents("other") == ["x.pdf"]
    assert len(pg_store.search(FAKE_MODEL, HashingEmbeddings().embed_query("x"), 10)) == 3
    zero = pg_store.search("other", [0.0, 0.0, 0.0], 1)
    assert zero[0].score == 0.0  # zero vector: no similarity rather than NaN


def test_retriever_on_pgvector(pg_store: PgVectorChunkStore) -> None:
    _load(pg_store)
    r = Retriever(pg_store, HashingEmbeddings(), FAKE_MODEL, k=1)
    assert r.retrieve("FCP actions Bourse")[0].citation == "[equity.pdf, p. 2]"


def test_sql_data_flags_are_idempotent(sql_repo: SqlFundRepository) -> None:
    sql_repo.upsert_funds([FundRecord("A", "A", "M", Category.BOND_SICAV)])
    flag = DataFlagRecord("A", date(2026, 12, 1), "NAV gap 2.00% between sources")
    assert sql_repo.add_data_flags([flag, flag]) == 1
    assert sql_repo.add_data_flags([flag]) == 0
    assert sql_repo.add_data_flags([]) == 0
    assert sql_repo.list_data_flags() == [flag]
    assert sql_repo.list_data_flags("B") == []
    with pytest.raises(UnknownFundError):
        sql_repo.add_data_flags([DataFlagRecord("B", date(2026, 12, 1), "x")])


def test_ingest_cli_into_pgvector(
    pg_url: str, pg_store: PgVectorChunkStore, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    pdf = make_pdf(tmp_path / "prospectus_bond.pdf", [["Sommaire"], [BOND]])
    assert ingest.main([str(pdf), "--db-url", pg_url]) == 0
    assert ingest.main([str(pdf), "--db-url", pg_url]) == 0  # re-run replaces, no duplicates
    assert "prospectus_bond.pdf: 2 page(s), 2 chunk(s)" in capsys.readouterr().out
    r = Retriever(pg_store, HashingEmbeddings(), FAKE_MODEL, k=5)
    found = r.retrieve("frais de gestion")
    assert len(found) == 2
    assert found[0].citation == "[prospectus_bond.pdf, p. 2]"

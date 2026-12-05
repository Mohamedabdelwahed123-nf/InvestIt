"""RAG: chunking, embedding factory, in-memory store, ingestion and retrieval with citations."""

from itertools import pairwise
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

from backend.config import Settings
from backend.rag import embeddings as emb
from backend.rag import ingest
from backend.rag.chunking import Chunk, chunk_pages, split_text
from backend.rag.embeddings import (
    FAKE_MODEL,
    EmbeddingConfigError,
    HashingEmbeddings,
    embedding_model_name,
    make_embeddings,
)
from backend.rag.ingest import IngestError, ingest_pages, ingest_pdf
from backend.rag.retrieve import (
    NO_PASSAGE,
    Retriever,
    format_passages,
    make_retrieve_tool,
    retrieve_tool_from_settings,
)
from backend.rag.store import InMemoryChunkStore, Passage, cosine
from backend.tests.fixtures.pdf import make_pdf

BOND_PAGE = (
    "Une SICAV obligataire investit surtout en obligations et en titres de creance. "
    "Le rachat des parts est possible chaque jour ouvrable a la valeur liquidative. "
    "Frais de gestion maximum: 1,5 % TTC par an."
)
EQUITY_PAGE = (
    "Un FCP actions investit au moins 60 % de ses actifs en actions cotees a la Bourse de Tunis. "
    "La valeur des parts peut baisser fortement. Duree de placement recommandee: 5 ans."
)


# --- chunking ---------------------------------------------------------------------------------


def test_short_page_is_one_chunk_with_normalised_spaces() -> None:
    assert split_text("  A  short\n page.  ") == ["A short page."]
    assert split_text("   ") == []


def test_chunks_end_on_sentences_and_overlap_on_words() -> None:
    text = " ".join(f"Sentence number {i} is here." for i in range(40))
    parts = split_text(text, size=120, overlap=30)
    assert len(parts) > 5
    assert all(len(p) <= 120 for p in parts)
    assert all(p.endswith(".") for p in parts[:-1])
    for before, after in pairwise(parts):
        assert after.split(" ")[0] in before  # the overlap repeats whole words


def test_a_giant_word_is_hard_cut() -> None:
    assert split_text("x" * 130, size=50, overlap=0) == ["x" * 50, "x" * 50, "x" * 30]


def test_bad_sizes_are_refused() -> None:
    with pytest.raises(ValueError):
        split_text("abc", size=10)
    with pytest.raises(ValueError):
        split_text("abc", size=100, overlap=60)


@given(st.text(alphabet=st.sampled_from("ab .\n"), max_size=600))
def test_chunking_never_loses_words(text: str) -> None:
    words = text.split()
    parts = split_text(text, size=60, overlap=10)
    assert all(len(p) <= 60 for p in parts)
    rebuilt = " ".join(parts).split()
    assert set(words) <= set(rebuilt)
    assert len(rebuilt) >= len(words)


def test_chunks_never_cross_pages_and_are_numbered_across_the_document() -> None:
    chunks = chunk_pages("p.pdf", [BOND_PAGE, "", EQUITY_PAGE], size=120, overlap=20)
    assert {c.page for c in chunks} == {1, 3}
    assert [c.index for c in chunks] == list(range(len(chunks)))
    assert all(c.document == "p.pdf" for c in chunks)
    assert "".join(c.text for c in chunks if c.page == 3).startswith("Un FCP actions")


# --- embeddings -------------------------------------------------------------------------------


def test_hashing_embeddings_are_deterministic_normalised_and_accent_blind() -> None:
    e = HashingEmbeddings()
    a, b = e.embed_query("Société obligataire"), e.embed_documents(["SOCIETE obligataire"])[0]
    assert a == b
    assert len(a) == 1024
    assert abs(sum(v * v for v in a) - 1) < 1e-9
    assert e.embed_query("!") == [0.0] * 1024
    assert cosine(e.embed_query("frais de gestion"), e.embed_query("les frais de gestion")) > 0.8


def test_factory_fake_is_the_default() -> None:
    settings = Settings(_env_file=None)
    assert isinstance(make_embeddings(settings), HashingEmbeddings)
    assert embedding_model_name(settings) == FAKE_MODEL


def test_factory_needs_a_model_and_a_key() -> None:
    with pytest.raises(EmbeddingConfigError, match="EMBEDDING_MODEL"):
        make_embeddings(Settings(_env_file=None, embedding_provider="openai"))
    with pytest.raises(EmbeddingConfigError, match="EMBEDDING_API_KEY"):
        make_embeddings(Settings(_env_file=None, embedding_provider="openai", embedding_model="m"))


def test_factory_names_the_missing_package(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(emb.PROVIDERS, "ollama", ("no_such_module_xyz", "X", "langchain-ollama"))
    settings = Settings(_env_file=None, embedding_provider="ollama", embedding_model="nomic")
    with pytest.raises(EmbeddingConfigError, match="uv add langchain-ollama"):
        make_embeddings(settings)


def test_factory_builds_the_provider_class_with_the_key(monkeypatch: pytest.MonkeyPatch) -> None:
    class FakeProvider:
        def __init__(self, **kwargs: object) -> None:
            self.kwargs = kwargs

    monkeypatch.setattr(emb, "_provider_class", lambda provider: FakeProvider)
    settings = Settings(
        _env_file=None, embedding_provider="mistral", embedding_model="m", llm_api_key="k"
    )
    built = make_embeddings(settings)
    assert built.kwargs == {"model": "m", "api_key": "k"}  # type: ignore[attr-defined]
    assert embedding_model_name(settings) == "mistral:m"


# --- store, ingestion, retrieval ----------------------------------------------------------------


@pytest.fixture
def store() -> InMemoryChunkStore:
    s = InMemoryChunkStore()
    ingest_pages("bond.pdf", [BOND_PAGE], s, HashingEmbeddings(), FAKE_MODEL)
    ingest_pages("equity.pdf", ["Sommaire", EQUITY_PAGE], s, HashingEmbeddings(), FAKE_MODEL)
    return s


@pytest.fixture
def retriever(store: InMemoryChunkStore) -> Retriever:
    return Retriever(store=store, embedder=HashingEmbeddings(), model=FAKE_MODEL, k=2)


def test_retrieval_returns_the_matching_page_with_its_citation(retriever: Retriever) -> None:
    top = retriever.retrieve("frais de gestion SICAV obligataire")[0]
    assert (top.document, top.page) == ("bond.pdf", 1)
    assert top.citation == "[bond.pdf, p. 1]"
    top = retriever.retrieve("FCP actions Bourse de Tunis")[0]
    assert (top.document, top.page, top.citation) == ("equity.pdf", 2, "[equity.pdf, p. 2]")


def test_weak_matches_are_dropped_below_min_score(store: InMemoryChunkStore) -> None:
    strict = Retriever(store, HashingEmbeddings(), FAKE_MODEL, k=2, min_score=0.2)
    assert strict.retrieve("zzzz qqqq") == []
    assert strict.retrieve("frais de gestion")[0].document == "bond.pdf"
    retriever = Retriever(store, HashingEmbeddings(), FAKE_MODEL)
    with pytest.raises(ValueError):
        retriever.retrieve("x")  # validated like the tool input


def test_reingestion_replaces_the_document_and_models_are_separate(
    store: InMemoryChunkStore,
) -> None:
    ingest_pages("bond.pdf", ["Nouveau texte."], store, HashingEmbeddings(), FAKE_MODEL)
    texts = [p.text for p in store.search(FAKE_MODEL, HashingEmbeddings().embed_query("x"), 10)]
    assert "Nouveau texte." in texts and BOND_PAGE not in texts
    assert store.documents(FAKE_MODEL) == ["bond.pdf", "equity.pdf"]
    assert store.documents("other-model") == []


def test_store_validates_its_input() -> None:
    s = InMemoryChunkStore()
    chunk = Chunk("a.pdf", 1, 0, "t")
    with pytest.raises(ValueError, match="one vector per chunk"):
        s.replace_document("m", [chunk], [])
    with pytest.raises(ValueError, match="exactly one document"):
        s.replace_document("m", [chunk, Chunk("b.pdf", 1, 0, "t")], [[1.0], [1.0]])
    with pytest.raises(ValueError, match="dimensions"):
        cosine([1.0], [1.0, 2.0])
    assert cosine([0.0], [1.0]) == 0.0


def test_ingestion_refuses_uncitable_names_and_empty_documents() -> None:
    s = InMemoryChunkStore()
    with pytest.raises(IngestError, match="must not contain"):
        ingest_pages("a, b.pdf", ["text"], s, HashingEmbeddings(), FAKE_MODEL)
    with pytest.raises(IngestError, match="no text found"):
        ingest_pages("scan.pdf", ["", "  "], s, HashingEmbeddings(), FAKE_MODEL)


def test_ingest_a_pdf_file(tmp_path: Path) -> None:
    pdf = make_pdf(tmp_path / "prospectus_bond.pdf", [["Sommaire"], [BOND_PAGE]])
    s = InMemoryChunkStore()
    report = ingest_pdf(pdf, s, HashingEmbeddings(), FAKE_MODEL)
    assert (report.document, report.pages, report.chunks) == ("prospectus_bond.pdf", 2, 2)
    r = Retriever(s, HashingEmbeddings(), FAKE_MODEL)
    assert r.retrieve("frais de gestion")[0].citation == "[prospectus_bond.pdf, p. 2]"


def test_unreadable_pdf(tmp_path: Path) -> None:
    bad = tmp_path / "bad.pdf"
    bad.write_bytes(b"not a pdf")
    with pytest.raises(IngestError, match="unreadable PDF"):
        ingest_pdf(bad, InMemoryChunkStore(), HashingEmbeddings(), FAKE_MODEL)


def test_format_passages() -> None:
    assert format_passages([]) == NO_PASSAGE
    p = Passage("a.pdf", 3, 0, "Text.", 0.9)
    assert format_passages([p, p]) == "[a.pdf, p. 3] Text.\n\n[a.pdf, p. 3] Text."


@pytest.mark.anyio
async def test_retrieve_tool_returns_cited_text_and_passages(retriever: Retriever) -> None:
    tool = make_retrieve_tool(retriever)
    call = {"type": "tool_call", "id": "c1", "name": "retrieve", "args": {"query": "rachat"}}
    message = await tool.ainvoke(call)
    assert message.content.startswith("[bond.pdf, p. 1] ")
    assert message.artifact[0]["document"] == "bond.pdf"
    assert set(message.artifact[0]) == {"document", "page", "chunk_index", "text", "score"}


def test_retrieve_tool_is_off_unless_configured() -> None:
    assert retrieve_tool_from_settings(Settings(_env_file=None)) is None
    tool = retrieve_tool_from_settings(
        Settings(_env_file=None, rag_store="db", database_url="postgresql+psycopg://u@h/db")
    )
    assert tool is not None and tool.name == "retrieve"


def test_ingest_cli_without_pdfs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(ingest, "PROSPECTUS_DIR", tmp_path)
    assert ingest.main([]) == 1
    assert "No prospectus PDF" in capsys.readouterr().err


def test_ingest_cli_ingests_and_reports_bad_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    import backend.rag.store as store_module

    memory = InMemoryChunkStore()
    monkeypatch.setattr(store_module, "PgVectorChunkStore", lambda factory: memory)
    good = make_pdf(tmp_path / "bond.pdf", [[BOND_PAGE]])
    bad = tmp_path / "bad.pdf"
    bad.write_bytes(b"not a pdf")
    url = "postgresql+psycopg://u@localhost/db"  # never connected: the store is replaced
    assert ingest.main([str(good), "--db-url", url]) == 0
    assert "bond.pdf: 1 page(s), 1 chunk(s)" in capsys.readouterr().out
    assert ingest.main([str(good), str(bad), "--db-url", url]) == 1
    assert "unreadable PDF" in capsys.readouterr().err
    assert memory.documents(FAKE_MODEL) == ["bond.pdf"]


def test_ingest_cli_reports_embedding_config_errors(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("EMBEDDING_PROVIDER", "openai")
    monkeypatch.setenv("EMBEDDING_MODEL", "")
    from backend.config import get_settings

    get_settings.cache_clear()
    try:
        assert ingest.main([str(make_pdf(tmp_path / "a.pdf", [["x y"]]))]) == 1
    finally:
        get_settings.cache_clear()
    assert "EMBEDDING_MODEL" in capsys.readouterr().err

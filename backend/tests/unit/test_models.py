"""The ORM schema matches docs/PLAN.md."""

from sqlalchemy import Numeric, UniqueConstraint

from backend.db.models import Base
from backend.db.vector import Vector, from_pgvector, to_pgvector


def test_tables_and_columns() -> None:
    tables = Base.metadata.tables
    assert set(tables) == {"funds", "nav_prices", "data_flags", "prospectus_chunks"}
    assert set(tables["funds"].c.keys()) == {
        "id",
        "code",
        "name",
        "manager",
        "category",
        "currency",
    }
    assert {"fund_id", "date", "nav", "source"} <= set(tables["nav_prices"].c.keys())
    assert {"fund_id", "date", "issue", "created_at"} <= set(tables["data_flags"].c.keys())


def test_nav_is_exact_numeric_and_unique_per_day() -> None:
    nav_prices = Base.metadata.tables["nav_prices"]
    nav_type = nav_prices.c.nav.type
    assert isinstance(nav_type, Numeric)
    assert (nav_type.precision, nav_type.scale, nav_type.asdecimal) == (18, 6, True)
    uniques = [
        {c.name for c in con.columns}
        for con in nav_prices.constraints
        if isinstance(con, UniqueConstraint)
    ]
    assert {"fund_id", "date"} in uniques
    assert Base.metadata.tables["funds"].c.code.unique


def test_prospectus_chunks_keep_citation_fields_and_a_vector() -> None:
    chunks = Base.metadata.tables["prospectus_chunks"]
    assert {"document", "page", "chunk_index", "text", "embedding_model", "embedding"} <= set(
        chunks.c.keys()
    )
    assert isinstance(chunks.c.embedding.type, Vector)
    assert chunks.c.embedding.type.get_col_spec() == "vector"
    assert Vector(3).get_col_spec() == "vector(3)"


def test_pgvector_text_round_trip() -> None:
    assert to_pgvector([1, 0.5, -2.25]) == "[1.0,0.5,-2.25]"
    assert from_pgvector("[1,0.5,-2.25]") == (1.0, 0.5, -2.25)
    assert from_pgvector("[]") == ()
    bind = Vector().bind_processor(None)
    result = Vector().result_processor(None, None)
    assert bind(None) is None and result(None) is None
    assert result(bind([0.25, 4])) == (0.25, 4.0)

"""Minimal SQLAlchemy type for a pgvector `vector` column (no extra dependency).

Values go in as pgvector text ('[0.1,0.2]') and come back as tuples of floats. Embeddings are
similarity scores, not money, so floats are fine here (rule 1 is about money).
"""

from collections.abc import Sequence
from typing import Any

from sqlalchemy import Float, cast, literal
from sqlalchemy.dialects.postgresql.base import ischema_names
from sqlalchemy.types import UserDefinedType


def to_pgvector(values: Sequence[float]) -> str:
    return "[" + ",".join(repr(float(v)) for v in values) + "]"


def from_pgvector(text: str) -> tuple[float, ...]:
    body = text.strip().removeprefix("[").removesuffix("]")
    return tuple(float(v) for v in body.split(",")) if body else ()


class Vector(UserDefinedType):
    """`vector` (any dimension) or `vector(dim)`."""

    cache_ok = True

    def __init__(self, dim: int | None = None) -> None:
        self.dim = dim

    def get_col_spec(self, **kw: Any) -> str:
        return "vector" if self.dim is None else f"vector({self.dim})"

    def bind_processor(self, dialect: Any):
        def process(value: Sequence[float] | None) -> str | None:
            return None if value is None else to_pgvector(value)

        return process

    def result_processor(self, dialect: Any, coltype: Any):
        def process(value: str | None) -> tuple[float, ...] | None:
            return None if value is None else from_pgvector(value)

        return process

    class comparator_factory(UserDefinedType.Comparator):
        def cosine_distance(self, other: Sequence[float]) -> Any:
            value = cast(literal(list(other), type_=Vector()), Vector())
            return self.op("<=>", return_type=Float())(value)


# Let Alembic / reflection recognise existing `vector` columns.
ischema_names["vector"] = Vector

"""Prospectus chunks with pgvector embeddings (RAG).

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-05
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from backend.db.vector import Vector

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.create_table(
        "prospectus_chunks",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("document", sa.String(length=200), nullable=False),
        sa.Column("page", sa.Integer(), nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("embedding_model", sa.String(length=100), nullable=False),
        sa.Column("embedding", Vector(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("page >= 1", name="ck_prospectus_chunks_page_positive"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "embedding_model", "document", "chunk_index", name="uq_prospectus_chunks_model_doc_idx"
        ),
    )
    op.create_index(
        op.f("ix_prospectus_chunks_embedding_model"),
        "prospectus_chunks",
        ["embedding_model"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_prospectus_chunks_embedding_model"), table_name="prospectus_chunks")
    op.drop_table("prospectus_chunks")

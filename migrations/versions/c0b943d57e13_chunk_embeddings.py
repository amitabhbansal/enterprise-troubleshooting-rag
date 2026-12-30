"""Store versioned 768-dimensional vectors. The database owns the extension."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB
from pgvector.sqlalchemy import VECTOR

revision = "c0b943d57e13"
down_revision = "130b8ac6b4be"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "chunk_embeddings",
        sa.Column("chunk_id", sa.BigInteger(), nullable=False),
        sa.Column("config_hash", sa.String(64), nullable=False),
        sa.Column("input_hash", sa.String(64), nullable=False),
        sa.Column("config", JSONB(), nullable=False),
        sa.Column("embedding", VECTOR(768), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("chunk_id", "config_hash", "input_hash"),
        sa.ForeignKeyConstraint(["chunk_id"], ["chunks.id"], ondelete="RESTRICT"),
        sa.CheckConstraint("config_hash ~ '^[0-9a-f]{64}$'", name="ck_embedding_config_hash"),
        sa.CheckConstraint("input_hash ~ '^[0-9a-f]{64}$'", name="ck_embedding_input_hash"),
        sa.CheckConstraint("jsonb_typeof(config) = 'object'", name="ck_embedding_config"),
        sa.CheckConstraint("abs(rag_vector.vector_norm(embedding) - 1) <= 0.001",
                           name="ck_embedding_unit"),
    )


def downgrade() -> None:
    op.drop_table("chunk_embeddings")

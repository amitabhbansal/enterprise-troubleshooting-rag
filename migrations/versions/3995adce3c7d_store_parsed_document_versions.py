"""store parsed document versions

Revision ID: 3995adce3c7d
Revises: ac87b810ce21
Create Date: 2026-12-21 00:17:25.866556

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '3995adce3c7d'
down_revision: Union[str, Sequence[str], None] = 'ac87b810ce21'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table('parsed_documents',
        sa.Column('id', sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column('document_id', sa.BigInteger(), nullable=False),
        sa.Column('raw_version', sa.Integer(), nullable=False),
        sa.Column('parser_version', sa.String(), nullable=False),
        sa.Column('markdown_content', sa.Text(), nullable=False),
        sa.Column('document_metadata', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('warnings', postgresql.JSONB(astext_type=sa.Text()), server_default='[]', nullable=False),
        sa.Column('parsed_hash', sa.String(length=64), nullable=False),
        sa.Column('processed_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("jsonb_typeof(document_metadata) = 'object'", name='ck_parsed_metadata'),
        sa.CheckConstraint("jsonb_typeof(warnings) = 'array'", name='ck_parsed_warnings'),
        sa.CheckConstraint('length(trim(markdown_content)) > 0', name='ck_parsed_nonempty_content'),
        sa.CheckConstraint('length(trim(parser_version)) > 0', name='ck_parsed_parser_version'),
        sa.CheckConstraint('raw_version > 0', name='ck_parsed_raw_version'),
        sa.ForeignKeyConstraint(['document_id', 'raw_version'], ['raw_documents.document_id', 'raw_documents.version'], name='fk_parsed_raw_document'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('document_id', 'raw_version', 'parser_version', name='uq_parsed_document_version')
    )


def downgrade() -> None:
    """Downgrade schema."""
    if op.get_bind().scalar(sa.text("SELECT EXISTS (SELECT 1 FROM parsed_documents)")):
        raise RuntimeError("Cannot downgrade while parsed document history exists.")
    op.drop_table('parsed_documents')

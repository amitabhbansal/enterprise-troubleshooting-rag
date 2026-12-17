"""track ingestion runs

Revision ID: 8d1aab87e05e
Revises: 63befa9fdbc1
Create Date: 2026-12-17 12:46:38.430878

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '8d1aab87e05e'
down_revision: Union[str, Sequence[str], None] = '63befa9fdbc1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table('ingestion_runs',
        sa.Column('id', sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column('source_instance', sa.String(), nullable=False),
        sa.Column('kb_id', sa.String(), nullable=False),
        sa.Column('mode', sa.String(), server_default='fixture', nullable=False),
        sa.Column('allow_partial', sa.Boolean(), server_default='false', nullable=False),
        sa.Column('status', sa.String(), server_default='RUNNING', nullable=False),
        sa.Column('started_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('finished_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('discovered_count', sa.Integer(), server_default='0', nullable=False),
        sa.Column('selected_count', sa.Integer(), server_default='0', nullable=False),
        sa.Column('successful_count', sa.Integer(), server_default='0', nullable=False),
        sa.Column('failed_attempts', sa.Integer(), server_default='0', nullable=False),
        sa.Column('skipped_count', sa.Integer(), server_default='0', nullable=False),
        sa.Column('details', postgresql.JSONB(astext_type=sa.Text()), server_default='{}', nullable=False),
        sa.CheckConstraint("(status = 'RUNNING' AND finished_at IS NULL) OR (status <> 'RUNNING' AND finished_at IS NOT NULL AND finished_at >= started_at)", name='ck_run_timestamps'),
        sa.CheckConstraint("mode = 'fixture'", name='ck_run_fixture_only'),
        sa.CheckConstraint("status <> 'COMPLETED' OR (selected_count > 0 AND successful_count = selected_count)", name='ck_run_complete'),
        sa.CheckConstraint("status <> 'PARTIAL' OR (successful_count > 0 AND successful_count < selected_count AND successful_count + failed_attempts + skipped_count = selected_count)", name='ck_run_partial'),
        sa.CheckConstraint("status IN ('RUNNING', 'COMPLETED', 'PARTIAL', 'FAILED')", name='ck_run_status'),
        sa.CheckConstraint('allow_partial OR skipped_count = 0', name='ck_run_skip_policy'),
        sa.CheckConstraint('discovered_count >= selected_count AND selected_count >= successful_count + failed_attempts + skipped_count AND successful_count >= 0 AND failed_attempts >= 0 AND skipped_count >= 0', name='ck_run_counts'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_run_source_started', 'ingestion_runs', ['source_instance', 'kb_id', 'started_at'], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index('ix_run_source_started', table_name='ingestion_runs')
    op.drop_table('ingestion_runs')

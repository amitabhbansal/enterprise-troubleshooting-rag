"""Allow live ingestion while retaining historical run records."""
from alembic import op
import sqlalchemy as sa

revision = "ac87b810ce21"
down_revision = "8d1aab87e05e"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("ck_run_fixture_only", "ingestion_runs", type_="check")
    op.create_check_constraint("ck_run_mode", "ingestion_runs", "mode IN ('fixture', 'live')")
    op.alter_column("ingestion_runs", "mode", server_default="live")


def downgrade() -> None:
    if op.get_bind().scalar(sa.text("SELECT EXISTS (SELECT 1 FROM ingestion_runs WHERE mode='live')")):
        raise RuntimeError("Cannot downgrade while live run history exists.")
    op.drop_constraint("ck_run_mode", "ingestion_runs", type_="check")
    op.create_check_constraint("ck_run_fixture_only", "ingestion_runs", "mode = 'fixture'")
    op.alter_column("ingestion_runs", "mode", server_default="fixture")

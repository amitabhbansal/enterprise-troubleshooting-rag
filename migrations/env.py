"""Use the application engine online and the PostgreSQL dialect for SQL previews."""
from alembic import context
from sqlalchemy.engine import Connection

from rag.db.models import Base
from rag.db.session import create_db_engine


def migrate(connection: Connection | None) -> None:
    context.configure(
        connection=connection,
        dialect_name="postgresql",
        target_metadata=Base.metadata,
        literal_binds=connection is None,
    )
    with context.begin_transaction():
        # Expose extension types only for this migration transaction.
        if connection is not None:
            connection.exec_driver_sql(
                "SELECT set_config('search_path', current_setting('search_path') || ', rag_vector', true)"
            )
        else:
            context.execute("SET LOCAL search_path TO public, rag_vector")
        context.run_migrations()


if context.is_offline_mode():
    migrate(None)
elif "connection" in context.config.attributes:
    migrate(context.config.attributes["connection"])
else:
    engine = create_db_engine()
    try:
        with engine.connect() as connection:
            migrate(connection)
    finally:
        engine.dispose()

from contextlib import contextmanager
from collections.abc import Iterator

from sqlalchemy.orm import Session
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine

from rag.settings import DatabaseSettings


def create_db_engine() -> Engine:
    settings = DatabaseSettings()

    return create_engine(
        settings.url.get_secret_value(),
        pool_pre_ping=True,
        hide_parameters=True,
    )


@contextmanager
def vector_session() -> Iterator[Session]:
    """Keep the active identities and ranked rows in one read-only snapshot."""
    engine = create_db_engine()
    try:
        with Session(engine) as session:
            connection = session.connection()
            connection.exec_driver_sql("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
            connection.exec_driver_sql(
                "SELECT set_config('search_path', current_setting('search_path') || ', rag_vector', true)"
            )
            yield session
    finally:
        engine.dispose()

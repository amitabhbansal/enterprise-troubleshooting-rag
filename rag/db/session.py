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
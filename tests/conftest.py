"""Test safety: connector tests must never fall back to real HTTP requests."""

import os
from pathlib import Path
from uuid import uuid4

import httpx
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy.schema import CreateSchema

from rag.db.session import create_db_engine


@pytest.fixture(autouse=True)
def block_live_http(monkeypatch: pytest.MonkeyPatch) -> None:
    def reject_request(
        transport: httpx.HTTPTransport, request: httpx.Request
    ) -> httpx.Response:
        pytest.fail(f"Unexpected live HTTP request: {request.method} {request.url}")

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", reject_request)


@pytest.fixture(scope="module")
def isolated_database():
    if os.getenv("RUN_POSTGRES_TESTS") != "1":
        pytest.skip("Set RUN_POSTGRES_TESTS=1 for isolated PostgreSQL checks")
    engine = create_db_engine()
    try:
        with engine.connect() as conn:
            transaction = conn.begin()
            try:
                schema = "test_rag_" + uuid4().hex
                conn.execute(CreateSchema(schema))
                conn.exec_driver_sql(f"SET LOCAL search_path TO {schema}, rag_vector")
                if conn.exec_driver_sql("select current_schema()").scalar_one() != schema:
                    raise RuntimeError("Test schema isolation failed")
                config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
                config.attributes["connection"] = conn
                command.upgrade(config, "head")
                yield conn
            finally:
                transaction.rollback()
    finally:
        engine.dispose()

"""Opt-in real PostgreSQL checks. All DDL and test rows roll back together."""
import os
from copy import deepcopy
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from sqlalchemy.schema import CreateSchema

from rag.db.models import Category, Document, RawDocument
from rag.db.repository import AUDIT_INSTANCE, digest, save_article, save_categories
from rag.db.session import create_db_engine
from rag.db_practice import PROJECT, load_fixtures
from rag.models import ArticleResponse


def test_digest_is_deterministic():
    assert digest({"a": 1, "b": 2}) == digest({"b": 2, "a": 1})
    assert digest([1, 2]) != digest([2, 1])


@pytest.fixture(scope="module")
def database():
    if os.getenv("RUN_POSTGRES_TESTS") != "1":
        pytest.skip("Set RUN_POSTGRES_TESTS=1 for isolated PostgreSQL checks")
    tree, kb_id, fixtures = load_fixtures()
    engine = create_db_engine()
    try:
        with engine.connect() as conn:
            transaction = conn.begin()
            try:
                schema = "test_rag_" + uuid4().hex
                conn.execute(CreateSchema(schema))
                conn.exec_driver_sql(f"SET LOCAL search_path TO {schema}")
                if conn.exec_driver_sql("select current_schema()").scalar_one() != schema:
                    raise RuntimeError("Test schema isolation failed")
                config = Config(str(PROJECT / "alembic.ini"))
                config.attributes["connection"] = conn
                command.upgrade(config, "head")
                with Session(conn, join_transaction_mode="create_savepoint") as session:
                    paths = save_categories(session, AUDIT_INSTANCE, kb_id, tree)
                    session.commit()
                yield conn, kb_id, paths, fixtures
            finally:
                transaction.rollback()
    finally:
        engine.dispose()


@pytest.fixture
def store(database):
    conn, kb_id, paths, fixtures = database
    with Session(conn, join_transaction_mode="create_savepoint") as session:
        records = []
        for summary, fetched, when in deepcopy(fixtures):
            records.append(dict(source=AUDIT_INSTANCE, kb_id=kb_id, summary=summary,
                                fetched=fetched, fetched_at=when, paths=paths))
        yield session, records


def test_two_formats_and_repeat_ingestion(store):
    session, records = store
    assert session.scalar(select(func.count()).select_from(Category)) == 106
    for record in records:
        doc_id, version = save_article(session, **record)
        assert version == 1
        assert save_article(session, **record) == (doc_id, 1)
        summary = record["summary"]
        raw = session.get(RawDocument, (doc_id, 1))
        doc = session.get(Document, doc_id)
        assert doc.category_id == summary.fields.kb_category.value
        assert doc.external_id == summary.id.removeprefix("kb_knowledge:")
        assert doc.listing_metadata == summary.model_dump(mode="json")
        assert doc.original_link == summary.link
        assert doc.citation_url == AUDIT_INSTANCE + "/community" + summary.link
        assert raw.raw_payload == record["fetched"].raw_response
        assert raw.category_path == record["paths"][doc.category_id]
        assert raw.fetched_at == record["fetched_at"]
        assert raw.payload_hash == digest(raw.raw_payload)
    assert session.scalar(select(func.count()).select_from(Document)) == 2
    assert session.scalar(select(func.count()).select_from(RawDocument)) == 2


def test_change_reversion_and_metadata_only_refresh(store):
    session, records = store
    initial = records[0]
    doc_id, _ = save_article(session, **initial)
    changed = deepcopy(initial)
    result = changed["fetched"]
    result.raw_response["result"]["content"] += "<p>Test change</p>"
    result.article = ArticleResponse.model_validate(result.raw_response).result
    assert save_article(session, **changed) == (doc_id, 2)
    assert save_article(session, **initial) == (doc_id, 3)
    initial["summary"].fields.sys_updated_on.value = "2026-01-01 00:00:00"
    assert save_article(session, **initial) == (doc_id, 3)
    hashes = session.scalars(select(RawDocument.content_hash).order_by(RawDocument.version)).all()
    assert len(hashes) == 3
    assert hashes[0] == hashes[2] != hashes[1]


@pytest.mark.parametrize("field", ["id", "number", "raw"])
def test_identity_mismatch(store, field):
    session, records = store
    record = records[0]
    if field == "raw":
        record["fetched"].raw_response["result"]["sys_id"] = "different"
    else:
        setattr(record["summary"], field, getattr(records[1]["summary"], field))
    with pytest.raises(ValueError, match="must match"):
        save_article(session, **record)
    assert session.scalar(select(func.count()).select_from(Document)) == 0


def test_identity_change_requires_review(store):
    session, records = store
    record = records[0]
    save_article(session, **record)
    record["summary"].id = "kb_knowledge:different"
    record["fetched"].article.sys_id = "different"
    record["fetched"].raw_response["result"]["sys_id"] = "different"
    with pytest.raises(ValueError, match="Review identity"):
        save_article(session, **record)


def test_rollback_after_snapshot_flush(store):
    session, records = store
    with pytest.raises(RuntimeError, match="simulated"):
        with session.begin():
            save_article(session, **records[0])
            raise RuntimeError("simulated write failure")
    for model in (Document, RawDocument):
        assert session.scalar(select(func.count()).select_from(model)) == 0

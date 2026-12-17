"""Opt-in real PostgreSQL checks. All DDL and test rows roll back together."""
from copy import deepcopy

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from rag.db.models import Category, Document, IngestionRun, RawDocument
from rag.db.repository import AUDIT_INSTANCE, digest, save_article, save_categories
from tests.samples import sample_records
from rag.models import ArticleResponse


def test_digest_is_deterministic():
    assert digest({"a": 1, "b": 2}) == digest({"b": 2, "a": 1})
    assert digest([1, 2]) != digest([2, 1])


@pytest.fixture(scope="module")
def database(isolated_database):
    tree, kb_id, samples = sample_records()
    with Session(isolated_database, join_transaction_mode="create_savepoint") as session:
        paths = save_categories(session, AUDIT_INSTANCE, kb_id, tree)
        session.commit()
    return isolated_database, kb_id, paths, samples


@pytest.fixture
def store(database):
    conn, kb_id, paths, samples = database
    with Session(conn, join_transaction_mode="create_savepoint") as session:
        records = []
        for summary, fetched, when in deepcopy(samples):
            records.append(dict(source=AUDIT_INSTANCE, kb_id=kb_id, summary=summary,
                                fetched=fetched, fetched_at=when, paths=paths))
        yield session, records


def test_two_formats_and_repeat_ingestion(store):
    session, records = store
    assert session.scalar(select(func.count()).select_from(Category)) == 3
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


def test_live_run_defaults_and_history(store):
    session, records = store
    run = IngestionRun(source_instance=AUDIT_INSTANCE, kb_id=records[0]["kb_id"])
    session.add(run)
    session.flush()
    assert run.mode == "live" and run.status == "RUNNING" and run.finished_at is None
    run.record_selection(113, [records[0]["summary"].number])
    run.record_article(records[0]["summary"].number)
    run.finish()
    session.flush()
    session.refresh(run)
    assert run.started_at <= run.finished_at and run.status == "COMPLETED"
    with pytest.raises(ValueError, match="RUNNING"):
        run.finish()


def test_discovery_failure_has_no_confirmed_counts(store):
    session, records = store
    run = IngestionRun(source_instance=AUDIT_INSTANCE, kb_id=records[0]["kb_id"])
    session.add(run)
    session.flush()
    run.fail("discovery_failed")
    session.flush()
    session.refresh(run)
    assert run.status == "FAILED" and run.details["failure"] == "discovery_failed"
    assert run.discovered_count == run.selected_count == run.failed_attempts == 0


@pytest.mark.parametrize("failures,status", [(0, "COMPLETED"), (1, "PARTIAL"), (2, "FAILED")])
def test_run_outcomes(store, failures, status):
    session, records = store
    run = IngestionRun(source_instance=AUDIT_INSTANCE, kb_id=records[0]["kb_id"])
    session.add(run)
    session.flush()
    numbers = [record["summary"].number for record in records]
    run.record_selection(2, numbers)
    with pytest.raises(ValueError, match="incomplete"):
        run.finish()
    for index, number in enumerate(numbers):
        run.record_article(number, error_code="invalid_detail" if index < failures else None)
    with pytest.raises(ValueError, match="pending"):
        run.record_article(numbers[0])
    run.finish()
    session.flush()
    session.refresh(run)
    assert run.status == status
    assert run.failed_attempts == failures
    assert run.successful_count == 2 - failures
    assert len(run.details["outcomes"]) == 2


def test_rolled_back_article_does_not_increment_run(store):
    session, records = store
    run = IngestionRun(source_instance=AUDIT_INSTANCE, kb_id=records[0]["kb_id"])
    session.add(run)
    session.flush()
    number = records[0]["summary"].number
    run.record_selection(1, [number])
    with pytest.raises(RuntimeError):
        with session.begin_nested():
            save_article(session, **records[0])
            run.record_article(number)
            session.flush()
            raise RuntimeError("rollback")
    session.refresh(run)
    assert run.successful_count == 0 and run.details["outcomes"] == {}
    assert session.scalar(select(func.count()).select_from(RawDocument)) == 0

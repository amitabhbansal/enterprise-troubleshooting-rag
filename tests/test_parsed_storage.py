"""Exercise real PostgreSQL constraints inside the isolated test schema."""
import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from rag.db.chunks import save_chunks
from rag.db.models import ChunkRecord, ParsedDocumentRecord, RawDocument
from rag.db.parsed import latest_snapshots, save_parsed_document
from rag.db.repository import AUDIT_INSTANCE, save_article, save_categories
from rag.models import ArticleAllowlist
from rag.processing import __main__ as runner
from rag.processing.chunking import chunk_article, enrich_chunks
from rag.processing.parser import build_parsed_document
from rag.processing.save_chunks import process_chunks
from tests.samples import PAIR, sample_records


@pytest.fixture
def db(isolated_database):
    boundary = isolated_database.begin_nested()
    try:
        tree, kb, records = sample_records()
        with Session(isolated_database) as session, session.begin():
            paths = save_categories(session, AUDIT_INSTANCE, kb, tree)
            for summary, fetched, when in records:
                save_article(session, source=AUDIT_INSTANCE, kb_id=kb, summary=summary,
                             fetched=fetched, fetched_at=when, paths=paths)
        yield isolated_database
    finally:
        boundary.rollback()


def latest(session):
    data = latest_snapshots(session, source=AUDIT_INSTANCE, kb_id=runner.KB_ID, numbers=PAIR)
    return build_parsed_document(**data[PAIR[0]])


def test_chunk_storage_and_replay(db):
    with Session(db) as session, session.begin():
        article = latest(session).model_copy(update={"markdown_content": "Check the file. " * 50})
        save_parsed_document(session, article)
        parent_id = session.scalars(select(ParsedDocumentRecord.id)).one()
        settings = dict(chunk_size=50, encoding_name="cl100k_base")
        chunks = enrich_chunks(article, chunk_article(article.markdown_content, **settings))
        assert len(chunks) > 1
        assert save_chunks(session, parent_id, chunks, **settings) == len(chunks)
        assert save_chunks(session, parent_id, chunks, **settings) == 0
        stored = session.scalars(select(ChunkRecord).order_by(ChunkRecord.chunk_index)).all()
        assert len(stored) == len(chunks)
        for row, chunk in zip(stored, chunks, strict=True):
            assert row.content == chunk.page_content
            assert row.content_hash == chunk.metadata["content_hash"]
            assert row.chunk_metadata["article_number"] == article.article_number
        with pytest.raises(ValueError, match="output changed"):
            save_chunks(session, parent_id, chunks[:-1], **settings)
        changed = enrich_chunks(article, chunk_article("Different text", **settings))
        with pytest.raises(ValueError, match="output changed"):
            save_chunks(session, parent_id, changed, **settings)
        with pytest.raises(ValueError, match="order"):
            save_chunks(session, parent_id, chunks[::-1], **settings)
        chunks[0].metadata["raw_version"] += 1
        with pytest.raises(ValueError, match="different parsed document"):
            save_chunks(session, parent_id, chunks, **settings)


def test_chunk_batch_rollback_and_budget(db):
    with Session(db) as session, session.begin():
        article = latest(session)
        save_parsed_document(session, article)
        parent_id = session.scalars(select(ParsedDocumentRecord.id)).one()
        for budget in (512, 400):
            chunks = enrich_chunks(article, chunk_article(article.markdown_content, chunk_size=budget))
            with pytest.raises(RuntimeError, match="rollback"), session.begin_nested():
                save_chunks(session, parent_id, chunks, chunk_size=budget, encoding_name="cl100k_base")
                raise RuntimeError("rollback")
            assert save_chunks(session, parent_id, chunks, chunk_size=budget,
                               encoding_name="cl100k_base") == len(chunks)
        assert set(session.scalars(select(ChunkRecord.chunk_size))) == {400, 512}


def test_versions_and_unchanged_raw(db):
    with Session(db) as session, session.begin():
        original = latest(session)
        assert save_parsed_document(session, original)
        assert not save_parsed_document(session, original)
        updated = original.model_copy(update={"parser_version": "1.1.0"})
        assert save_parsed_document(session, updated)
        with pytest.raises(ValueError, match="output changed"):
            save_parsed_document(session, original.model_copy(update={"title": "Different"}))
        tree, kb, records = sample_records()
        summary, fetched, when = records[0]
        summary.title = "New snapshot title"
        paths = save_categories(session, AUDIT_INSTANCE, kb, tree)
        save_article(session, source=AUDIT_INSTANCE, kb_id=kb, summary=summary,
                     fetched=fetched, fetched_at=when, paths=paths)
        new = latest(session)
        assert new.raw_version == 2 and new.title == summary.title
        assert save_parsed_document(session, new)
        stored = session.scalars(select(ParsedDocumentRecord).order_by(ParsedDocumentRecord.id)).all()
        assert len(stored) == 3
        assert stored[0].parsed_hash == stored[1].parsed_hash != stored[2].parsed_hash
        assert stored[0].document_metadata["title"] == original.title
        assert stored[2].document_metadata["title"] == new.title
        assert session.get(RawDocument, (original.document_id, 1)).raw_payload == fetched.raw_response


def test_foreign_key_requires_exact_snapshot(db):
    with Session(db) as session:
        original = latest(session)
        with pytest.raises(IntegrityError) as error, session.begin_nested():
            save_parsed_document(session, original.model_copy(update={"raw_version": 2}))
        assert error.value.orig.sqlstate == "23503"


def test_cli_replay_and_missing(db, capsys):
    selection = ArticleAllowlist(article_numbers=PAIR)
    assert runner.process_articles(db, selection) == 0
    assert "inserted 2" in capsys.readouterr().out
    assert runner.process_articles(db, selection) == 0
    assert "unchanged 2" in capsys.readouterr().out
    assert runner.process_articles(db, ArticleAllowlist(article_numbers=["KB0000000"])) == 1
    assert "missing 1" in capsys.readouterr().out


def test_mvp_chunk_preview_save_and_replay(db):
    selection = ArticleAllowlist(article_numbers=PAIR)
    with Session(db) as session, session.begin():
        save_parsed_document(session, latest(session))
    with pytest.raises(ValueError, match="Missing current parsed"):
        process_chunks(db, selection, save=True)
    assert runner.process_articles(db, selection) == 0
    assert process_chunks(db, selection) == 0
    with Session(db) as session:
        assert session.scalar(select(ChunkRecord.id)) is None
    inserted = process_chunks(db, selection, save=True)
    assert inserted >= 2
    assert process_chunks(db, selection, save=True) == 0
    with Session(db) as session:
        rows = session.scalars(select(ChunkRecord)).all()
        assert len(rows) == inserted
        assert {row.chunk_metadata["article_number"] for row in rows} == set(PAIR)


def test_independent_rollback(db, monkeypatch):
    def fail_after_write(session, document):
        inserted = save_parsed_document(session, document)
        if document.article_number == PAIR[0]:
            raise RuntimeError("forced rollback")
        return inserted

    monkeypatch.setattr(runner, "save_parsed_document", fail_after_write)
    assert runner.process_articles(db, ArticleAllowlist(article_numbers=PAIR)) == 1
    with Session(db) as session:
        saved = session.scalars(select(ParsedDocumentRecord)).one()
        assert saved.document_metadata["article_number"] == PAIR[1]
        assert "## Question" in saved.markdown_content


def test_embedding_selection_excludes_old_budget_and_stale_parent(db):
    from rag.processing.evaluate_chunks import audit_selection
    from rag.processing.save_chunks import CHUNK_SIZE, ENCODING

    selection = ArticleAllowlist(article_numbers=[PAIR[0]])
    with Session(db) as session, session.begin():
        article = latest(session)
        save_parsed_document(session, article)
        parent_id = session.scalars(select(ParsedDocumentRecord.id)).one()
        for budget in (400, CHUNK_SIZE):
            parts = chunk_article(article.markdown_content, chunk_size=budget, encoding_name=ENCODING)
            save_chunks(session, parent_id, enrich_chunks(article, parts),
                        chunk_size=budget, encoding_name=ENCODING)
        report, rows = audit_selection(session, selection)
        assert not report.errors and rows
        assert {row.chunk_size for row in rows} == {CHUNK_SIZE}

        tree, kb, records = sample_records()
        summary, fetched, when = records[0]
        summary.title = "New unparsed snapshot"
        paths = save_categories(session, AUDIT_INSTANCE, kb, tree)
        save_article(session, source=AUDIT_INSTANCE, kb_id=kb, summary=summary,
                     fetched=fetched, fetched_at=when, paths=paths)
        report, rows = audit_selection(session, selection)
        assert not rows
        assert report.errors == [f"{PAIR[0]} missing latest parsed article"]

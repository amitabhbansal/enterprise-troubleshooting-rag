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


def test_embedding_storage_versions_and_conflicts(db):
    from dataclasses import replace
    from hashlib import sha256
    from rag.db.embeddings import compatible, encoder_config, save_embeddings
    from rag.db.models import ChunkEmbedding
    from rag.processing.save_embeddings import current_inputs

    selection = ArticleAllowlist(article_numbers=PAIR)
    with Session(db) as session, session.begin():
        for row in latest_snapshots(session, source=AUDIT_INSTANCE, kb_id=runner.KB_ID,
                                    numbers=PAIR).values():
            save_parsed_document(session, build_parsed_document(**row))
    process_chunks(db, selection, save=True)
    config = encoder_config()
    with Session(db) as session, session.begin():
        inputs = current_inputs(session, selection)
        assert len(inputs) == 2
        first = inputs[0]
        vector = [1.0] + [0.0] * 767
        values = {first.chunk_id: vector}
        assert save_embeddings(session, [first], config, values) == 1
        assert save_embeddings(session, [first], config, values) == 0
        with pytest.raises(ValueError, match="Conflicting"), session.begin_nested():
            save_embeddings(session, [first], config, {first.chunk_id: vector[::-1]})
        missing = [i for i in inputs if i.chunk_id not in compatible(session, inputs, config)]
        assert missing == inputs[1:]
        assert save_embeddings(session, missing, config, {missing[0].chunk_id: vector}) == 1
        changed = dict(config, digest="new")
        assert not compatible(session, inputs, changed)
        assert save_embeddings(session, [first], changed, values) == 1
        updated = replace(first, text="new", embedding_input_hash=sha256(b"new").hexdigest())
        assert not compatible(session, [updated], config)
        assert save_embeddings(session, [updated], config, values) == 1
        assert len(compatible(session, inputs, config)) == 2
        assert len(session.scalars(select(ChunkEmbedding)).all()) == 4
        with pytest.raises(RuntimeError), session.begin_nested():
            save_embeddings(session, [updated], changed, values)
            raise RuntimeError("Rollback")
        assert not compatible(session, [updated], changed)


def test_exact_search_uses_only_current_vectors(db, monkeypatch):
    """A stale perfect match must lose to a weaker, current embedding."""
    from dataclasses import replace
    from hashlib import sha256
    from unittest.mock import Mock

    from rag.db.embeddings import encoder_config, save_embeddings
    from rag.processing.save_embeddings import current_inputs
    from rag.retrieval import vector_search as search

    selection = ArticleAllowlist(article_numbers=PAIR)
    assert runner.process_articles(db, selection) == 0
    process_chunks(db, selection, save=True)
    monkeypatch.setattr(search, "ALLOWLIST", Mock(read_bytes=lambda: selection.model_dump_json().encode()))
    monkeypatch.setattr(search, "vector_session", lambda: Session(db))

    def source_rows():
        return [
            db.execute(select(model.__table__).order_by(*model.__table__.primary_key)).all()
            for model in (RawDocument, ParsedDocumentRecord, ChunkRecord)
        ]

    before = source_rows()
    config = encoder_config()
    query = [1.0, 0.0] + [0.0] * 766
    with Session(db) as session, session.begin():
        first, second = current_inputs(session, selection)
        old = replace(first, text="old", embedding_input_hash=sha256(b"old").hexdigest())
        save_embeddings(session, [old], config, {first.chunk_id: query})
        save_embeddings(session, [first], dict(config, digest="old"), {first.chunk_id: query})
        save_embeddings(session, [second], config, {second.chunk_id: [0.6, 0.8] + [0.0] * 766})

    with pytest.raises(ValueError, match="Incomplete"):
        search.similarity_search(query, top_k=1)

    with Session(db) as session, session.begin():
        save_embeddings(session, [first], config, {first.chunk_id: [0.0, 1.0] + [0.0] * 766})

    hits = search.similarity_search(query)
    assert [hit.chunk_id for hit in hits] == [second.chunk_id, first.chunk_id]
    assert [hit.distance for hit in hits] == pytest.approx([0.4, 1.0], abs=1e-6)
    assert search.similarity_search(query, top_k=1) == hits[:1]
    tied = search.similarity_search([0.0, 0.0, 1.0] + [0.0] * 765)
    assert [hit.chunk_id for hit in tied] == sorted([first.chunk_id, second.chunk_id])
    assert source_rows() == before

    tree, kb, records = sample_records()
    summary, fetched, when = records[0]
    summary.title = "New snapshot with no current parse"
    with Session(db) as session, session.begin():
        paths = save_categories(session, AUDIT_INSTANCE, kb, tree)
        save_article(session, source=AUDIT_INSTANCE, kb_id=kb, summary=summary,
                     fetched=fetched, fetched_at=when, paths=paths)
    with pytest.raises(ValueError, match="Active chunk audit failed"):
        search.similarity_search(query)

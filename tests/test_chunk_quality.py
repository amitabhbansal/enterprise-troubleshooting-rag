"""Mutation checks: stored output can be wrong even with a correct content hash."""
from hashlib import sha256

import pytest

from rag.db.models import ChunkRecord, ParsedDocumentRecord
from rag.db.repository import AUDIT_INSTANCE
from rag.ingestion.orchestrator import KB_ID
from rag.processing.chunking import count_tokens
from rag.processing.evaluate_chunks import Report, audit_article, render

KB = "KB0000001"


def audit(md, pieces, *, mutate=None):
    metadata = dict(article_number=KB, source_instance=AUDIT_INSTANCE, kb_id=KB_ID,
                    source_url=None, language="en", title="Test", category_path=["Files"])
    parent = ParsedDocumentRecord(id=3, markdown_content=md, document_metadata=metadata,
                                  document_id=1, raw_version=1, parser_version="1")
    records = []
    for i, (text, labels) in enumerate(pieces):
        meta = dict(metadata, document_id=1, raw_version=1, parser_version="1")
        meta.update(labels)
        records.append(ChunkRecord(parsed_document_id=3, chunk_index=i, content=text,
                                   chunk_metadata=meta, token_count=count_tokens(text),
                                   content_hash=sha256(text.encode()).hexdigest()))
    if mutate:
        mutate(records[0])
    result = Report()
    audit_article(result, KB, parent, records)
    return result


def test_table_with_repeated_header_and_duplicate_rows():
    header = "| Type |\n| --- |\n"
    row = "| DGN |"
    md = header + row + "\n" + row
    parts = [(header + row, {}), (header + row, {})]
    assert not audit(md, parts).errors
    for text in [row, header + "| PDF |", "| Wrong |\n| --- |\n" + row]:
        assert f"FAIL {KB} table" in render(audit(md, [parts[0], (text, {})]))


def test_answer_context_and_intact_qa():
    md = "## Question\nWhy?\n## Answer\nBecause. More."
    assert not audit(md, [(md, {})]).errors
    incomplete = "## Question\nWhy?\n## Answer\n"
    assert audit(incomplete, [(incomplete, {})]).errors
    answer = {"H2": "Answer", "question": "Why?"}
    parts = [("Why?", {"H2": "Question"}), ("Because.", answer), ("More.", answer.copy())]
    assert not audit(md, parts).errors
    del parts[-1][1]["question"]
    assert "question" in str(audit(md, parts).errors)


def test_continuation_needs_code_even_if_article_coverage_is_complete():
    warning = "### Warning: Ab_0123\nFailure"
    fix = "### Solution\nRestart"
    tag = {"error_codes": ["Ab_0123"]}
    md = warning + "\n" + fix
    result = audit(md, [(warning, tag), (fix, tag)])
    assert not result.errors and result.counts["separate_solution_markers"] == 1
    assert "error_codes" in str(audit(md, [(warning, tag), (fix, {})]).errors)


def test_nonbreaking_space_loss_and_empty_heading():
    md = "## Title\nStart\n## \na\u202fb"
    first = ("Start", {"H2": "Title"})
    assert not audit(md, [first, ("a b", {"H2": ""})]).errors
    lost = audit(md, [first, ("ab", {"H2": ""})])
    assert lost.counts["lost_boundaries"] == 1 and len(lost.errors) == 1
    assert "body differs" in str(audit(md, [first, ("a", {})]).errors)


@pytest.mark.parametrize("change", [
    lambda row: setattr(row, "token_count", 0),
    lambda row: setattr(row, "content_hash", "wrong"),
    lambda row: setattr(row, "chunk_index", 2),
    lambda row: row.chunk_metadata.pop("source_url"),
    lambda row: row.chunk_metadata.update(article_number="KB0000002"),
])
def test_storage_fields(change):
    assert audit("Hello", [("Hello", {})], mutate=change).errors


def test_missing_and_over_budget():
    assert audit("Text", []).errors
    long = "hello " * 550
    assert "budget" in str(audit(long, [(long, {})]).errors)

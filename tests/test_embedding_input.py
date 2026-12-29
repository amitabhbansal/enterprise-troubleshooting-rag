from copy import deepcopy
from hashlib import sha256

import pytest

from rag.db.models import ChunkRecord
from rag.processing.embedding_input import (
    INPUT_VERSION, build_enriched_input, build_text_input, prepare_embedding_input,
)


def saved(content="Check the level.", **metadata):
    return ChunkRecord(id=11, content=content, content_hash=sha256(content.encode()).hexdigest(),
                       chunk_metadata=metadata)


def test_enriched_exact_input_and_provenance():
    row = saved("Check the level.  \n", title="Inconsistent Data",
                H1="Category: Inconsistent Data", H2="Level", error_codes=["DgnV8_0215"])
    original = deepcopy(row.chunk_metadata)
    item = prepare_embedding_input(row, "context_enriched")
    expected = "title: Inconsistent Data | text: Section: Level\nError code: DgnV8_0215\n\nCheck the level.  \n"
    assert item.text == expected
    assert item.embedding_input_hash == sha256(expected.encode()).hexdigest()
    assert item.chunk_id == row.id and item.content_hash == row.content_hash
    assert item.input_version == INPUT_VERSION and item.strategy == "context_enriched"
    assert row.chunk_metadata == original and row.content == "Check the level.  \n"
    assert prepare_embedding_input(row, "context_enriched") == item


def test_different_section_changes_only_enriched_hash():
    first = saved(H2="Alert messages")
    other = saved(H2="Attachment")
    other.id = 12
    a = prepare_embedding_input(first, "text_only")
    b = prepare_embedding_input(other, "text_only")
    assert a.text == "title: none | text: Check the level."
    assert a.chunk_id != b.chunk_id and a.embedding_input_hash == b.embedding_input_hash
    assert (prepare_embedding_input(first, "context_enriched").embedding_input_hash
            != prepare_embedding_input(other, "context_enriched").embedding_input_hash)


def test_optional_labels_and_excluded_metadata():
    row = saved(title=None, H1=" ", H2="", error_codes=None)
    assert build_text_input(row) == build_enriched_input(row)
    before = prepare_embedding_input(row, "context_enriched")
    row.chunk_metadata.update(source_url="https://example.org", language="en", document_id=42)
    assert prepare_embedding_input(row, "context_enriched") == before


def test_deduplication_exact_codes_and_question():
    row = saved("### Warning: Ab_0001 and Ab_00020", H1="Files", H2="files",
                error_codes=["Ab_0001", "Ab_0002", "Ab_0002"], question="Why?")
    assert build_enriched_input(row) == (
        "title: none | text: Category: Files\nError code: Ab_0002\nQuestion: Why?\n\n" + row.content
    )
    row = saved("## Question\nWhy?\n## Answer\nBecause.", question="Why?")
    assert build_enriched_input(row) == build_text_input(row)


@pytest.mark.parametrize("builder", [build_text_input, build_enriched_input])
def test_empty_content_even_with_metadata(builder):
    with pytest.raises(ValueError, match="empty"):
        builder(saved(" \n\t", title="Example", H2="Level"))


def test_invalid_input():
    row = saved()
    with pytest.raises(ValueError, match="strategy"):
        prepare_embedding_input(row, "unknown")
    row.content = "Modified"
    with pytest.raises(ValueError, match="hash"):
        prepare_embedding_input(row, "text_only")
    with pytest.raises(ValueError, match="list"):
        build_enriched_input(saved(error_codes="Ab_0001"))


def test_empty_string_before_formatting():
    with pytest.raises(ValueError, match="empty"):
        prepare_embedding_input(saved("", title="Example"), "context_enriched")

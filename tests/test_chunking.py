import hashlib

import pytest

from rag.processing.chunking import CHUNKER_VERSION, chunk_article, count_tokens, enrich_chunks
from rag.processing.models import ParsedDocument


def test_empty_and_invalid_budget():
    assert chunk_article("   ") == []
    with pytest.raises(ValueError):
        chunk_article("Hello", chunk_size=0)


@pytest.mark.parametrize("space", ["\u202f", "\u00a0"])
def test_markdown_split_preserves_word_boundaries(space):
    text = f"Reports{space}DgnV8_0200{space}as a Warning."
    md = f"## Level\n\n{text}\n\n## Notes\n\n" + "Check file. " * 25
    assert chunk_article(md)[0].page_content == md
    chunks = chunk_article(md, chunk_size=40)
    assert chunks[0].page_content.strip() == "Reports DgnV8_0200 as a Warning."
    assert chunks[0].metadata["H2"] == "Level"
    assert chunks[1].metadata["H2"] == "Notes"


def test_short_question_and_answer_stay_together():
    text = "## Question\n\nWhy?\n\n## Answer\n\nBecause."
    chunks = chunk_article(text, chunk_size=count_tokens(text))
    assert [c.page_content for c in chunks] == [text]


def test_long_answer_keeps_question():
    text = "## Question\n\nWhy?\n\n## Answer\n\n" + "Repeat. " * 90
    chunks = chunk_article(text, chunk_size=40)
    assert len(chunks) > 2
    for chunk in chunks[1:]:
        assert chunk.metadata["question"] == "Why?"
        assert count_tokens(chunk.page_content) <= 40


def test_multiple_codes_and_new_section():
    text = (
        "## Files\n\n###\n\n### Warning: Ab_0001, Cd_0002\n\n"
        + "Missing file. " * 60
        + "\n\n### Solution\n\nRestore file.\n\n## Notes\n\nSee Ab_0001."
    )
    chunks = chunk_article(text, chunk_size=48)
    assert len(chunks) > 2
    assert chunks[-1].metadata == {"H2": "Notes"}
    for chunk in chunks[:-1]:
        assert chunk.metadata["error_codes"] == ["Ab_0001", "Cd_0002"]
        assert chunk.metadata["H2"] == "Files"
        assert count_tokens(chunk.page_content) <= 48
    chunks[0].metadata["error_codes"].clear()
    assert len(chunks[1].metadata["error_codes"]) == 2


def test_table_inside_warning_keeps_rows_and_context():
    header = "| Version | Notes |\n| --- | --- |"
    rows = [f"| {i} | Some fixes |" for i in range(15)]
    text = "### Warning: Ab_0001\n\n" + header + "\n" + "\n".join(rows)
    chunks = chunk_article(text, chunk_size=45)
    actual = []
    for chunk in chunks[1:]:
        assert chunk.page_content.startswith(header)
        assert chunk.metadata["error_codes"] == ["Ab_0001"]
        actual.extend(chunk.page_content.splitlines()[2:])
    assert actual == rows


def test_impossible_table_budget_reports_error():
    with pytest.raises(ValueError, match="Table header"):
        chunk_article("| Notes |\n| --- |\n| A long note |", chunk_size=4)


@pytest.mark.parametrize("url", [None, "https://example.org/kb/1"])
def test_enrichment_preserves_text_and_keeps_metadata_independent(url):
    article = ParsedDocument(
        document_id=12, raw_version=2, parser_version="1.0.0",
        source_instance="https://example.org", kb_id="kb", external_id="record",
        article_number="KB0098331", title="Example", language="en",
        category_path=["Troubleshooting", "Files"], source_url=url,
        markdown_content="## Files\n\n### Warning: Ab_0001\n\n" + "Check the file. " * 50,
        warnings=["Article-level warning"],
    )
    original = chunk_article(article.markdown_content, chunk_size=50)
    result = enrich_chunks(article, original)
    assert len(result) == len(original) > 1
    for index, chunk in enumerate(result):
        assert chunk.page_content == original[index].page_content
        assert chunk.metadata == {
            "H2": "Files", "error_codes": ["Ab_0001"],
            "document_id": 12, "raw_version": 2, "parser_version": "1.0.0",
            "article_number": "KB0098331", "title": "Example", "language": "en",
            "category_path": ["Troubleshooting", "Files"], "source_url": url,
            "chunk_index": index, "token_count": count_tokens(chunk.page_content),
            "chunker_version": CHUNKER_VERSION,
            "content_hash": hashlib.sha256(chunk.page_content.encode("utf-8")).hexdigest(),
        }
    assert enrich_chunks(article, []) == []
    assert enrich_chunks(article, result) == result
    renamed = article.model_copy(update={"title": "Updated title"})
    first_hash = result[0].metadata["content_hash"]
    assert enrich_chunks(renamed, original)[0].metadata["content_hash"] == first_hash
    changed = original[0].model_copy(update={"page_content": original[0].page_content + "!"})
    assert enrich_chunks(article, [changed])[0].metadata["content_hash"] != first_hash
    result[0].metadata["category_path"].clear()
    result[0].metadata["error_codes"].clear()
    assert result[1].metadata["category_path"] == article.category_path == ["Troubleshooting", "Files"]
    assert original[0].metadata == {"H2": "Files", "error_codes": ["Ab_0001"]}
    assert result[1].metadata["error_codes"] == ["Ab_0001"]

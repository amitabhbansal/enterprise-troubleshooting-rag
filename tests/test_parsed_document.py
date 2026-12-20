from copy import deepcopy

import pytest
from pydantic import ValidationError

from rag.db.repository import AUDIT_INSTANCE
from rag.processing.models import ParsedDocument
from rag.processing.parser import PARSER_VERSION, build_parsed_document
from tests.samples import sample_records


def snapshot(index=0):
    _, kb_id, records = sample_records()
    summary, fetched, _ = records[index]
    return dict(
        document_id=18, raw_version=2, source_instance=AUDIT_INSTANCE,
        kb_id=kb_id, article_number=summary.number,
        raw_payload=fetched.raw_response, listing_metadata=summary.model_dump(),
        category_path=["Root", "Original branch"],
    )


def test_snapshot_identity_reproducibility_and_round_trip():
    data = snapshot()
    data["listing_metadata"]["title"] = "Historical title"
    before = deepcopy(data)
    doc = build_parsed_document(**data)
    assert data == before
    assert doc.title == "Historical title" and doc.category_path == data["category_path"]
    assert (doc.document_id, doc.raw_version, doc.parser_version) == (18, 2, PARSER_VERSION)
    assert doc.source_url == AUDIT_INSTANCE + "/community" + data["listing_metadata"]["link"]
    assert doc.markdown_content == "Example" and not doc.warnings
    assert doc == ParsedDocument.model_validate_json(doc.model_dump_json())
    assert doc == build_parsed_document(**data)


def test_sections_references_and_attachment_metadata():
    data = snapshot(1)
    result = data["raw_payload"]["result"]
    result["attachments"] = [dict(sys_id="a" * 32, file_name="answer.png", size_bytes="51")]
    result["content"][1]["content"] += '<img src="' + 'a' * 32 + '.iix"><a href="#help">Help</a>'
    doc = build_parsed_document(**data)
    assert doc.markdown_content.index("## Question") < doc.markdown_content.index("## Answer")
    assert doc.images[0].section == "Answer" and doc.images[0].matched
    assert doc.attachments[0].size_bytes == 51
    assert doc.references[0].url == "#help"


def test_warnings_aggregate_without_inventing_a_citation():
    data = snapshot()
    data["listing_metadata"]["link"] = "https://example.org"
    data["raw_payload"]["result"]["content"] = (
        '<img src="missing"><table><tr><td rowspan="2">test</td></tr></table>'
    )
    doc = build_parsed_document(**data)
    assert doc.source_url is None
    assert len(doc.warnings) == 3
    assert "Preserved table" in doc.warnings[1]


@pytest.mark.parametrize("field", ["kb_id", "article_number", "sys_id"])
def test_rejects_mismatched_snapshot(field):
    data = snapshot()
    if field == "sys_id":
        data["raw_payload"]["result"][field] = "wrong"
    else:
        data[field] = "wrong"
    with pytest.raises(ValueError, match="identity mismatch"):
        build_parsed_document(**data)


@pytest.mark.parametrize("content", ["<p> </p>", [], 12])
def test_invalid_content(content):
    data = snapshot()
    data["raw_payload"]["result"]["content"] = content
    with pytest.raises(ValidationError):
        build_parsed_document(**data)


def test_empty_section_is_not_hidden_by_label():
    data = snapshot(1)
    data["raw_payload"]["result"]["content"][0]["content"] = ""
    with pytest.raises(ValueError, match="Empty section"):
        build_parsed_document(**data)

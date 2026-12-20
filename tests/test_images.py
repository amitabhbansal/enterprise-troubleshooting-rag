from copy import deepcopy

import pytest

from rag.models import ContentSection
from rag.processing.images import extract_attachment_id, extract_images

ID = "a" * 32
OTHER = "b" * 32


@pytest.mark.parametrize("src", [
    f"{ID}.iix", f"/sys_attachment.do?other=1&sys_id={ID}#part"
])
def test_known_sources(src):
    assert extract_attachment_id(src) == ID


@pytest.mark.parametrize("src", [
    "logo.png", "bad.iix", "/sys_attachment.do", "https://[broken",
    f"https://example.org/sys_attachment.do?sys_id={ID}",
    f"/sys_attachment.do?sys_id={ID}&sys_id={OTHER}",
])
def test_no_guessed_id(src):
    assert extract_attachment_id(src) is None


def test_match_by_id_keep_unused_metadata_and_preserve_input():
    attachments = [
        dict(sys_id=OTHER, file_name="manual.pdf", extra_field="retained"),
        dict(sys_id=ID, file_name="image.png", size_bytes="14935", state="available"),
    ]
    before = deepcopy(attachments)
    html = f'<img alt=" " src="{ID}.iix"><img alt="Dialog" src="{ID}.iix">'
    result = extract_images(html, attachments)
    first, second = result.images
    assert first.matched and first.alt_text is None
    assert first.file_name == "image.png" and first.size_bytes == 14935
    assert second.matched and second.alt_text == "Dialog"
    assert len(result.attachments) == 2 and not result.warnings
    assert result.attachments[0].model_dump()["extra_field"] == "retained"
    assert attachments == before
    assert extract_images(html, attachments) == result


def test_question_answer_and_missing_metadata():
    sections = [
        ContentSection(label="Question", column="q", type="html",
                       content=f'<img src="/sys_attachment.do?sys_id={ID}">'),
        ContentSection(label="Answer", column="a", type="html",
                       content=f'<img src="{OTHER}.iix">'),
    ]
    result = extract_images(sections, [dict(sys_id=OTHER, size_bytes=0)])
    first, second = result.images
    assert first.section == "Question" and first.attachment_id == ID
    assert not first.matched and first.file_name is None and first.size_bytes is None
    assert second.section == "Answer" and second.matched and second.size_bytes == 0
    assert len(result.warnings) == 1


def test_duplicate_ids_are_ambiguous():
    result = extract_images(f'<img src="{ID}.iix">', [dict(sys_id=ID), dict(sys_id=ID)])
    assert len(result.attachments) == 2
    assert not result.images[0].matched and result.warnings


def test_malformed_metadata_and_missing_source():
    result = extract_images(f'<img alt="Diagram"><img src="{ID}.iix">',
                            [None, dict(sys_id=ID, file_name="ok", size_bytes="-1")])
    assert result.images[0].src is None and result.images[0].alt_text == "Diagram"
    assert result.images[1].file_name == "ok" and result.images[1].size_bytes is None
    assert len(result.warnings) == 3


def test_external_url_is_preserved_without_match():
    src = f"https://example.org/sys_attachment.do?sys_id={ID}"
    result = extract_images(f'<img src="{src}">', [dict(sys_id=ID)])
    assert result.images[0].src == src and not result.images[0].matched
    assert result.warnings


def test_no_images_or_attachments():
    result = extract_images("<p>Text</p>")
    assert not result.images and not result.attachments and not result.warnings

"""Check the meaning of Markdown output using small, offline HTML examples."""
import pytest

from rag.models import ContentSection
from rag.processing.parser import parse_content


def test_troubleshooting_article_keeps_hierarchy_codes_and_nested_steps():
    html = """
    <style>.error {color:red}</style><script>track()</script>
    <h2>Error message</h2>
    <p><span><strong>Issue:</strong></span></p>
    <ul><li>Error: DgnV8Bridge_0003<ul><li>Open site_model.dgn</li></ul></li></ul>
    <p><strong>Cause:</strong></p><p>Missing&nbsp;access.</p>
    <p><strong>Solution:</strong></p>
    <ol><li>Check access.</li><li>Restart.</li></ol>
    """
    expected = """## Error message

### Issue

- Error: DgnV8Bridge_0003
  - Open site_model.dgn

### Cause

Missing access.

### Solution

1. Check access.
2. Restart."""
    assert parse_content(html) == expected
    assert parse_content(html) == expected


@pytest.mark.parametrize("html, expected", [
    ("<p><strong>Issue:</strong> Read only.</p>", "**Issue:** Read only."),
    ("<p><strong>Important:</strong></p>", "**Important:**"),
    ("<p>Solution:</p>", "Solution:"),
    ('<p><a href="#fix"><strong>Solution:</strong></a></p>', "[**Solution:**](#fix)"),
    ('<p><strong>Cause:</strong><img src="diagram.png" alt=""/></p>', "![](diagram.png)"),
    ("<table><tr><td><p><strong>Issue:</strong></p></td></tr></table>", "**Issue:**"),
])
def test_non_heading_content_is_not_promoted_or_lost(html, expected):
    markdown = parse_content(html)
    assert "### " not in markdown
    assert expected in markdown


@pytest.mark.parametrize("text", [
    "Ifc_0020, Ifc_0021",
    "DgnV8Bridge_0003",
    "site_model-v2.1.dgn",
    "v1.1.647 (2015 - 2026)",
])
def test_literal_technical_identifiers_survive_formatting(text):
    html = f'<p class="technical"><span style="color:red">{text}</span></p>'
    assert parse_content(html) == text


def test_entities_and_nonbreaking_spaces_are_normalized():
    html = "<p>Check&nbsp;A&#160;&amp;&#xA0;B for &#34;Missing Data&#34;.</p>"
    assert parse_content(html) == 'Check A & B for "Missing Data".'


def test_code_indentation_and_blank_lines_survive():
    html = "<pre><code>if ok:\n    run_job()\n\nnext_step()</code></pre>"
    assert "if ok:\n    run_job()\n\nnext_step()" in parse_content(html)


def test_question_answer_keeps_labels_text_and_reference_targets_in_order():
    sections = [
        ContentSection(label="Question", column="kb_question", type="html",
                       content="<h3>Error</h3><p>Ifc_0020 &amp; Ifc_0021</p>"),
        ContentSection(label="Answer", column="kb_answer", type="html",
                       content='<p>See <a href="#details">details</a>.</p>'
                               '<img src="setup.iix" alt="Setup diagram">'),
    ]
    markdown = parse_content(sections)
    question, answer = markdown.split("## Answer\n\n")
    assert question == "## Question\n\n### Error\n\nIfc_0020 & Ifc_0021\n\n"
    assert "See [details](#details)." in answer
    assert "![Setup diagram](setup.iix)" in answer


def test_script_and_style_alone_are_not_article_content():
    html = '<script>alert("fake error")</script><style>.error{display:block}</style>'
    assert parse_content(html) == ""

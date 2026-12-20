import pytest

from rag.db.repository import AUDIT_INSTANCE
from rag.models import ContentSection
from rag.processing.links import extract_links


@pytest.mark.parametrize("route", [
    "/community?id=kb_article&amp;sysparm_article=",
    "/community?id=kb_article_view&amp;sysparm_article=",
    "/kb_view.do?sysparm_article=",
])
def test_bentley_article(route):
    url = AUDIT_INSTANCE + route + "KB0098347#details"
    ref, = extract_links(f'<a href="{url}">Access <b>denied</b></a>')
    assert ref.text == "Access denied"
    assert ref.url == url.replace("&amp;", "&")
    assert ref.kind == "article" and ref.article_number == "KB0098347"


@pytest.mark.parametrize("url, kind", [
    ("#part", "anchor"),
    (AUDIT_INSTANCE + "/csp", "support"),
    ("https://example.org/community?id=kb_article&sysparm_article=KB0098389", "external"),
    ("/community?id=kb_article&sysparm_article=bad", "invalid"),
    ("?id=kb_article&sysparm_article=KB0098347&sysparm_article=KB0098389", "invalid"),
    ("?id=kb_article_view&sys_kb_id=953ee66847f102909091861f536d43d5", "article"),
    ("https://[broken", "invalid"),
    ("relative/page", "other"),
])
def test_no_guessed_number(url, kind):
    ref, = extract_links(f'<a href="{url}">link</a>')
    assert ref.kind == kind and ref.article_number is None
    assert ref.url == url


def test_sections_keep_order_and_repeated_targets():
    content = [
        ContentSection(label="Question", column="q", type="html",
                       content='<a id="top"></a><a href="#top">first</a>'),
        ContentSection(label="Answer", column="a", type="html",
                       content='<a href="">empty</a><a href="#top">again</a>'),
    ]
    first, second = extract_links(content)
    assert (first.text, second.text) == ("first", "again")

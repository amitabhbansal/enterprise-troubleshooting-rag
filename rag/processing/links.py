"""Read references from source HTML without opening the links."""
from typing import Literal
from urllib.parse import parse_qs, urlsplit

from bs4 import BeautifulSoup
from pydantic import BaseModel, TypeAdapter, ValidationError

from rag.db.repository import AUDIT_INSTANCE
from rag.models import ArticleNumber, ContentSection

ARTICLE_NUMBER = TypeAdapter(ArticleNumber)
PORTAL = urlsplit(AUDIT_INSTANCE)


class LinkReference(BaseModel):
    text: str
    url: str
    kind: Literal["anchor", "article", "support", "external", "other", "invalid"]
    article_number: ArticleNumber | None = None


def _reference(text: str, url: str) -> LinkReference:
    def link(kind, number=None):
        return LinkReference(text=text, url=url, kind=kind, article_number=number)

    if url.startswith("#"):
        return link("anchor")
    try:
        target = urlsplit(url)
        port = target.port
    except ValueError:
        return link("invalid")

    if target.scheme and target.scheme not in {"http", "https"}:
        return link("other")
    if target.scheme and not target.hostname:
        return link("invalid")
    if target.netloc:
        if target.hostname != PORTAL.hostname:
            return link("external")
        if target.scheme not in ("", PORTAL.scheme) or port not in (None, 443) or target.username is not None:
            return link("other")

    # Retain the original href. Only interpret known Bentley routes.
    if target.path == "/csp":
        return link("support")
    params = parse_qs(target.query, keep_blank_values=True)
    portal_article = (
        (target.path == "/community" or url.startswith("?"))
        and params.get("id") in (["kb_article"], ["kb_article_view"])
    )
    if not portal_article and target.path != "/kb_view.do":
        return link("other")

    numbers = params.get("sysparm_article", [])
    if len(numbers) == 1:
        try:
            number = ARTICLE_NUMBER.validate_python(numbers[0])
        except ValidationError:
            return link("invalid")
        return link("article", number)

    # A record ID alone does not tell us the KB number.
    if not numbers and portal_article and params.get("sys_kb_id", [""])[0]:
        return link("article")
    return link("invalid")


def extract_links(content: str | list[ContentSection]) -> list[LinkReference]:
    """Keep occurrences in source order, including repeated links and fragments."""
    blocks = []
    if isinstance(content, str):
        blocks.append(content)
    else:
        for section in content:
            blocks.append(section.content)

    references = []
    for html in blocks:
        soup = BeautifulSoup(html, "html.parser")
        for anchor in soup.select("a[href]"):
            url = anchor["href"].strip()
            if not url:
                continue
            text = anchor.get_text(" ", strip=True)
            references.append(_reference(text, url))
    return references

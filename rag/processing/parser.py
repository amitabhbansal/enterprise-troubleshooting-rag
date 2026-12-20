from typing import Any

from bs4 import BeautifulSoup

from rag.db.repository import resolve_citation
from rag.models import ArticleResponse, ArticleSummary, ContentSection
from rag.processing.images import extract_images
from rag.processing.links import extract_links
from rag.processing.models import ParsedDocument
from rag.processing.tables import ArticleMarkdownConverter


# Bump when conversion rules or output semantics change.
PARSER_VERSION = "1.0.0"


def clean_html(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")

    section_labels = {"Issue:", "Cause:", "Solution:"}

    paragraphs = soup.find_all("p")

    for paragraph in paragraphs:
        if paragraph.find_parent("table"):
            continue
        label = paragraph.get_text(" ", strip=True)

        if (
            label in section_labels
            and paragraph.find("strong")
            and not paragraph.find(["a", "img", "br"])
        ):
            paragraph.name = "h3"
            paragraph.string = label.removesuffix(":")

    return str(soup)


def normalize_markdown(markdown: str) -> str:
    markdown = markdown.replace("\u00a0", " ")

    return markdown.strip()


def convert_html_to_markdown(html: str, *, warning_log: list[str] | None = None) -> str:
    cleaned_html = clean_html(html)

    converter = ArticleMarkdownConverter(
        warning_log=warning_log,
        heading_style="ATX",
        bullets="-",
        escape_underscores=False,
        table_infer_header=True,
    )

    return normalize_markdown(converter.convert(cleaned_html))


def parse_content(
    content: str | list[ContentSection], *, warning_log: list[str] | None = None
) -> str:
    if isinstance(content, str):
        return convert_html_to_markdown(content, warning_log=warning_log)

    parts = []

    for section in content:
        heading = f"## {section.label}"

        body = convert_html_to_markdown(section.content, warning_log=warning_log)
        if not body:
            raise ValueError(f"Empty section: {section.label}")

        section_markdown = f"{heading}\n\n{body}"

        parts.append(section_markdown)

    return "\n\n".join(parts)


def build_parsed_document(
    *,
    document_id: int,
    raw_version: int,
    source_instance: str,
    kb_id: str,
    article_number: str,
    raw_payload: dict[str, Any],
    listing_metadata: dict[str, Any],
    category_path: list[str],
) -> ParsedDocument:
    """Build from one snapshot without reading the database or network."""
    article = ArticleResponse.model_validate(raw_payload).result
    summary = ArticleSummary.model_validate(listing_metadata)
    fields = summary.fields
    if (
        fields is None
        or fields.kb_knowledge_base.value != kb_id
        or not (article_number == summary.number == fields.number.value == article.number)
        or summary.id != f"kb_knowledge:{article.sys_id}"
    ):
        raise ValueError("Snapshot identity mismatch")

    media = extract_images(article.content, raw_payload["result"].get("attachments"))
    warnings = list(media.warnings)
    markdown = parse_content(article.content, warning_log=warnings)
    citation = resolve_citation(source_instance, summary.link, article.sys_id)
    if citation is None:
        warnings.append("Unverified source citation.")

    return ParsedDocument(
        document_id=document_id,
        raw_version=raw_version,
        parser_version=PARSER_VERSION,
        source_instance=source_instance,
        kb_id=kb_id,
        external_id=article.sys_id,
        article_number=article.number,
        title=summary.title,
        language=article.language,
        category_path=category_path,
        source_url=citation,
        markdown_content=markdown,
        references=extract_links(article.content),
        images=media.images,
        attachments=media.attachments,
        warnings=warnings,
    )


def preview_article(article_number: str) -> None:
    from sqlalchemy.orm import Session

    from rag.db.parsed import latest_snapshots
    from rag.db.repository import AUDIT_INSTANCE
    from rag.db.session import create_db_engine
    from rag.ingestion.orchestrator import KB_ID

    engine = create_db_engine()

    try:
        with Session(engine) as session:
            snapshot = latest_snapshots(
                session, source=AUDIT_INSTANCE, kb_id=KB_ID, numbers=[article_number]
            ).get(article_number)
    finally:
        engine.dispose()

    if snapshot is None:
        print("Article not found.")
        return

    document = build_parsed_document(**snapshot)
    content = snapshot["raw_payload"]["result"]["content"]
    print(f"Article: {document.article_number}")
    print(f"Content type: {type(content).__name__}")

    print("\n========== BEFORE ==========\n")

    if isinstance(content, str):
        print(content)
    else:
        for section in content:
            print(f"\nSection: {section['label']}")
            print(section["content"])

    references = document.references
    markdown = document.markdown_content

    print("\n========== AFTER ==========\n")
    print(markdown)
    print(f"\nCharacters: {len(markdown)}")

    print(f"\n========== LINKS ({len(references)}) ==========\n")
    for reference in references[:3]:
        print(reference.model_dump_json(indent=2))

    matched = sum(image.matched for image in document.images)
    print(f"\n========== IMAGES ({len(document.images)}) ==========\n")
    print(f"Attachments: {len(document.attachments)} | Matched images: {matched}")
    for image in document.images[:3]:
        print(image.model_dump_json(indent=2))
    print("\n========== PARSED DOCUMENT (summary) ==========\n")
    print(document.model_dump_json(
        indent=2, exclude={"markdown_content", "references", "images", "attachments"}
    ))


if __name__ == "__main__":
    preview_article("KB0098348")

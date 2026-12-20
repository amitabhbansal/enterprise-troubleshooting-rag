"""PostgreSQL writes. The caller owns the transaction and supplies fetched data."""
import hashlib
import json
from datetime import datetime
from urllib.parse import urljoin

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from rag.db.models import Category, Document, RawDocument
from rag.discovery import collect_category_paths
from rag.models import ArticleFetchResult, ArticleResponse, ArticleSummary, CategoryNode

# Verified category page and query-only article route in docs/data-source-discovery.md.
AUDIT_INSTANCE = "https://bentleysystems.service-now.com"


def resolve_citation(source: str, link: str, sys_id: str) -> str | None:
    if source == AUDIT_INSTANCE and link == f"?id=kb_article_view&sys_kb_id={sys_id}":
        return urljoin(source + "/community", link)
    return None


def digest(value: object) -> str:
    encoded = json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def save_categories(
    session: Session, source: str, kb_id: str, root: CategoryNode
) -> dict[str, list[str]]:
    paths: dict[str, list[str]] = {}
    collect_category_paths(root, [], paths)
    rows = []

    def visit(node: CategoryNode, parent_id: str | None) -> None:
        rows.append(dict(
            source_instance=source, kb_id=kb_id, category_id=node.value,
            parent_id=parent_id, label=node.label, path=paths[node.value],
        ))
        for child in node.subcategories:
            visit(child, node.value)

    visit(root, None)
    stmt = insert(Category).values(rows)
    session.execute(stmt.on_conflict_do_update(
        index_elements=["source_instance", "kb_id", "category_id"],
        set_={"parent_id": stmt.excluded.parent_id, "label": stmt.excluded.label,
              "path": stmt.excluded.path},
    ))
    return paths


def save_article(
    session: Session, *, source: str, kb_id: str, summary: ArticleSummary,
    fetched: ArticleFetchResult, fetched_at: datetime, paths: dict[str, list[str]],
) -> tuple[int, int]:
    """Return local document ID and current snapshot version without committing."""
    article = fetched.article
    fields = summary.fields
    if fields is None or fields.kb_knowledge_base.value != kb_id:
        raise ValueError("Missing or mismatched knowledge base metadata")
    category_id = fields.kb_category.value
    if category_id not in paths:
        raise ValueError("Category missing from the source tree")
    if not (
        article.number == summary.number == fields.number.value
        and article.sys_id
        and summary.id == f"kb_knowledge:{article.sys_id}"
        and ArticleResponse.model_validate(fetched.raw_response).result == article
    ):
        raise ValueError("Listing, detail and raw response must match")
    if fetched_at.utcoffset() is None:
        raise ValueError("Fetch time must include a timezone")

    citation = resolve_citation(source, summary.link, article.sys_id)

    listing = summary.model_dump(mode="json")
    metadata = dict(
        category_id=category_id, title=summary.title, language=article.language,
        workflow_state=fields.workflow_state.value, original_link=summary.link,
        citation_url=citation, listing_metadata=listing,
    )
    # The upsert holds the row lock until commit. Compare only against the latest version.
    stmt = insert(Document).values(
        source_instance=source, kb_id=kb_id, article_number=article.number,
        external_id=article.sys_id, **metadata,
    )
    upsert = stmt.on_conflict_do_update(
        constraint="uq_document_number",
        set_=metadata,
        where=Document.external_id == stmt.excluded.external_id,
    )
    doc_id = session.scalar(upsert.returning(Document.id))
    if doc_id is None:
        raise ValueError("Source record changed for this article number. Review identity.")

    payload_hash = digest(fetched.raw_response)
    content_hash = digest({
        "article": article.model_dump(mode="json"),
        "attachments": fetched.raw_response["result"].get("attachments"),
        "embedded_content": fetched.raw_response["result"].get("embedded_content"),
        "title": summary.title, "category_id": category_id, "path": paths[category_id],
        "workflow": fields.workflow_state.value, "link": summary.link,
    })
    latest = session.execute(
        select(RawDocument.version, RawDocument.payload_hash, RawDocument.content_hash)
        .where(RawDocument.document_id == doc_id)
        .order_by(RawDocument.version.desc()).limit(1)
    ).one_or_none()
    if latest and (latest.payload_hash, latest.content_hash) == (payload_hash, content_hash):
        return doc_id, latest.version

    version = latest.version + 1 if latest else 1
    session.add(RawDocument(
        document_id=doc_id, version=version, raw_payload=fetched.raw_response,
        listing_metadata=listing, category_path=paths[category_id],
        payload_hash=payload_hash, content_hash=content_hash, fetched_at=fetched_at,
    ))
    session.flush()
    return doc_id, version

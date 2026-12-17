"""Practical 08 only. Read two local fixtures before opening any transaction."""
from datetime import UTC, datetime
from pathlib import Path

import httpx
from sqlalchemy.orm import Session

from rag.db.models import Document, RawDocument
from rag.db.repository import AUDIT_INSTANCE, digest, save_article, save_categories
from rag.db.session import create_db_engine
from rag.discovery import select_articles
from rag.models import (
    ArticleAllowlist, ArticleFetchResult, ArticleListResponse, ArticleSummary, CategoryNode,
)
from rag.servicenow import ServiceNowConnector

PROJECT = Path(__file__).resolve().parents[1]
RAW = PROJECT / "data/raw"
NUMBERS = ("KB0098389", "KB0042644")


def load_fixtures() -> tuple[
    CategoryNode, str, list[tuple[ArticleSummary, ArticleFetchResult, datetime]]
]:
    tree = CategoryNode.model_validate_json((RAW / "rag-tree.json").read_bytes())
    listing = ArticleListResponse.model_validate_json(
        (RAW / "rag-scope-fields.json").read_bytes()
    ).result
    allowed = ArticleAllowlist.model_validate_json(
        (PROJECT / "config/mvp_articles.json").read_bytes()
    )
    selected = select_articles(listing.articles, allowed)
    by_number = {summary.number: summary for summary in selected}

    def handler(request: httpx.Request) -> httpx.Response:
        number = request.url.path.rsplit("/", 1)[-1]
        if number not in NUMBERS:
            raise ValueError("No saved detail fixture")
        return httpx.Response(200, content=(RAW / f"{number}.json").read_bytes())

    records = []
    with httpx.Client(base_url=AUDIT_INSTANCE, transport=httpx.MockTransport(handler)) as client:
        connector = ServiceNowConnector(client)
        for number in NUMBERS:
            fetched = connector.get_article(number)
            records.append((by_number[number], fetched, datetime.now(UTC)))
    return tree, listing.meta.kb, records


def main() -> None:
    tree, kb_id, records = load_fixtures()
    engine = create_db_engine()
    try:
        saved = []
        with Session(engine) as session, session.begin():
            paths = save_categories(session, AUDIT_INSTANCE, kb_id, tree)
            for summary, fetched, when in records:
                key = save_article(
                    session, source=AUDIT_INSTANCE, kb_id=kb_id, summary=summary,
                    fetched=fetched, fetched_at=when, paths=paths,
                )
                saved.append((key, summary, fetched))

        with Session(engine) as session:
            print("Category paths:", len(paths))
            for (doc_id, version), summary, fetched in saved:
                doc = session.get(Document, doc_id)
                raw = session.get(RawDocument, (doc_id, version))
                if not (
                    doc and raw and doc.article_number == summary.number
                    and doc.external_id == fetched.article.sys_id
                    and doc.listing_metadata == summary.model_dump(mode="json")
                    and raw.raw_payload == fetched.raw_response
                    and raw.payload_hash == digest(fetched.raw_response)
                    and raw.category_path == paths[doc.category_id]
                ):
                    raise RuntimeError(f"Read-back failed for {summary.number}")
                print(f"{doc.article_number} | id={doc_id} | v{version} | "
                      f"{type(fetched.article.content).__name__} | JSONB verified")
                print(" > ".join(raw.category_path))
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()

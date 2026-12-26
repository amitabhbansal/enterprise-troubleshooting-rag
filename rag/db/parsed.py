"""Read scoped raw snapshots and persist versioned parser output."""
from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.engine import RowMapping
from sqlalchemy.orm import Session

from rag.db.models import Document, ParsedDocumentRecord, RawDocument
from rag.db.repository import digest
from rag.processing.models import ParsedDocument


def latest_snapshots(
    session: Session, *, source: str, kb_id: str, numbers: Sequence[str]
) -> dict[str, RowMapping]:
    latest = (
        select(func.max(RawDocument.version))
        .where(RawDocument.document_id == Document.id)
        .correlate(Document)
        .scalar_subquery()
    )
    query = (
        select(
            RawDocument.document_id,
            RawDocument.version.label("raw_version"),
            Document.source_instance,
            Document.kb_id,
            Document.article_number,
            RawDocument.raw_payload,
            RawDocument.listing_metadata,
            RawDocument.category_path,
        )
        .join(Document, Document.id == RawDocument.document_id)
        .where(
            Document.source_instance == source,
            Document.kb_id == kb_id,
            Document.article_number.in_(numbers),
            RawDocument.version == latest,
        )
    )
    snapshots = {}
    for row in session.execute(query).mappings():
        snapshots[row["article_number"]] = row
    return snapshots


def latest_parsed_documents(
    session: Session, *, source: str, kb_id: str, numbers: Sequence[str], parser_version: str
) -> dict[str, ParsedDocumentRecord]:
    """Only accept the requested parser's output for the latest raw version."""
    latest = (
        select(func.max(RawDocument.version))
        .where(RawDocument.document_id == Document.id)
        .correlate(Document)
        .scalar_subquery()
    )
    query = (
        select(Document.article_number, ParsedDocumentRecord)
        .join(ParsedDocumentRecord, ParsedDocumentRecord.document_id == Document.id)
        .where(
            Document.source_instance == source,
            Document.kb_id == kb_id,
            Document.article_number.in_(numbers),
            ParsedDocumentRecord.raw_version == latest,
            ParsedDocumentRecord.parser_version == parser_version,
        )
    )
    return dict(session.execute(query).all())


def save_parsed_document(session: Session, document: ParsedDocument) -> bool:
    """True for a new row, False for an identical replay. Caller owns commit."""
    key = dict(
        document_id=document.document_id,
        raw_version=document.raw_version,
        parser_version=document.parser_version,
    )
    # Keep version identity separate from the fingerprint of the actual output.
    output = document.model_dump(mode="json", exclude=set(key))
    parsed_hash = digest(output)
    markdown = output.pop("markdown_content")
    warnings = output.pop("warnings")
    stmt = (
        insert(ParsedDocumentRecord)
        .values(**key, markdown_content=markdown, warnings=warnings,
                document_metadata=output, parsed_hash=parsed_hash)
        .on_conflict_do_nothing(constraint="uq_parsed_document_version")
        .returning(ParsedDocumentRecord.id)
    )
    if session.scalar(stmt) is not None:
        return True

    existing = session.execute(
        select(ParsedDocumentRecord.parsed_hash).filter_by(**key)
    ).scalar_one()
    if existing != parsed_hash:
        raise ValueError("Parsed output changed for the same snapshot and parser version")
    return False

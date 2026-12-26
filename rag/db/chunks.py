"""Save one complete, ordered batch of enriched chunks per parsed article."""
from collections.abc import Sequence
from hashlib import sha256

from langchain_core.documents import Document
from sqlalchemy import insert, select
from sqlalchemy.orm import Session

from rag.db.models import ChunkRecord, ParsedDocumentRecord


def save_chunks(
    session: Session,
    parsed_document_id: int,
    chunks: Sequence[Document],
    *,
    chunk_size: int,
    encoding_name: str,
) -> int:
    """Return inserted count, or zero for an identical replay. Caller owns commit."""
    if not chunks:
        raise ValueError("Expected a nonempty chunk batch")
    version = chunks[0].metadata["chunker_version"]
    if not version or not encoding_name or chunk_size <= 0:
        raise ValueError("Invalid chunking configuration")

    # Serialize concurrent saves for this article before checking for a replay.
    parent = session.execute(
        select(
            ParsedDocumentRecord.document_id,
            ParsedDocumentRecord.raw_version,
            ParsedDocumentRecord.parser_version,
        ).where(ParsedDocumentRecord.id == parsed_document_id).with_for_update()
    ).mappings().one()
    key = dict(
        parsed_document_id=parsed_document_id,
        chunker_version=version,
        chunk_size=chunk_size,
        encoding_name=encoding_name,
    )
    rows = []
    for index, chunk in enumerate(chunks):
        metadata = chunk.metadata.copy()
        if any(metadata.get(name) != value for name, value in parent.items()):
            raise ValueError("Chunk belongs to a different parsed document")
        if metadata.pop("chunk_index") != index or metadata.pop("chunker_version") != version:
            raise ValueError("Inconsistent chunk order or version")
        content_hash = metadata.pop("content_hash")
        if content_hash != sha256(chunk.page_content.encode("utf-8")).hexdigest():
            raise ValueError("Chunk content hash mismatch")
        rows.append(dict(
            chunk_index=index,
            content=chunk.page_content,
            content_hash=content_hash,
            token_count=metadata.pop("token_count"),
            chunk_metadata=metadata,
        ))

    existing = session.execute(
        select(
            ChunkRecord.chunk_index, ChunkRecord.content, ChunkRecord.content_hash,
            ChunkRecord.token_count, ChunkRecord.chunk_metadata,
        ).filter_by(**key).order_by(ChunkRecord.chunk_index)
    ).mappings().all()
    if existing:
        if existing != rows:
            raise ValueError("Chunk output changed for the same parsed document and configuration")
        return 0

    session.execute(insert(ChunkRecord), [key | row for row in rows])
    return len(rows)

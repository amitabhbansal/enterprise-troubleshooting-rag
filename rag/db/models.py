"""PostgreSQL storage models, independent of the Pydantic API contract."""
from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger, CheckConstraint, DateTime, ForeignKey, ForeignKeyConstraint,
    Identity, Index, String, Text, UniqueConstraint, func,
)
from pgvector.sqlalchemy import VECTOR
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Category(Base):
    __tablename__ = "categories"
    __table_args__ = (
        ForeignKeyConstraint(
            ["source_instance", "kb_id", "parent_id"],
            ["categories.source_instance", "categories.kb_id", "categories.category_id"],
            name="fk_category_parent",
        ),
        Index("ix_category_parent", "source_instance", "kb_id", "parent_id"),
    )

    source_instance: Mapped[str] = mapped_column(primary_key=True)
    kb_id: Mapped[str] = mapped_column(primary_key=True)
    category_id: Mapped[str] = mapped_column(primary_key=True)
    parent_id: Mapped[str | None]
    label: Mapped[str]
    path: Mapped[list[str]] = mapped_column(ARRAY(String))


class Document(Base):
    __tablename__ = "documents"
    __table_args__ = (
        UniqueConstraint("source_instance", "kb_id", "article_number", name="uq_document_number"),
        UniqueConstraint("source_instance", "external_id", name="uq_document_record"),
        ForeignKeyConstraint(
            ["source_instance", "kb_id", "category_id"],
            ["categories.source_instance", "categories.kb_id", "categories.category_id"],
            name="fk_document_category",
        ),
        Index("ix_document_category", "source_instance", "kb_id", "category_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    source_instance: Mapped[str]
    kb_id: Mapped[str]
    category_id: Mapped[str]
    external_id: Mapped[str]
    article_number: Mapped[str]
    title: Mapped[str]
    language: Mapped[str]
    workflow_state: Mapped[str]
    original_link: Mapped[str]
    citation_url: Mapped[str | None]
    listing_metadata: Mapped[dict[str, Any]] = mapped_column(JSONB)


class RawDocument(Base):
    __tablename__ = "raw_documents"
    __table_args__ = (CheckConstraint("version > 0", name="ck_snapshot_version"),)

    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id"), primary_key=True)
    version: Mapped[int] = mapped_column(primary_key=True)
    raw_payload: Mapped[dict[str, Any]] = mapped_column(JSONB)
    listing_metadata: Mapped[dict[str, Any]] = mapped_column(JSONB)
    category_path: Mapped[list[str]] = mapped_column(ARRAY(String))
    payload_hash: Mapped[str] = mapped_column(String(64))
    content_hash: Mapped[str] = mapped_column(String(64))
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    stored_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class IngestionRun(Base):
    """One ingestion run. The caller owns the transaction for each update."""

    __tablename__ = "ingestion_runs"
    __table_args__ = (
        CheckConstraint("mode IN ('fixture', 'live')", name="ck_run_mode"),
        CheckConstraint(
            "status IN ('RUNNING', 'COMPLETED', 'PARTIAL', 'FAILED')",
            name="ck_run_status",
        ),
        CheckConstraint(
            "(status = 'RUNNING' AND finished_at IS NULL) OR "
            "(status <> 'RUNNING' AND finished_at IS NOT NULL AND finished_at >= started_at)",
            name="ck_run_timestamps",
        ),
        CheckConstraint(
            "discovered_count >= selected_count AND selected_count >= "
            "successful_count + failed_attempts + skipped_count AND "
            "successful_count >= 0 AND failed_attempts >= 0 AND skipped_count >= 0",
            name="ck_run_counts",
        ),
        CheckConstraint(
            "status <> 'COMPLETED' OR (selected_count > 0 AND successful_count = selected_count)",
            name="ck_run_complete",
        ),
        CheckConstraint(
            "status <> 'PARTIAL' OR (successful_count > 0 AND successful_count < selected_count "
            "AND successful_count + failed_attempts + skipped_count = selected_count)",
            name="ck_run_partial",
        ),
        CheckConstraint("allow_partial OR skipped_count = 0", name="ck_run_skip_policy"),
        Index("ix_run_source_started", "source_instance", "kb_id", "started_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    source_instance: Mapped[str]
    kb_id: Mapped[str]
    mode: Mapped[str] = mapped_column(server_default="live")
    allow_partial: Mapped[bool] = mapped_column(server_default="false")
    status: Mapped[str] = mapped_column(server_default="RUNNING")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    discovered_count: Mapped[int] = mapped_column(server_default="0")
    selected_count: Mapped[int] = mapped_column(server_default="0")
    successful_count: Mapped[int] = mapped_column(server_default="0")
    failed_attempts: Mapped[int] = mapped_column(server_default="0")
    skipped_count: Mapped[int] = mapped_column(server_default="0")
    details: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default="{}")

    def _require_running(self) -> None:
        if self.status != "RUNNING":
            raise ValueError("Only a persisted RUNNING run can be updated")

    def record_selection(self, discovered: int, selected: list[str]) -> None:
        """Call only after the discovery generator finishes successfully."""
        self._require_running()
        if self.selected_count or not selected or len(set(selected)) != len(selected):
            raise ValueError("Expected a single nonempty selection of unique numbers")
        if discovered < len(selected):
            raise ValueError("Selection exceeds discovery count")
        self.discovered_count = discovered
        self.selected_count = len(selected)
        self.details = {"selected": list(selected), "outcomes": {}}

    def record_article(self, number: str, *, error_code: str | None = None) -> None:
        """Record a success in the write transaction or a failure after rollback."""
        self._require_running()
        outcomes = self.details.get("outcomes", {}).copy()
        if number not in self.details.get("selected", []) or number in outcomes:
            raise ValueError("Article is not pending")
        if error_code is None:
            self.successful_count += 1
            outcomes[number] = {"status": "SUCCESS"}
        else:
            self.failed_attempts += 1
            outcomes[number] = {"status": "FAILED", "code": error_code}
        self.details = {**self.details, "outcomes": outcomes}

    def fail(self, code: str) -> None:
        """Use a short reason code, never an exception message or a raw payload."""
        self._require_running()
        self.details = {**self.details, "failure": code}
        self.status = "FAILED"
        self.finished_at = func.clock_timestamp()

    def finish(self) -> None:
        self._require_running()
        accounted = self.successful_count + self.failed_attempts + self.skipped_count
        if not self.selected_count or accounted != self.selected_count:
            raise ValueError("Cannot finalize an incomplete selection")
        if not self.successful_count:
            self.fail("no_successful_articles")
            return
        self.status = "COMPLETED" if self.successful_count == self.selected_count else "PARTIAL"
        self.finished_at = func.clock_timestamp()

class ParsedDocumentRecord(Base):
    """One immutable output for a particular source snapshot and parser release."""

    __tablename__ = "parsed_documents"
    __table_args__ = (
        ForeignKeyConstraint(
            ["document_id", "raw_version"],
            ["raw_documents.document_id", "raw_documents.version"],
            name="fk_parsed_raw_document",
        ),
        UniqueConstraint(
            "document_id", "raw_version", "parser_version",
            name="uq_parsed_document_version",
        ),
        CheckConstraint("raw_version > 0", name="ck_parsed_raw_version"),
        CheckConstraint("length(trim(parser_version)) > 0", name="ck_parsed_parser_version"),
        CheckConstraint("length(trim(markdown_content)) > 0", name="ck_parsed_nonempty_content"),
        CheckConstraint("jsonb_typeof(document_metadata) = 'object'", name="ck_parsed_metadata"),
        CheckConstraint("jsonb_typeof(warnings) = 'array'", name="ck_parsed_warnings"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    document_id: Mapped[int] = mapped_column(BigInteger)
    raw_version: Mapped[int]
    parser_version: Mapped[str]
    markdown_content: Mapped[str] = mapped_column(Text)
    document_metadata: Mapped[dict[str, Any]] = mapped_column(JSONB)
    warnings: Mapped[list[str]] = mapped_column(JSONB, server_default="[]")
    parsed_hash: Mapped[str] = mapped_column(String(64))
    processed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ChunkRecord(Base):
    """One ordered chunk of a parsed document for a given chunking configuration."""

    __tablename__ = "chunks"
    __table_args__ = (
        UniqueConstraint(
            "parsed_document_id", "chunker_version", "chunk_size", "encoding_name",
            "chunk_index", name="uq_chunk_identity",
        ),
        CheckConstraint("chunk_index >= 0", name="ck_chunk_index"),
        CheckConstraint("chunk_size > 0", name="ck_chunk_size"),
        CheckConstraint("token_count > 0 AND token_count <= chunk_size", name="ck_chunk_token_count"),
        CheckConstraint("length(trim(content)) > 0", name="ck_chunk_content"),
        CheckConstraint("jsonb_typeof(chunk_metadata) = 'object'", name="ck_chunk_metadata"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    parsed_document_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("parsed_documents.id"))
    chunk_index: Mapped[int]
    chunker_version: Mapped[str]
    chunk_size: Mapped[int]
    encoding_name: Mapped[str]
    content: Mapped[str] = mapped_column(Text)
    content_hash: Mapped[str] = mapped_column(String(64))
    token_count: Mapped[int]
    chunk_metadata: Mapped[dict[str, Any]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ChunkEmbedding(Base):
    """One immutable vector per source chunk, encoder contract and exact input."""
    __tablename__ = "chunk_embeddings"
    __table_args__ = (
        CheckConstraint("config_hash ~ '^[0-9a-f]{64}$'", name="ck_embedding_config_hash"),
        CheckConstraint("input_hash ~ '^[0-9a-f]{64}$'", name="ck_embedding_input_hash"),
        CheckConstraint("jsonb_typeof(config) = 'object'", name="ck_embedding_config"),
        CheckConstraint("abs(rag_vector.vector_norm(embedding) - 1) <= 0.001",
                        name="ck_embedding_unit"),
    )

    chunk_id: Mapped[int] = mapped_column(ForeignKey("chunks.id", ondelete="RESTRICT"), primary_key=True)
    config_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    input_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    config: Mapped[dict[str, Any]] = mapped_column(JSONB)
    embedding: Mapped[list[float]] = mapped_column(VECTOR(768))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

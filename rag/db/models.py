"""PostgreSQL storage models, independent of the Pydantic API contract."""
from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger, CheckConstraint, DateTime, ForeignKey, ForeignKeyConstraint,
    Identity, Index, String, UniqueConstraint, func,
)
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

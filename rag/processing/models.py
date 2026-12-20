"""Validated output of processing one versioned article snapshot."""
from pydantic import BaseModel, ConfigDict, Field

from rag.models import ArticleNumber
from rag.processing.images import AttachmentMetadata, ImageReference
from rag.processing.links import LinkReference


class ParsedDocument(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    document_id: int = Field(gt=0)
    raw_version: int = Field(gt=0)
    parser_version: str = Field(min_length=1)

    source_instance: str = Field(min_length=1)
    kb_id: str = Field(min_length=1)
    external_id: str = Field(min_length=1)
    article_number: ArticleNumber

    title: str = Field(min_length=1)
    language: str
    category_path: list[str] = Field(min_length=1)
    source_url: str | None

    markdown_content: str = Field(min_length=1)
    references: list[LinkReference] = Field(default_factory=list)
    images: list[ImageReference] = Field(default_factory=list)
    attachments: list[AttachmentMetadata] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)

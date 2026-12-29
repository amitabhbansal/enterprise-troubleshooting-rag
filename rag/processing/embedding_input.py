"""Prepare EmbeddingGemma document inputs in memory, without calling a model."""
import re
from dataclasses import dataclass
from hashlib import sha256
from typing import Literal

from rag.db.models import ChunkRecord

INPUT_VERSION = "1.0.0"
Strategy = Literal["text_only", "context_enriched"]


@dataclass(frozen=True)
class EmbeddingInput:
    """Keep the source row distinct even when two chunks have the same input."""
    chunk_id: int
    content_hash: str
    strategy: Strategy
    input_version: str
    text: str
    embedding_input_hash: str


def _format_document(title: str, body: str) -> str:
    # Only this function adds the document prompt. Preserve the original body.
    if not body.strip():
        raise ValueError("Chunk content cannot be empty")
    return f"title: {title or 'none'} | text: {body}"


def build_text_input(chunk: ChunkRecord) -> str:
    return _format_document("none", chunk.content)


def _label(value: str | None) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        raise ValueError("Expected a string metadata label")
    return " ".join(value.split())


def build_enriched_input(chunk: ChunkRecord) -> str:
    """Add only useful context. Never edit the stored Markdown or metadata."""
    if not chunk.content.strip():
        raise ValueError("Chunk content cannot be empty")
    meta = chunk.chunk_metadata or {}
    title = _label(meta.get("title"))
    seen = {title.casefold()}
    context = []
    for key, label in (("H1", "Category"), ("H2", "Section")):
        heading = _label(meta.get(key))
        if key == "H1":
            heading = re.sub(r"^category\s*:\s*", "", heading, flags=re.I)
        if heading and heading.casefold() not in seen:
            context.append(f"{label}: {heading}")
            seen.add(heading.casefold())

    codes = meta.get("error_codes")
    if codes is not None and not isinstance(codes, list):
        raise ValueError("Expected error_codes to be a list")
    missing_codes = []
    for item in codes or []:
        code = _label(item)
        if code and code not in missing_codes and not re.search(
            rf"(?<!\w){re.escape(code)}(?!\w)", chunk.content
        ):
            missing_codes.append(code)
    if missing_codes:
        context.append("Error code: " + ", ".join(missing_codes))

    question = _label(meta.get("question"))
    if question and question not in " ".join(chunk.content.split()):
        context.append(f"Question: {question}")

    prefix = "\n".join(context) + "\n\n" if context else ""
    return _format_document(title, prefix + chunk.content)


def prepare_embedding_input(chunk: ChunkRecord, strategy: Strategy) -> EmbeddingInput:
    """Build and fingerprint the exact UTF-8 string for one persisted chunk."""
    if chunk.id is None:
        raise ValueError("Expected a saved chunk ID")
    if strategy == "text_only":
        text = build_text_input(chunk)
    elif strategy == "context_enriched":
        text = build_enriched_input(chunk)
    else:
        raise ValueError("Unknown embedding input strategy")
    if sha256(chunk.content.encode("utf-8")).hexdigest() != chunk.content_hash:
        raise ValueError("Chunk content hash mismatch")
    return EmbeddingInput(
        chunk_id=chunk.id,
        content_hash=chunk.content_hash,
        strategy=strategy,
        input_version=INPUT_VERSION,
        text=text,
        embedding_input_hash=sha256(text.encode("utf-8")).hexdigest(),
    )

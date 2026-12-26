"""Split one parsed Markdown article in memory. Start with chunk_article()."""

import hashlib
import re

import tiktoken
from langchain_core.documents import Document
from langchain_text_splitters import (
    MarkdownHeaderTextSplitter,
    RecursiveCharacterTextSplitter,
)

from rag.processing.models import ParsedDocument

CHUNKER_VERSION = "1.0.1"

# MarkdownHeaderTextSplitter drops these separators via str.isprintable().
_WORD_SPACES = str.maketrans({"\u202f": " ", "\u00a0": " "})


def split_recursive(
    markdown: str,
    *,
    chunk_size: int = 512,
    chunk_overlap: int = 0,
    encoding_name: str = "cl100k_base",
) -> list[str]:
    splitter = RecursiveCharacterTextSplitter.from_tiktoken_encoder(
        encoding_name=encoding_name,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )

    return splitter.split_text(markdown)


def extract_heading_codes(line: str) -> list[str]:
    heading = r"^###\s+(?:Warning|Error|Fatal Error|Info)\s*:"

    if not re.match(heading, line.strip(), re.IGNORECASE):
        return []

    return re.findall(r"\b[A-Za-z][A-Za-z0-9]*_[0-9]{4}\b", line)


def group_section(section_body: str) -> list[str]:
    groups = []
    current_lines = []

    for line in section_body.splitlines(keepends=True):
        codes = extract_heading_codes(line)

        if codes and current_lines:
            groups.append("".join(current_lines))
            current_lines = []

        current_lines.append(line)

    if current_lines:
        groups.append("".join(current_lines))

    return groups


def group_article(markdown: str) -> list[Document]:
    splitter = MarkdownHeaderTextSplitter(
        headers_to_split_on=[("#", "H1"), ("##", "H2")],
        strip_headers=True,
    )

    groups = []

    for section in splitter.split_text(markdown.translate(_WORD_SPACES)):
        for text in group_section(section.page_content):
            if text.strip() and not re.fullmatch(r"#{1,6}", text.strip()):
                groups.append(
                    Document(
                        page_content=text,
                        metadata=section.metadata.copy(),
                    )
                )

    return groups


def count_tokens(
    text: str,
    *,
    encoding_name: str = "cl100k_base",
) -> int:
    encoding = tiktoken.get_encoding(encoding_name)

    tokens = encoding.encode(text)

    return len(tokens)


def _split_table(lines: list[str], budget: int, encoding: str) -> list[str]:
    """Keep rows intact and include the header in every size check."""
    header = "\n".join(lines[:2])
    current = header
    parts = []
    for row in lines[2:]:
        candidate = current + "\n" + row
        if count_tokens(candidate, encoding_name=encoding) > budget:
            if current != header:
                parts.append(current)
            candidate = header + "\n" + row
            if count_tokens(candidate, encoding_name=encoding) > budget:
                raise ValueError("Table header and one row exceed the token budget")
        current = candidate

    parts.append(current)
    return parts


# Pipe tables emitted by the project's Markdown converter.
_TABLE = re.compile(
    r"^\|[^\n]*\|[ \t]*\n"
    r"^\|(?:[ \t]*:?-+:?[ \t]*\|)+[ \t]*\n"
    r"(?:^\|[^\n]*\|[ \t]*(?:\n|$))+",
    re.MULTILINE,
)


def _split_content(text: str, budget: int, encoding: str) -> list[str]:
    if count_tokens(text, encoding_name=encoding) <= budget:
        return [text]

    # LangChain inserts Markdown hard breaks. For near-limit prose, try a
    # single newline first to avoid orphaning the last image or caption.
    if "```" not in text and "~~~" not in text:
        compact = text.replace("  \n", "\n").strip()
        if count_tokens(compact, encoding_name=encoding) <= budget:
            return [compact]

    # Split prose around tables so a sentence splitter never cuts a table row.
    parts = []
    start = 0
    for table in _TABLE.finditer(text):
        before = text[start:table.start()].strip()
        if before:
            parts.extend(split_recursive(before, chunk_size=budget, encoding_name=encoding))
        parts.extend(_split_table(table.group().splitlines(), budget, encoding))
        start = table.end()

    remaining = text[start:].strip()
    if remaining:
        parts.extend(split_recursive(remaining, chunk_size=budget, encoding_name=encoding))
    return parts


def chunk_troubleshooting_group(
    group: Document,
    *,
    chunk_size: int = 512,
    encoding_name: str = "cl100k_base",
) -> list[Document]:
    text = group.page_content
    heading = text.partition("\n")[0]
    codes = extract_heading_codes(heading)

    if not codes:
        raise ValueError("Expected a troubleshooting heading with a code")

    parts = _split_content(text, chunk_size, encoding_name)

    chunks = []

    for part in parts:
        metadata = group.metadata.copy()
        metadata["error_codes"] = codes.copy()

        chunks.append(
            Document(
                page_content=part,
                metadata=metadata,
            )
        )

    return chunks


def chunk_article(
    markdown: str,
    *,
    chunk_size: int = 512,
    encoding_name: str = "cl100k_base",
) -> list[Document]:
    """Return ordered chunks. The budget applies to page_content, excluding metadata."""
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    if not markdown.strip():
        return []

    if count_tokens(markdown, encoding_name=encoding_name) <= chunk_size:
        codes = []
        for line in markdown.splitlines():
            codes.extend(extract_heading_codes(line))
        metadata = {"error_codes": codes} if codes else {}
        return [Document(page_content=markdown, metadata=metadata)]

    chunks = []
    question = None
    for group in group_article(markdown):
        text = group.page_content
        section = group.metadata.get("H2", "").strip().casefold()
        if section == "question":
            question = text.strip()
        elif section != "answer":
            question = None
        if section == "answer" and question:
            group.metadata["question"] = question

        if extract_heading_codes(text.partition("\n")[0]):
            pieces = chunk_troubleshooting_group(
                group, chunk_size=chunk_size, encoding_name=encoding_name
            )
            chunks.extend(pieces)
        else:
            for part in _split_content(text, chunk_size, encoding_name):
                chunks.append(Document(page_content=part, metadata=group.metadata.copy()))

    if not chunks:
        raise ValueError("No content groups produced for nonempty Markdown")
    for chunk in chunks:
        if count_tokens(chunk.page_content, encoding_name=encoding_name) > chunk_size:
            raise ValueError("Final chunk exceeds the token budget")
    return chunks


def enrich_chunks(
    document: ParsedDocument,
    chunks: list[Document],
    *,
    encoding_name: str = "cl100k_base",
) -> list[Document]:
    """Attach provenance to the ordered chunks of one article, without changing inputs."""
    enriched = []
    for index, chunk in enumerate(chunks):
        # Preserve section, codes and Q&A metadata without sharing mutable lists.
        result = chunk.model_copy(deep=True)
        result.metadata.update(
            document_id=document.document_id,
            raw_version=document.raw_version,
            parser_version=document.parser_version,
            article_number=document.article_number,
            title=document.title,
            language=document.language,
            category_path=document.category_path.copy(),
            source_url=document.source_url,
            chunk_index=index,
            token_count=count_tokens(chunk.page_content, encoding_name=encoding_name),
            chunker_version=CHUNKER_VERSION,
            content_hash=hashlib.sha256(
                chunk.page_content.encode("utf-8")
            ).hexdigest(),
        )
        enriched.append(result)
    return enriched

"""Read-only structural audit of the configured MVP. No re-chunking or HTTP."""
import re
import sys
from bisect import bisect_right
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from hashlib import sha256
from statistics import median

from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from rag.db.models import ChunkRecord, ParsedDocumentRecord
from rag.db.parsed import latest_parsed_documents
from rag.db.repository import AUDIT_INSTANCE
from rag.db.session import create_db_engine
from rag.ingestion.orchestrator import ALLOWLIST, KB_ID
from rag.models import ArticleAllowlist
from rag.processing.chunking import CHUNKER_VERSION, count_tokens
from rag.processing.parser import PARSER_VERSION
from rag.processing.save_chunks import CHUNK_SIZE, ENCODING

SMALL = 50
CODE = re.compile(r"\b[A-Za-z][A-Za-z0-9]*_\d{4}\b")
CODE_HEADING = re.compile(r"^###\s+(?:Warning|Error|Fatal Error|Info)\s*:")
DIVIDER = re.compile(r"\|(?:\s*:?-+:?\s*\|)+")
BANDS = [(1, 49), (50, 99), (100, 299), (300, 449), (450, CHUNK_SIZE)]


@dataclass
class Report:
    counts: Counter = field(default_factory=Counter)
    sizes: list[int] = field(default_factory=list)
    hashes: dict[str, list[str]] = field(default_factory=lambda: defaultdict(list))
    codes: set[str] = field(default_factory=set)
    errors: list[str] = field(default_factory=list)
    review: list[str] = field(default_factory=list)
    articles: list[str] = field(default_factory=list)


@dataclass
class Body:
    words: list[str] = field(default_factory=list)
    rows: list[tuple[str, str, str]] = field(default_factory=list)
    headers: list[tuple[str, str]] = field(default_factory=list)
    # Offsets exclude whitespace so a lost space cannot shift later associations.
    starts: list[int] = field(default_factory=list)
    contexts: list[dict] = field(default_factory=list)
    length: int = 0


def scan(text: str, *, strip_sections: bool) -> Body:
    """Read the project's Markdown independently from its splitting implementation."""
    body = Body()
    lines = [line.strip() for line in text.splitlines()]
    context = {}
    header = None
    question = []
    for i, line in enumerate(lines):
        if line == "##" and strip_sections:
            context = {k: v for k, v in context.items() if k == "H1"}
            question = []
        if not line or re.fullmatch(r"#{1,6}", line):
            header = None
            continue
        section = re.fullmatch(r"(#{1,2})\s+(.+)", line)
        if section and strip_sections:
            if section[1] == "#":
                context = {"H1": section[2]}
                question = []
            else:
                context.pop("error_codes", None)
                context.pop("question", None)
                if section[2].casefold() == "answer" and question:
                    context["question"] = " ".join(question)
                question = []
                context["H2"] = section[2]
            continue
        if context.get("H2", "").casefold() == "question":
            question.extend(line.split())
        if CODE_HEADING.match(line) and CODE.findall(line):
            context["error_codes"] = CODE.findall(line)
        if line.startswith("|") and line.endswith("|"):
            if i + 1 < len(lines) and DIVIDER.fullmatch(lines[i + 1]):
                header = (line, lines[i + 1])
                body.headers.append(header)
                continue
            if header and DIVIDER.fullmatch(line):
                continue
            body.rows.append((*(header or ("", "")), line))
        else:
            header = None
        body.starts.append(body.length)
        body.contexts.append(context.copy())
        body.words.extend(line.split())
        body.length += len("".join(line.split()))
    return body


def audit_article(report: Report, number: str, parent: ParsedDocumentRecord,
                  chunks: list[ChunkRecord]) -> None:
    if not chunks:
        report.errors.append(f"{number} missing chunk batch")
        return
    md = parent.markdown_content
    source = scan(md, strip_sections=True)
    split = len(chunks) > 1
    expected = dict(parent.document_metadata)
    if (expected.get("article_number"), expected.get("source_instance"), expected.get("kb_id")) != (
        number, AUDIT_INSTANCE, KB_ID
    ):
        report.errors.append(f"{number} source identity")
    expected.update(document_id=parent.document_id, raw_version=parent.raw_version,
                    parser_version=parent.parser_version)
    keys = ("article_number", "document_id", "raw_version", "parser_version",
            "title", "language", "source_url", "category_path")
    actual_rows, actual_headers, words, parts = [], [], [], []
    labels = set()
    sizes = []
    codes = set()
    code_starts = {}
    for i, row in enumerate(chunks):
        loc = f"{number}[{row.chunk_index}]"
        meta = row.chunk_metadata
        size = count_tokens(row.content, encoding_name=ENCODING)
        sizes.append(size)
        digest = sha256(row.content.encode()).hexdigest()
        report.hashes[digest].append(loc)
        if row.chunk_index != i or row.parsed_document_id != parent.id:
            report.errors.append(f"{loc} position or parent")
        if not row.content.strip() or not 0 < size <= CHUNK_SIZE or size != row.token_count:
            report.errors.append(f"{loc} token count or budget")
        if digest != row.content_hash:
            report.errors.append(f"{loc} hash")
        for key in keys:
            if key not in meta or key not in expected or meta[key] != expected[key]:
                report.errors.append(f"{loc} metadata {key}")
        if size < SMALL:
            report.review.append(f"{loc} small ({size} tokens)")
        for key in ("H1", "H2"):
            if meta.get(key):
                labels.add((key, str(meta[key])))
        tags = meta.get("error_codes", [])
        if not isinstance(tags, list) or not all(isinstance(c, str) for c in tags):
            report.errors.append(f"{loc} malformed codes")
            tags = []
        codes.update(tags)
        if tags:
            report.counts["tagged_chunks"] += 1
        # A visible solution in a later piece needs review for single-chunk retrieval.
        for line in row.content.splitlines():
            if CODE_HEADING.match(line.strip()):
                for code in CODE.findall(line):
                    code_starts[code] = row.chunk_index
            if re.fullmatch(r"###\s+(Solution|Resolution)\s*:?", line.strip(), re.I):
                for code in tags:
                    start_index = code_starts.get(code)
                    if start_index is not None and start_index != row.chunk_index:
                        report.counts["separate_solution_markers"] += 1
                        report.review.append(f"{number} {code} heading [{start_index}] "
                                             f"solution [{row.chunk_index}]")
        part = scan(row.content, strip_sections=not split)
        actual_rows.extend(part.rows)
        actual_headers.extend(part.headers)
        words.extend(part.words)
        parts.append(part)

    report.sizes.extend(sizes)
    report.articles.append(f"{number}  {len(chunks):3} chunks  {min(sizes):3}–{max(sizes):3} tokens")
    report.counts.update(tables=len(source.headers), table_parts=len(actual_headers),
                         source_rows=len(source.rows), saved_rows=len(actual_rows))
    if source.rows != actual_rows:
        report.errors.append(f"{number} table row order, values or associated header")
    if set(source.headers) != set(actual_headers) or any(not h for h, _, _ in actual_rows):
        report.errors.append(f"{number} table header")
    source_codes = set()
    for line in md.splitlines():
        if CODE_HEADING.match(line.strip()):
            source_codes.update(CODE.findall(line))
    report.codes.update(source_codes)
    if source_codes != codes:
        report.errors.append(f"{number} code coverage {sorted(source_codes ^ codes)}")

    sections = re.split(r"^##[ \t]+([^\n]*)$", md, flags=re.M)
    for i in range(1, len(sections), 2):
        if sections[i].strip().casefold() == "question":
            report.counts["questions"] += 1
            if (not sections[i + 1].strip() or i + 3 >= len(sections)
                    or sections[i + 2].strip().casefold() != "answer"
                    or not sections[i + 3].strip()):
                report.errors.append(f"{number} incomplete source Q&A")
        elif sections[i].strip().casefold() == "answer":
            if i < 3 or sections[i - 2].strip().casefold() != "question":
                report.errors.append(f"{number} answer without question")
    if not split:
        if chunks[0].content != md:
            report.errors.append(f"{number} whole document differs")
        return

    for level, title in re.findall(r"^(#{1,2})[ \t]+(.+)$", md, re.M):
        if title.strip() and (f"H{len(level)}", title.strip()) not in labels:
            report.review.append(f"{number} heading absent from metadata: {title.strip()}")
    if "".join(source.words) != "".join(words):
        report.errors.append(f"{number} normalized body differs; context alignment unavailable")
        return

    # Compare word boundaries separately from actual missing/reordered characters.
    def boundaries(tokens: list[str]) -> set[int]:
        offsets = set()
        pos = 0
        for token in tokens:
            pos += len(token)
            offsets.add(pos)
        return offsets

    original, saved = boundaries(source.words), boundaries(words)
    lost, added = original - saved, saved - original
    if lost or added:
        report.errors.append(f"{number} word boundaries lost={len(lost)} added={len(added)}")
        report.counts.update(lost_boundaries=len(lost), added_boundaries=len(added))

    start = 0
    for row, part in zip(chunks, parts, strict=True):
        end = start + part.length
        loc = f"{number}[{row.chunk_index}]"
        if row.chunk_metadata.get("H2") == "":
            report.review.append(f"{loc} empty H2 in source and metadata")
        if any(start < pos <= end for pos in lost | added):
            report.counts["spacing_chunks"] += 1
            report.review.append(f"{loc} check word spacing")
        # Each covered source line must agree with this chunk, including continuations.
        first = max(0, bisect_right(source.starts, start) - 1)
        last = bisect_right(source.starts, end - 1)
        wrong = set()
        for context in source.contexts[first:last]:
            for key in ("H1", "H2", "error_codes", "question"):
                value = row.chunk_metadata.get(key)
                if key in ("H1", "H2") and value == "":
                    value = None
                if key == "question" and isinstance(value, str):
                    value = " ".join(value.split())
                if value != context.get(key):
                    wrong.add(key)
        if wrong:
            report.errors.append(f"{loc} wrong context {sorted(wrong)}")
        start = end


def audit_active_chunks(
    engine: Engine, selection: ArticleAllowlist
) -> tuple[Report, list[ChunkRecord]]:
    """Return the exact rows audited in one read-only snapshot."""
    with Session(engine) as session:
        session.connection().exec_driver_sql("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        return audit_selection(session, selection)


def audit_selection(
    session: Session, selection: ArticleAllowlist
) -> tuple[Report, list[ChunkRecord]]:
    """Audit the current configuration within the caller's snapshot."""
    rows = []
    report = Report()
    numbers = selection.article_numbers
    parents = latest_parsed_documents(session, source=AUDIT_INSTANCE, kb_id=KB_ID,
                                      numbers=numbers, parser_version=PARSER_VERSION)
    query = select(ChunkRecord).where(
        ChunkRecord.parsed_document_id.in_([p.id for p in parents.values()]),
        ChunkRecord.chunker_version == CHUNKER_VERSION,
        ChunkRecord.chunk_size == CHUNK_SIZE,
        ChunkRecord.encoding_name == ENCODING,
    ).order_by(ChunkRecord.parsed_document_id, ChunkRecord.chunk_index)
    batches = defaultdict(list)
    for chunk in session.scalars(query):
        batches[chunk.parsed_document_id].append(chunk)
    for number in numbers:
        if number not in parents:
            report.errors.append(f"{number} missing latest parsed article")
            continue
        parent = parents[number]
        audit_article(report, number, parent, batches[parent.id])
        rows.extend(batches[parent.id])
    for locations in report.hashes.values():
        if len(locations) > 1:
            report.counts["duplicate_groups"] += 1
            report.review.append("Same text: " + ", ".join(locations))
    return report, rows


def evaluate(engine: Engine, selection: ArticleAllowlist) -> Report:
    return audit_active_chunks(engine, selection)[0]


def render(report: Report) -> str:
    lines = [f"Parser {PARSER_VERSION} | chunker {CHUNKER_VERSION} | {ENCODING} | budget {CHUNK_SIZE}",
             *report.articles, f"Articles {len(report.articles)} | chunks {len(report.sizes)}"]
    if report.sizes:
        lines.append(f"Median {median(report.sizes)} | unique heading codes {len(report.codes)}")
        for low, high in BANDS:
            lines.append(f"{low}-{high} tokens: {sum(low <= n <= high for n in report.sizes)}")
    for key, count in sorted(report.counts.items()):
        lines.append(f"{key}: {count}")
    for issue in report.errors:
        lines.append("FAIL " + issue)
    for note in report.review:
        lines.append("REVIEW " + note)
    status = "FAIL" if report.errors else "REVIEW" if report.review else "PASS"
    return "\n".join(lines + [f"Status: {status}"])


if __name__ == "__main__":
    try:
        engine = create_db_engine()
        try:
            result = evaluate(engine, ArticleAllowlist.model_validate_json(ALLOWLIST.read_bytes()))
        finally:
            engine.dispose()
        print(render(result))
        sys.exit(1 if result.errors else 0)
    except Exception as error:
        sys.exit(f"Audit incomplete ({type(error).__name__})")

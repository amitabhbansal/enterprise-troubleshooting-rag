"""Preview MVP chunks from saved Markdown. Pass --save to persist the batch."""
import argparse
import sys

from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from rag.db.chunks import save_chunks
from rag.db.parsed import latest_parsed_documents
from rag.db.repository import AUDIT_INSTANCE
from rag.db.session import create_db_engine
from rag.ingestion.orchestrator import ALLOWLIST, KB_ID
from rag.models import ArticleAllowlist
from rag.processing.chunking import chunk_article, enrich_chunks
from rag.processing.models import ParsedDocument
from rag.processing.parser import PARSER_VERSION

CHUNK_SIZE = 512
ENCODING = "cl100k_base"


def process_chunks(engine: Engine, selection: ArticleAllowlist, *, save: bool = False) -> int:
    numbers = selection.article_numbers
    with Session(engine) as session:
        records = latest_parsed_documents(
            session, source=AUDIT_INSTANCE, kb_id=KB_ID, numbers=numbers,
            parser_version=PARSER_VERSION,
        )
    missing = sorted(set(numbers) - records.keys())
    if missing:
        raise ValueError(f"Missing current parsed articles: {', '.join(missing)}")

    # Prepare the small MVP batch before opening the write transaction.
    batches = {}
    total = 0
    for number in numbers:
        record = records[number]
        document = ParsedDocument(
            document_id=record.document_id, raw_version=record.raw_version,
            parser_version=record.parser_version, markdown_content=record.markdown_content,
            warnings=record.warnings, **record.document_metadata,
        )
        if (document.article_number, document.source_instance, document.kb_id) != (
            number, AUDIT_INSTANCE, KB_ID
        ):
            raise ValueError(f"Parsed article identity mismatch for {number}")
        chunks = chunk_article(document.markdown_content, chunk_size=CHUNK_SIZE, encoding_name=ENCODING)
        if not chunks:
            raise ValueError(f"No chunks generated for {number}")
        batches[record.id] = enrich_chunks(document, chunks, encoding_name=ENCODING)
        total += len(chunks)
        print(f"{number} | parsed ID {record.id} | chunks {len(chunks)}")

    print(f"Articles {len(numbers)} | chunks {total}")
    if not save:
        print("Preview only")
        return 0

    inserted = 0
    with Session(engine) as session, session.begin():
        # Use a stable lock order for overlapping runs.
        for parsed_id in sorted(batches):
            inserted += save_chunks(
                session, parsed_id, batches[parsed_id],
                chunk_size=CHUNK_SIZE, encoding_name=ENCODING,
            )
    print(f"Inserted {inserted} | unchanged {total - inserted}")
    return inserted


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", action="store_true", help="Commit all selected chunks together")
    args = parser.parse_args()
    selection = ArticleAllowlist.model_validate_json(ALLOWLIST.read_bytes())
    engine = create_db_engine()
    try:
        process_chunks(engine, selection, save=args.save)
    finally:
        engine.dispose()


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"Chunk processing failed ({type(error).__name__})", file=sys.stderr)
        sys.exit(1)

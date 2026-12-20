"""Manually process only the configured MVP from PostgreSQL."""
import sys

from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from rag.db.parsed import latest_snapshots, save_parsed_document
from rag.db.repository import AUDIT_INSTANCE
from rag.db.session import create_db_engine
from rag.ingestion.orchestrator import ALLOWLIST, KB_ID
from rag.models import ArticleAllowlist
from rag.processing.parser import build_parsed_document


def process_articles(engine: Engine, selection: ArticleAllowlist) -> int:
    numbers = selection.article_numbers
    with Session(engine) as session:
        snapshots = latest_snapshots(
            session, source=AUDIT_INSTANCE, kb_id=KB_ID, numbers=numbers
        )

    inserted = unchanged = missing = failed = warnings = 0
    for number in numbers:
        snapshot = snapshots.get(number)
        if snapshot is None:
            print(f"{number} MISSING")
            missing += 1
            continue
        try:
            document = build_parsed_document(**snapshot)
            with Session(engine) as session, session.begin():
                created = save_parsed_document(session, document)
        except Exception as error:
            # Exception messages can contain raw source or connection details.
            print(f"{number} FAILED ({type(error).__name__})", file=sys.stderr)
            failed += 1
            continue
        if created:
            inserted += 1
        else:
            unchanged += 1
        warnings += len(document.warnings)
        print(f"{number} {'INSERTED' if created else 'UNCHANGED'} "
              f"raw={document.raw_version} parser={document.parser_version} "
              f"warnings={len(document.warnings)}")

    print(f"Selected {len(numbers)} | inserted {inserted} | unchanged {unchanged} | "
          f"missing {missing} | failed {failed} | warnings {warnings}")
    return 1 if missing or failed else 0


def main() -> int:
    selection = ArticleAllowlist.model_validate_json(ALLOWLIST.read_bytes())
    engine = create_db_engine()
    try:
        return process_articles(engine, selection)
    finally:
        engine.dispose()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:
        print(f"Processing failed ({type(error).__name__})", file=sys.stderr)
        sys.exit(1)

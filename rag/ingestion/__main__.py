"""Run one manual ServiceNow synchronization."""
import sys

import httpx
from sqlalchemy.orm import Session

from rag.db.models import IngestionRun
from rag.db.session import create_db_engine
from rag.ingestion.orchestrator import run_ingestion
from rag.servicenow import ServiceNowConnector
from rag.settings import Settings


def main() -> int:
    settings = Settings()
    engine = create_db_engine()
    try:
        with httpx.Client(
            base_url=str(settings.base_url),
            timeout=settings.timeout_seconds,
            headers={"Accept": "application/json"},
        ) as client:
            run_id = run_ingestion(engine, ServiceNowConnector(client))
        with Session(engine) as session:
            run = session.get_one(IngestionRun, run_id)
            print(
                f"Run {run.id} {run.status} | discovered {run.discovered_count} | "
                f"selected {run.selected_count} | successful {run.successful_count} | "
                f"failed {run.failed_attempts}"
            )
            return 0 if run.status == "COMPLETED" else 1
    finally:
        engine.dispose()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:
        print(f"Ingestion failed ({type(error).__name__}). Check configuration and ingestion_runs.",
              file=sys.stderr)
        sys.exit(1)

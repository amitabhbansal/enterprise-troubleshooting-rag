"""Manual, incremental vector persistence for the configured MVP."""
import sys
from time import perf_counter

import httpx
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from rag.db.embeddings import compatible, encoder_config, save_embeddings
from rag.db.session import create_db_engine
from rag.ingestion.orchestrator import ALLOWLIST
from rag.models import ArticleAllowlist
from rag.processing.embed_chunks import embed_chunks
from rag.processing.embedding_input import EmbeddingInput, prepare_embedding_input
from rag.processing.evaluate_chunks import audit_selection


def current_inputs(session: Session, selection: ArticleAllowlist) -> list[EmbeddingInput]:
    report, rows = audit_selection(session, selection)
    if report.errors:
        raise ValueError("Active chunk audit failed. Run evaluate_chunks.")
    return [prepare_embedding_input(row, "context_enriched") for row in rows]


def persist(engine: Engine, selection: ArticleAllowlist, client: httpx.Client) -> int:
    start = perf_counter()
    config = encoder_config()
    with Session(engine) as session:
        session.connection().exec_driver_sql("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        inputs = current_inputs(session, selection)
        existing = compatible(session, inputs, config)
    missing = [item for item in inputs if item.chunk_id not in existing]
    print(f"Selected {len(inputs)} | compatible {len(existing)} | missing {len(missing)}", flush=True)
    inserted = 0
    if missing:
        # No open database transaction while Ollama is running.
        version = client.get("/api/version").raise_for_status().json()["version"]
        if version != config["runtime_version"]:
            raise ValueError("Review changed Ollama runtime before generation")
        vectors = embed_chunks(client, missing)
        with Session(engine) as session, session.begin():
            # Short MVP commit window. Fail fast if ingestion is currently writing.
            session.connection().exec_driver_sql(
                "LOCK TABLE documents, raw_documents, parsed_documents, chunks IN SHARE MODE NOWAIT"
            )
            if current_inputs(session, selection) != inputs:
                raise ValueError("Active inputs changed during inference. Rerun.")
            inserted = save_embeddings(session, missing, config, vectors)
            if len(compatible(session, inputs, config)) != len(inputs):
                raise ValueError("Incomplete active coverage")
    print(f"Generated {len(missing)} | inserted {inserted} | unchanged {len(inputs)-inserted} | "
          f"rejected 0 | failed 0 | {perf_counter()-start:.3f}s")
    return inserted


def main() -> None:
    selection = ArticleAllowlist.model_validate_json(ALLOWLIST.read_bytes())
    engine = create_db_engine()
    try:
        with httpx.Client(base_url="http://127.0.0.1:11434", trust_env=False, timeout=120) as client:
            persist(engine, selection, client)
    finally:
        engine.dispose()


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        detail = str(exc) if type(exc) in (ValueError, RuntimeError) else type(exc).__name__
        sys.exit(f"Persistence failed: {detail}")

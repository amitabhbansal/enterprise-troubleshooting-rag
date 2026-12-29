"""Generate enriched MVP embeddings in memory using local Ollama."""
import math
import sys
from itertools import batched
from time import perf_counter

import httpx

from rag.db.session import create_db_engine
from rag.ingestion.orchestrator import ALLOWLIST
from rag.models import ArticleAllowlist
from rag.processing.embedding_input import EmbeddingInput, prepare_embedding_input
from rag.processing.evaluate_chunks import audit_active_chunks

MODEL = "embeddinggemma:latest"
DIGEST = "85462619ee721b466c5927d109d4cb765861907d5417b9109caebc4e614679f1"
DIMENSION = 768
BATCH_SIZE = 8


def load_inputs() -> list[EmbeddingInput]:
    selection = ArticleAllowlist.model_validate_json(ALLOWLIST.read_bytes())
    engine = create_db_engine()
    try:
        report, rows = audit_active_chunks(engine, selection)
    finally:
        engine.dispose()
    if report.errors:
        raise ValueError(f"Audit failed with {len(report.errors)} errors. Run evaluate_chunks.")
    print(f"Articles {len(selection.article_numbers)} | selected {len(rows)}")
    return [prepare_embedding_input(row, "context_enriched") for row in rows]


def validate_vectors(payload: object, expected: int) -> list[list[float]]:
    if not isinstance(payload, dict) or payload.get("model") != MODEL:
        raise ValueError("Unexpected model response")
    vectors = payload.get("embeddings")
    if not isinstance(vectors, list) or len(vectors) != expected:
        raise ValueError("Output count mismatch")
    for vector in vectors:
        if not isinstance(vector, list) or len(vector) != DIMENSION:
            raise ValueError("Invalid vector dimensions")
        if not all(type(x) in (int, float) and math.isfinite(x) for x in vector):
            raise ValueError("Invalid vector value")
        if abs(math.hypot(*vector) - 1) > 0.001:
            raise ValueError("Expected a unit vector")
    return vectors


def check_model(client: httpx.Client) -> None:
    models = client.get("/api/tags").raise_for_status().json()["models"]
    if not any(m["name"] == MODEL and m["digest"] == DIGEST for m in models):
        raise ValueError("Expected local model digest unavailable")


def embed_chunks(client: httpx.Client, inputs: list[EmbeddingInput],
                 batch_size: int = BATCH_SIZE) -> dict[int, list[float]]:
    """Use Ollama's positional order. Never return a partial run."""
    ids = {item.chunk_id for item in inputs}
    if not inputs or None in ids or len(ids) != len(inputs) or batch_size < 1:
        raise ValueError("Check batch size and unique chunk IDs")
    check_model(client)
    results = {}
    start = perf_counter()
    for number, batch in enumerate(batched(inputs, batch_size), 1):
        before = perf_counter()
        try:
            response = client.post("/api/embed", json={
                "model": MODEL, "input": [item.text for item in batch],
                "truncate": False, "keep_alive": "5m",
            })
            payload = response.raise_for_status().json()
            vectors = validate_vectors(payload, len(batch))
        except (httpx.HTTPError, ValueError, OverflowError) as exc:
            pending = len(inputs) - len(results) - len(batch)
            reason = str(exc) if type(exc) is ValueError else type(exc).__name__
            raise RuntimeError(
                f"Batch {number}: {reason} | validated {len(results)} | "
                f"failed {len(batch)} | pending {pending}"
            ) from exc
        for item, vector in zip(batch, vectors, strict=True):
            results[item.chunk_id] = vector
        if number == 1:
            warm_start = perf_counter()
            load_ns = payload.get("load_duration")
            load = f"{load_ns / 1e9:.3f}s" if isinstance(load_ns, int) else "unreported"
            print(f"First batch {warm_start - before:.3f}s | Ollama load {load}")
    elapsed = perf_counter() - start
    warm = perf_counter() - warm_start
    check_model(client)
    if results.keys() != ids:
        raise RuntimeError("Incomplete chunk mapping")
    print(f"Batch size {batch_size} | batches {number} | valid {len(results)} | rejected 0 | failed 0")
    print(f"Embedding wall time {elapsed:.3f}s | {len(results)/elapsed:.2f} chunks/s")
    if len(inputs) > batch_size:
        print(f"Remaining warm batches {warm:.3f}s | {(len(inputs)-batch_size)/warm:.2f} chunks/s")
    print(f"Dimensions {DIMENSION} | float32 equivalent {len(results)*DIMENSION*4} bytes")
    return results


def main() -> None:
    inputs = load_inputs()
    with httpx.Client(base_url="http://127.0.0.1:11434", trust_env=False, timeout=120) as client:
        embed_chunks(client, inputs)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        # Avoid printing connection details, article content or HTTP payloads.
        detail = str(exc) if type(exc) in (ValueError, RuntimeError) else type(exc).__name__
        sys.exit(f"Embedding run failed: {detail}")

"""Immutable pgvector rows. Caller owns transactions and source selection."""
import json
from hashlib import sha256
from math import isclose

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from rag.db.models import ChunkEmbedding
from rag.processing.embed_chunks import DIGEST, DIMENSION, MODEL, validate_vectors
from rag.processing.embedding_input import INPUT_VERSION, EmbeddingInput


def encoder_config() -> dict:
    # Conservative compatibility boundary. The artifact includes its tokenizer.
    return dict(model=MODEL, digest=DIGEST, runtime="ollama", runtime_version="0.40.3",
                precision="BF16", dimensions=DIMENSION, pooling="model-default",
                normalization="unit", options={}, truncate=False,
                input_strategy="context_enriched", input_version=INPUT_VERSION)


def fingerprint(config: dict) -> str:
    canonical = json.dumps(config, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return sha256(canonical.encode()).hexdigest()


def input_keys(inputs: list[EmbeddingInput], config: dict) -> dict[int, str]:
    keys = {}
    for item in inputs:
        if item.chunk_id is None or item.chunk_id in keys:
            raise ValueError("Missing or duplicate chunk ID")
        if (item.strategy != config["input_strategy"] or item.input_version != config["input_version"]
                or sha256(item.text.encode()).hexdigest() != item.embedding_input_hash):
            raise ValueError("Embedding input contract mismatch")
        keys[item.chunk_id] = item.embedding_input_hash
    if not keys:
        raise ValueError("No eligible chunks")
    return keys


def compatible(session: Session, inputs: list[EmbeddingInput], config: dict) -> dict[int, list[float]]:
    keys = input_keys(inputs, config)
    query = select(ChunkEmbedding).where(
        ChunkEmbedding.chunk_id.in_(keys.keys()),
        ChunkEmbedding.config_hash == fingerprint(config),
    )
    found = {}
    for row in session.scalars(query):
        if row.input_hash != keys[row.chunk_id]:
            continue
        if row.config != config:
            raise ValueError("Persisted encoder metadata mismatch")
        found[row.chunk_id] = row.embedding
    validate_vectors({"model": MODEL, "embeddings": list(found.values())}, len(found))
    return found


def save_embeddings(session: Session, inputs: list[EmbeddingInput], config: dict,
                    generated: dict[int, list[float]]) -> int:
    """Insert missing identities and verify both new rows and concurrent winners."""
    keys = input_keys(inputs, config)
    if generated.keys() != keys.keys():
        raise ValueError("Incomplete embedding mapping")
    validate_vectors({"model": MODEL, "embeddings": list(generated.values())}, len(keys))
    digest = fingerprint(config)
    rows = []
    for chunk_id, input_hash in keys.items():
        rows.append(dict(chunk_id=chunk_id, input_hash=input_hash, config_hash=digest,
                         config=config, embedding=generated[chunk_id]))
    statement = insert(ChunkEmbedding).values(rows).on_conflict_do_nothing(
        index_elements=["chunk_id", "config_hash", "input_hash"]
    ).returning(ChunkEmbedding.chunk_id)
    inserted = session.scalars(statement).all()
    stored = compatible(session, inputs, config)
    if stored.keys() != keys.keys():
        raise ValueError("Missing persisted vector")
    for chunk_id, vector in generated.items():
        # PostgreSQL vector components are float32.
        for actual, expected in zip(stored[chunk_id], vector, strict=True):
            if not isclose(actual, expected, rel_tol=1e-6, abs_tol=1e-7):
                raise ValueError(f"Conflicting vector for chunk {chunk_id}")
    return len(inserted)

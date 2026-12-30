"""Exact cosine ranking for the small, audited MVP snapshot."""
from dataclasses import dataclass

from sqlalchemy import func, select, tuple_
from sqlalchemy.orm import Session

from rag.db.embeddings import encoder_config, fingerprint, input_keys
from rag.db.models import ChunkEmbedding, ChunkRecord
from rag.db.session import vector_session
from rag.ingestion.orchestrator import ALLOWLIST
from rag.models import ArticleAllowlist
from rag.processing.embed_chunks import MODEL, validate_vectors
from rag.processing.save_embeddings import current_inputs


@dataclass(frozen=True)
class SearchHit:
    chunk_id: int
    article_number: str
    chunk_index: int
    error_codes: tuple[str, ...]
    distance: float
    excerpt: str

    @property
    def similarity(self) -> float:
        return 1.0 - self.distance


def similarity_search(query_vector: list[float], top_k: int = 5) -> list[SearchHit]:
    """Rank eligible chunks by exact cosine distance, smallest first."""
    if type(top_k) is not int or top_k < 1:
        raise ValueError("top_k must be a positive integer")
    validate_vectors({"model": MODEL, "embeddings": [query_vector]}, 1)
    distance = ChunkEmbedding.embedding.cosine_distance(query_vector)
    with vector_session() as session:
        eligible, expected = _active_scope(session)
        query = (
            select(ChunkRecord, distance, func.count().over().label("total"))
            .join(ChunkEmbedding)
            .where(*eligible)
            .order_by(distance, ChunkRecord.id)
            .limit(top_k)
        )
        rows = session.execute(query).all()
        if not rows or rows[0].total != expected:
            raise ValueError("Incomplete active embeddings. Check the persistence run.")
        return _to_hits(rows)


def _active_scope(session: Session):
    """Match current chunks, exact input text and the stored model contract."""
    selection = ArticleAllowlist.model_validate_json(ALLOWLIST.read_bytes())
    config = encoder_config()
    keys = input_keys(current_inputs(session, selection), config)
    filters = (
        ChunkEmbedding.config_hash == fingerprint(config),
        ChunkEmbedding.config == config,
        tuple_(ChunkEmbedding.chunk_id, ChunkEmbedding.input_hash).in_(list(keys.items())),
    )
    return filters, len(keys)


def _to_hits(rows) -> list[SearchHit]:
    hits = []
    for chunk, score, _ in rows:
        metadata = chunk.chunk_metadata
        hits.append(SearchHit(
            chunk_id=chunk.id,
            article_number=metadata["article_number"],
            chunk_index=chunk.chunk_index,
            error_codes=tuple(metadata.get("error_codes") or []),
            distance=score,
            excerpt=" ".join(chunk.content.split())[:90],
        ))
    return hits

"""Retrieve ranked chunks for one plain-text question."""
from rag.retrieval.query_embedding import embed_query
from rag.retrieval.vector_search import SearchHit, similarity_search


def retrieve(question: str, top_k: int = 5) -> list[SearchHit]:
    if type(top_k) is not int or top_k < 1:
        raise ValueError("top_k must be a positive integer")

    query_vector = embed_query(question)
    return similarity_search(query_vector, top_k)

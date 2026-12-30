import json
from contextlib import nullcontext
from unittest.mock import Mock

import httpx
import pytest

from rag.processing.embed_chunks import MODEL
from rag.retrieval.query_embedding import StrictOllamaEmbeddings, embed_query
from rag.retrieval.vector_search import SearchHit, similarity_search


def test_query_contract(monkeypatch):
    vector = [1.0] + [0.0] * 767
    calls = []

    def respond(request):
        assert request.url.path == "/api/embed"
        body = json.loads(request.content)
        assert body["model"] == MODEL and body["truncate"] is False
        calls.append(body["input"])
        return httpx.Response(200, json={"model": MODEL, "embeddings": [vector]})

    model = StrictOllamaEmbeddings(
        model=MODEL, sync_client_kwargs={"transport": httpx.MockTransport(respond)}
    )
    monkeypatch.setattr("rag.retrieval.query_embedding.local_model", lambda: model)
    assert embed_query("  What failed? ") == vector
    assert calls == [["task: search result | query: What failed?"]]


def test_invalid_inputs_before_io():
    with pytest.raises(ValueError, match="empty"):
        embed_query("   ")
    with pytest.raises(ValueError, match="top_k"):
        similarity_search([], 0)
    with pytest.raises(ValueError, match="dimensions"):
        similarity_search([0.0])


def test_incomplete_coverage_rejected(monkeypatch):
    import rag.retrieval.vector_search as search
    monkeypatch.setattr(search, "current_inputs", lambda *_: [])
    monkeypatch.setattr(search, "input_keys", lambda *_: {1: "a", 2: "b"})
    session = Mock()
    monkeypatch.setattr(search, "vector_session", lambda: nullcontext(session))
    session.execute.return_value.all.return_value = [Mock(total=1)]
    with pytest.raises(ValueError, match="Incomplete"):
        similarity_search([1.0] + [0.0] * 767)


def test_similarity_from_distance():
    assert SearchHit(1, "KB", 0, (), 0.469569, "").similarity == pytest.approx(0.530431)


def test_retrieve_passes_question_vector_and_limit(monkeypatch):
    from rag.retrieval import retriever

    vector = [1.0] + [0.0] * 767
    embed = Mock(return_value=vector)
    search = Mock(return_value=[SearchHit(243, "KB0098331", 28, (), 0.47, "Example")])
    monkeypatch.setattr(retriever, "embed_query", embed)
    monkeypatch.setattr(retriever, "similarity_search", search)

    with pytest.raises(ValueError, match="top_k"):
        retriever.retrieve("Example", 0)
    embed.assert_not_called()
    hits = retriever.retrieve("How do I resolve DgnV8_0215?", top_k=1)
    embed.assert_called_once_with("How do I resolve DgnV8_0215?")
    search.assert_called_once_with(vector, 1)
    assert hits[0].chunk_id == 243

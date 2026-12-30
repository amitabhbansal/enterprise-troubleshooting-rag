"""LangChain query embeddings for the locally stored EmbeddingGemma vectors."""
from functools import cache

import httpx
from langchain_ollama import OllamaEmbeddings

from rag.db.embeddings import encoder_config
from rag.processing.embed_chunks import MODEL, check_model, validate_vectors

LOCAL_URL = "http://127.0.0.1:11434"


def embed_query(question: str) -> list[float]:
    question = question.strip()
    if not question:
        raise ValueError("Question cannot be empty")

    model = local_model()
    return model.embed_query(f"task: search result | query: {question}")


class StrictOllamaEmbeddings(OllamaEmbeddings):
    """LangChain 1.2 delegates embed_query to this method but omits truncate."""

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        response = self._client.embed(self.model, texts, truncate=False, keep_alive="5m")
        return validate_vectors(response.model_dump(), len(texts))


@cache
def local_model() -> OllamaEmbeddings:
    with httpx.Client(base_url=LOCAL_URL, trust_env=False, timeout=90) as client:
        version = client.get("/api/version").raise_for_status().json()["version"]
        if version != encoder_config()["runtime_version"]:
            raise ValueError("Review changed Ollama runtime before retrieval")
        check_model(client)
    return StrictOllamaEmbeddings(
        model=MODEL, base_url=LOCAL_URL,
        client_kwargs={"trust_env": False, "timeout": 90, "follow_redirects": False},
    )

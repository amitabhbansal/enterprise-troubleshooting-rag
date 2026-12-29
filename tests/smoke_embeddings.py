"""Opt-in local check. Run with python -m tests.smoke_embeddings."""
import math

import httpx

from rag.processing.embed_chunks import MODEL, check_model, validate_vectors


def main() -> None:
    with httpx.Client(base_url="http://127.0.0.1:11434", trust_env=False, timeout=90) as client:
        check_model(client)
        print("Ollama", client.get("/api/version").raise_for_status().json()["version"])
        payload = {"model": MODEL, "input": ["title: Example | text: Check the file."],
                   "truncate": False}
        vectors = []
        for _ in range(2):
            response = client.post("/api/embed", json=payload).raise_for_status()
            vectors.append(validate_vectors(response.json(), 1)[0])
        a, b = vectors
        cosine = math.sumprod(a, b) / (math.hypot(*a) * math.hypot(*b))
        print(f"Repeat cosine {cosine:.9f}")
        if cosine < 0.99999:
            raise RuntimeError("Unexpected change in vector direction")
        payload["input"] = ["example " * 4096]
        response = client.post("/api/embed", json=payload)
        if response.status_code != 400 or "context" not in response.json()["error"].lower():
            raise RuntimeError(f"Unexpected oversized input result {response.status_code}")
        print("Oversized input rejected with HTTP 400")


if __name__ == "__main__":
    main()

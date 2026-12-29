import httpx
import pytest

from rag.processing.embed_chunks import DIGEST, MODEL, embed_chunks, validate_vectors
from rag.processing.embedding_input import EmbeddingInput


def item(i):
    return EmbeddingInput(i, "hash", "context_enriched", "1", str(i), "input-hash")


def unit(i):
    vector = [0.0] * 768
    vector[i] = 1.0
    return vector


def test_order_and_short_final_batch():
    batches = []

    def respond(request):
        import json
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": MODEL, "digest": DIGEST}]})
        assert request.url.path == "/api/embed"
        body = json.loads(request.content)
        assert body["truncate"] is False
        batches.append(body["input"])
        vectors = [unit(int(i)) for i in body["input"]]
        return httpx.Response(200, json={"model": MODEL, "embeddings": vectors})

    with httpx.Client(transport=httpx.MockTransport(respond), base_url="http://localhost") as client:
        result = embed_chunks(client, [item(4), item(1), item(7)], batch_size=2)
    assert batches == [["4", "1"], ["7"]]
    assert result == {4: unit(4), 1: unit(1), 7: unit(7)}


@pytest.mark.parametrize("inputs", [[], [item(1), item(1)], [item(None)]])
def test_invalid_identity_before_inference(inputs):
    with pytest.raises(ValueError):
        embed_chunks(None, inputs)


@pytest.mark.parametrize("bad", [
    [], [unit(0), unit(1)], [[1]], [[0] * 768],
    [[float("nan")] * 768], [[True] + [0] * 767], None,
])
def test_reject_invalid_output(bad):
    with pytest.raises(ValueError):
        validate_vectors({"model": MODEL, "embeddings": bad}, 1)


@pytest.mark.parametrize("failure", ["short", "oversized", "malformed", "timeout"])
def test_second_batch_aborts_without_partial_results(failure):
    import json
    calls = []

    def respond(request):
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": MODEL, "digest": DIGEST}]})
        body = json.loads(request.content)
        assert body["truncate"] is False
        calls.append(body["input"])
        if len(calls) == 1:
            return httpx.Response(200, json={"model": MODEL, "embeddings": [unit(0), unit(1)]})
        if failure == "timeout":
            raise httpx.ReadTimeout("synthetic timeout")
        if failure == "oversized":
            assert len(body["input"][0]) > 2048
            return httpx.Response(400, json={"error": "input exceeds context"})
        if failure == "malformed":
            return httpx.Response(200, content=b"{")
        return httpx.Response(200, json={"model": MODEL, "embeddings": [unit(2)]})

    inputs = [item(i) for i in range(5)]
    if failure == "oversized":
        from dataclasses import replace
        inputs[2] = replace(inputs[2], text="example " * 4096)
    with httpx.Client(transport=httpx.MockTransport(respond), base_url="http://localhost") as client:
        with pytest.raises(RuntimeError, match=r"Batch 2: .*validated 2 .*failed 2 .*pending 1"):
            embed_chunks(client, inputs, batch_size=2)
    assert len(calls) == 2


def test_changed_artifact_blocks_inference():
    def respond(request):
        assert request.url.path == "/api/tags"
        return httpx.Response(200, json={"models": [{"name": MODEL, "digest": "different"}]})

    with httpx.Client(transport=httpx.MockTransport(respond), base_url="http://localhost") as client:
        with pytest.raises(ValueError, match="digest"):
            embed_chunks(client, [item(1)])


def test_infinite_value():
    with pytest.raises(ValueError, match="value"):
        validate_vectors({"model": MODEL, "embeddings": [[float("inf")] * 768]}, 1)

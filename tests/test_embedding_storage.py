from dataclasses import replace
from hashlib import sha256

import pytest

from rag.db.embeddings import encoder_config, fingerprint, input_keys, save_embeddings
from rag.processing.embedding_input import EmbeddingInput


def test_config_contract():
    config = encoder_config()
    assert fingerprint(config) == fingerprint(dict(reversed(config.items())))
    assert "batch_size" not in config and "keep_alive" not in config
    for key in ("digest", "input_version", "input_strategy", "normalization", "dimensions"):
        assert fingerprint(config) != fingerprint({**config, key: "changed"})


def test_identity_and_mapping():
    config = encoder_config()
    item = EmbeddingInput(1, "hash", config["input_strategy"], config["input_version"],
                          "example", sha256(b"example").hexdigest())
    assert len(input_keys([item, replace(item, chunk_id=2)], config)) == 2
    for invalid in ([], [item, item], [replace(item, text="modified")],
                    [replace(item, input_version="changed")]):
        with pytest.raises(ValueError):
            input_keys(invalid, config)
    with pytest.raises(ValueError, match="mapping"):
        save_embeddings(None, [item], config, {})


def test_only_missing_chunks_reach_model_and_changed_snapshot_aborts(monkeypatch):
    from contextlib import nullcontext
    from unittest.mock import Mock
    from rag.processing import save_embeddings as runner

    config = encoder_config()
    one = EmbeddingInput(1, "hash", config["input_strategy"], config["input_version"],
                         "example", sha256(b"example").hexdigest())
    two = replace(one, chunk_id=2)
    client = Mock()
    client.get.return_value.raise_for_status.return_value.json.return_value = {
        "version": config["runtime_version"]}
    session = Mock()
    session.begin.return_value = nullcontext()
    monkeypatch.setattr(runner, "Session", lambda engine: nullcontext(session))
    monkeypatch.setattr(runner, "current_inputs", Mock(side_effect=[[one, two], [one]]))
    monkeypatch.setattr(runner, "compatible", Mock(return_value={1: [1]}))
    generate = Mock(return_value={2: [1]})
    save = Mock()
    monkeypatch.setattr(runner, "embed_chunks", generate)
    monkeypatch.setattr(runner, "save_embeddings", save)
    with pytest.raises(ValueError, match="changed"):
        runner.persist(None, None, client)
    generate.assert_called_once_with(client, [two])
    save.assert_not_called()


def test_unchanged_replay_skips_http_and_writes(monkeypatch):
    from contextlib import nullcontext
    from unittest.mock import Mock
    from rag.processing import save_embeddings as runner

    config = encoder_config()
    item = EmbeddingInput(1, "hash", config["input_strategy"], config["input_version"],
                          "example", sha256(b"example").hexdigest())
    monkeypatch.setattr(runner, "Session", lambda engine: nullcontext(Mock()))
    monkeypatch.setattr(runner, "current_inputs", lambda *_: [item])
    monkeypatch.setattr(runner, "compatible", lambda *_: {1: [1.0] + [0.0] * 767})
    generate, save, client = Mock(), Mock(), Mock()
    monkeypatch.setattr(runner, "embed_chunks", generate)
    monkeypatch.setattr(runner, "save_embeddings", save)
    assert runner.persist(None, None, client) == 0
    assert not client.mock_calls
    generate.assert_not_called()
    save.assert_not_called()

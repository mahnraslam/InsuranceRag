from __future__ import annotations

import logging
import math
from collections.abc import Sequence

import pytest
from fastapi.testclient import TestClient

from services.embedding.config import (
    DEFAULT_DIMENSIONS,
    DEFAULT_MODEL_NAME,
    DEFAULT_QUERY_PREFIX,
    EmbeddingSettings,
    from_env,
)
from services.embedding.main import create_app
from services.embedding.model import l2_normalize, prepare_texts
from services.embedding.schemas import InputType


class FakeEmbedder:
    def __init__(
        self,
        dimensions: int = DEFAULT_DIMENSIONS,
        fail_warmup: bool = False,
        fail_embed: bool = False,
    ) -> None:
        self.model_name = DEFAULT_MODEL_NAME
        self.dimensions = dimensions
        self.fail_warmup = fail_warmup
        self.fail_embed = fail_embed
        self.calls: list[tuple[list[str], InputType]] = []

    def warmup(self) -> None:
        if self.fail_warmup:
            raise RuntimeError("simulated warmup failure")

    def embed(self, texts: Sequence[str], input_type: InputType) -> list[list[float]]:
        if self.fail_embed:
            raise RuntimeError("simulated inference failure")
        self.calls.append((list(texts), input_type))
        prepared = prepare_texts(texts, input_type=input_type, query_prefix=DEFAULT_QUERY_PREFIX)
        vectors: list[list[float]] = []
        for item in prepared:
            seed = float(sum(ord(ch) for ch in item))
            raw = [(seed + idx + 1.0) for idx in range(self.dimensions)]
            vectors.append(l2_normalize(raw, self.dimensions))
        return vectors


def test_config_defaults_for_online_and_batch_modes(monkeypatch):
    monkeypatch.delenv("EMBEDDING_MODE", raising=False)
    monkeypatch.delenv("SERVICE_NAME", raising=False)
    monkeypatch.delenv("EMBEDDING_MAX_BATCH_SIZE", raising=False)
    online = from_env()
    assert online.deployment_mode == "online"
    assert online.service_name == "embedding"
    assert online.max_batch_size == 16
    assert online.dimensions == 384
    assert online.log_query_text is False

    monkeypatch.setenv("EMBEDDING_MODE", "batch")
    batch = from_env()
    assert batch.deployment_mode == "batch"
    assert batch.service_name == "embedding-batch"
    assert batch.max_batch_size == 64


def test_config_rejects_invalid_mode(monkeypatch):
    monkeypatch.setenv("EMBEDDING_MODE", "invalid")
    with pytest.raises(ValueError, match="EMBEDDING_MODE"):
        from_env()


def test_prepare_texts_applies_prefix_only_to_queries():
    texts = ["Is flood covered?"]
    assert prepare_texts(texts, "query", DEFAULT_QUERY_PREFIX) == [
        f"{DEFAULT_QUERY_PREFIX}Is flood covered?"
    ]
    assert prepare_texts(texts, "document", DEFAULT_QUERY_PREFIX) == texts


def test_l2_normalize_returns_unit_vector_and_validates_inputs():
    vec = l2_normalize([3.0, 4.0], expected_dims=2)
    assert math.isclose(math.sqrt(sum(x * x for x in vec)), 1.0, rel_tol=1e-6)

    with pytest.raises(ValueError, match="dimensions"):
        l2_normalize([1.0], expected_dims=2)

    with pytest.raises(ValueError, match="Zero-norm"):
        l2_normalize([0.0, 0.0], expected_dims=2)


def test_health_returns_503_when_startup_fails():
    app = create_app(
        settings=EmbeddingSettings(),
        embedder=FakeEmbedder(fail_warmup=True),
    )
    with TestClient(app) as client:
        resp = client.get("/health")
        assert resp.status_code == 503
        assert resp.json()["status"] == "not_ready"

        embed_resp = client.post("/embed", json={"texts": ["hello"], "input_type": "query"})
        assert embed_resp.status_code == 503
        assert embed_resp.json()["code"] == "model_not_ready"


def test_embed_query_and_document_batch_and_request_id():
    fake = FakeEmbedder()
    app = create_app(
        settings=EmbeddingSettings(max_batch_size=4, max_text_chars=100),
        embedder=fake,
    )
    with TestClient(app) as client:
        health = client.get("/health")
        assert health.status_code == 200
        assert health.json() == {"status": "ok", "service": "embedding"}

        q_resp = client.post(
            "/embed",
            headers={"X-Request-ID": "req-123"},
            json={"texts": ["What is covered?"], "input_type": "query"},
        )
        assert q_resp.status_code == 200
        assert q_resp.headers["X-Request-ID"] == "req-123"
        q_data = q_resp.json()
        assert q_data["dimensions"] == 384
        assert q_data["normalized"] is True
        assert q_data["input_type"] == "query"
        assert q_data["request_id"] == "req-123"
        assert len(q_data["embeddings"]) == 1
        assert len(q_data["embeddings"][0]) == 384
        norm = math.sqrt(sum(x * x for x in q_data["embeddings"][0]))
        assert math.isclose(norm, 1.0, rel_tol=1e-6)

        d_resp = client.post(
            "/embed",
            json={"texts": ["What is covered?", "Exclusions section"], "input_type": "document"},
        )
        assert d_resp.status_code == 200
        d_data = d_resp.json()
        assert d_data["request_id"]
        assert d_resp.headers["X-Request-ID"] == d_data["request_id"]
        assert len(d_data["embeddings"]) == 2
        assert d_data["embeddings"][0] != q_data["embeddings"][0]


def test_embed_validation_errors():
    app = create_app(
        settings=EmbeddingSettings(max_batch_size=2, max_text_chars=10),
        embedder=FakeEmbedder(),
    )
    with TestClient(app) as client:
        assert client.post("/embed", json={"texts": [], "input_type": "query"}).status_code == 422
        assert (
            client.post("/embed", json={"texts": ["   "], "input_type": "document"}).status_code
            == 422
        )
        assert (
            client.post(
                "/embed", json={"texts": ["a", "b", "c"], "input_type": "query"}
            ).status_code
            == 422
        )
        assert (
            client.post(
                "/embed", json={"texts": ["01234567890"], "input_type": "document"}
            ).status_code
            == 422
        )
        assert (
            client.post("/embed", json={"texts": ["ok"], "input_type": "invalid"}).status_code
            == 422
        )


def test_embed_handles_inference_error_and_omits_raw_text_in_logs(caplog):
    app = create_app(
        settings=EmbeddingSettings(log_query_text=False),
        embedder=FakeEmbedder(),
    )
    secret_query = "CONFIDENTIAL_POLICY_TEXT_XYZ"
    with caplog.at_level(logging.INFO):
        with TestClient(app) as client:
            resp = client.post("/embed", json={"texts": [secret_query], "input_type": "query"})
            assert resp.status_code == 200
    assert secret_query not in caplog.text

    failing_app = create_app(
        settings=EmbeddingSettings(log_query_text=False),
        embedder=FakeEmbedder(fail_embed=True),
    )
    with TestClient(failing_app) as client:
        resp = client.post(
            "/embed",
            headers={"X-Request-ID": "req-err"},
            json={"texts": ["hello"], "input_type": "query"},
        )
        assert resp.status_code == 500
        assert resp.json()["code"] == "embedding_failed"
        assert resp.json()["request_id"] == "req-err"

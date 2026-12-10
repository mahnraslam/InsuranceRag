from __future__ import annotations

from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from libs.ragcommon.config import Settings
from services.retrieval.embedding_client import EmbeddingUnavailableError
from services.retrieval.main import RetrievalDependencies, create_app
from services.retrieval.qdrant_search import search_live_chunks


class FakeEmbeddingClient:
    def __init__(self, fail: bool = False) -> None:
        self.fail = fail
        self.calls: list[tuple[str, str]] = []

    def embed_query(self, query: str, *, request_id: str = "") -> list[float]:
        self.calls.append((query, request_id))
        if self.fail:
            raise EmbeddingUnavailableError("embedding down")
        return [0.1] * 384


class FakeQdrantClient:
    def __init__(self, points=None, exc: Exception | None = None) -> None:
        self.points = points or []
        self.exc = exc
        self.last_query_kwargs = None

    def query_points(self, **kwargs):
        self.last_query_kwargs = kwargs
        if self.exc is not None:
            raise self.exc
        return SimpleNamespace(points=self.points)


@pytest.mark.req("R08.a")
def test_search_live_chunks_filters_active_and_preserves_actual_payload():
    qdrant = FakeQdrantClient(
        points=[
            SimpleNamespace(
                score=0.88,
                payload={
                    "doc_id": "motor-insurance-policy-wording",
                    "doc_key": "motor-insurance-policy-wording",
                    "doc_version": 1,
                    "page": 5,
                    "page_end": 5,
                    "section": "Coverage",
                    "chunk_index": 2,
                    "doc_type": "motor",
                    "text": "Motor > Coverage\nFlood damage is covered.",
                    "active": True,
                },
            )
        ]
    )
    chunks = search_live_chunks(qdrant, [0.1] * 384, top_k=3)

    assert len(chunks) == 1
    assert chunks[0]["doc_id"] == "motor-insurance-policy-wording"
    assert chunks[0]["page"] == 5
    assert chunks[0]["section"] == "Coverage"
    assert chunks[0]["filename"] is None
    assert qdrant.last_query_kwargs["using"] == "dense"
    must = qdrant.last_query_kwargs["query_filter"].must
    assert must[0].key == "active"
    assert must[0].match.value is True


def test_retrieve_endpoint_returns_chunks_and_handles_failures():
    qdrant = FakeQdrantClient(
        points=[
            SimpleNamespace(
                score=0.81,
                payload={
                    "doc_id": "home-insurance-policy-wording",
                    "page": 2,
                    "section": "Perils",
                    "text": "Home > Perils\nStorm damage covered.",
                },
            )
        ]
    )
    app = create_app(
        settings=Settings(top_k=4),
        deps=RetrievalDependencies(embedding_client=FakeEmbeddingClient(), qdrant_client=qdrant),
    )
    with TestClient(app) as client:
        resp = client.post(
            "/v1/retrieve",
            headers={"X-Request-ID": "req-ret-1"},
            json={"query": "Is storm damage covered?"},
        )
    assert resp.status_code == 200
    body = resp.json()
    assert body["top_k"] == 4
    assert body["top_score"] == 0.81
    assert body["request_id"] == "req-ret-1"
    assert [t["stage"] for t in body["timings_ms"]] == ["embed", "search"]

    failing_embed = create_app(
        deps=RetrievalDependencies(
            embedding_client=FakeEmbeddingClient(fail=True),
            qdrant_client=qdrant,
        )
    )
    with TestClient(failing_embed) as client:
        resp = client.post("/v1/retrieve", json={"query": "test"})
    assert resp.status_code == 503
    assert resp.json()["code"] == "embedding_unavailable"

    failing_qdrant = create_app(
        deps=RetrievalDependencies(
            embedding_client=FakeEmbeddingClient(),
            qdrant_client=FakeQdrantClient(exc=RuntimeError("qdrant down")),
        )
    )
    with TestClient(failing_qdrant) as client:
        resp = client.post("/v1/retrieve", json={"query": "test"})
    assert resp.status_code == 503
    assert resp.json()["code"] == "qdrant_unavailable"

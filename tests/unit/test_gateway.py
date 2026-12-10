from __future__ import annotations

import logging
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from libs.ragcommon.config import Settings
from services.gateway.main import (
    DownstreamServiceError,
    GatewayDependencies,
    HttpBackendClients,
    create_app,
)


class FakeBackend:
    def __init__(
        self,
        *,
        chunks=None,
        top_score: float = 0.85,
        generation=None,
        retrieve_error: DownstreamServiceError | None = None,
        generate_error: DownstreamServiceError | None = None,
    ) -> None:
        self.chunks = chunks if chunks is not None else []
        self.top_score = top_score
        self.generation = generation or {
            "answerable": True,
            "abstained": False,
            "abstention_reason": "none",
            "answer": "Flood damage is covered.",
            "citations": [
                {
                    "doc_id": "motor-insurance-policy-wording",
                    "document_id": "motor-insurance-policy-wording",
                    "page": 5,
                    "section": "Coverage",
                    "snippet": "Flood damage is covered.",
                    "score": 0.85,
                }
            ],
            "usage": {"input_tokens": 50, "output_tokens": 12, "estimated_usd": 0.0},
            "duration_ms": 22.5,
        }
        self.retrieve_error = retrieve_error
        self.generate_error = generate_error
        self.generate_calls = 0

    def retrieve(self, query: str, top_k: int, *, request_id: str):
        if self.retrieve_error is not None:
            raise self.retrieve_error
        return {
            "chunks": self.chunks,
            "top_k": top_k,
            "collection": "policies_live",
            "top_score": self.top_score,
            "timings_ms": [
                {"stage": "embed", "duration_ms": 4.2},
                {"stage": "search", "duration_ms": 6.1},
            ],
            "request_id": request_id,
        }

    def generate(self, question: str, chunks, *, request_id: str):
        self.generate_calls += 1
        if self.generate_error is not None:
            raise self.generate_error
        return self.generation


@pytest.mark.req("R07.b")
def test_gateway_rejects_unauthorized_and_invalid_queries():
    app = create_app(
        settings=Settings(api_key="secret-key"),
        deps=GatewayDependencies(backend=FakeBackend(), api_key="secret-key"),
    )
    with TestClient(app) as client:
        assert client.post("/v1/query", json={"question": "test"}).status_code == 401
        assert (
            client.post(
                "/v1/query",
                headers={"X-API-Key": "wrong"},
                json={"question": "test"},
            ).status_code
            == 401
        )
        assert (
            client.post(
                "/v1/query",
                headers={"X-API-Key": "secret-key"},
                json={"question": "   "},
            ).status_code
            == 422
        )


@pytest.mark.req("R10.a")
def test_gateway_abstains_at_gate1_without_calling_generation():
    backend = FakeBackend(
        chunks=[{"doc_id": "home", "page": 1, "section": "Cover", "text": "x"}],
        top_score=0.2,
    )
    app = create_app(
        settings=Settings(api_key="secret-key", abstain_min_score=0.4),
        deps=GatewayDependencies(backend=backend, api_key="secret-key"),
    )
    with TestClient(app) as client:
        resp = client.post(
            "/v1/query",
            headers={"X-API-Key": "secret-key"},
            json={"question": "What is Bitcoin price?"},
        )
    assert resp.status_code == 200
    data = resp.json()
    assert data["abstained"] is True
    assert data["answerable"] is False
    assert data["citations"] == []
    assert backend.generate_calls == 0


@pytest.mark.req("R07.a")
@pytest.mark.req("R11.a")
@pytest.mark.req("R11.b")
def test_gateway_returns_cited_answer_timings_and_omits_raw_query_in_logs(caplog):
    backend = FakeBackend(
        chunks=[
            {
                "doc_id": "motor-insurance-policy-wording",
                "page": 5,
                "section": "Coverage",
                "text": "Flood damage is covered.",
                "score": 0.85,
            }
        ],
        top_score=0.85,
    )
    app = create_app(
        settings=Settings(api_key="secret-key", top_k=5, log_query_text=False),
        deps=GatewayDependencies(backend=backend, api_key="secret-key"),
    )
    secret_question = "CONFIDENTIAL_USER_QUESTION_ABC"
    with caplog.at_level(logging.INFO):
        with TestClient(app) as client:
            resp = client.post(
                "/v1/query",
                headers={"X-API-Key": "secret-key", "X-Request-ID": "req-gw-1"},
                json={"question": secret_question},
            )
    assert resp.status_code == 200
    data = resp.json()
    assert data["abstained"] is False
    assert data["answer"] == "Flood damage is covered."
    assert data["citations"][0]["doc_id"] == "motor-insurance-policy-wording"
    assert data["retrieval"]["top_k"] == 5
    assert data["request_id"] == "req-gw-1"
    stages = {item["stage"] for item in data["timings_ms"]}
    assert {"embed", "search", "generate", "total"} <= stages
    assert secret_question not in caplog.text


def test_gateway_maps_downstream_errors_to_503():
    app = create_app(
        settings=Settings(api_key="secret-key"),
        deps=GatewayDependencies(
            backend=FakeBackend(
                retrieve_error=DownstreamServiceError("qdrant_unavailable", "Qdrant down")
            ),
            api_key="secret-key",
        ),
    )
    with TestClient(app) as client:
        resp = client.post(
            "/v1/query",
            headers={"X-API-Key": "secret-key"},
            json={"question": "Does motor cover flood?"},
        )
    assert resp.status_code == 503
    assert resp.json()["code"] == "qdrant_unavailable"


def test_gateway_has_no_cross_service_imports():
    gateway_source = (
        Path(__file__).resolve().parents[2] / "services" / "gateway" / "main.py"
    ).read_text(encoding="utf-8")
    assert "services.generation" not in gateway_source
    assert "services.retrieval" not in gateway_source


def test_http_backend_clients_convert_downstream_4xx_and_5xx_to_gateway_errors():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v1/retrieve":
            return httpx.Response(
                422,
                json={"code": "bad_query", "message": "Invalid query"},
            )
        return httpx.Response(
            503,
            json={"code": "llm_unavailable", "message": "Groq down"},
        )

    backend = HttpBackendClients("http://retrieval:8000", "http://generation:8000")
    backend._retrieval_client = httpx.Client(transport=httpx.MockTransport(handler))
    backend._generation_client = httpx.Client(transport=httpx.MockTransport(handler))

    with pytest.raises(DownstreamServiceError) as ret_exc:
        backend.retrieve("q", 5, request_id="r1")
    assert ret_exc.value.code == "bad_query"

    with pytest.raises(DownstreamServiceError) as gen_exc:
        backend.generate("q", [], request_id="r2")
    assert gen_exc.value.code == "llm_unavailable"

    app = create_app(
        settings=Settings(api_key="secret-key"),
        deps=GatewayDependencies(backend=backend, api_key="secret-key"),
    )
    with TestClient(app) as client:
        resp = client.post(
            "/v1/query",
            headers={"X-API-Key": "secret-key"},
            json={"question": "Does motor cover flood?"},
        )
    assert resp.status_code == 503
    assert resp.json()["code"] == "bad_query"

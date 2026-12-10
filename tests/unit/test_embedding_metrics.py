from collections.abc import Sequence

from fastapi.testclient import TestClient

from services.embedding.config import EmbeddingSettings
from services.embedding.main import create_app
from services.embedding.schemas import InputType


class MetricsEmbedder:
    model_name = "test-model"
    dimensions = 2

    def __init__(self, fail: bool = False) -> None:
        self.fail = fail

    def warmup(self) -> None:
        return None

    def embed(self, texts: Sequence[str], input_type: InputType) -> list[list[float]]:
        if self.fail:
            raise RuntimeError("model unavailable")
        return [[0.6, 0.8] for _ in texts]


def test_embedding_metrics_include_service_and_input_type_labels():
    app = create_app(
        settings=EmbeddingSettings(service_name="embedding-batch"),
        embedder=MetricsEmbedder(),
    )

    with TestClient(app) as client:
        response = client.post(
            "/embed",
            json={"texts": ["first", "second"], "input_type": "query"},
        )
        assert response.status_code == 200

        metrics = client.get("/metrics").text

    assert "rag_embedding_duration_seconds_count{service=\"embedding-batch\"} 1.0" in metrics
    assert "rag_embedding_batch_size_count{service=\"embedding-batch\"} 1.0" in metrics
    assert (
        'rag_embedding_texts_total{input_type="query",service="embedding-batch"} 2.0'
        in metrics
    )
    assert "rag_http_requests_total" in metrics


def test_embedding_errors_are_counted_by_code_and_service():
    app = create_app(
        settings=EmbeddingSettings(service_name="embedding"),
        embedder=MetricsEmbedder(fail=True),
    )

    with TestClient(app) as client:
        response = client.post(
            "/embed",
            json={"texts": ["first"], "input_type": "document"},
        )
        assert response.status_code == 500
        assert response.json()["code"] == "embedding_failed"
        metrics = client.get("/metrics").text

    assert (
        'rag_embedding_errors_total{code="embedding_failed",service="embedding"} 1.0'
        in metrics
    )
    assert "rag_embedding_duration_seconds_count{service=\"embedding\"} 1.0" in metrics

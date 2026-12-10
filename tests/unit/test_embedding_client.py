from __future__ import annotations

import pytest

from services.ingestion.embedding_client import (
    EmbeddingClient,
    TransientEmbeddingError,
)
from services.ingestion.errors import PermanentIngestionError


class FakeResponse:
    def __init__(self, status_code: int, payload=None) -> None:
        self.status_code = status_code
        self._payload = payload

    def json(self):
        return self._payload


class FakeHttpClient:
    def __init__(self, response) -> None:
        self.response = response
        self.request = None

    def post(self, url, json):
        self.request = (url, json)
        if isinstance(self.response, Exception):
            raise self.response
        return self.response

    def close(self) -> None:
        pass


def _client(monkeypatch, response) -> tuple[EmbeddingClient, FakeHttpClient]:
    import services.ingestion.embedding_client as module

    fake = FakeHttpClient(response)
    monkeypatch.setattr(module.httpx, "Client", lambda **_: fake)
    return EmbeddingClient("http://embedding-batch:8000/"), fake


def test_embedding_client_sends_document_batch_and_checks_dimensions(monkeypatch):
    vector = [0.0] * 384
    client, fake = _client(
        monkeypatch,
        FakeResponse(200, {"embeddings": [vector]}),
    )

    result = client.embed(["policy text"], input_type="document")

    assert fake.request == (
        "http://embedding-batch:8000/embed",
        {"texts": ["policy text"], "input_type": "document"},
    )
    assert result == [vector]


@pytest.mark.parametrize("status_code", [408, 429, 500, 503])
def test_embedding_client_marks_server_and_backpressure_errors_transient(
    monkeypatch,
    status_code,
):
    client, _ = _client(monkeypatch, FakeResponse(status_code))

    with pytest.raises(TransientEmbeddingError):
        client.embed(["policy text"], input_type="document")


def test_embedding_client_marks_invalid_input_permanent(monkeypatch):
    client, _ = _client(monkeypatch, FakeResponse(422))

    with pytest.raises(PermanentIngestionError):
        client.embed(["policy text"], input_type="document")


def test_embedding_client_rejects_malformed_success_response(monkeypatch):
    client, _ = _client(monkeypatch, FakeResponse(200, {"embeddings": [[1.0]]}))

    with pytest.raises(TransientEmbeddingError):
        client.embed(["policy text"], input_type="document")

from __future__ import annotations

import httpx

from services.ingestion.errors import PermanentIngestionError


class TransientEmbeddingError(Exception):
    pass


class EmbeddingClient:
    def __init__(
        self,
        base_url: str,
        timeout_seconds: float = 120.0,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._client = httpx.Client(timeout=timeout_seconds)

    def embed(self, texts: list[str], input_type: str) -> list[list[float]]:
        try:
            response = self._client.post(
                f"{self._base_url}/embed",
                json={"texts": texts, "input_type": input_type},
            )
        except httpx.HTTPError as exc:
            raise TransientEmbeddingError(f"Embedding request failed: {exc}") from exc

        if response.status_code in {408, 429} or response.status_code >= 500:
            raise TransientEmbeddingError(
                f"Embedding service returned HTTP {response.status_code}"
            )
        if response.status_code >= 400:
            raise PermanentIngestionError(
                f"Embedding rejected document batch: HTTP {response.status_code}"
            )

        try:
            payload = response.json()
            vectors = payload["embeddings"]
            if len(vectors) != len(texts) or any(len(vector) != 384 for vector in vectors):
                raise ValueError("embedding response has unexpected vector shape")
            return [[float(value) for value in vector] for vector in vectors]
        except (KeyError, TypeError, ValueError) as exc:
            raise TransientEmbeddingError(
                f"Embedding service returned an invalid response: {exc}"
            ) from exc

    def close(self) -> None:
        self._client.close()

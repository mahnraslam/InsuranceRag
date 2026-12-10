from __future__ import annotations

import httpx

from libs.ragcommon.qdrant import DEFAULT_DENSE_DIMENSIONS


class EmbeddingUnavailableError(RuntimeError):
    """Raised when the online embedding service fails or returns invalid data."""


class OnlineEmbeddingClient:
    def __init__(
        self,
        base_url: str,
        timeout_seconds: float = 10.0,
        max_retries: int = 1,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._max_retries = max(0, max_retries)
        self._client = httpx.Client(timeout=timeout_seconds)

    def embed_query(self, query: str, *, request_id: str = "") -> list[float]:
        headers = {"X-Request-ID": request_id} if request_id else {}
        last_error: Exception | None = None
        for _ in range(self._max_retries + 1):
            try:
                response = self._client.post(
                    f"{self._base_url}/embed",
                    json={"texts": [query], "input_type": "query"},
                    headers=headers,
                )
            except httpx.HTTPError as exc:
                last_error = exc
                continue

            if response.status_code in {408, 429} or response.status_code >= 500:
                last_error = EmbeddingUnavailableError(
                    f"Embedding service returned HTTP {response.status_code}"
                )
                continue
            if response.status_code >= 400:
                raise EmbeddingUnavailableError(
                    f"Embedding service rejected query with HTTP {response.status_code}"
                )

            try:
                vectors = response.json()["embeddings"]
                if len(vectors) != 1 or len(vectors[0]) != DEFAULT_DENSE_DIMENSIONS:
                    raise ValueError("Unexpected embedding vector shape")
                return [float(value) for value in vectors[0]]
            except (KeyError, TypeError, ValueError) as exc:
                raise EmbeddingUnavailableError(
                    f"Invalid embedding response: {exc}"
                ) from exc

        raise EmbeddingUnavailableError(f"Embedding service unavailable: {last_error}")

    def close(self) -> None:
        self._client.close()

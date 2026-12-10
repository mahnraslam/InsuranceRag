from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Protocol

from services.embedding.config import DEFAULT_DIMENSIONS, DEFAULT_MODEL_NAME, DEFAULT_QUERY_PREFIX
from services.embedding.schemas import InputType


class EmbedderProtocol(Protocol):
    model_name: str
    dimensions: int

    def warmup(self) -> None: ...

    def embed(self, texts: Sequence[str], input_type: InputType) -> list[list[float]]: ...


def prepare_texts(
    texts: Sequence[str],
    input_type: InputType,
    query_prefix: str,
) -> list[str]:
    if input_type == "query" and query_prefix:
        return [f"{query_prefix}{text}" for text in texts]
    return list(texts)


def l2_normalize(vector: Sequence[float], expected_dims: int) -> list[float]:
    if len(vector) != expected_dims:
        raise ValueError(
            f"Expected {expected_dims} embedding dimensions, got {len(vector)}"
        )
    floats = [float(x) for x in vector]
    norm = math.sqrt(sum(x * x for x in floats))
    if norm == 0.0:
        raise ValueError("Zero-norm embedding vector cannot be normalized")
    return [x / norm for x in floats]


class FastEmbedder:
    """CPU-backed BGE embedding wrapper using FastEmbed (ONNX Runtime)."""

    def __init__(
        self,
        model_name: str = DEFAULT_MODEL_NAME,
        dimensions: int = DEFAULT_DIMENSIONS,
        query_prefix: str = DEFAULT_QUERY_PREFIX,
        cache_dir: str | None = None,
        threads: int | None = None,
    ) -> None:
        from fastembed import TextEmbedding

        self.model_name = model_name
        self.dimensions = dimensions
        self.query_prefix = query_prefix

        kwargs: dict[str, object] = {"model_name": model_name}
        if cache_dir is not None:
            kwargs["cache_dir"] = cache_dir
        if threads is not None:
            kwargs["threads"] = threads
        self._model = TextEmbedding(**kwargs)  # type: ignore[arg-type]

    def warmup(self) -> None:
        vectors = self.embed(["warmup"], input_type="document")
        if len(vectors) != 1 or len(vectors[0]) != self.dimensions:
            raise RuntimeError("Embedding model warmup failed dimension check")

    def embed(self, texts: Sequence[str], input_type: InputType) -> list[list[float]]:
        if not texts:
            raise ValueError("texts must not be empty")
        prepared = prepare_texts(texts, input_type=input_type, query_prefix=self.query_prefix)
        raw_vectors = list(self._model.embed(prepared))
        return [l2_normalize(vec.tolist(), self.dimensions) for vec in raw_vectors]

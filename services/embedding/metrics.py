from __future__ import annotations

from dataclasses import dataclass

from prometheus_client import CollectorRegistry, Counter, Histogram


@dataclass(frozen=True)
class EmbeddingMetrics:
    duration_seconds: Histogram
    batch_size: Histogram
    texts_total: Counter
    errors_total: Counter


def install_embedding_metrics(
    registry: CollectorRegistry,
    service_name: str,
) -> EmbeddingMetrics:
    return EmbeddingMetrics(
        duration_seconds=Histogram(
            "rag_embedding_duration_seconds",
            "Embedding inference duration in seconds.",
            labelnames=("service",),
            registry=registry,
        ),
        batch_size=Histogram(
            "rag_embedding_batch_size",
            "Number of texts in each embedding inference batch.",
            labelnames=("service",),
            registry=registry,
        ),
        texts_total=Counter(
            "rag_embedding_texts_total",
            "Total number of successfully embedded texts.",
            labelnames=("service", "input_type"),
            registry=registry,
        ),
        errors_total=Counter(
            "rag_embedding_errors_total",
            "Total embedding errors by response code.",
            labelnames=("service", "code"),
            registry=registry,
        ),
    )

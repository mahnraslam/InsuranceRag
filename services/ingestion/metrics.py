from __future__ import annotations

from dataclasses import dataclass

from prometheus_client import CollectorRegistry, Counter, Histogram


@dataclass(frozen=True)
class IngestionMetrics:
    documents_total: Counter
    chunks_total: Counter
    duration_seconds: Histogram


def create_ingestion_metrics(registry: CollectorRegistry) -> IngestionMetrics:
    return IngestionMetrics(
        documents_total=Counter(
            "rag_ingestion_documents_total",
            "Documents completed by ingestion status.",
            ("status",),
            registry=registry,
        ),
        chunks_total=Counter(
            "rag_ingestion_chunks_total",
            "Chunks written by the ingestion worker.",
            registry=registry,
        ),
        duration_seconds=Histogram(
            "rag_ingestion_duration_seconds",
            "Document processing duration in seconds.",
            registry=registry,
        ),
    )

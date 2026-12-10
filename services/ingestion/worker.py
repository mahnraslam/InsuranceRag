from __future__ import annotations

import json
import logging
import os
import threading
import time
import uuid
from collections.abc import Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pika
import structlog
import uvicorn
from fastapi import FastAPI
from qdrant_client import QdrantClient

from libs.ragcommon.config import Settings, from_env
from libs.ragcommon.logging import configure_logging
from libs.ragcommon.metrics import create_metrics_registry, install_http_metrics
from libs.ragcommon.qdrant import ensure_collection
from libs.ragcommon.registry import (
    get_document,
    list_document_versions,
    mark_failed,
    mark_indexed,
    mark_processing,
    supersede_previous,
)
from libs.ragcommon.service import (
    health_router,
    install_request_id_middleware,
)
from services.ingestion.chunker import DocumentChunk, chunk_document, count_bge_tokens
from services.ingestion.cleaner import clean_document
from services.ingestion.embedding_client import EmbeddingClient
from services.ingestion.errors import PermanentIngestionError
from services.ingestion.indexer import index_chunks, set_active
from services.ingestion.metrics import create_ingestion_metrics
from services.ingestion.parser import parse_pdf

logger = structlog.get_logger(__name__)

if TYPE_CHECKING:
    import psycopg
JOBS_QUEUE = "ingestion.jobs"
RETRY_QUEUE = "ingestion.retry"
DLQ_QUEUE = "ingestion.dlq"
MAX_ATTEMPTS = 3


@dataclass(frozen=True)
class IngestionJob:
    job_id: str
    doc_key: str
    doc_version: int
    sha256: str
    filename: str
    raw_path: str
    doc_type: str
    metadata: dict[str, Any]

    @classmethod
    def from_payload(cls, payload: dict[str, Any]) -> IngestionJob:
        try:
            return cls(
                job_id=str(payload["job_id"]),
                doc_key=str(payload["doc_key"]),
                doc_version=int(payload["doc_version"]),
                sha256=str(payload["sha256"]),
                filename=str(payload["filename"]),
                raw_path=str(payload["raw_path"]),
                doc_type=str(payload.get("doc_type", "unknown")),
                metadata=dict(payload.get("metadata") or {}),
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise PermanentIngestionError(f"Invalid ingestion job payload: {exc}") from exc


@dataclass(frozen=True)
class WorkerDependencies:
    connection_factory: Callable[[], psycopg.Connection]
    qdrant: QdrantClient
    embedding_client: Any
    raw_docs_path: Path
    chunk_size: int
    chunk_overlap: int
    embedding_batch_size: int
    parse: Callable[..., Any] = parse_pdf
    clean: Callable[..., Any] = clean_document
    chunk: Callable[..., list[DocumentChunk]] = chunk_document
    count_tokens: Callable[[str], int] = count_bge_tokens
    index: Callable[..., list[str]] = index_chunks
    set_active: Callable[..., None] = set_active
    ensure_collection: Callable[..., str] = ensure_collection


class IngestionWorker:
    def __init__(self, deps: WorkerDependencies) -> None:
        self.deps = deps
        self.ready = False
        self.http_metrics = create_metrics_registry()
        self.ingestion_metrics = create_ingestion_metrics(self.http_metrics.registry)

    def process_job(self, job: IngestionJob) -> str:
        started = time.perf_counter()
        try:
            result = self._process_job(job)
        except PermanentIngestionError as exc:
            with self.deps.connection_factory() as connection:
                record = get_document(connection, job.doc_key, job.doc_version)
                if record is not None and record.status != "indexed":
                    mark_failed(connection, job.doc_key, job.doc_version, str(exc))
                logger.error(
                    "ingestion_document_failed",
                    job_id=job.job_id,
                    doc_key=job.doc_key,
                    doc_version=job.doc_version,
                    error=str(exc),
                )
            self.ingestion_metrics.documents_total.labels(status="failed").inc()
            return "failed"
        finally:
            self.ingestion_metrics.duration_seconds.observe(time.perf_counter() - started)

        self.ingestion_metrics.documents_total.labels(status=result).inc()
        return result

    def _process_job(self, job: IngestionJob) -> str:
        source = Path(job.raw_path)
        if not source.is_file():
            raise PermanentIngestionError(f"Raw document is missing: {source.name}")
        if source.resolve().parent != self.deps.raw_docs_path.resolve():
            raise PermanentIngestionError("Raw document path is outside the raw-docs volume")

        with self.deps.connection_factory() as connection:
            record = get_document(connection, job.doc_key, job.doc_version)
            if record is None:
                raise PermanentIngestionError("Document claim was not found in registry")
            if record.status == "failed":
                return "failed"
            if record.status == "indexed":
                self._activate_version(
                    connection,
                    job,
                    record.collection or self.deps.ensure_collection(
                        self.deps.qdrant,
                        self.deps.chunk_size,
                        self.deps.chunk_overlap,
                    ),
                )
                return "duplicate"
            mark_processing(connection, job.doc_key, job.doc_version)
            connection.commit()

            parsed = self.deps.parse(source)
            cleaned = self.deps.clean(parsed)
            chunks = self.deps.chunk(
                cleaned,
                self.deps.chunk_size,
                self.deps.chunk_overlap,
                self.deps.count_tokens,
                doc_title=Path(job.filename).stem,
            )
            if not chunks:
                raise PermanentIngestionError("Document yielded no indexable text chunks")

            vectors: list[list[float]] = []
            for offset in range(0, len(chunks), self.deps.embedding_batch_size):
                batch = chunks[offset : offset + self.deps.embedding_batch_size]
                vectors.extend(
                    self.deps.embedding_client.embed(
                        [chunk.text for chunk in batch],
                        input_type="document",
                    )
                )

            collection = str(
                job.metadata.get("target_collection")
                or self.deps.ensure_collection(
                    self.deps.qdrant,
                    self.deps.chunk_size,
                    self.deps.chunk_overlap,
                )
            )
            self.deps.index(
                self.deps.qdrant,
                collection,
                chunks,
                vectors,
                doc_key=job.doc_key,
                doc_version=job.doc_version,
                sha256=job.sha256,
                doc_type=job.doc_type,
            )
            mark_indexed(
                connection,
                job.doc_key,
                job.doc_version,
                len(chunks),
                collection,
            )
            connection.commit()

            self._activate_version(connection, job, collection)

        self.ingestion_metrics.chunks_total.inc(len(chunks))
        logger.info(
            "ingestion_document_indexed",
            job_id=job.job_id,
            doc_key=job.doc_key,
            doc_version=job.doc_version,
            chunk_count=len(chunks),
            collection=collection,
        )
        return "indexed"

    def _activate_version(
        self,
        connection: psycopg.Connection,
        job: IngestionJob,
        collection: str,
    ) -> None:
        versions = list_document_versions(connection, job.doc_key)
        for previous in versions:
            if previous.active and previous.doc_version != job.doc_version:
                self.deps.set_active(
                    self.deps.qdrant,
                    previous.collection or collection,
                    job.doc_key,
                    previous.doc_version,
                    False,
                )
        supersede_previous(connection, job.doc_key, job.doc_version)
        connection.commit()
        self.deps.set_active(
            self.deps.qdrant,
            collection,
            job.doc_key,
            job.doc_version,
            True,
        )

    def on_delivery(
        self,
        channel: Any,
        method: Any,
        properties: Any,
        body: bytes,
    ) -> None:
        try:
            payload = json.loads(body)
            job = IngestionJob.from_payload(payload)
        except (json.JSONDecodeError, PermanentIngestionError) as exc:
            if self._publish(channel, DLQ_QUEUE, body, {"error": str(exc)}):
                channel.basic_ack(delivery_tag=method.delivery_tag)
            else:
                channel.basic_nack(delivery_tag=method.delivery_tag, requeue=True)
            return

        try:
            result = self.process_job(job)
        except Exception as exc:
            headers = dict(properties.headers or {})
            attempts = int(headers.get("attempts", 0)) + 1
            destination = RETRY_QUEUE if attempts < MAX_ATTEMPTS else DLQ_QUEUE
            headers["attempts"] = attempts
            headers["last_error"] = str(exc)[:500]
            if not self._publish(channel, destination, body, headers):
                channel.basic_nack(delivery_tag=method.delivery_tag, requeue=True)
                return
            channel.basic_ack(delivery_tag=method.delivery_tag)
            logger.error(
                "ingestion_job_retry_scheduled",
                job_id=job.job_id,
                attempts=attempts,
                destination=destination,
                error=str(exc),
            )
            return

        channel.basic_ack(delivery_tag=method.delivery_tag)
        logger.info("ingestion_job_acknowledged", job_id=job.job_id, status=result)

    @staticmethod
    def _publish(
        channel: Any,
        routing_key: str,
        body: bytes,
        headers: dict[str, Any],
    ) -> bool:
        return (
            channel.basic_publish(
                exchange="",
                routing_key=routing_key,
                body=body,
                properties=pika.BasicProperties(
                    delivery_mode=2,
                    content_type="application/json",
                    headers=headers,
                    message_id=str(uuid.uuid4()),
                ),
                mandatory=True,
            )
            is not False
        )


def create_app(worker: IngestionWorker) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.ready = worker.ready
        yield
        app.state.ready = False

    app = FastAPI(title="InsuranceRAG Ingestion Worker", lifespan=lifespan)
    install_request_id_middleware(app, "ingestion-worker")
    install_http_metrics(app, "ingestion-worker", worker.http_metrics)
    app.include_router(
        health_router("ingestion-worker", lambda: worker.ready)
    )
    return app


def _settings() -> Settings:
    return from_env()


def build_worker(settings: Settings | None = None) -> IngestionWorker:
    import psycopg

    cfg = settings or _settings()
    return IngestionWorker(
        WorkerDependencies(
            connection_factory=lambda: psycopg.connect(cfg.postgres_dsn),
            qdrant=QdrantClient(url=cfg.qdrant_url),
            embedding_client=EmbeddingClient(cfg.embedding_batch_url),
            raw_docs_path=Path(cfg.raw_docs_path),
            chunk_size=cfg.chunk_size,
            chunk_overlap=cfg.chunk_overlap,
            embedding_batch_size=cfg.embedding_batch_size,
        )
    )


def consume(worker: IngestionWorker, settings: Settings | None = None) -> None:
    cfg = settings or _settings()
    parameters = pika.URLParameters(cfg.rabbitmq_url)
    connection = pika.BlockingConnection(parameters)
    channel = connection.channel()
    channel.confirm_delivery()
    channel.basic_qos(prefetch_count=1)
    worker.ready = True
    channel.basic_consume(
        queue=JOBS_QUEUE,
        on_message_callback=worker.on_delivery,
        auto_ack=False,
    )
    logger.info("ingestion_worker_started", service="ingestion-worker")
    try:
        channel.start_consuming()
    finally:
        worker.ready = False
        connection.close()


def main() -> None:
    logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
    configure_logging(os.getenv("LOG_LEVEL", "INFO"))
    cfg = _settings()
    worker = build_worker(cfg)
    app = create_app(worker)
    server = uvicorn.Server(
        uvicorn.Config(app, host="0.0.0.0", port=8000, workers=1)
    )
    server_thread = threading.Thread(target=server.run, daemon=True)
    server_thread.start()
    consume(worker, cfg)


if __name__ == "__main__":
    main()

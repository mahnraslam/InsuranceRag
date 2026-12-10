from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import uuid
from collections.abc import Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pika
import structlog
import uvicorn
from fastapi import FastAPI, File, Form, Query, Request, UploadFile
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse

from libs.ragcommon.config import Settings, from_env
from libs.ragcommon.logging import configure_logging
from libs.ragcommon.metrics import install_http_metrics
from libs.ragcommon.registry import (
    DocumentRecord,
    claim_by_filename,
    find_by_sha256,
    get_document,
    list_documents,
    release_claim,
    requeue_document,
    restore_retry_claim,
)
from libs.ragcommon.service import (
    error_response,
    health_router,
    install_request_id_middleware,
)

logger = structlog.get_logger(__name__)
UPLOAD_CHUNK_SIZE = 1024 * 1024


@dataclass(frozen=True)
class ApiDependencies:
    connection_factory: Callable[[], Any]
    publish_job: Callable[[dict[str, Any]], None]
    raw_docs_path: Path
    api_key: str
    max_upload_bytes: int


def _publish_to_rabbitmq(job: dict[str, Any], rabbitmq_url: str) -> None:
    connection = pika.BlockingConnection(pika.URLParameters(rabbitmq_url))
    try:
        channel = connection.channel()
        channel.confirm_delivery()
        published = channel.basic_publish(
            exchange="",
            routing_key="ingestion.jobs",
            body=json.dumps(job),
            properties=pika.BasicProperties(
                content_type="application/json",
                delivery_mode=2,
                message_id=job["job_id"],
            ),
            mandatory=True,
        )
        if published is False:
            raise RuntimeError("RabbitMQ did not confirm the ingestion job")
    finally:
        connection.close()


def _postgres_connection(dsn: str):
    import psycopg

    return psycopg.connect(dsn)


def _as_document(record: DocumentRecord) -> dict[str, Any]:
    return {
        "doc_key": record.doc_key,
        "sha256": record.sha256,
        "filename": record.filename,
        "doc_version": record.doc_version,
        "active": record.active,
        "status": record.status,
        "failure_reason": record.failure_reason,
        "chunk_count": record.chunk_count,
        "collection": record.collection,
        "attempts": record.attempts,
        "doc_type": record.doc_type,
        "created_at": record.created_at,
        "updated_at": record.updated_at,
    }


def create_app(
    settings: Settings | None = None,
    deps: ApiDependencies | None = None,
) -> FastAPI:
    cfg = settings or from_env()
    dependencies = deps or ApiDependencies(
        connection_factory=lambda: _postgres_connection(cfg.postgres_dsn),
        publish_job=lambda job: _publish_to_rabbitmq(job, cfg.rabbitmq_url),
        raw_docs_path=Path(cfg.raw_docs_path),
        api_key=cfg.api_key,
        max_upload_bytes=cfg.max_upload_bytes,
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        configure_logging(cfg.log_level)
        dependencies.raw_docs_path.mkdir(parents=True, exist_ok=True)
        app.state.ready = True
        yield
        app.state.ready = False

    app = FastAPI(title="InsuranceRAG Ingestion API", lifespan=lifespan)
    install_request_id_middleware(app, "ingestion-api")
    install_http_metrics(app, "ingestion-api")
    app.include_router(
        health_router("ingestion-api", lambda: app.state.ready)
    )

    def authorized(request: Request) -> bool:
        supplied = request.headers.get("X-API-Key", "")
        return bool(dependencies.api_key) and hmac.compare_digest(
            supplied,
            dependencies.api_key,
        )

    @app.post("/v1/documents")
    async def upload_document(
        request: Request,
        file: UploadFile = File(...),
        doc_type: str = Form("unknown"),
    ) -> JSONResponse:
        request_id = getattr(request.state, "request_id", "")
        if not authorized(request):
            return error_response(401, "unauthorized", "Valid X-API-Key required", request_id)
        filename = Path(file.filename or "upload").name
        if not filename or filename in {".", ".."}:
            return error_response(422, "invalid_filename", "A filename is required", request_id)

        dependencies.raw_docs_path.mkdir(parents=True, exist_ok=True)
        temporary = dependencies.raw_docs_path / f".{uuid.uuid4().hex}.upload"
        digest = hashlib.sha256()
        byte_count = 0
        too_large = False
        try:
            with temporary.open("xb") as target:
                while True:
                    chunk = await file.read(UPLOAD_CHUNK_SIZE)
                    if not chunk:
                        break
                    byte_count += len(chunk)
                    if byte_count > dependencies.max_upload_bytes:
                        too_large = True
                        break
                    digest.update(chunk)
                    target.write(chunk)
        except OSError as exc:
            temporary.unlink(missing_ok=True)
            logger.error(
                "ingestion_upload_read_failed",
                request_id=request_id,
                filename=filename,
                error=str(exc),
            )
            return error_response(400, "upload_failed", "Could not read uploaded file", request_id)
        finally:
            await file.close()

        if too_large:
            temporary.unlink(missing_ok=True)
            return error_response(
                413,
                "upload_too_large",
                f"Upload exceeds {dependencies.max_upload_bytes} bytes",
                request_id,
            )

        sha256 = digest.hexdigest()
        raw_path = dependencies.raw_docs_path / f"{sha256}.upload"
        created_target = False
        claim_committed = False
        if raw_path.exists():
            temporary.unlink(missing_ok=True)
        else:
            os.replace(temporary, raw_path)
            created_target = True

        try:
            with dependencies.connection_factory() as connection:
                claim = claim_by_filename(
                    connection,
                    filename=filename,
                    sha256=sha256,
                    raw_path=str(raw_path),
                    doc_type=doc_type,
                )
                if claim is None:
                    existing = find_by_sha256(connection, sha256)
                    if existing is None:
                        raise RuntimeError("SHA-256 claim conflicted but no record exists")
                    return JSONResponse(
                        status_code=200,
                        content=jsonable_encoder(
                            {
                                "status": "duplicate",
                                "doc_key": existing.doc_key,
                                "doc_version": existing.doc_version,
                                "request_id": request_id,
                            }
                        ),
                    )

                doc_key, doc_version = claim
                connection.commit()
                claim_committed = True
                job = {
                    "job_id": str(uuid.uuid4()),
                    "doc_key": doc_key,
                    "doc_version": doc_version,
                    "sha256": sha256,
                    "filename": filename,
                    "raw_path": str(raw_path),
                    "doc_type": doc_type,
                    "metadata": {},
                }
                try:
                    dependencies.publish_job(job)
                except Exception as exc:
                    logger.error(
                        "ingestion_job_publish_failed",
                        request_id=request_id,
                        doc_key=doc_key,
                        doc_version=doc_version,
                        error=str(exc),
                    )
                    release_claim(connection, doc_key, doc_version)
                    connection.commit()
                    claim_committed = False
                    if created_target:
                        raw_path.unlink(missing_ok=True)
                    return error_response(
                        503,
                        "queue_unavailable",
                        "Could not queue document for ingestion",
                        request_id,
                    )
                logger.info(
                    "ingestion_document_queued",
                    request_id=request_id,
                    doc_key=doc_key,
                    doc_version=doc_version,
                    sha256=sha256,
                    bytes=byte_count,
                )
                return JSONResponse(
                    status_code=202,
                    content={
                        "status": "queued",
                        "doc_key": doc_key,
                        "doc_version": doc_version,
                        "sha256": sha256,
                        "request_id": request_id,
                    },
                )
        except Exception as exc:
            logger.error(
                "ingestion_upload_failed",
                request_id=request_id,
                filename=filename,
                error=str(exc),
            )
            if created_target and not claim_committed and raw_path.exists():
                raw_path.unlink()
            return error_response(
                503,
                "registry_unavailable",
                "Could not register uploaded document",
                request_id,
            )

    @app.get("/v1/documents")
    def documents(
        request: Request,
        limit: int = Query(default=100, ge=1, le=1000),
        offset: int = Query(default=0, ge=0),
    ) -> JSONResponse:
        request_id = getattr(request.state, "request_id", "")
        if not authorized(request):
            return error_response(401, "unauthorized", "Valid X-API-Key required", request_id)
        with dependencies.connection_factory() as connection:
            records = list_documents(connection, limit, offset)
        return JSONResponse(
            content=jsonable_encoder(
                {
                    "documents": [_as_document(record) for record in records],
                    "request_id": request_id,
                }
            )
        )

    @app.get("/v1/documents/{doc_key}")
    def document_status(request: Request, doc_key: str) -> JSONResponse:
        request_id = getattr(request.state, "request_id", "")
        if not authorized(request):
            return error_response(401, "unauthorized", "Valid X-API-Key required", request_id)
        with dependencies.connection_factory() as connection:
            record = get_document(connection, doc_key)
        if record is None:
            return error_response(404, "document_not_found", "Document not found", request_id)
        return JSONResponse(
            content=jsonable_encoder(
                {
                    "document": _as_document(record),
                    "request_id": request_id,
                }
            )
        )

    @app.post("/v1/documents/{doc_key}/retry")
    def retry_document(
        request: Request,
        doc_key: str,
        doc_version: int | None = Query(default=None, ge=1),
        allow_stale_processing: bool = Query(default=False),
        stale_after_seconds: int = Query(default=300, ge=60, le=86400),
    ) -> JSONResponse:
        request_id = getattr(request.state, "request_id", "")
        if not authorized(request):
            return error_response(401, "unauthorized", "Valid X-API-Key required", request_id)

        with dependencies.connection_factory() as connection:
            record = get_document(connection, doc_key, doc_version)
            if record is None:
                return error_response(404, "document_not_found", "Document not found", request_id)
            if not record.raw_path or not Path(record.raw_path).is_file():
                return error_response(
                    409,
                    "raw_file_missing",
                    "Original raw PDF is missing; cannot retry",
                    request_id,
                )
            if record.status == "indexed":
                return error_response(
                    409,
                    "invalid_status",
                    "Indexed documents cannot be retried",
                    request_id,
                )
            if record.status == "claimed":
                return error_response(
                    409,
                    "invalid_status",
                    "Document is already queued for processing",
                    request_id,
                )
            if record.status == "processing" and not allow_stale_processing:
                return error_response(
                    409,
                    "document_processing",
                    "Document is currently processing; pass allow_stale_processing=true if stuck",
                    request_id,
                )
            previous_status = record.status
            previous_failure_reason = record.failure_reason
            if not requeue_document(
                connection,
                record.doc_key,
                record.doc_version,
                allow_stale_processing=allow_stale_processing,
                stale_after_seconds=stale_after_seconds,
            ):
                return error_response(
                    409,
                    "invalid_status",
                    "Document is not eligible for retry",
                    request_id,
                )
            connection.commit()

            job = {
                "job_id": str(uuid.uuid4()),
                "doc_key": record.doc_key,
                "doc_version": record.doc_version,
                "sha256": record.sha256,
                "filename": record.filename,
                "raw_path": str(record.raw_path),
                "doc_type": record.doc_type or "unknown",
                "metadata": {},
            }
            try:
                dependencies.publish_job(job)
            except Exception as exc:
                restore_retry_claim(
                    connection,
                    record.doc_key,
                    record.doc_version,
                    previous_status,
                    previous_failure_reason,
                )
                connection.commit()
                logger.error(
                    "ingestion_retry_publish_failed",
                    request_id=request_id,
                    doc_key=record.doc_key,
                    doc_version=record.doc_version,
                    error=str(exc),
                )
                return error_response(
                    503,
                    "queue_unavailable",
                    "Could not queue document for retry",
                    request_id,
                )

        logger.info(
            "ingestion_document_retried",
            request_id=request_id,
            doc_key=record.doc_key,
            doc_version=record.doc_version,
            sha256=record.sha256,
        )
        return JSONResponse(
            status_code=202,
            content={
                "status": "queued",
                "doc_key": record.doc_key,
                "doc_version": record.doc_version,
                "sha256": record.sha256,
                "request_id": request_id,
            },
        )

    return app


def main() -> None:
    logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
    cfg = from_env()
    uvicorn.run(
        create_app(cfg),
        host="0.0.0.0",
        port=8000,
        workers=1,
    )


if __name__ == "__main__":
    main()

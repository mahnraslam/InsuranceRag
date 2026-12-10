from __future__ import annotations

import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from libs.ragcommon.logging import configure_logging
from libs.ragcommon.schemas import Health, to_dict
from services.embedding.config import EmbeddingSettings, from_env
from services.embedding.model import EmbedderProtocol, FastEmbedder
from services.embedding.schemas import EmbedRequest, EmbedResponse, ErrorResponse

logger = structlog.get_logger(__name__)


def _get_request_id(request: Request) -> str:
    return getattr(request.state, "request_id", "")


def _error_response(
    status_code: int,
    code: str,
    message: str,
    request_id: str,
) -> JSONResponse:
    payload = ErrorResponse(code=code, message=message, request_id=request_id)
    return JSONResponse(status_code=status_code, content=payload.model_dump())


def create_app(
    settings: EmbeddingSettings | None = None,
    embedder: EmbedderProtocol | None = None,
) -> FastAPI:
    cfg = settings or from_env()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        configure_logging(cfg.log_level)
        app.state.settings = cfg
        app.state.ready = False
        app.state.embedder = embedder
        try:
            active_embedder = embedder or FastEmbedder(
                model_name=cfg.model_name,
                dimensions=cfg.dimensions,
                query_prefix=cfg.query_prefix,
                cache_dir=cfg.cache_dir,
                threads=cfg.threads,
            )
            active_embedder.warmup()
            app.state.embedder = active_embedder
            app.state.ready = True
            logger.info(
                "embedding_service_ready",
                service=cfg.service_name,
                mode=cfg.deployment_mode,
                model=cfg.model_name,
                dimensions=cfg.dimensions,
                max_batch_size=cfg.max_batch_size,
            )
        except Exception as exc:
            app.state.ready = False
            logger.error(
                "embedding_service_startup_failed",
                service=cfg.service_name,
                error=str(exc),
            )
        yield
        app.state.ready = False

    app = FastAPI(title="InsuranceRAG Embedding Service", lifespan=lifespan)

    @app.middleware("http")
    async def request_id_middleware(request: Request, call_next):
        request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        request.state.request_id = request_id
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(
            request_id=request_id,
            service=cfg.service_name,
        )
        try:
            response = await call_next(request)
            response.headers["X-Request-ID"] = request_id
            return response
        finally:
            structlog.contextvars.clear_contextvars()

    @app.get("/health")
    def health(request: Request) -> JSONResponse:
        if not getattr(request.app.state, "ready", False):
            return JSONResponse(
                status_code=503,
                content=to_dict(Health(status="not_ready", service=cfg.service_name)),
            )
        return JSONResponse(
            status_code=200,
            content=to_dict(Health(status="ok", service=cfg.service_name)),
        )

    @app.post("/embed", response_model=EmbedResponse)
    def embed(payload: EmbedRequest, request: Request):
        request_id = _get_request_id(request)
        active_embedder: EmbedderProtocol | None = getattr(request.app.state, "embedder", None)
        if not getattr(request.app.state, "ready", False) or active_embedder is None:
            return _error_response(
                status_code=503,
                code="model_not_ready",
                message="Embedding model is not ready",
                request_id=request_id,
            )

        if len(payload.texts) > cfg.max_batch_size:
            return _error_response(
                status_code=422,
                code="batch_too_large",
                message=(
                    f"Batch size {len(payload.texts)} exceeds max_batch_size {cfg.max_batch_size}"
                ),
                request_id=request_id,
            )

        for idx, text in enumerate(payload.texts):
            if len(text) > cfg.max_text_chars:
                return _error_response(
                    status_code=422,
                    code="text_too_long",
                    message=(
                        f"texts[{idx}] length {len(text)} exceeds max_text_chars "
                        f"{cfg.max_text_chars}"
                    ),
                    request_id=request_id,
                )

        started = time.perf_counter()
        try:
            vectors = active_embedder.embed(payload.texts, input_type=payload.input_type)
        except ValueError as exc:
            logger.warning(
                "embedding_validation_error",
                input_type=payload.input_type,
                batch_size=len(payload.texts),
                error=str(exc),
            )
            return _error_response(
                status_code=422,
                code="invalid_input",
                message=str(exc),
                request_id=request_id,
            )
        except Exception as exc:
            logger.error(
                "embedding_inference_failed",
                input_type=payload.input_type,
                batch_size=len(payload.texts),
                error=str(exc),
            )
            return _error_response(
                status_code=500,
                code="embedding_failed",
                message="Embedding inference failed",
                request_id=request_id,
            )

        duration_ms = round((time.perf_counter() - started) * 1000.0, 3)
        log_fields: dict[str, object] = {
            "input_type": payload.input_type,
            "batch_size": len(payload.texts),
            "dimensions": active_embedder.dimensions,
            "duration_ms": duration_ms,
        }
        if cfg.log_query_text:
            log_fields["texts"] = payload.texts
        logger.info("embedding_completed", **log_fields)

        return EmbedResponse(
            embeddings=vectors,
            model=active_embedder.model_name,
            dimensions=active_embedder.dimensions,
            input_type=payload.input_type,
            normalized=True,
            duration_ms=duration_ms,
            request_id=request_id,
        )

    return app


app = create_app()

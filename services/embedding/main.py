from __future__ import annotations

import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI, Request

from libs.ragcommon.logging import configure_logging
from libs.ragcommon.metrics import HttpMetrics, install_http_metrics
from libs.ragcommon.service import (
    error_response,
    health_router,
    install_request_id_middleware,
)
from services.embedding.config import EmbeddingSettings, from_env
from services.embedding.metrics import install_embedding_metrics
from services.embedding.model import EmbedderProtocol, FastEmbedder
from services.embedding.schemas import EmbedRequest, EmbedResponse

logger = structlog.get_logger(__name__)


def _get_request_id(request: Request) -> str:
    return getattr(request.state, "request_id", "")


def create_app(
    settings: EmbeddingSettings | None = None,
    deps: EmbedderProtocol | None = None,
    *,
    embedder: EmbedderProtocol | None = None,
) -> FastAPI:
    if deps is not None and embedder is not None:
        raise ValueError("Provide either deps or embedder, not both")
    cfg = settings or from_env()
    injected_embedder = embedder or deps

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        configure_logging(cfg.log_level)
        app.state.settings = cfg
        app.state.ready = False
        app.state.embedder = injected_embedder
        try:
            active_embedder = injected_embedder or FastEmbedder(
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
    install_request_id_middleware(app, cfg.service_name)
    http_metrics: HttpMetrics = install_http_metrics(app, cfg.service_name)
    embedding_metrics = install_embedding_metrics(http_metrics.registry, cfg.service_name)
    app.include_router(
        health_router(
            cfg.service_name,
            lambda: getattr(app.state, "ready", False),
        )
    )

    @app.post("/embed", response_model=EmbedResponse)
    def embed(payload: EmbedRequest, request: Request):
        request_id = _get_request_id(request)

        def embedding_error(status: int, code: str, message: str):
            embedding_metrics.errors_total.labels(
                service=cfg.service_name,
                code=code,
            ).inc()
            return error_response(status, code, message, request_id)

        active_embedder: EmbedderProtocol | None = getattr(request.app.state, "embedder", None)
        if not getattr(request.app.state, "ready", False) or active_embedder is None:
            return embedding_error(503, "model_not_ready", "Embedding model is not ready")

        if len(payload.texts) > cfg.max_batch_size:
            return embedding_error(
                422,
                "batch_too_large",
                (
                    f"Batch size {len(payload.texts)} exceeds max_batch_size {cfg.max_batch_size}"
                ),
            )

        for idx, text in enumerate(payload.texts):
            if len(text) > cfg.max_text_chars:
                return embedding_error(
                    422,
                    "text_too_long",
                    (
                        f"texts[{idx}] length {len(text)} exceeds max_text_chars "
                        f"{cfg.max_text_chars}"
                    ),
                )

        started = time.perf_counter()
        embedding_metrics.batch_size.labels(service=cfg.service_name).observe(
            len(payload.texts)
        )
        try:
            vectors = active_embedder.embed(payload.texts, input_type=payload.input_type)
        except ValueError as exc:
            logger.warning(
                "embedding_validation_error",
                input_type=payload.input_type,
                batch_size=len(payload.texts),
                error=str(exc),
            )
            return embedding_error(422, "invalid_input", str(exc))
        except Exception as exc:
            logger.error(
                "embedding_inference_failed",
                input_type=payload.input_type,
                batch_size=len(payload.texts),
                error=str(exc),
            )
            return embedding_error(500, "embedding_failed", "Embedding inference failed")
        finally:
            embedding_metrics.duration_seconds.labels(service=cfg.service_name).observe(
                time.perf_counter() - started
            )

        duration_ms = round((time.perf_counter() - started) * 1000.0, 3)
        embedding_metrics.texts_total.labels(
            service=cfg.service_name,
            input_type=payload.input_type,
        ).inc(len(payload.texts))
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

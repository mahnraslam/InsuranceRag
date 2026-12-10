from __future__ import annotations

import os
import time
from collections.abc import Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any

import structlog
import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator
from qdrant_client import QdrantClient

from libs.ragcommon.config import Settings, from_env
from libs.ragcommon.logging import configure_logging
from libs.ragcommon.metrics import install_http_metrics
from libs.ragcommon.qdrant import LIVE_ALIAS
from libs.ragcommon.service import (
    error_response,
    health_router,
    install_request_id_middleware,
)
from services.retrieval.embedding_client import (
    EmbeddingUnavailableError,
    OnlineEmbeddingClient,
)
from services.retrieval.qdrant_search import RetrievalBackendError, search_live_chunks

logger = structlog.get_logger(__name__)
MAX_TOP_K = 50


class RetrieveRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=2000)
    top_k: int | None = Field(default=None, ge=1, le=MAX_TOP_K)

    @field_validator("query")
    @classmethod
    def validate_non_blank_query(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("query must not be blank")
        return stripped


@dataclass(frozen=True)
class RetrievalDependencies:
    embedding_client: Any
    qdrant_client: Any
    search_fn: Callable[..., list[dict[str, Any]]] = search_live_chunks
    collection: str = LIVE_ALIAS


def create_app(
    settings: Settings | None = None,
    deps: RetrievalDependencies | None = None,
) -> FastAPI:
    cfg = settings or from_env()
    dependencies = deps or RetrievalDependencies(
        embedding_client=OnlineEmbeddingClient(cfg.embedding_url),
        qdrant_client=QdrantClient(url=cfg.qdrant_url, timeout=5),
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        configure_logging(cfg.log_level)
        app.state.ready = True
        yield
        app.state.ready = False
        close = getattr(dependencies.embedding_client, "close", None)
        if callable(close):
            close()

    app = FastAPI(title="InsuranceRAG Retrieval Service", lifespan=lifespan)
    install_request_id_middleware(app, "retrieval")
    install_http_metrics(app, "retrieval")
    app.include_router(health_router("retrieval", lambda: getattr(app.state, "ready", False)))

    @app.post("/v1/retrieve")
    def retrieve(payload: RetrieveRequest, request: Request) -> JSONResponse:
        request_id = getattr(request.state, "request_id", "")
        top_k = min(payload.top_k or cfg.top_k, MAX_TOP_K)

        embed_started = time.perf_counter()
        try:
            vector = dependencies.embedding_client.embed_query(
                payload.query,
                request_id=request_id,
            )
        except EmbeddingUnavailableError as exc:
            logger.error("retrieval_embedding_failed", error=str(exc))
            return error_response(503, "embedding_unavailable", str(exc), request_id)
        embed_ms = round((time.perf_counter() - embed_started) * 1000.0, 3)

        search_started = time.perf_counter()
        try:
            chunks = dependencies.search_fn(
                dependencies.qdrant_client,
                vector,
                collection=dependencies.collection,
                top_k=top_k,
            )
        except RetrievalBackendError as exc:
            logger.error("retrieval_qdrant_failed", error=str(exc))
            return error_response(503, "qdrant_unavailable", str(exc), request_id)
        search_ms = round((time.perf_counter() - search_started) * 1000.0, 3)

        top_score = max((float(chunk.get("score", 0.0)) for chunk in chunks), default=0.0)
        doc_ids = list(
            dict.fromkeys(
                str(chunk.get("doc_id", "")) for chunk in chunks if chunk.get("doc_id")
            )
        )
        log_fields: dict[str, Any] = {
            "hits": len(chunks),
            "top_k": top_k,
            "top_score": round(top_score, 4),
            "doc_ids": doc_ids,
            "embed_ms": embed_ms,
            "search_ms": search_ms,
        }
        if cfg.log_query_text:
            log_fields["query"] = payload.query
        logger.info("retrieval_completed", **log_fields)

        return JSONResponse(
            status_code=200,
            content={
                "chunks": chunks,
                "top_k": top_k,
                "collection": dependencies.collection,
                "top_score": top_score,
                "timings_ms": [
                    {"stage": "embed", "duration_ms": embed_ms},
                    {"stage": "search", "duration_ms": search_ms},
                ],
                "request_id": request_id,
            },
        )

    return app


app = create_app()


def main() -> None:
    cfg = from_env()
    uvicorn.run(
        create_app(cfg),
        host="0.0.0.0",
        port=int(os.getenv("PORT", "8000")),
        workers=1,
    )


if __name__ == "__main__":
    main()

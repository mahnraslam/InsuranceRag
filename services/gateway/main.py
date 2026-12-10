from __future__ import annotations

import hmac
import os
import threading
import time
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any

import httpx
import structlog
import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator

from libs.ragcommon.config import Settings, from_env
from libs.ragcommon.logging import configure_logging
from libs.ragcommon.metrics import install_http_metrics
from libs.ragcommon.schemas import ABSTENTION_ANSWER
from libs.ragcommon.service import (
    error_response,
    health_router,
    install_request_id_middleware,
)

logger = structlog.get_logger(__name__)


class QueryRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)
    top_k: int | None = Field(default=None, ge=1, le=50)

    @field_validator("question")
    @classmethod
    def validate_non_blank_question(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("question must not be blank")
        return stripped


class DownstreamServiceError(RuntimeError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


class HttpBackendClients:
    def __init__(
        self,
        retrieval_url: str,
        generation_url: str,
        *,
        retrieval_timeout: float = 15.0,
        generation_timeout: float = 45.0,
    ) -> None:
        self._retrieval_url = retrieval_url.rstrip("/")
        self._generation_url = generation_url.rstrip("/")
        self._retrieval_client = httpx.Client(timeout=retrieval_timeout)
        self._generation_client = httpx.Client(timeout=generation_timeout)

    def _post_json(
        self,
        client: httpx.Client,
        url: str,
        payload: dict[str, Any],
        *,
        request_id: str,
        service: str,
    ) -> dict[str, Any]:
        try:
            response = client.post(
                url,
                json=payload,
                headers={"X-Request-ID": request_id},
            )
            if response.status_code >= 400:
                is_json = response.headers.get("content-type", "").startswith(
                    "application/json"
                )
                detail = response.json() if is_json else {}
                default_code = (
                    f"{service}_unavailable"
                    if response.status_code >= 500
                    else f"{service}_error"
                )
                raise DownstreamServiceError(
                    str(detail.get("code") or default_code),
                    str(
                        detail.get("message")
                        or f"{service.title()} returned HTTP {response.status_code}"
                    ),
                )
            response.raise_for_status()
            return response.json()
        except DownstreamServiceError:
            raise
        except httpx.HTTPError as exc:
            raise DownstreamServiceError(f"{service}_unavailable", str(exc)) from exc

    def retrieve(self, query: str, top_k: int, *, request_id: str) -> dict[str, Any]:
        return self._post_json(
            self._retrieval_client,
            f"{self._retrieval_url}/v1/retrieve",
            {"query": query, "top_k": top_k},
            request_id=request_id,
            service="retrieval",
        )

    def generate(
        self,
        question: str,
        chunks: list[dict[str, Any]],
        *,
        request_id: str,
    ) -> dict[str, Any]:
        return self._post_json(
            self._generation_client,
            f"{self._generation_url}/v1/generate",
            {"question": question, "chunks": chunks},
            request_id=request_id,
            service="generation",
        )

    def close(self) -> None:
        self._retrieval_client.close()
        self._generation_client.close()


@dataclass(frozen=True)
class GatewayDependencies:
    backend: Any
    api_key: str


def create_app(
    settings: Settings | None = None,
    deps: GatewayDependencies | None = None,
) -> FastAPI:
    cfg = settings or from_env()
    dependencies = deps or GatewayDependencies(
        backend=HttpBackendClients(
            cfg.retrieval_url,
            cfg.generation_url,
            generation_timeout=max(45.0, cfg.llm_timeout * (cfg.llm_max_retries + 1) + 5.0),
        ),
        api_key=cfg.api_key,
    )
    inflight = threading.BoundedSemaphore(cfg.max_inflight)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        configure_logging(cfg.log_level)
        app.state.ready = True
        yield
        app.state.ready = False
        close = getattr(dependencies.backend, "close", None)
        if callable(close):
            close()

    app = FastAPI(title="InsuranceRAG Gateway Service", lifespan=lifespan)
    install_request_id_middleware(app, "gateway")
    install_http_metrics(app, "gateway")
    app.include_router(health_router("gateway", lambda: getattr(app.state, "ready", False)))

    def authorized(request: Request) -> bool:
        supplied = request.headers.get("X-API-Key", "")
        return bool(dependencies.api_key) and hmac.compare_digest(
            supplied,
            dependencies.api_key,
        )

    @app.post("/v1/query")
    def query(payload: QueryRequest, request: Request) -> JSONResponse:
        request_id = getattr(request.state, "request_id", "")
        if not authorized(request):
            return error_response(401, "unauthorized", "Valid X-API-Key required", request_id)

        if not inflight.acquire(blocking=False):
            return JSONResponse(
                status_code=503,
                headers={"Retry-After": "1"},
                content={
                    "code": "overloaded",
                    "message": "Gateway concurrency limit reached",
                    "request_id": request_id,
                },
            )

        started = time.perf_counter()
        try:
            top_k = payload.top_k or cfg.top_k
            try:
                retrieval = dependencies.backend.retrieve(
                    payload.question,
                    top_k,
                    request_id=request_id,
                )
            except DownstreamServiceError as exc:
                logger.error("gateway_retrieval_failed", code=exc.code, error=str(exc))
                return error_response(503, exc.code, str(exc), request_id)

            chunks = list(retrieval.get("chunks") or [])
            top_score = float(retrieval.get("top_score") or 0.0)
            timings_ms = list(retrieval.get("timings_ms") or [])
            doc_ids = list(
                dict.fromkeys(
                    str(chunk.get("doc_id", "")) for chunk in chunks if chunk.get("doc_id")
                )
            )
            retrieval_meta = {
                "top_k": int(retrieval.get("top_k") or top_k),
                "collection": retrieval.get("collection", ""),
                "hits": len(chunks),
                "top_score": round(top_score, 4),
            }

            if not chunks or (cfg.abstain_min_score > 0.0 and top_score < cfg.abstain_min_score):
                total_ms = round((time.perf_counter() - started) * 1000.0, 3)
                timings_ms.append({"stage": "total", "duration_ms": total_ms})
                logger.info(
                    "gateway_query_abstained",
                    gate="retrieval",
                    hits=len(chunks),
                    top_score=round(top_score, 4),
                    doc_ids=doc_ids,
                    duration_ms=total_ms,
                )
                return JSONResponse(
                    status_code=200,
                    content={
                        "question": payload.question,
                        "answerable": False,
                        "abstained": True,
                        "abstention_reason": "insufficient_context",
                        "answer": ABSTENTION_ANSWER,
                        "citations": [],
                        "retrieval": retrieval_meta,
                        "usage": {"input_tokens": 0, "output_tokens": 0, "estimated_usd": 0.0},
                        "timings_ms": timings_ms,
                        "request_id": request_id,
                    },
                )

            try:
                generation = dependencies.backend.generate(
                    payload.question,
                    chunks,
                    request_id=request_id,
                )
            except DownstreamServiceError as exc:
                logger.error("gateway_generation_failed", code=exc.code, error=str(exc))
                return error_response(503, exc.code, str(exc), request_id)

            timings_ms.append(
                {"stage": "generate", "duration_ms": float(generation.get("duration_ms") or 0.0)}
            )
            total_ms = round((time.perf_counter() - started) * 1000.0, 3)
            timings_ms.append({"stage": "total", "duration_ms": total_ms})

            answerable = bool(generation.get("answerable", False))
            abstained = bool(generation.get("abstained", not answerable))
            abstention_reason = str(generation.get("abstention_reason") or "none")
            log_fields: dict[str, Any] = {
                "answerable": answerable,
                "abstained": abstained,
                "abstention_reason": abstention_reason,
                "hits": len(chunks),
                "top_score": round(top_score, 4),
                "doc_ids": doc_ids,
                "citations": len(generation.get("citations") or []),
                "duration_ms": total_ms,
            }
            if cfg.log_query_text:
                log_fields["question"] = payload.question
            logger.info("gateway_query_completed", **log_fields)

            return JSONResponse(
                status_code=200,
                content={
                    "question": payload.question,
                    "answerable": answerable,
                    "abstained": abstained,
                    "abstention_reason": abstention_reason,
                    "answer": str(generation.get("answer") or ABSTENTION_ANSWER),
                    "citations": list(generation.get("citations") or []),
                    "retrieval": retrieval_meta,
                    "usage": dict(generation.get("usage") or {}),
                    "timings_ms": timings_ms,
                    "request_id": request_id,
                },
            )
        finally:
            inflight.release()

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

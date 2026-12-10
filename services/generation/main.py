from __future__ import annotations

import os
import time
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any

import structlog
import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator

from libs.ragcommon.config import Settings, from_env
from libs.ragcommon.llm import (
    LLMClientProtocol,
    LLMConfigurationError,
    LLMUnavailableError,
    OpenAICompatibleLLMClient,
)
from libs.ragcommon.logging import configure_logging
from libs.ragcommon.metrics import install_http_metrics
from libs.ragcommon.service import (
    error_response,
    health_router,
    install_request_id_middleware,
)
from services.generation.prompt import (
    ABSTENTION_ANSWER,
    build_prompt,
    parse_generation_output,
)

logger = structlog.get_logger(__name__)


class GenerateRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)
    chunks: list[dict[str, Any]] = Field(default_factory=list)

    @field_validator("question")
    @classmethod
    def validate_non_blank_question(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("question must not be blank")
        return stripped


@dataclass(frozen=True)
class GenerationDependencies:
    llm_client: LLMClientProtocol


def create_app(
    settings: Settings | None = None,
    deps: GenerationDependencies | None = None,
) -> FastAPI:
    cfg = settings or from_env()
    dependencies = deps or GenerationDependencies(
        llm_client=OpenAICompatibleLLMClient.from_settings(cfg)
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        configure_logging(cfg.log_level)
        app.state.ready = True
        yield
        app.state.ready = False

    app = FastAPI(title="InsuranceRAG Generation Service", lifespan=lifespan)
    install_request_id_middleware(app, "generation")
    install_http_metrics(app, "generation")
    app.include_router(health_router("generation", lambda: getattr(app.state, "ready", False)))

    @app.post("/v1/generate")
    def generate(payload: GenerateRequest, request: Request) -> JSONResponse:
        request_id = getattr(request.state, "request_id", "")
        if not payload.chunks:
            return JSONResponse(
                status_code=200,
                content={
                    "answerable": False,
                    "abstained": True,
                    "abstention_reason": "insufficient_context",
                    "answer": ABSTENTION_ANSWER,
                    "citations": [],
                    "usage": {"input_tokens": 0, "output_tokens": 0, "estimated_usd": 0.0},
                    "model": "",
                    "duration_ms": 0.0,
                    "request_id": request_id,
                },
            )

        messages, included_chunks = build_prompt(
            payload.question,
            payload.chunks,
            max_context_chars=cfg.max_context_chars,
        )
        started = time.perf_counter()
        try:
            result = dependencies.llm_client.generate(
                messages,
                max_tokens=cfg.max_output_tokens,
                temperature=cfg.llm_temperature,
            )
        except (LLMConfigurationError, LLMUnavailableError) as exc:
            logger.error("generation_llm_failed", error=str(exc))
            return error_response(503, "llm_unavailable", str(exc), request_id)
        duration_ms = round((time.perf_counter() - started) * 1000.0, 3)

        parsed = parse_generation_output(result.content, included_chunks)
        logger.info(
            "generation_completed",
            answerable=parsed.answerable,
            abstained=parsed.abstained,
            abstention_reason=parsed.abstention_reason,
            citations=len(parsed.citations),
            input_tokens=result.input_tokens,
            output_tokens=result.output_tokens,
            duration_ms=duration_ms,
        )
        return JSONResponse(
            status_code=200,
            content={
                "answerable": parsed.answerable,
                "abstained": parsed.abstained,
                "abstention_reason": parsed.abstention_reason,
                "answer": parsed.answer,
                "citations": parsed.citations,
                "usage": {
                    "input_tokens": result.input_tokens,
                    "output_tokens": result.output_tokens,
                    "estimated_usd": 0.0,
                },
                "model": result.model,
                "duration_ms": duration_ms,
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

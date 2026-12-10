from __future__ import annotations

import uuid
from collections.abc import Callable

import structlog
from fastapi import APIRouter, FastAPI
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from libs.ragcommon.schemas import Health, to_dict


class ErrorResponse(BaseModel):
    code: str
    message: str
    request_id: str


def install_request_id_middleware(app: FastAPI, service_name: str) -> None:
    @app.middleware("http")
    async def request_id_middleware(request, call_next):
        request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        request.state.request_id = request_id
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(
            request_id=request_id,
            service=service_name,
        )
        try:
            response = await call_next(request)
            response.headers["X-Request-ID"] = request_id
            return response
        finally:
            structlog.contextvars.clear_contextvars()


def error_response(
    status: int,
    code: str,
    message: str,
    request_id: str,
) -> JSONResponse:
    payload = ErrorResponse(code=code, message=message, request_id=request_id)
    return JSONResponse(status_code=status, content=payload.model_dump())


def health_router(service_name: str, is_ready: Callable[[], bool]) -> APIRouter:
    router = APIRouter()

    @router.get("/health")
    def health() -> JSONResponse:
        ready = is_ready()
        return JSONResponse(
            status_code=200 if ready else 503,
            content=to_dict(
                Health(status="ok" if ready else "not_ready", service=service_name)
            ),
        )

    return router

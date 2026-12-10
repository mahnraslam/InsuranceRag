from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import Response
from fastapi.routing import APIRoute
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    CollectorRegistry,
    Counter,
    Histogram,
    generate_latest,
)


@dataclass(frozen=True)
class HttpMetrics:
    registry: CollectorRegistry
    requests_total: Counter
    request_duration_seconds: Histogram


def create_metrics_registry() -> HttpMetrics:
    registry = CollectorRegistry()
    requests_total = Counter(
        "rag_http_requests_total",
        "Total HTTP requests handled by RAG services.",
        labelnames=("service", "route", "status"),
        registry=registry,
    )
    request_duration_seconds = Histogram(
        "rag_http_request_duration_seconds",
        "HTTP request duration in seconds.",
        labelnames=("service", "route"),
        registry=registry,
    )
    return HttpMetrics(
        registry=registry,
        requests_total=requests_total,
        request_duration_seconds=request_duration_seconds,
    )


def install_http_metrics(
    app: FastAPI,
    service_name: str,
    metrics: HttpMetrics | None = None,
) -> HttpMetrics:
    http_metrics = metrics or create_metrics_registry()
    app.state.http_metrics = http_metrics

    @app.middleware("http")
    async def http_metrics_middleware(request: Request, call_next: Any):
        started = time.perf_counter()
        status_code = 500
        try:
            response = await call_next(request)
            status_code = response.status_code
            return response
        finally:
            route = request.scope.get("route")
            route_template = route.path if isinstance(route, APIRoute) else "unmatched"
            elapsed = time.perf_counter() - started
            http_metrics.requests_total.labels(
                service=service_name,
                route=route_template,
                status=str(status_code),
            ).inc()
            http_metrics.request_duration_seconds.labels(
                service=service_name,
                route=route_template,
            ).observe(elapsed)

    @app.get("/metrics", include_in_schema=False)
    def metrics_endpoint() -> Response:
        return Response(
            content=generate_latest(http_metrics.registry),
            media_type=CONTENT_TYPE_LATEST,
        )

    return http_metrics

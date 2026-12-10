from fastapi import FastAPI
from fastapi.testclient import TestClient

from libs.ragcommon.metrics import install_http_metrics
from libs.ragcommon.service import (
    error_response,
    health_router,
    install_request_id_middleware,
)


def test_service_helpers_expose_health_errors_request_ids_and_route_metrics():
    readiness = {"ready": True}
    app = FastAPI()
    install_request_id_middleware(app, "test-service")
    install_http_metrics(app, "test-service")
    app.include_router(health_router("test-service", lambda: readiness["ready"]))

    @app.get("/records/{record_id}")
    def get_record(record_id: str):
        return {"record_id": record_id}

    with TestClient(app) as client:
        supplied = client.get(
            "/records/private-value",
            headers={"X-Request-ID": "req-test"},
        )
        assert supplied.status_code == 200
        assert supplied.headers["X-Request-ID"] == "req-test"

        generated = client.get("/health")
        assert generated.headers["X-Request-ID"]
        assert generated.json() == {"status": "ok", "service": "test-service"}

        readiness["ready"] = False
        unavailable = client.get("/health")
        assert unavailable.status_code == 503
        assert unavailable.json()["status"] == "not_ready"

        metrics = client.get("/metrics")
        assert metrics.status_code == 200
        route_metric = next(
            line
            for line in metrics.text.splitlines()
            if line.startswith("rag_http_requests_total{")
            and 'route="/records/{record_id}"' in line
        )
        assert 'service="test-service"' in route_metric
        assert 'status="200"' in route_metric
        assert 'route="/records/private-value"' not in metrics.text
        assert "rag_http_request_duration_seconds_count" in metrics.text


def test_error_response_has_shared_envelope():
    response = error_response(422, "bad_input", "Invalid request", "req-42")

    assert response.status_code == 422
    assert response.body == (
        b'{"code":"bad_input","message":"Invalid request","request_id":"req-42"}'
    )

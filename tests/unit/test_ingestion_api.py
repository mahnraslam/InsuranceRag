from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient

from services.ingestion.api import ApiDependencies, create_app


class FakeConnection:
    def __init__(self) -> None:
        self.commits = 0

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return None

    def commit(self) -> None:
        self.commits += 1


def _record(doc_key: str, digest: str):
    now = datetime.now(timezone.utc)
    return SimpleNamespace(
        doc_key=doc_key,
        sha256=digest,
        filename="policy.pdf",
        doc_version=1,
        active=False,
        status="claimed",
        failure_reason=None,
        chunk_count=None,
        collection=None,
        attempts=0,
        doc_type="home",
        created_at=now,
        updated_at=now,
    )


def _app(tmp_path, monkeypatch, *, publish=None, api_key="test-key", max_bytes=1024):
    import services.ingestion.api as module

    state = {"claim": ("policy", 1), "record": None, "released": []}

    def claim(connection, **kwargs):
        state["record"] = _record("policy", kwargs["sha256"])
        return state["claim"]

    monkeypatch.setattr(module, "claim_by_filename", claim)
    monkeypatch.setattr(
        module,
        "find_by_sha256",
        lambda connection, digest: state["record"],
    )
    monkeypatch.setattr(
        module,
        "release_claim",
        lambda connection, key, version: state["released"].append((key, version)),
    )
    monkeypatch.setattr(
        module,
        "list_documents",
        lambda *_: [state["record"]] if state["record"] else [],
    )
    monkeypatch.setattr(
        module,
        "get_document",
        lambda *_: state["record"],
    )
    published = []

    def publish_job(job):
        if publish:
            publish(job)
        published.append(job)

    deps = ApiDependencies(
        connection_factory=FakeConnection,
        publish_job=publish_job,
        raw_docs_path=tmp_path / "raw_docs",
        api_key=api_key,
        max_upload_bytes=max_bytes,
    )
    return create_app(deps=deps), state, published


def test_upload_queues_new_document_and_calculates_sha256(tmp_path, monkeypatch):
    app, state, published = _app(tmp_path, monkeypatch)
    content = b"valid or invalid; worker determines document validity"

    with TestClient(app) as client:
        response = client.post(
            "/v1/documents",
            headers={"X-API-Key": "test-key"},
            files={"file": ("home.pdf", content, "application/pdf")},
            data={"doc_type": "home"},
        )

    assert response.status_code == 202
    assert response.json()["status"] == "queued"
    assert response.json()["sha256"] == hashlib.sha256(content).hexdigest()
    assert published[0]["doc_key"] == "policy"
    assert Path(published[0]["raw_path"]).read_bytes() == content
    assert state["released"] == []


def test_duplicate_sha_returns_existing_record_without_publish(tmp_path, monkeypatch):
    app, state, published = _app(tmp_path, monkeypatch)
    state["claim"] = None
    content = b"already registered content"

    with TestClient(app) as client:
        response = client.post(
            "/v1/documents",
            headers={"X-API-Key": "test-key"},
            files={"file": ("renamed.pdf", content, "application/pdf")},
        )

    assert response.status_code == 200
    assert response.json()["status"] == "duplicate"
    assert published == []
    assert len(list((tmp_path / "raw_docs").glob("*.upload"))) == 1


def test_missing_or_wrong_api_key_is_rejected(tmp_path, monkeypatch):
    app, _, _ = _app(tmp_path, monkeypatch)

    with TestClient(app) as client:
        missing = client.get("/v1/documents")
        wrong = client.get("/v1/documents", headers={"X-API-Key": "wrong"})
        upload = client.post(
            "/v1/documents",
            headers={"X-API-Key": "wrong"},
            files={"file": ("policy.pdf", b"data", "application/pdf")},
        )

    assert missing.status_code == 401
    assert wrong.status_code == 401
    assert upload.status_code == 401


def test_queue_failure_releases_claim_and_raw_file(tmp_path, monkeypatch):
    def fail_publish(_):
        raise RuntimeError("RabbitMQ unavailable")

    app, state, published = _app(tmp_path, monkeypatch, publish=fail_publish)
    content = b"retryable upload"

    with TestClient(app) as client:
        response = client.post(
            "/v1/documents",
            headers={"X-API-Key": "test-key"},
            files={"file": ("policy.pdf", content, "application/pdf")},
        )

    assert response.status_code == 503
    assert response.json()["code"] == "queue_unavailable"
    assert state["released"] == [("policy", 1)]
    assert not list((tmp_path / "raw_docs").glob("*.upload"))
    assert published == []


def test_upload_limit_and_document_status_routes(tmp_path, monkeypatch):
    app, state, _ = _app(tmp_path, monkeypatch, max_bytes=3)
    state["record"] = _record("policy", "a" * 64)

    with TestClient(app) as client:
        too_large = client.post(
            "/v1/documents",
            headers={"X-API-Key": "test-key"},
            files={"file": ("policy.pdf", b"four", "application/pdf")},
        )
        listed = client.get("/v1/documents", headers={"X-API-Key": "test-key"})
        detail = client.get(
            "/v1/documents/policy",
            headers={"X-API-Key": "test-key"},
        )

    assert too_large.status_code == 413
    assert listed.json()["documents"][0]["doc_key"] == "policy"
    assert detail.json()["document"]["status"] == "claimed"

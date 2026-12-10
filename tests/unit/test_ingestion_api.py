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
        self.rollbacks = 0

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return None

    def commit(self) -> None:
        self.commits += 1

    def rollback(self) -> None:
        self.rollbacks += 1


def _record(
    doc_key: str,
    digest: str,
    *,
    status: str = "claimed",
    raw_path: str | None = None,
):
    now = datetime.now(timezone.utc)
    return SimpleNamespace(
        doc_key=doc_key,
        sha256=digest,
        filename="policy.pdf",
        doc_version=1,
        active=False,
        status=status,
        failure_reason=None,
        chunk_count=None,
        collection=None,
        attempts=0,
        raw_path=raw_path,
        doc_type="home",
        created_at=now,
        updated_at=now,
    )


def _app(tmp_path, monkeypatch, *, publish=None, api_key="test-key", max_bytes=1024):
    import services.ingestion.api as module

    state = {
        "claim": ("policy", 1),
        "record": None,
        "released": [],
        "requeued": [],
        "restored": [],
        "requeue_result": True,
        "committed_status": None,
        "connections": [],
    }

    class TrackingConnection(FakeConnection):
        def commit(self) -> None:
            super().commit()
            if state["record"] is not None:
                state["committed_status"] = state["record"].status

    def connection_factory():
        conn = TrackingConnection()
        state["connections"].append(conn)
        return conn

    def claim(connection, **kwargs):
        state["record"] = _record("policy", kwargs["sha256"])
        return state["claim"]

    def requeue(connection, key, version, **kwargs):
        state["requeued"].append((key, version, kwargs))
        if state["requeue_result"] and state["record"] is not None:
            state["record"].status = "claimed"
            state["record"].failure_reason = None
        return state["requeue_result"]

    def restore(connection, key, version, prev_status, prev_reason=None):
        state["restored"].append((key, version, prev_status, prev_reason))
        if state["record"] is not None:
            state["record"].status = prev_status
            state["record"].failure_reason = prev_reason
        return True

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
    monkeypatch.setattr(module, "requeue_document", requeue)
    monkeypatch.setattr(module, "restore_retry_claim", restore)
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
        connection_factory=connection_factory,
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


def test_retry_failed_document_requeues_original_raw_file(tmp_path, monkeypatch):
    app, state, published = _app(tmp_path, monkeypatch)
    raw_dir = tmp_path / "raw_docs"
    raw_dir.mkdir(parents=True, exist_ok=True)
    digest = "a" * 64
    raw_file = raw_dir / f"{digest}.upload"
    raw_file.write_bytes(b"%PDF-1.4")
    state["record"] = _record("policy", digest, status="failed", raw_path=str(raw_file))

    with TestClient(app) as client:
        response = client.post(
            "/v1/documents/policy/retry",
            headers={"X-API-Key": "test-key"},
        )

    assert response.status_code == 202
    assert response.json()["status"] == "queued"
    assert response.json()["doc_key"] == "policy"
    assert len(published) == 1
    assert published[0]["raw_path"] == str(raw_file)
    assert published[0]["sha256"] == digest
    assert state["requeued"][0][0:2] == ("policy", 1)
    assert state["connections"][-1].commits == 1
    assert state["connections"][-1].rollbacks == 0


def test_retry_rejects_missing_raw_file(tmp_path, monkeypatch):
    app, state, published = _app(tmp_path, monkeypatch)
    missing_path = tmp_path / "raw_docs" / ("b" * 64 + ".upload")
    state["record"] = _record("policy", "b" * 64, status="failed", raw_path=str(missing_path))

    with TestClient(app) as client:
        response = client.post(
            "/v1/documents/policy/retry",
            headers={"X-API-Key": "test-key"},
        )

    assert response.status_code == 409
    assert response.json()["code"] == "raw_file_missing"
    assert published == []
    assert state["requeued"] == []


def test_retry_rejects_invalid_and_active_processing_statuses(tmp_path, monkeypatch):
    app, state, published = _app(tmp_path, monkeypatch)
    raw_dir = tmp_path / "raw_docs"
    raw_dir.mkdir(parents=True, exist_ok=True)
    raw_file = raw_dir / ("c" * 64 + ".upload")
    raw_file.write_bytes(b"%PDF-1.4")

    with TestClient(app) as client:
        unauth = client.post("/v1/documents/policy/retry")
        assert unauth.status_code == 401

        state["record"] = _record("policy", "c" * 64, status="indexed", raw_path=str(raw_file))
        indexed = client.post(
            "/v1/documents/policy/retry",
            headers={"X-API-Key": "test-key"},
        )
        assert indexed.status_code == 409
        assert indexed.json()["code"] == "invalid_status"

        state["record"] = _record("policy", "c" * 64, status="processing", raw_path=str(raw_file))
        active_proc = client.post(
            "/v1/documents/policy/retry",
            headers={"X-API-Key": "test-key"},
        )
        assert active_proc.status_code == 409
        assert active_proc.json()["code"] == "document_processing"

        state["requeue_result"] = False
        not_stale_yet = client.post(
            "/v1/documents/policy/retry?allow_stale_processing=true",
            headers={"X-API-Key": "test-key"},
        )
        assert not_stale_yet.status_code == 409
        assert not_stale_yet.json()["code"] == "invalid_status"

        state["requeue_result"] = True
        stale_proc = client.post(
            "/v1/documents/policy/retry?allow_stale_processing=true",
            headers={"X-API-Key": "test-key"},
        )
        assert stale_proc.status_code == 202

    assert len(published) == 1


def test_retry_commits_claimed_before_worker_consumes_on_publish(tmp_path, monkeypatch):
    seen_by_worker = []

    def simulate_immediate_worker_consume(job):
        seen_by_worker.append((job["doc_key"], state["committed_status"]))

    app, state, published = _app(
        tmp_path,
        monkeypatch,
        publish=simulate_immediate_worker_consume,
    )
    raw_dir = tmp_path / "raw_docs"
    raw_dir.mkdir(parents=True, exist_ok=True)
    raw_file = raw_dir / ("e" * 64 + ".upload")
    raw_file.write_bytes(b"%PDF-1.4")
    state["record"] = _record("policy", "e" * 64, status="failed", raw_path=str(raw_file))
    state["committed_status"] = "failed"

    with TestClient(app) as client:
        response = client.post(
            "/v1/documents/policy/retry",
            headers={"X-API-Key": "test-key"},
        )

    assert response.status_code == 202
    assert seen_by_worker == [("policy", "claimed")]
    assert len(published) == 1


def test_retry_restores_previous_status_on_queue_publish_failure(tmp_path, monkeypatch):
    def fail_publish(_):
        raise RuntimeError("RabbitMQ unavailable")

    app, state, published = _app(tmp_path, monkeypatch, publish=fail_publish)
    raw_dir = tmp_path / "raw_docs"
    raw_dir.mkdir(parents=True, exist_ok=True)
    raw_file = raw_dir / ("d" * 64 + ".upload")
    raw_file.write_bytes(b"%PDF-1.4")
    state["record"] = _record("policy", "d" * 64, status="failed", raw_path=str(raw_file))
    state["record"].failure_reason = "old error"

    with TestClient(app) as client:
        response = client.post(
            "/v1/documents/policy/retry",
            headers={"X-API-Key": "test-key"},
        )

    assert response.status_code == 503
    assert response.json()["code"] == "queue_unavailable"
    assert published == []
    assert state["restored"] == [("policy", 1, "failed", "old error")]
    assert state["committed_status"] == "failed"
    assert state["connections"][-1].commits == 2

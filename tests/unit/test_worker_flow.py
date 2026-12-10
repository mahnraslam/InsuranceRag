from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from services.ingestion.chunker import DocumentChunk
from services.ingestion.errors import CorruptPdfError, PermanentIngestionError
from services.ingestion.worker import IngestionJob, IngestionWorker, WorkerDependencies


class FakeConnection:
    def __init__(self) -> None:
        self.commits = 0

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return None

    def commit(self) -> None:
        self.commits += 1


class FakeEmbedding:
    def embed(self, texts: list[str], input_type: str) -> list[list[float]]:
        assert input_type == "document"
        return [[1.0] + [0.0] * 383 for _ in texts]


class FakeChannel:
    def __init__(self, publish_result: bool = True) -> None:
        self.publish_result = publish_result
        self.published = []
        self.acked = []
        self.nacked = []

    def basic_publish(self, **kwargs):
        self.published.append(kwargs)
        return self.publish_result

    def basic_ack(self, **kwargs):
        self.acked.append(kwargs)

    def basic_nack(self, **kwargs):
        self.nacked.append(kwargs)


def _job(raw_path: Path) -> IngestionJob:
    return IngestionJob(
        job_id="job-1",
        doc_key="home-policy",
        doc_version=1,
        sha256="a" * 64,
        filename="Home Policy.pdf",
        raw_path=str(raw_path),
        doc_type="home",
        metadata={},
    )


def _worker(raw_dir: Path, **overrides) -> IngestionWorker:
    raw_dir.mkdir(parents=True, exist_ok=True)
    source = raw_dir / "policy.pdf"
    source.write_bytes(b"test")
    values = {
        "connection_factory": FakeConnection,
        "qdrant": object(),
        "embedding_client": FakeEmbedding(),
        "raw_docs_path": raw_dir,
        "chunk_size": 512,
        "chunk_overlap": 10,
        "embedding_batch_size": 8,
        "parse": lambda path: object(),
        "clean": lambda document: object(),
        "chunk": lambda *args, **kwargs: [
            DocumentChunk("Home Policy > coverage\nFire covered", 1, 1, "coverage", 0)
        ],
        "count_tokens": lambda text: len(text.split()),
        "index": lambda *args, **kwargs: ["point-1"],
        "set_active": lambda *args, **kwargs: None,
        "ensure_collection": lambda *args, **kwargs: "policies__c512_o10",
    }
    values.update(overrides)
    return IngestionWorker(WorkerDependencies(**values)), source


def test_worker_indexes_document_and_sets_active_payload(tmp_path, monkeypatch):
    import services.ingestion.worker as module

    raw_dir = tmp_path / "raw_docs"
    events: list[tuple] = []
    record = SimpleNamespace(status="claimed", collection=None, active=False)
    monkeypatch.setattr(module, "get_document", lambda *_: record)
    monkeypatch.setattr(module, "mark_processing", lambda *_: events.append(("processing",)))
    monkeypatch.setattr(
        module,
        "mark_indexed",
        lambda *args: (
            events.append(("indexed", args[3], args[4])),
            setattr(record, "status", "indexed"),
            setattr(record, "collection", args[4]),
        ),
    )
    monkeypatch.setattr(
        module,
        "list_document_versions",
        lambda *_: [SimpleNamespace(active=False, doc_version=1, collection="policies__c512_o10")],
    )
    monkeypatch.setattr(
        module,
        "supersede_previous",
        lambda *_: events.append(("superseded",)),
    )

    worker, source = _worker(raw_dir)
    result = worker.process_job(_job(source))

    assert result == "indexed"
    assert events[0] == ("processing",)
    assert events[1] == ("indexed", 1, "policies__c512_o10")
    assert events[2] == ("superseded",)
    assert worker.ingestion_metrics.chunks_total._value.get() == 1
    assert worker.ingestion_metrics.documents_total.labels(status="indexed")._value.get() == 1


@pytest.mark.req("R06.a")
def test_permanent_parser_failure_is_persisted_without_retry(tmp_path, monkeypatch):
    import services.ingestion.worker as module

    raw_dir = tmp_path / "raw_docs"
    failed: list[str] = []
    record = SimpleNamespace(status="claimed", collection=None)
    monkeypatch.setattr(module, "get_document", lambda *_: record)
    monkeypatch.setattr(module, "mark_processing", lambda *_: None)
    monkeypatch.setattr(
        module,
        "mark_failed",
        lambda connection, key, version, reason: failed.append(reason),
    )

    def parse(_):
        raise CorruptPdfError("bad pdf")

    worker, source = _worker(raw_dir, parse=parse)
    assert worker.process_job(_job(source)) == "failed"
    assert failed == ["bad pdf"]


@pytest.mark.req("R06.b")
def test_transient_job_failure_is_retried_then_dead_lettered(tmp_path, monkeypatch):
    worker, source = _worker(tmp_path / "raw_docs")
    monkeypatch.setattr(
        worker,
        "process_job",
        lambda _: (_ for _ in ()).throw(RuntimeError("temporary")),
    )
    payload = {
        "job_id": "job-1",
        "doc_key": "home-policy",
        "doc_version": 1,
        "sha256": "a" * 64,
        "filename": "Home Policy.pdf",
        "raw_path": str(source),
    }
    method = SimpleNamespace(delivery_tag=7)
    properties = SimpleNamespace(headers={"attempts": 2})
    channel = FakeChannel()

    worker.on_delivery(channel, method, properties, json.dumps(payload).encode())

    assert channel.published[0]["routing_key"] == "ingestion.dlq"
    assert channel.published[0]["properties"].headers["attempts"] == 3
    assert channel.acked == [{"delivery_tag": 7}]
    assert channel.nacked == []


def test_worker_requeues_if_retry_publish_fails(tmp_path, monkeypatch):
    worker, source = _worker(tmp_path / "raw_docs")
    monkeypatch.setattr(
        worker,
        "process_job",
        lambda _: (_ for _ in ()).throw(RuntimeError("temporary")),
    )
    payload = {
        "job_id": "job-1",
        "doc_key": "home-policy",
        "doc_version": 1,
        "sha256": "a" * 64,
        "filename": "Home Policy.pdf",
        "raw_path": str(source),
    }
    channel = FakeChannel(publish_result=False)
    worker.on_delivery(
        channel,
        SimpleNamespace(delivery_tag=8),
        SimpleNamespace(headers={}),
        json.dumps(payload).encode(),
    )

    assert channel.nacked == [{"delivery_tag": 8, "requeue": True}]
    assert channel.acked == []


def test_job_payload_rejects_missing_required_fields():
    with pytest.raises(PermanentIngestionError):
        IngestionJob.from_payload({})


def test_worker_skips_already_failed_document_idempotently(tmp_path, monkeypatch):
    worker, source = _worker(tmp_path / "raw_docs")
    monkeypatch.setattr(
        "services.ingestion.worker.get_document",
        lambda *_: SimpleNamespace(status="failed", active=False, collection=None),
    )

    def _should_not_run(*_):
        raise AssertionError("failed document should not be reprocessed")

    monkeypatch.setattr("services.ingestion.worker.mark_processing", _should_not_run)

    assert worker.process_job(_job(source)) == "failed"

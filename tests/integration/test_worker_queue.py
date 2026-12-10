from __future__ import annotations

import json
import os
import uuid
from pathlib import Path

import pika
import pytest

from services.ingestion.worker import IngestionWorker, WorkerDependencies


@pytest.mark.integration
@pytest.mark.req("R06.b")
def test_transient_job_is_persistently_routed_to_dead_letter_queue(monkeypatch, tmp_path):
    url = os.getenv("TEST_RABBITMQ_URL")
    if not url:
        pytest.skip("Set TEST_RABBITMQ_URL to run RabbitMQ worker integration checks")

    import services.ingestion.worker as module

    suffix = uuid.uuid4().hex
    input_queue = f"worker-test-{suffix}-input"
    output_queue = f"worker-test-{suffix}-dlq"
    connection = pika.BlockingConnection(pika.URLParameters(url))
    channel = connection.channel()
    channel.confirm_delivery()
    channel.queue_declare(queue=input_queue, exclusive=True, auto_delete=True)
    channel.queue_declare(queue=output_queue, exclusive=True, auto_delete=True)
    monkeypatch.setattr(module, "DLQ_QUEUE", output_queue)
    monkeypatch.setattr(module, "MAX_ATTEMPTS", 1)

    worker = IngestionWorker(
        WorkerDependencies(
            connection_factory=lambda: None,
            qdrant=object(),
            embedding_client=object(),
            raw_docs_path=Path(tmp_path),
            chunk_size=512,
            chunk_overlap=10,
            embedding_batch_size=8,
        )
    )
    monkeypatch.setattr(
        worker,
        "process_job",
        lambda _: (_ for _ in ()).throw(RuntimeError("temporary embedding failure")),
    )
    payload = {
        "job_id": suffix,
        "doc_key": f"worker-test-{suffix}",
        "doc_version": 1,
        "sha256": "a" * 64,
        "filename": "worker-test.pdf",
        "raw_path": str(Path(tmp_path) / "worker-test.upload"),
    }

    try:
        channel.basic_publish(
            exchange="",
            routing_key=input_queue,
            body=json.dumps(payload),
            properties=pika.BasicProperties(
                content_type="application/json",
                delivery_mode=2,
                headers={},
            ),
            mandatory=True,
        )
        method, properties, body = channel.basic_get(
            queue=input_queue,
            auto_ack=False,
        )
        assert method is not None
        worker.on_delivery(channel, method, properties, body)

        dead_letter_method, dead_letter_properties, dead_letter_body = channel.basic_get(
            queue=output_queue,
            auto_ack=False,
        )
        assert dead_letter_method is not None
        assert json.loads(dead_letter_body) == payload
        assert dead_letter_properties.headers["attempts"] == 1
        assert "temporary embedding failure" in dead_letter_properties.headers["last_error"]
        channel.basic_ack(delivery_tag=dead_letter_method.delivery_tag)
        assert channel.basic_get(queue=input_queue, auto_ack=True)[0] is None
    finally:
        channel.queue_delete(queue=input_queue)
        channel.queue_delete(queue=output_queue)
        connection.close()

import json
from pathlib import Path


def test_rabbitmq_definitions_include_retry_and_dlq():
    path = (
        Path(__file__).resolve().parents[2]
        / "deploy"
        / "rabbitmq"
        / "definitions.json"
    )
    definitions = json.loads(path.read_text(encoding="utf-8"))
    queue_names = {queue["name"] for queue in definitions["queues"]}
    assert {"ingestion.jobs", "ingestion.retry", "ingestion.dlq"} <= queue_names

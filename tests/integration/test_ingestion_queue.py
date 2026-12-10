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
    queues = {queue["name"]: queue for queue in definitions["queues"]}
    queue_names = set(queues)
    assert {"ingestion.jobs", "ingestion.retry", "ingestion.dlq"} <= queue_names
    retry_arguments = queues["ingestion.retry"]["arguments"]
    assert retry_arguments["x-message-ttl"] == 5000
    assert retry_arguments["x-dead-letter-routing-key"] == "ingestion.jobs"
    assert queues["ingestion.jobs"]["arguments"] == {}
    assert queues["ingestion.dlq"]["durable"] is True

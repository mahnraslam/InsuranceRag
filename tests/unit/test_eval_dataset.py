import json


def test_dataset_records_have_required_shape(tmp_path):
    path = tmp_path / "questions.jsonl"
    path.write_text(
        json.dumps(
            {
                "id": "q1",
                "category": "simple_factual",
                "question": "Is X covered?",
                "answer": "Verify against source",
                "reference_contexts": [],
            }
        )
        + "\n",
        encoding="utf-8",
    )
    record = json.loads(path.read_text(encoding="utf-8").splitlines()[0])
    assert set(record) >= {
        "id",
        "category",
        "question",
        "answer",
        "reference_contexts",
    }

import json


def test_manifest_schema(tmp_path):
    manifest = tmp_path / "manifest.json"
    manifest.write_text(
        json.dumps({"snapshot": "unconfirmed", "documents": []}),
        encoding="utf-8",
    )
    payload = json.loads(manifest.read_text(encoding="utf-8"))
    assert "snapshot" in payload
    assert isinstance(payload["documents"], list)

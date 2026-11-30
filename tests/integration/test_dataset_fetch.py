import json
from pathlib import Path


def test_dataset_manifest_is_present_and_explicitly_unconfirmed():
    manifest = (
        Path(__file__).resolve().parents[2] / "data" / "manifest.json"
    )
    payload = json.loads(manifest.read_text(encoding="utf-8"))
    assert payload["snapshot"] == "unconfirmed"
    assert isinstance(payload["documents"], list)

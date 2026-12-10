import hashlib
import json
from pathlib import Path

import pytest

from tools.fetch_dataset import verify


@pytest.mark.req("R12.b")
def test_dataset_manifest_is_present_and_names_the_snapshot():
    manifest = (
        Path(__file__).resolve().parents[2] / "data" / "manifest.json"
    )
    payload = json.loads(manifest.read_text(encoding="utf-8"))
    assert payload["snapshot"] == "UBL policy wordings"
    documents = payload["documents"]
    assert len(documents) == 5
    assert all(document.get("doc_type") for document in documents)
    assert all(document.get("size", 0) > 0 for document in documents)


@pytest.mark.req("R12.b")
def test_manifest_inventory_sizes_match_downloaded_documents():
    root = Path(__file__).resolve().parents[2]
    manifest_path = root / "data" / "manifest.json"
    payload = json.loads(manifest_path.read_text(encoding="utf-8"))

    for document in payload["documents"]:
        file_path = manifest_path.parent / document["path"]
        content = file_path.read_bytes()
        assert len(content) == document["size"]
        assert hashlib.sha256(content).hexdigest() == document["sha256"]
        assert document["doc_type"]


def test_dataset_manifest_hashes_verify_against_snapshot(capsys):
    root = Path(__file__).resolve().parents[2]
    manifest_path = root / "data" / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    result = verify(manifest, manifest_path)

    assert result == 0
    assert "5 PDF(s) verified" in capsys.readouterr().out

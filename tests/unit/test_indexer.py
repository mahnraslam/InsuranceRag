from __future__ import annotations

from services.ingestion.chunker import DocumentChunk
from services.ingestion.indexer import index_chunks, set_active


class FakeQdrant:
    def __init__(self) -> None:
        self.batches = []
        self.payload_updates = []

    def upsert(self, **kwargs) -> None:
        self.batches.append(kwargs)

    def set_payload(self, **kwargs) -> None:
        self.payload_updates.append(kwargs)


def test_indexer_uses_deterministic_ids_and_required_inactive_payload():
    client = FakeQdrant()
    chunks = [
        DocumentChunk("policy title > coverage\ncovered", 2, 2, "coverage", 0),
        DocumentChunk("policy title > exclusions\nexcluded", 3, 3, "exclusions", 1),
    ]
    vectors = [[0.0] * 384, [0.1] * 384]

    ids = index_chunks(
        client,
        "policies__c512_o10",
        chunks,
        vectors,
        doc_key="motor-policy",
        doc_version=2,
        sha256="a" * 64,
        doc_type="motor",
        batch_size=1,
    )
    duplicate_ids = index_chunks(
        client,
        "policies__c512_o10",
        chunks,
        vectors,
        doc_key="motor-policy",
        doc_version=2,
        sha256="a" * 64,
        doc_type="motor",
    )

    assert ids == duplicate_ids
    assert len(set(ids)) == 2
    assert [len(batch["points"]) for batch in client.batches] == [1, 1, 2]
    point = client.batches[0]["points"][0]
    assert point.id == ids[0]
    assert point.vector == {"dense": vectors[0]}
    assert point.payload == {
        "doc_id": "motor-policy",
        "doc_key": "motor-policy",
        "doc_version": 2,
        "page": 2,
        "page_end": 2,
        "section": "coverage",
        "chunk_index": 0,
        "text": "policy title > coverage\ncovered",
        "active": False,
        "sha256": "a" * 64,
        "doc_type": "motor",
    }


def test_set_active_updates_only_matching_document_version():
    client = FakeQdrant()

    set_active(client, "policies__c512_o10", "motor-policy", 2, True)

    assert client.payload_updates[0]["payload"] == {"active": True}
    selector = client.payload_updates[0]["points"]
    assert len(selector.must) == 2


def test_indexer_validates_vector_count_dimensions_and_batch_size():
    client = FakeQdrant()
    chunk = DocumentChunk("policy > coverage\ntext", 1, 1, "coverage", 0)
    options = {
        "doc_key": "policy",
        "doc_version": 1,
        "sha256": "b" * 64,
        "doc_type": "policy",
    }

    try:
        index_chunks(client, "collection", [chunk], [], **options)
    except ValueError as exc:
        assert "counts must match" in str(exc)
    else:
        raise AssertionError("Mismatched vector count was accepted")

    try:
        index_chunks(client, "collection", [chunk], [[0.0]], **options)
    except ValueError as exc:
        assert "384" in str(exc)
    else:
        raise AssertionError("Invalid vector dimensions were accepted")

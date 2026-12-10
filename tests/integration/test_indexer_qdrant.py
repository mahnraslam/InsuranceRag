from __future__ import annotations

import os
import uuid

import pytest
from qdrant_client import QdrantClient
from qdrant_client.http import models

from services.ingestion.chunker import DocumentChunk
from services.ingestion.indexer import index_chunks, set_active


@pytest.mark.integration
@pytest.mark.req("R03.a")
@pytest.mark.req("R03.b")
def test_indexer_upserts_points_with_metadata_and_stable_ids():
    url = os.getenv("TEST_QDRANT_URL")
    if not url:
        pytest.skip("Set TEST_QDRANT_URL to run Qdrant indexer integration checks")
    client = QdrantClient(url=url, timeout=60)
    collection = "policies__c512_o10"
    existing = {item.name for item in client.get_collections().collections}
    if collection not in existing:
        client.close()
        pytest.skip("Initialize the P1 policies__c512_o10 collection first")
    doc_key = f"p3-doc-{uuid.uuid4().hex}"
    sha256 = uuid.uuid4().hex * 2
    initial_count = client.count(collection_name=collection, exact=True).count

    chunks = [
        DocumentChunk(
            "Home policy > coverage\nFire damage is covered.",
            4,
            4,
            "coverage",
            0,
        ),
        DocumentChunk(
            "Home policy > exclusions\nFlood damage is excluded.",
            5,
            5,
            "exclusions",
            1,
        ),
    ]
    vectors = [[1.0] + [0.0] * 383, [0.0, 1.0] + [0.0] * 382]
    ids = []

    try:
        ids = index_chunks(
            client,
            collection,
            chunks,
            vectors,
            doc_key=doc_key,
            doc_version=1,
            sha256=sha256,
            doc_type="home",
        )
        repeated_ids = index_chunks(
            client,
            collection,
            chunks,
            vectors,
            doc_key=doc_key,
            doc_version=1,
            sha256=sha256,
            doc_type="home",
        )

        assert repeated_ids == ids
        assert client.count(collection_name=collection, exact=True).count == initial_count + 2
        points = client.retrieve(
            collection_name=collection,
            ids=ids,
            with_payload=True,
            with_vectors=True,
        )
        by_id = {point.id: point for point in points}
        assert by_id[ids[0]].payload == {
            "doc_id": doc_key,
            "doc_key": doc_key,
            "doc_version": 1,
            "page": 4,
            "page_end": 4,
            "section": "coverage",
            "chunk_index": 0,
            "text": chunks[0].text,
            "active": False,
            "sha256": sha256,
            "doc_type": "home",
        }
        assert by_id[ids[0]].vector["dense"] == vectors[0]
        set_active(client, collection, doc_key, 1, True)
        active = client.retrieve(
            collection_name=collection,
            ids=ids[:1],
            with_payload=True,
        )
        assert active[0].payload["active"] is True
    finally:
        if ids:
            client.delete(
                collection_name=collection,
                points_selector=models.PointIdsList(points=ids),
                wait=True,
            )
        client.close()

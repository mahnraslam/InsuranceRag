from __future__ import annotations

from collections.abc import Sequence

from qdrant_client import QdrantClient
from qdrant_client.http import models

from libs.ragcommon.qdrant import point_id
from services.ingestion.chunker import DocumentChunk

DEFAULT_UPSERT_BATCH_SIZE = 64


def index_chunks(
    client: QdrantClient,
    collection: str,
    chunks: Sequence[DocumentChunk],
    vectors: Sequence[Sequence[float]],
    *,
    doc_key: str,
    doc_version: int,
    sha256: str,
    doc_type: str,
    batch_size: int = DEFAULT_UPSERT_BATCH_SIZE,
) -> list[str]:
    if len(chunks) != len(vectors):
        raise ValueError("chunk and vector counts must match")
    if batch_size < 1:
        raise ValueError("batch_size must be positive")

    ids = [
        point_id(doc_key, sha256, chunk.chunk_index)
        for chunk in chunks
    ]
    for offset in range(0, len(chunks), batch_size):
        batch_chunks = chunks[offset : offset + batch_size]
        batch_vectors = vectors[offset : offset + batch_size]
        points = []
        batch_ids = ids[offset : offset + len(batch_chunks)]
        for chunk, vector, identifier in zip(
            batch_chunks,
            batch_vectors,
            batch_ids,
            strict=True,
        ):
            if len(vector) != 384:
                raise ValueError(
                    f"Expected 384 vector dimensions, received {len(vector)}"
                )
            points.append(
                models.PointStruct(
                    id=identifier,
                    vector={"dense": list(vector)},
                    payload={
                        "doc_id": doc_key,
                        "doc_key": doc_key,
                        "doc_version": doc_version,
                        "page": chunk.page,
                        "page_end": chunk.page_end,
                        "section": chunk.section,
                        "chunk_index": chunk.chunk_index,
                        "text": chunk.text,
                        "active": False,
                        "sha256": sha256,
                        "doc_type": doc_type,
                    },
                )
            )
        client.upsert(collection_name=collection, points=points, wait=True)
    return ids


def set_active(
    client: QdrantClient,
    collection: str,
    doc_key: str,
    version: int,
    active: bool,
) -> None:
    client.set_payload(
        collection_name=collection,
        payload={"active": active},
        points=models.Filter(
            must=[
                models.FieldCondition(
                    key="doc_key",
                    match=models.MatchValue(value=doc_key),
                ),
                models.FieldCondition(
                    key="doc_version",
                    match=models.MatchValue(value=version),
                ),
            ]
        ),
        wait=True,
    )

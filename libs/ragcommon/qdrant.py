from __future__ import annotations

from qdrant_client import QdrantClient
from qdrant_client.http import models

DEFAULT_DENSE_DIMENSIONS = 384
LIVE_ALIAS = "policies_live"


def collection_name(size: int, overlap: int) -> str:
    if size not in (256, 512) or overlap not in (0, 10, 20):
        raise ValueError("unsupported chunk configuration")
    return f"policies__c{size}_o{overlap}"


def ensure_collection(
    client: QdrantClient,
    size: int = 512,
    overlap: int = 10,
) -> str:
    name = collection_name(size, overlap)
    existing = {item.name for item in client.get_collections().collections}
    if name not in existing:
        return create_collection(client, name, size, overlap)

    info = client.get_collection(name)
    vectors = info.config.params.vectors
    sparse = info.config.params.sparse_vectors or {}
    if not isinstance(vectors, dict) or "dense" not in vectors:
        raise RuntimeError(f"Collection {name!r} has no named dense vector")
    if vectors["dense"].size != DEFAULT_DENSE_DIMENSIONS:
        raise RuntimeError(
            f"Collection {name!r} has dense dimensions {vectors['dense'].size}; "
            f"expected {DEFAULT_DENSE_DIMENSIONS}"
        )
    if "sparse" not in sparse:
        raise RuntimeError(
            f"Collection {name!r} has no reserved sparse vector; "
            "create and reindex into a replacement collection"
        )
    return name


def create_collection(
    client: QdrantClient,
    name: str,
    size: int,
    overlap: int,
) -> str:
    base_name = collection_name(size, overlap)
    if name != base_name and not name.startswith(f"{base_name}__"):
        raise ValueError("collection name must identify its chunk configuration")
    client.create_collection(
        collection_name=name,
        vectors_config={
            "dense": models.VectorParams(
                size=DEFAULT_DENSE_DIMENSIONS,
                distance=models.Distance.COSINE,
            )
        },
        sparse_vectors_config={
            "sparse": models.SparseVectorParams(
                index=models.SparseIndexParams(on_disk=False),
                modifier=models.Modifier.IDF,
            )
        },
        shard_number=3,
        replication_factor=2,
        write_consistency_factor=1,
        hnsw_config=models.HnswConfigDiff(m=16, ef_construct=128),
    )
    return name


def set_live_alias(client: QdrantClient, collection: str) -> None:
    aliases = {
        alias.alias_name: alias.collection_name
        for alias in client.get_aliases().aliases
    }
    current = aliases.get(LIVE_ALIAS)
    if current == collection:
        return
    operations: list[models.AliasOperations] = []
    if current is not None:
        operations.append(
            models.DeleteAliasOperation(
                delete_alias=models.DeleteAlias(alias_name=LIVE_ALIAS)
            )
        )
    operations.append(
        models.CreateAliasOperation(
            create_alias=models.CreateAlias(
                alias_name=LIVE_ALIAS,
                collection_name=collection,
            )
        )
    )
    client.update_collection_aliases(change_aliases_operations=operations)


def point_id(doc_key: str, sha256: str, chunk_index: int) -> str:
    import uuid

    return str(
        uuid.uuid5(
            uuid.NAMESPACE_URL,
            f"{doc_key}:{sha256}:{chunk_index}",
        )
    )

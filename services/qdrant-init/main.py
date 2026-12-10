from __future__ import annotations

import os
import time

from qdrant_client import QdrantClient
from qdrant_client.http import models


def wait_for_qdrant(client: QdrantClient) -> None:
    for _ in range(60):
        try:
            client.get_collections()
            return
        except Exception:
            time.sleep(1)
    raise RuntimeError("Qdrant did not become ready")


def main() -> None:
    url = os.getenv("QDRANT_URL", "http://qdrant-node1:6333")
    client = QdrantClient(url=url)
    wait_for_qdrant(client)

    collection = "policies__c512_o10"
    if collection not in {item.name for item in client.get_collections().collections}:
        client.create_collection(
            collection_name=collection,
            vectors_config={
                "dense": models.VectorParams(
                    size=384,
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
    else:
        collection_info = client.get_collection(collection)
        sparse_vectors = collection_info.config.params.sparse_vectors or {}
        if "sparse" not in sparse_vectors:
            raise RuntimeError(
                f"Collection {collection!r} exists without the reserved sparse vector. "
                "Create a replacement collection and switch the live alias after reindexing."
            )

    aliases = {alias.alias_name: alias.collection_name for alias in client.get_aliases().aliases}
    if aliases.get("policies_live") != collection:
        client.update_collection_aliases(
            change_aliases_operations=[
                models.CreateAliasOperation(
                    create_alias=models.CreateAlias(
                        alias_name="policies_live",
                        collection_name=collection,
                    )
                )
            ]
        )
    print("qdrant init: PASS")


if __name__ == "__main__":
    main()

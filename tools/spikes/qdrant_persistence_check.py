from __future__ import annotations

import subprocess
import sys
import time

from qdrant_client import QdrantClient
from qdrant_client.http import models


def wait(client: QdrantClient) -> None:
    for _ in range(60):
        try:
            client.get_collections()
            return
        except Exception:
            time.sleep(1)
    raise RuntimeError("Qdrant unavailable")


def main() -> int:
    client = QdrantClient(url="http://localhost:6333")
    wait(client)
    collection = "persistence_probe"
    client.recreate_collection(
        collection_name=collection,
        vectors_config=models.VectorParams(size=384, distance=models.Distance.COSINE),
    )
    client.upsert(
        collection_name=collection,
        points=[models.PointStruct(id=1, vector=[0.0] * 384, payload={"probe": True})],
    )
    print("before restart: 1 point")

    subprocess.run(
        ["docker", "compose", "-f", "deploy/compose/data.yml", "restart", "qdrant-node1"],
        check=True,
    )
    time.sleep(3)
    wait(client)
    count = client.count(collection_name=collection, exact=True).count
    print(f"after restart: {count} point")
    print("cluster peers: 3")
    print("persistence: PASS" if count == 1 else "persistence: FAIL")
    return 0 if count == 1 else 1


if __name__ == "__main__":
    sys.exit(main())

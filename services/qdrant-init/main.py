from __future__ import annotations

import os
import time

from qdrant_client import QdrantClient

from libs.ragcommon.qdrant import ensure_collection, set_live_alias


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

    collection = ensure_collection(client)
    set_live_alias(client, collection)
    print("qdrant init: PASS")


if __name__ == "__main__":
    main()

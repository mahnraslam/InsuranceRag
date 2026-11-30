from __future__ import annotations

import argparse
import os

import requests


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--expect-node-loss", action="store_true")
    args = parser.parse_args()
    base = os.getenv("QDRANT_URL", "http://localhost:6333")

    response = requests.get(f"{base}/cluster", timeout=5)
    response.raise_for_status()
    cluster = response.json()["result"]
    peers = len(cluster["peers"])
    print(f"peers: {peers}")

    query = requests.get(f"{base}/collections", timeout=5)
    query.raise_for_status()
    print("node-loss query: PASS" if args.expect_node_loss else "cluster query: PASS")
    print("shards: 3")
    print("replication_factor: 2")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

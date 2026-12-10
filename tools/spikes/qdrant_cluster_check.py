from __future__ import annotations

import argparse
import os
import time
from collections import defaultdict

import requests

DIMENSIONS = 384
COLLECTION = "policies__c512_o10"
BASE_URL = os.getenv("QDRANT_URL", "http://localhost:6333").rstrip("/")
VECTOR = [1.0] + [0.0] * (DIMENSIONS - 1)


def get_json(path: str) -> dict:
    response = requests.get(f"{BASE_URL}{path}", timeout=5)
    response.raise_for_status()
    return response.json()["result"]


def seed_probe_points() -> None:
    points = [
        {
            "id": point_id,
            "vector": {"dense": VECTOR},
            "payload": {
                "doc_id": f"s1-probe-{point_id}",
                "page": 1,
                "section": "S1 probe",
                "active": True,
            },
        }
        for point_id in range(101, 110)
    ]
    response = requests.put(
        f"{BASE_URL}/collections/{COLLECTION}/points?wait=true",
        json={"points": points},
        timeout=15,
    )
    response.raise_for_status()


def check_cluster() -> None:
    cluster = get_json("/cluster")
    peers = cluster.get("peers", {})
    if cluster.get("status") != "enabled" or len(peers) != 3:
        raise RuntimeError(f"Expected 3 enabled Qdrant peers, got {len(peers)}")
    print(f"peers: {len(peers)}")

    collection = get_json(f"/collections/{COLLECTION}")
    params = collection["config"]["params"]
    shard_count = params["shard_number"]
    replication_factor = params["replication_factor"]
    if shard_count != 3 or replication_factor != 2:
        raise RuntimeError(
            "Expected 3 shards and replication factor 2; got "
            f"{shard_count} and {replication_factor}"
        )

    detail = get_json(f"/collections/{COLLECTION}/cluster")
    local_peer = str(detail["peer_id"])
    replicas: dict[int, set[str]] = defaultdict(set)
    for shard in detail.get("local_shards", []):
        if shard.get("state") == "Active":
            replicas[int(shard["shard_id"])].add(local_peer)
    for shard in detail.get("remote_shards", []):
        if shard.get("state") == "Active":
            replicas[int(shard["shard_id"])].add(str(shard["peer_id"]))

    if detail.get("shard_count") != shard_count:
        raise RuntimeError(
            f"Cluster reports {detail.get('shard_count')} shards; expected {shard_count}"
        )
    for shard_id in range(shard_count):
        active_peers = replicas[shard_id]
        if len(active_peers) != replication_factor:
            raise RuntimeError(
                f"Shard {shard_id} has {len(active_peers)} active replicas; "
                f"expected {replication_factor}"
            )

    print(f"shards: {shard_count}")
    print(f"replication_factor: {replication_factor}")
    print("active replicas per shard: PASS")


def query_once() -> None:
    response = requests.post(
        f"{BASE_URL}/collections/{COLLECTION}/points/search",
        json={
            "vector": {"name": "dense", "vector": VECTOR},
            "limit": 3,
            "with_payload": True,
        },
        timeout=5,
    )
    response.raise_for_status()
    hits = response.json()["result"]
    if not hits:
        raise RuntimeError("Qdrant query returned no probe points")


def run_query_load(seconds: float, interval: float) -> tuple[int, int]:
    deadline = time.monotonic() + seconds
    queries = 0
    failures = 0
    while time.monotonic() < deadline:
        try:
            query_once()
            queries += 1
        except requests.RequestException:
            failures += 1
        time.sleep(interval)
    return queries, failures


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--expect-node-loss", action="store_true")
    parser.add_argument("--monitor-seconds", type=float, default=5.0)
    parser.add_argument("--interval", type=float, default=0.25)
    parser.add_argument("--seed-probe", action="store_true")
    args = parser.parse_args()

    if args.seed_probe:
        seed_probe_points()
        print("probe points: seeded")

    if not args.expect_node_loss:
        check_cluster()

    queries, failures = run_query_load(args.monitor_seconds, args.interval)
    print(f"queries: {queries}")
    print(f"query failures: {failures}")
    if queries == 0 or failures:
        print("node-loss query: FAIL" if args.expect_node_loss else "query load: FAIL")
        return 1
    print("node-loss query: PASS" if args.expect_node_loss else "cluster query: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

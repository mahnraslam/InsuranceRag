from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time

import requests

BASE_URL = os.getenv("QDRANT_URL", "http://localhost:6333").rstrip("/")
COLLECTION = "persistence_probe"
VECTOR = [1.0] + [0.0] * 383


def request(method: str, path: str, **kwargs: object) -> requests.Response:
    response = requests.request(method, f"{BASE_URL}{path}", timeout=10, **kwargs)
    response.raise_for_status()
    return response


def wait() -> None:
    for _ in range(60):
        try:
            request("GET", "/collections")
            return
        except requests.RequestException:
            time.sleep(1)
    raise RuntimeError("Qdrant unavailable")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", default="insurance-rag")
    args = parser.parse_args()
    wait()

    response = requests.delete(f"{BASE_URL}/collections/{COLLECTION}", timeout=10)
    if response.status_code not in (200, 404):
        response.raise_for_status()
    request(
        "PUT",
        f"/collections/{COLLECTION}",
        json={"vectors": {"size": len(VECTOR), "distance": "Cosine"}},
    )
    request(
        "PUT",
        f"/collections/{COLLECTION}/points?wait=true",
        json={
            "points": [
                {"id": 1, "vector": VECTOR, "payload": {"probe": True}}
            ]
        },
    )
    print("before restart: 1 point")

    subprocess.run(
        [
            "docker",
            "compose",
            "-p",
            args.project,
            "-f",
            "deploy/compose/data.yml",
            "restart",
            "qdrant-node1",
        ],
        check=True,
    )
    wait()
    count = request(
        "POST",
        f"/collections/{COLLECTION}/points/count",
        json={"exact": True},
    ).json()["result"]["count"]
    print(f"after restart: {count} point")
    peers = request("GET", "/cluster").json()["result"]["peers"]
    print(f"cluster peers: {len(peers)}")
    passed = count == 1 and len(peers) == 3
    print("persistence: PASS" if passed else "persistence: FAIL")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())

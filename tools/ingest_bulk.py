from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path
from typing import Any

import httpx
from pypdf import PdfReader
from qdrant_client import QdrantClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from libs.ragcommon.qdrant import LIVE_ALIAS  # noqa: E402
from tools.fetch_dataset import load_manifest, verify  # noqa: E402


def _upload(
    client: httpx.Client,
    api: str,
    api_key: str,
    document: dict[str, Any],
    path: Path,
) -> dict[str, Any]:
    with path.open("rb") as source:
        response = client.post(
            f"{api.rstrip('/')}/v1/documents",
            headers={"X-API-Key": api_key},
            files={"file": (path.name, source, "application/pdf")},
            data={"doc_type": document.get("doc_type", "unknown")},
        )
    if response.status_code not in (200, 202):
        raise RuntimeError(
            f"Upload failed for {path.name}: HTTP {response.status_code} "
            f"{response.json().get('message', response.text)}"
        )
    return response.json()


def _wait_for_jobs(
    client: httpx.Client,
    api: str,
    api_key: str,
    jobs: list[dict[str, Any]],
    timeout_seconds: int,
) -> dict[tuple[str, int], dict[str, Any]]:
    pending = {
        (job["doc_key"], int(job["doc_version"]))
        for job in jobs
        if job["status"] == "queued"
    }
    results: dict[tuple[str, int], dict[str, Any]] = {}
    deadline = time.monotonic() + timeout_seconds
    while pending and time.monotonic() < deadline:
        for doc_key, version in tuple(pending):
            response = client.get(
                f"{api.rstrip('/')}/v1/documents/{doc_key}",
                headers={"X-API-Key": api_key},
            )
            response.raise_for_status()
            record = response.json()["document"]
            if record["status"] in {"indexed", "failed"}:
                results[(doc_key, version)] = record
                pending.remove((doc_key, version))
        if pending:
            time.sleep(2)
    if pending:
        raise TimeoutError(
            f"Timed out waiting for indexed documents: {sorted(pending)}"
        )
    return results


def _write_inventory(
    manifest_path: Path,
    documents: list[dict[str, Any]],
    statuses: dict[str, dict[str, Any]],
    output: Path,
) -> None:
    rows = []
    for item in documents:
        path = manifest_path.parent / item["path"]
        record = statuses.get(item["path"], {})
        try:
            pages = len(PdfReader(str(path)).pages)
        except Exception as exc:
            raise RuntimeError(f"Could not inspect page count for {path.name}: {exc}") from exc
        rows.append(
            (
                path.name,
                item.get("doc_type", "unknown"),
                path.stat().st_size,
                pages,
                record.get("chunk_count", 0),
                record.get("status", "duplicate"),
            )
        )

    output.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# Ingestion inventory",
        "",
        "| Document | Type | Size (bytes) | Pages | Chunks | Status |",
        "|---|---|---:|---:|---:|---|",
    ]
    lines.extend(
        f"| {name} | {doc_type} | {size} | {pages} | {chunks} | {status} |"
        for name, doc_type, size, pages, chunks, status in rows
    )
    lines.extend(
        [
            "",
            f"Documents: {len(rows)}",
            f"Bytes: {sum(row[2] for row in rows)}",
            f"Chunks: {sum(row[4] for row in rows)}",
        ]
    )
    output.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run(args: argparse.Namespace) -> int:
    manifest_path = Path(args.manifest)
    manifest = load_manifest(manifest_path)
    if verify(manifest, manifest_path):
        return 1
    documents = manifest.get("documents", [])
    if not documents:
        raise RuntimeError("Manifest contains no documents")

    api_key = args.api_key or os.getenv("API_KEY", "")
    if not api_key:
        raise RuntimeError("Set API_KEY or pass --api-key before uploading")

    api = args.api
    jobs: list[dict[str, Any]] = []
    statuses: dict[str, dict[str, Any]] = {}
    with httpx.Client(timeout=httpx.Timeout(120.0, connect=10.0)) as client:
        for document in documents:
            path = manifest_path.parent / document["path"]
            result = _upload(client, api, api_key, document, path)
            result["path"] = document["path"]
            jobs.append(result)
            if result["status"] == "duplicate":
                doc_resp = client.get(
                    f"{api.rstrip('/')}/v1/documents/{result['doc_key']}",
                    headers={"X-API-Key": api_key},
                )
                if doc_resp.status_code == 200:
                    statuses[document["path"]] = doc_resp.json()["document"]
                else:
                    statuses[document["path"]] = {"status": "duplicate"}
            else:
                print(
                    f"queued: {path.name} -> "
                    f"{result['doc_key']} v{result['doc_version']}",
                    flush=True,
                )

        terminal = _wait_for_jobs(
            client,
            api,
            api_key,
            jobs,
            args.timeout,
        )
        for job in jobs:
            key = (job["doc_key"], int(job["doc_version"]))
            if key in terminal:
                statuses[job["path"]] = terminal[key]

    indexed = sum(record.get("status") == "indexed" for record in statuses.values())
    failed = sum(record.get("status") == "failed" for record in statuses.values())
    duplicates = sum(record.get("status") == "duplicate" for record in statuses.values())
    _write_inventory(
        manifest_path,
        documents,
        statuses,
        Path(args.inventory_out),
    )

    qdrant = QdrantClient(url=args.qdrant_url, timeout=30)
    try:
        point_count = qdrant.count(collection_name=LIVE_ALIAS, exact=True).count
    finally:
        qdrant.close()

    print(f"documents: {indexed} indexed, {failed} failed, {duplicates} duplicate")
    print(f"points in {LIVE_ALIAS}: {point_count}")
    print(f"inventory: {args.inventory_out}")
    return 1 if failed else 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Upload and monitor the policy manifest")
    parser.add_argument("--manifest", default="data/manifest.json")
    parser.add_argument("--api", default="http://localhost:8000")
    parser.add_argument("--api-key")
    parser.add_argument("--qdrant-url", default="http://localhost:6333")
    parser.add_argument("--timeout", type=int, default=3600)
    parser.add_argument("--inventory-out", default="reports/ingestion/inventory.md")
    args = parser.parse_args()
    try:
        return run(args)
    except (httpx.HTTPError, OSError, RuntimeError, TimeoutError, ValueError) as exc:
        print(f"bulk ingest failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

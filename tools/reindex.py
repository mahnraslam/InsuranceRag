from __future__ import annotations

import argparse
import os
import sys
import uuid
from pathlib import Path

from qdrant_client import QdrantClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from libs.ragcommon.qdrant import (  # noqa: E402
    LIVE_ALIAS,
    collection_name,
    create_collection,
)


def _current_alias(client: QdrantClient) -> str | None:
    return next(
        (
            alias.collection_name
            for alias in client.get_aliases().aliases
            if alias.alias_name == LIVE_ALIAS
        ),
        None,
    )


def _dry_run(client: QdrantClient, size: int, overlap: int) -> int:
    base = collection_name(size, overlap)
    planned = f"{base}__reindex_<run-id>"
    current = _current_alias(client)
    print("mode: dry-run")
    print(f"target collection: {planned}")
    print(f"current alias: {LIVE_ALIAS} -> {current or 'not set'}")
    print(f"plan: build {base} config from active registry raw files")
    print(f"plan: atomically switch {LIVE_ALIAS} to the completed collection")
    print("plan: retain the previous collection; no collection will be deleted")
    return 0


def _reindex(size: int, overlap: int) -> int:
    import psycopg

    from libs.ragcommon.config import from_env
    from libs.ragcommon.qdrant import set_live_alias
    from libs.ragcommon.registry import list_documents, mark_indexed
    from services.ingestion.chunker import chunk_document, count_bge_tokens
    from services.ingestion.cleaner import clean_document
    from services.ingestion.embedding_client import EmbeddingClient
    from services.ingestion.indexer import index_chunks, set_active
    from services.ingestion.parser import parse_pdf

    settings = from_env()
    qdrant = QdrantClient(url=settings.qdrant_url, timeout=60)
    collection_base = collection_name(size, overlap)
    target = f"{collection_base}__reindex_{uuid.uuid4().hex[:12]}"
    embedding = EmbeddingClient(settings.embedding_batch_url)
    try:
        with psycopg.connect(settings.postgres_dsn) as connection:
            records = []
            offset = 0
            while True:
                batch = list_documents(connection, limit=1000, offset=offset)
                records.extend(
                    record
                    for record in batch
                    if record.status == "indexed" and record.active
                )
                if len(batch) < 1000:
                    break
                offset += len(batch)
            if not records:
                raise RuntimeError("No active indexed documents are available to reindex")

            create_collection(qdrant, target, size, overlap)
            for record in records:
                if not record.raw_path:
                    raise RuntimeError(
                        f"Registry row {record.doc_key} v{record.doc_version} has no raw path"
                    )
                source = Path(record.raw_path)
                parsed = clean_document(parse_pdf(source))
                chunks = chunk_document(
                    parsed,
                    size,
                    overlap,
                    count_bge_tokens,
                    doc_title=Path(record.filename).stem,
                )
                vectors: list[list[float]] = []
                for start in range(0, len(chunks), settings.embedding_batch_size):
                    batch = chunks[start : start + settings.embedding_batch_size]
                    vectors.extend(
                        embedding.embed(
                            [chunk.text for chunk in batch],
                            input_type="document",
                        )
                    )
                index_chunks(
                    qdrant,
                    target,
                    chunks,
                    vectors,
                    doc_key=record.doc_key,
                    doc_version=record.doc_version,
                    sha256=record.sha256,
                    doc_type=record.doc_type or "unknown",
                )
                set_active(
                    qdrant,
                    target,
                    record.doc_key,
                    record.doc_version,
                    True,
                )
                mark_indexed(
                    connection,
                    record.doc_key,
                    record.doc_version,
                    len(chunks),
                    target,
                )
                connection.commit()
                print(f"reindexed: {record.doc_key} v{record.doc_version} ({len(chunks)} chunks)")

            set_live_alias(qdrant, target)
            print(f"alias swapped: {LIVE_ALIAS} -> {target}")
            print("previous collection retained")
            return 0
    finally:
        embedding.close()
        qdrant.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="Build a new collection and swap the live alias")
    parser.add_argument("--chunk-size", type=int, choices=(256, 512), default=512)
    parser.add_argument("--overlap", type=int, choices=(0, 10, 20), default=10)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if args.dry_run:
        qdrant = QdrantClient(
            url=os.getenv("QDRANT_URL", "http://localhost:6333"),
            timeout=30,
        )
        try:
            return _dry_run(qdrant, args.chunk_size, args.overlap)
        finally:
            qdrant.close()
    try:
        return _reindex(args.chunk_size, args.overlap)
    except Exception as exc:
        print(f"reindex failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    import psycopg


@dataclass(frozen=True)
class DocumentRecord:
    doc_key: str
    sha256: str
    filename: str
    doc_version: int
    active: bool
    status: str
    failure_reason: str | None
    created_at: Any
    updated_at: Any
    chunk_count: int | None
    collection: str | None
    attempts: int
    raw_path: str | None
    doc_type: str | None


def normalize_doc_key(filename: str) -> str:
    stem = unicodedata.normalize("NFKC", filename.rsplit(".", 1)[0]).strip().lower()
    key = re.sub(r"[^a-z0-9]+", "-", stem).strip("-")
    if not key:
        raise ValueError("filename must produce a non-empty document key")
    return key[:200]


def claim_document(
    connection: psycopg.Connection,
    *,
    doc_key: str,
    sha256: str,
    filename: str,
    raw_path: str | None = None,
    doc_type: str | None = None,
) -> tuple[str, int] | None:
    row = connection.execute(
        """
        SELECT doc_key, doc_version
        FROM claim_document(%s, %s, %s, 1, %s, %s)
        """,
        (doc_key, sha256, filename, raw_path, doc_type),
    ).fetchone()
    return (row[0], row[1]) if row else None


def claim_by_filename(
    connection: psycopg.Connection,
    *,
    filename: str,
    sha256: str,
    raw_path: str | None = None,
    doc_type: str | None = None,
) -> tuple[str, int] | None:
    return claim_document(
        connection,
        doc_key=normalize_doc_key(filename),
        sha256=sha256,
        filename=filename,
        raw_path=raw_path,
        doc_type=doc_type,
    )


def find_by_sha256(connection: psycopg.Connection, sha256: str) -> DocumentRecord | None:
    row = connection.execute(
        "SELECT * FROM documents WHERE sha256 = %s",
        (sha256,),
    ).fetchone()
    return _record(row) if row else None


def get_document(
    connection: psycopg.Connection,
    doc_key: str,
    doc_version: int | None = None,
) -> DocumentRecord | None:
    if doc_version is None:
        row = connection.execute(
            """
            SELECT * FROM documents
            WHERE doc_key = %s
            ORDER BY doc_version DESC
            LIMIT 1
            """,
            (doc_key,),
        ).fetchone()
    else:
        row = connection.execute(
            "SELECT * FROM documents WHERE doc_key = %s AND doc_version = %s",
            (doc_key, doc_version),
        ).fetchone()
    return _record(row) if row else None


def mark_processing(
    connection: psycopg.Connection,
    doc_key: str,
    doc_version: int,
) -> None:
    _require_transition(
        connection,
        "SELECT mark_processing(%s, %s)",
        (doc_key, doc_version),
        "processing",
    )


def mark_indexed(
    connection: psycopg.Connection,
    doc_key: str,
    doc_version: int,
    chunk_count: int,
    collection: str,
) -> None:
    if chunk_count < 0:
        raise ValueError("chunk_count must not be negative")
    _require_transition(
        connection,
        "SELECT mark_indexed(%s, %s, %s, %s)",
        (doc_key, doc_version, chunk_count, collection),
        "indexed",
    )


def mark_failed(
    connection: psycopg.Connection,
    doc_key: str,
    doc_version: int,
    reason: str,
) -> None:
    _require_transition(
        connection,
        "SELECT mark_failed(%s, %s, %s)",
        (doc_key, doc_version, reason),
        "failed",
    )


def supersede_previous(
    connection: psycopg.Connection,
    doc_key: str,
    doc_version: int,
) -> None:
    _require_transition(
        connection,
        "SELECT supersede_previous(%s, %s)",
        (doc_key, doc_version),
        "superseded",
    )


def requeue_document(
    connection: psycopg.Connection,
    doc_key: str,
    doc_version: int,
    *,
    allow_stale_processing: bool = False,
    stale_after_seconds: int = 300,
) -> bool:
    if stale_after_seconds < 1:
        raise ValueError("stale_after_seconds must be positive")
    row = connection.execute(
        "SELECT requeue_document(%s, %s, %s, %s)",
        (doc_key, doc_version, allow_stale_processing, stale_after_seconds),
    ).fetchone()
    return bool(row and row[0])


def restore_retry_claim(
    connection: psycopg.Connection,
    doc_key: str,
    doc_version: int,
    previous_status: str,
    previous_failure_reason: str | None = None,
) -> bool:
    if previous_status not in {"failed", "processing"}:
        raise ValueError("previous_status must be 'failed' or 'processing'")
    row = connection.execute(
        "SELECT restore_retry_claim(%s, %s, %s, %s)",
        (doc_key, doc_version, previous_status, previous_failure_reason),
    ).fetchone()
    return bool(row and row[0])


def list_documents(
    connection: psycopg.Connection,
    limit: int = 100,
    offset: int = 0,
) -> list[DocumentRecord]:
    if limit < 1 or limit > 1000 or offset < 0:
        raise ValueError("limit must be 1..1000 and offset must be non-negative")
    rows = connection.execute(
        """
        SELECT * FROM documents
        ORDER BY updated_at DESC, doc_key, doc_version DESC
        LIMIT %s OFFSET %s
        """,
        (limit, offset),
    ).fetchall()
    return [_record(row) for row in rows]


def list_document_versions(
    connection: psycopg.Connection,
    doc_key: str,
) -> list[DocumentRecord]:
    rows = connection.execute(
        """
        SELECT * FROM documents
        WHERE doc_key = %s
        ORDER BY doc_version
        """,
        (doc_key,),
    ).fetchall()
    return [_record(row) for row in rows]


def release_claim(
    connection: psycopg.Connection,
    doc_key: str,
    doc_version: int,
) -> None:
    cursor = connection.execute(
        """
        DELETE FROM documents
        WHERE doc_key = %s
          AND doc_version = %s
          AND status = 'claimed'
          AND attempts = 0
        """,
        (doc_key, doc_version),
    )
    if cursor.rowcount != 1:
        raise ValueError("Claim could not be released after queue publish failure")


def _require_transition(
    connection: psycopg.Connection,
    query: str,
    parameters: tuple[Any, ...],
    target: str,
) -> None:
    row = connection.execute(query, parameters).fetchone()
    if not row or not row[0]:
        raise ValueError(f"Document status transition to {target!r} was not applied")


def _record(row: Any) -> DocumentRecord:
    return DocumentRecord(
        doc_key=row[0],
        sha256=row[1],
        filename=row[2],
        doc_version=row[3],
        active=row[4],
        status=row[5],
        failure_reason=row[6],
        created_at=row[7],
        updated_at=row[8],
        chunk_count=row[9],
        collection=row[10],
        attempts=row[11],
        raw_path=row[12],
        doc_type=row[13],
    )

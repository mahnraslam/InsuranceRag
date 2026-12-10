from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from qdrant_client import QdrantClient
from qdrant_client.http import models
from qdrant_client.http.exceptions import UnexpectedResponse

from libs.ragcommon.qdrant import LIVE_ALIAS


class RetrievalBackendError(RuntimeError):
    """Raised when Qdrant fails to execute a similarity search."""


def search_live_chunks(
    client: QdrantClient,
    vector: Sequence[float],
    *,
    collection: str = LIVE_ALIAS,
    top_k: int = 5,
    timeout_seconds: int = 5,
) -> list[dict[str, Any]]:
    try:
        response = client.query_points(
            collection_name=collection,
            query=list(vector),
            using="dense",
            query_filter=models.Filter(
                must=[
                    models.FieldCondition(
                        key="active",
                        match=models.MatchValue(value=True),
                    )
                ]
            ),
            limit=top_k,
            with_payload=True,
            timeout=timeout_seconds,
        )
    except UnexpectedResponse as exc:
        if getattr(exc, "status_code", None) == 404:
            return []
        raise RetrievalBackendError(f"Qdrant search failed: HTTP {exc.status_code}") from exc
    except Exception as exc:
        raise RetrievalBackendError(f"Qdrant search failed: {exc}") from exc

    chunks: list[dict[str, Any]] = []
    for point in getattr(response, "points", []) or []:
        payload = dict(getattr(point, "payload", None) or {})
        doc_id = str(payload.get("doc_id") or payload.get("doc_key") or "")
        chunks.append(
            {
                "doc_id": doc_id,
                "doc_key": str(payload.get("doc_key") or doc_id),
                "doc_version": payload.get("doc_version"),
                "filename": payload.get("filename"),
                "page": int(payload.get("page") or 0),
                "page_end": payload.get("page_end"),
                "section": str(payload.get("section") or ""),
                "chunk_index": payload.get("chunk_index"),
                "doc_type": payload.get("doc_type"),
                "text": str(payload.get("text") or ""),
                "score": float(getattr(point, "score", 0.0) or 0.0),
            }
        )
    return chunks

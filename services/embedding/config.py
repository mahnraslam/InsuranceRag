from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Literal

from libs.ragcommon.config import from_env as ragcommon_from_env

DeploymentMode = Literal["online", "batch"]

DEFAULT_MODEL_NAME = "BAAI/bge-small-en-v1.5"
DEFAULT_DIMENSIONS = 384
DEFAULT_QUERY_PREFIX = "Represent this sentence for searching relevant passages: "


@dataclass(frozen=True)
class EmbeddingSettings:
    deployment_mode: DeploymentMode = "online"
    service_name: str = "embedding"
    model_name: str = DEFAULT_MODEL_NAME
    dimensions: int = DEFAULT_DIMENSIONS
    query_prefix: str = DEFAULT_QUERY_PREFIX
    max_batch_size: int = 16
    max_text_chars: int = 8192
    cache_dir: str | None = None
    threads: int | None = None
    log_level: str = "INFO"
    log_query_text: bool = False


def _parse_optional_int(raw: str | None) -> int | None:
    if raw is None or not raw.strip():
        return None
    value = int(raw)
    if value <= 0:
        raise ValueError(f"Expected positive integer, got {value}")
    return value


def from_env() -> EmbeddingSettings:
    shared = ragcommon_from_env()
    raw_mode = os.getenv("EMBEDDING_MODE", "online").strip().lower()
    if raw_mode not in ("online", "batch"):
        raise ValueError(f"Invalid EMBEDDING_MODE: {raw_mode!r}; expected 'online' or 'batch'")
    mode: DeploymentMode = raw_mode  # type: ignore[assignment]

    default_service = "embedding-batch" if mode == "batch" else "embedding"
    default_batch_size = 64 if mode == "batch" else 16

    cache_dir = os.getenv("FASTEMBED_CACHE_PATH", "").strip() or None
    threads = _parse_optional_int(os.getenv("EMBEDDING_THREADS"))

    return EmbeddingSettings(
        deployment_mode=mode,
        service_name=os.getenv("SERVICE_NAME", default_service).strip() or default_service,
        model_name=os.getenv("EMBEDDING_MODEL_NAME", DEFAULT_MODEL_NAME).strip()
        or DEFAULT_MODEL_NAME,
        dimensions=int(os.getenv("EMBEDDING_DIMENSIONS", str(DEFAULT_DIMENSIONS))),
        query_prefix=os.getenv("EMBEDDING_QUERY_PREFIX", DEFAULT_QUERY_PREFIX),
        max_batch_size=int(os.getenv("EMBEDDING_MAX_BATCH_SIZE", str(default_batch_size))),
        max_text_chars=int(os.getenv("EMBEDDING_MAX_TEXT_CHARS", "8192")),
        cache_dir=cache_dir,
        threads=threads,
        log_level=os.getenv("LOG_LEVEL", "INFO").strip().upper() or "INFO",
        log_query_text=shared.log_query_text,
    )

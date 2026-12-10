from __future__ import annotations

import hashlib
import os
import subprocess
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

REGISTRY_SQL = (
    Path(__file__).resolve().parents[2]
    / "services"
    / "postgres"
    / "init"
    / "001_registry.sql"
)


def _container() -> str:
    value = os.getenv("TEST_POSTGRES_CONTAINER")
    if not value:
        pytest.skip("Set TEST_POSTGRES_CONTAINER to run Postgres integration checks")
    return value


def _psql(container: str, query: str) -> str:
    result = subprocess.run(
        [
            "docker",
            "exec",
            container,
            "psql",
            "-X",
            "-U",
            "rag",
            "-d",
            "rag",
            "-qAt",
            "-v",
            "ON_ERROR_STOP=1",
            "-c",
            query,
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip()


def test_registry_schema_contains_dedup_and_version_fields():
    sql = REGISTRY_SQL.read_text(encoding="utf-8")
    assert "sha256 TEXT NOT NULL UNIQUE" in sql
    assert "doc_key TEXT NOT NULL" in sql
    assert "doc_version INTEGER NOT NULL" in sql
    assert "PRIMARY KEY (doc_key, doc_version)" in sql
    assert "CREATE OR REPLACE FUNCTION claim_document" in sql


def test_concurrent_duplicate_claims_create_one_registry_row():
    container = _container()
    claim_id = uuid.uuid4().hex
    doc_key = f"test-{claim_id}"
    digest = hashlib.sha256(claim_id.encode()).hexdigest()

    def claim(_: int) -> tuple[str, int] | None:
        result = _psql(
            container,
            "SELECT doc_key || ':' || doc_version FROM "
            f"claim_document('{doc_key}', '{digest}', 'concurrent.pdf', 1)",
        )
        if not result:
            return None
        claimed_key, version = result.split(":", maxsplit=1)
        return claimed_key, int(version)

    try:
        with ThreadPoolExecutor(max_workers=8) as executor:
            results = list(executor.map(claim, range(8)))

        assert sum(result is not None for result in results) == 1
        assert _psql(
            container,
            f"SELECT count(*) FROM documents WHERE sha256 = '{digest}'",
        ) == "1"
    finally:
        _psql(container, f"DELETE FROM documents WHERE sha256 = '{digest}'")

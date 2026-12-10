from __future__ import annotations

import hashlib
import os
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from libs.ragcommon.registry import (
    claim_by_filename,
    find_by_sha256,
    get_document,
    list_documents,
    mark_failed,
    mark_indexed,
    mark_processing,
    normalize_doc_key,
    supersede_previous,
)

try:
    import psycopg
except ImportError:
    psycopg = None

MIGRATION = (
    Path(__file__).resolve().parents[2]
    / "services"
    / "postgres"
    / "init"
    / "002_registry_columns.sql"
)


@pytest.fixture(scope="module")
def postgres_dsn():
    dsn = os.getenv("TEST_POSTGRES_DSN")
    if not dsn or psycopg is None:
        pytest.skip("Set TEST_POSTGRES_DSN to run registry client integration checks")
    with psycopg.connect(dsn, autocommit=True) as connection:
        connection.execute(MIGRATION.read_text(encoding="utf-8"), prepare=False)
    return dsn


def _digest(seed: str) -> str:
    return hashlib.sha256(seed.encode()).hexdigest()


@pytest.mark.integration
@pytest.mark.req("R05.a")
@pytest.mark.req("R05.b")
@pytest.mark.req("R06.a")
def test_concurrent_sha_claim_has_one_winner_and_status_transitions(postgres_dsn):
    unique = uuid.uuid4().hex
    filename = f"Registry-{unique}.pdf"
    digest = _digest(unique)

    def claim(_: int):
        with psycopg.connect(postgres_dsn) as connection:
            return claim_by_filename(
                connection,
                filename=filename,
                sha256=digest,
                raw_path=f"/raw/{unique}.pdf",
                doc_type="test",
            )

    try:
        with ThreadPoolExecutor(max_workers=8) as executor:
            results = list(executor.map(claim, range(8)))

        winners = [result for result in results if result is not None]
        assert winners == [(normalize_doc_key(filename), 1)]

        doc_key, doc_version = winners[0]
        with psycopg.connect(postgres_dsn) as connection:
            mark_processing(connection, doc_key, doc_version)
            mark_indexed(connection, doc_key, doc_version, 4, "policies__c512_o10")
            supersede_previous(connection, doc_key, doc_version)
            row = get_document(connection, doc_key, doc_version)
            assert row is not None
            assert row.status == "indexed"
            assert row.active is True
            assert row.chunk_count == 4
            assert row.attempts == 1
            assert row.raw_path == f"/raw/{unique}.pdf"
            assert row.doc_type == "test"
            assert find_by_sha256(connection, digest) == row
            assert any(item.doc_key == doc_key for item in list_documents(connection))
    finally:
        with psycopg.connect(postgres_dsn) as connection:
            connection.execute("DELETE FROM documents WHERE sha256 = %s", (digest,))


@pytest.mark.integration
@pytest.mark.req("R05.a")
@pytest.mark.req("R05.b")
@pytest.mark.req("R06.a")
def test_renamed_duplicate_does_not_claim_and_new_version_supersedes(postgres_dsn):
    unique = uuid.uuid4().hex
    doc_key = f"policy-{unique}"
    first_sha = _digest(f"{unique}-v1")
    second_sha = _digest(f"{unique}-v2")

    try:
        with psycopg.connect(postgres_dsn) as connection:
            first = claim_by_filename(
                connection,
                filename=f"{doc_key}.pdf",
                sha256=first_sha,
                raw_path="/raw/first.pdf",
            )
            duplicate = claim_by_filename(
                connection,
                filename=f"renamed-{doc_key}.pdf",
                sha256=first_sha,
                raw_path="/raw/renamed.pdf",
            )
            assert first == (doc_key, 1)
            assert duplicate is None

            mark_processing(connection, doc_key, 1)
            mark_indexed(connection, doc_key, 1, 2, "policies__c512_o10")
            supersede_previous(connection, doc_key, 1)

            second = claim_by_filename(
                connection,
                filename=f"{doc_key}.pdf",
                sha256=second_sha,
                raw_path="/raw/second.pdf",
            )
            assert second == (doc_key, 2)
            mark_processing(connection, doc_key, 2)
            mark_indexed(connection, doc_key, 2, 3, "policies__c512_o10")
            supersede_previous(connection, doc_key, 2)

            versions = [
                get_document(connection, doc_key, version)
                for version in (1, 2)
            ]
            assert [record.active for record in versions if record] == [False, True]

            failed_key = f"bad-{unique}"
            failed_sha = _digest(f"{unique}-invalid")
            claim_by_filename(
                connection,
                filename=f"{failed_key}.pdf",
                sha256=failed_sha,
            )
            mark_failed(connection, failed_key, 1, "invalid document")
            failed = get_document(connection, failed_key, 1)
            assert failed is not None
            assert failed.status == "failed"
            assert failed.failure_reason == "invalid document"
    finally:
        with psycopg.connect(postgres_dsn) as connection:
            connection.execute(
                "DELETE FROM documents WHERE doc_key LIKE %s OR sha256 IN (%s, %s)",
                (f"%{unique}%", first_sha, second_sha),
            )

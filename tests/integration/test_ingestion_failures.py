from __future__ import annotations

import io
import os
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

try:
    import psycopg
except (ImportError, OSError):
    psycopg = None

from libs.ragcommon.registry import normalize_doc_key
from services.ingestion.api import ApiDependencies, create_app
from services.ingestion.chunker import chunk_document
from services.ingestion.cleaner import clean_document
from services.ingestion.indexer import index_chunks
from services.ingestion.parser import parse_pdf
from services.ingestion.worker import IngestionJob, IngestionWorker, WorkerDependencies


@pytest.fixture
def postgres_dsn():
    dsn = os.getenv("TEST_POSTGRES_DSN")
    if not dsn or psycopg is None:
        pytest.skip("Set TEST_POSTGRES_DSN to run ingestion failure integration checks")
    return dsn


def _text_pdf() -> bytes:
    writer = PdfWriter()
    page = writer.add_blank_page(width=612, height=792)
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    page[NameObject("/Resources")] = DictionaryObject(
        {
            NameObject("/Font"): DictionaryObject(
                {NameObject("/F1"): writer._add_object(font)}
            )
        }
    )
    stream = DecodedStreamObject()
    stream.set_data(
        b"BT /F1 12 Tf 72 720 Td "
        b"(Valid home policy coverage applies to insured property.) Tj ET"
    )
    page[NameObject("/Contents")] = writer._add_object(stream)
    output = io.BytesIO()
    writer.write(output)
    return output.getvalue()


def _encrypted_pdf() -> bytes:
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    writer.encrypt("integration-test")
    output = io.BytesIO()
    writer.write(output)
    return output.getvalue()


def _empty_pdf() -> bytes:
    output = io.BytesIO()
    PdfWriter().write(output)
    return output.getvalue()


def _blank_pdf() -> bytes:
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    output = io.BytesIO()
    writer.write(output)
    return output.getvalue()


class FakeEmbedding:
    def embed(self, texts: list[str], input_type: str) -> list[list[float]]:
        assert input_type == "document"
        return [[1.0] + [0.0] * 383 for _ in texts]


class FakeQdrant:
    def __init__(self) -> None:
        self.points = {}

    def upsert(self, *, points, **_):
        self.points.update({str(point.id): point for point in points})


def _pipeline(dsn: str, raw_dir: Path, jobs: list[dict], qdrant: FakeQdrant):
    def publish(job):
        jobs.append(job)

    api = create_app(
        deps=ApiDependencies(
            connection_factory=lambda: psycopg.connect(dsn),
            publish_job=publish,
            raw_docs_path=raw_dir,
            api_key="integration-key",
            max_upload_bytes=10 * 1024 * 1024,
        )
    )

    worker = IngestionWorker(
        WorkerDependencies(
            connection_factory=lambda: psycopg.connect(dsn),
            qdrant=qdrant,
            embedding_client=FakeEmbedding(),
            raw_docs_path=raw_dir,
            chunk_size=512,
            chunk_overlap=10,
            embedding_batch_size=8,
            parse=parse_pdf,
            clean=clean_document,
            chunk=lambda parsed, size, overlap, counter, doc_title: chunk_document(
                parsed,
                size,
                overlap,
                counter,
                doc_title,
            ),
            count_tokens=lambda text: len(text.split()),
            index=index_chunks,
            set_active=lambda *args: None,
            ensure_collection=lambda *args: "p3-integration-collection",
        )
    )
    return api, worker


def _submit_and_process(client, worker, jobs, filename: str, data: bytes):
    response = client.post(
        "/v1/documents",
        headers={"X-API-Key": "integration-key"},
        files={"file": (filename, data, "application/pdf")},
        data={"doc_type": "integration"},
    )
    assert response.status_code in {200, 202}
    if response.status_code == 202:
        job = jobs.pop(0)
        result = worker.process_job(IngestionJob.from_payload(job))
        return response, result
    return response, "duplicate"


@pytest.mark.integration
@pytest.mark.req("R05.a")
@pytest.mark.req("R05.b")
@pytest.mark.req("R06.a")
def test_invalid_documents_fail_and_valid_document_indexes_afterward(
    postgres_dsn,
    tmp_path,
    monkeypatch,
):
    import services.ingestion.parser as parser_module

    monkeypatch.setattr(
        parser_module,
        "_ocr_pages",
        lambda _path, page_numbers: {number: "" for number in page_numbers},
    )
    raw_dir = tmp_path / "raw_docs"
    raw_dir.mkdir()
    jobs: list[dict] = []
    qdrant = FakeQdrant()
    api, worker = _pipeline(postgres_dsn, raw_dir, jobs, qdrant)
    suffix = uuid.uuid4().hex
    bad_files = [
        (f"non-pdf-{suffix}.pdf", b"this is not a PDF"),
        (f"truncated-{suffix}.pdf", b"%PDF-1.7\n1 0 obj << /Type /Catalog >>"),
        (f"encrypted-{suffix}.pdf", _encrypted_pdf()),
        (f"empty-{suffix}.pdf", _empty_pdf()),
        (f"scanned-{suffix}.pdf", _blank_pdf()),
    ]
    indexed_filename = f"valid-{suffix}.pdf"
    indexed_content = _text_pdf()
    created_keys = []

    try:
        with TestClient(api) as client:
            for filename, content in bad_files:
                response, result = _submit_and_process(
                    client,
                    worker,
                    jobs,
                    filename,
                    content,
                )
                assert response.status_code == 202
                assert result == "failed"
                created_keys.append(normalize_doc_key(filename))
                status_response = client.get(
                    f"/v1/documents/{normalize_doc_key(filename)}",
                    headers={"X-API-Key": "integration-key"},
                )
                assert status_response.status_code == 200
                reason = status_response.json()["document"]["failure_reason"]
                assert reason
                if filename.startswith("scanned-"):
                    assert "after OCR" in reason

            response, result = _submit_and_process(
                client,
                worker,
                jobs,
                indexed_filename,
                indexed_content,
            )
            assert response.status_code == 202
            assert result == "indexed"
            created_keys.append(normalize_doc_key(indexed_filename))
            record_response = client.get(
                f"/v1/documents/{normalize_doc_key(indexed_filename)}",
                headers={"X-API-Key": "integration-key"},
            )
            assert record_response.status_code == 200
            assert record_response.json()["document"]["status"] == "indexed"

            point_count = len(qdrant.points)
            duplicate, duplicate_result = _submit_and_process(
                client,
                worker,
                jobs,
                indexed_filename,
                indexed_content,
            )
            renamed, renamed_result = _submit_and_process(
                client,
                worker,
                jobs,
                f"renamed-{suffix}.pdf",
                indexed_content,
            )
            assert duplicate.status_code == 200
            assert renamed.status_code == 200
            assert duplicate_result == renamed_result == "duplicate"
            assert jobs == []
            assert len(qdrant.points) == point_count
    finally:
        with psycopg.connect(postgres_dsn) as connection:
            for doc_key in created_keys:
                connection.execute(
                    "DELETE FROM documents WHERE doc_key = %s",
                    (doc_key,),
                )

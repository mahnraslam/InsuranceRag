from pathlib import Path

import pytest

from services.ingestion.parser import parse_pdf

POLICY_DIR = Path(__file__).resolve().parents[2] / "data" / "policies"


@pytest.mark.integration
@pytest.mark.req("R01.a")
def test_all_approved_pdfs_parse_to_per_page_text():
    pdf_paths = sorted(POLICY_DIR.glob("*.pdf"))
    assert len(pdf_paths) == 5

    parsed = [parse_pdf(path) for path in pdf_paths]

    assert len(parsed) == 5
    assert all(document.pages for document in parsed)
    assert all(
        sum(len(page.text) for page in document.pages) / len(document.pages) >= 20
        for document in parsed
    )
    assert all(
        [page.number for page in document.pages] == list(range(1, len(document.pages) + 1))
        for document in parsed
    )
    assert sum(page.ocr_used for document in parsed for page in document.pages) > 0

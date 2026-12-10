import pytest

from services.ingestion.cleaner import clean_document, clean_page_text, repeated_edge_lines
from services.ingestion.parser import PageText, ParsedDocument


@pytest.mark.req("R01.c")
def test_clean_document_removes_repeated_headers_and_preserves_page_provenance():
    document = ParsedDocument(
        pages=[
            PageText(1, "POLICY WORDINGS\nThis is a cover-\nage clause.\nFooter"),
            PageText(2, "POLICY WORDINGS\nSecond page text.\nFooter"),
            PageText(3, "POLICY WORDINGS\nThird page text.\nFooter", ocr_used=True),
        ]
    )

    cleaned = clean_document(document, repeated_line_fraction=0.6)

    assert all("POLICY WORDINGS" not in page.text for page in cleaned.pages)
    assert all("Footer" not in page.text for page in cleaned.pages)
    assert "coverage clause" in cleaned.pages[0].text
    assert [page.number for page in cleaned.pages] == [1, 2, 3]
    assert cleaned.pages[2].ocr_used is True


def test_clean_page_text_normalizes_unicode_and_whitespace():
    assert clean_page_text("Ａ  policy\x00\nword-\ning  \n\n\nclause") == (
        "A policy\nwording\n\nclause"
    )


def test_clean_page_text_strips_unpaired_surrogates():
    assert clean_page_text("before\ud83d after") == "before after"


def test_repeated_edge_lines_validate_threshold_and_avoid_single_page_lines():
    pages = [PageText(1, "A\nbody\nZ"), PageText(2, "A\nother\nZ")]
    assert repeated_edge_lines(pages, 1.0) == {"A", "Z"}
    with pytest.raises(ValueError, match="fraction"):
        repeated_edge_lines(pages, 0)

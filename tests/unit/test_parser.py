from __future__ import annotations

from pathlib import Path

import pytest
from pypdf import PdfReader, PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from services.ingestion.errors import (
    CorruptPdfError,
    EmptyPdfError,
    EncryptedPdfError,
    ScannedNoTextError,
)
from services.ingestion.parser import PageText, ParsedDocument, parse_pdf


def _write_text_pdf(path: Path, text: str = "Insurance policy wording and coverage") -> None:
    writer = PdfWriter()
    page = writer.add_blank_page(width=612, height=792)
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    font_ref = writer._add_object(font)
    page[NameObject("/Resources")] = DictionaryObject(
        {
            NameObject("/Font"): DictionaryObject(
                {NameObject("/F1"): font_ref}
            )
        }
    )
    content = DecodedStreamObject()
    escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    content.set_data(f"BT /F1 12 Tf 72 720 Td ({escaped}) Tj ET".encode())
    page[NameObject("/Contents")] = writer._add_object(content)
    with path.open("wb") as stream:
        writer.write(stream)


def test_parse_pdf_preserves_text_and_one_based_page_numbers(tmp_path, monkeypatch):
    source = tmp_path / "policy.pdf"
    _write_text_pdf(source)
    monkeypatch.setattr(
        "services.ingestion.parser._ocr_pages",
        lambda *_: pytest.fail("OCR should not run for text-readable PDFs"),
    )

    parsed = parse_pdf(source)

    assert isinstance(parsed, ParsedDocument)
    assert parsed.pages == [
        PageText(number=1, text="Insurance policy wording and coverage")
    ]


@pytest.mark.req("R01.a")
def test_text_pdf_is_parsed_with_page_boundaries(tmp_path):
    source = tmp_path / "policy.pdf"
    _write_text_pdf(source)

    result = parse_pdf(source)

    assert result.pages[0].number == 1
    assert "Insurance policy wording" in result.pages[0].text


@pytest.mark.req("R01.b")
@pytest.mark.parametrize(
    ("kind", "error"),
    [
        ("encrypted", EncryptedPdfError),
        ("empty", EmptyPdfError),
        ("corrupt", CorruptPdfError),
        ("scanned", ScannedNoTextError),
    ],
)
def test_parse_pdf_reports_typed_permanent_failures(tmp_path, monkeypatch, kind, error):
    source = tmp_path / f"{kind}.pdf"
    if kind == "encrypted":
        writer = PdfWriter()
        writer.add_blank_page(width=612, height=792)
        writer.encrypt("password")
        with source.open("wb") as stream:
            writer.write(stream)
    elif kind == "empty":
        with source.open("wb") as stream:
            PdfWriter().write(stream)
    elif kind == "corrupt":
        source.write_bytes(b"not a PDF")
    else:
        writer = PdfWriter()
        writer.add_blank_page(width=612, height=792)
        with source.open("wb") as stream:
            writer.write(stream)
        monkeypatch.setattr(
            "services.ingestion.parser._ocr_pages",
            lambda *_: {1: ""},
        )

    with pytest.raises(error):
        parse_pdf(source)


def test_scanned_page_uses_ocr_and_marks_provenance(tmp_path, monkeypatch):
    source = tmp_path / "scan.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    with source.open("wb") as stream:
        writer.write(stream)
    monkeypatch.setattr(
        "services.ingestion.parser._ocr_pages",
        lambda path, page_numbers: {1: "Recognized policy wording"},
    )

    result = parse_pdf(source)

    assert result.pages == [
        PageText(
            number=1,
            text="Recognized policy wording",
            ocr_used=True,
            ocr_attempted=True,
        )
    ]


def test_ocr_fallback_marks_attempted_but_not_used(tmp_path, monkeypatch):
    source = tmp_path / "mixed.pdf"
    writer = PdfWriter()
    page1 = writer.add_blank_page(width=612, height=792)
    writer.add_blank_page(width=612, height=792)
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    page1[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/Font"): DictionaryObject({NameObject("/F1"): writer._add_object(font)})}
    )
    stream = DecodedStreamObject()
    stream.set_data(
        b"BT /F1 12 Tf 72 720 Td "
        b"(Sufficient policy coverage text on page one for threshold.) Tj ET"
    )
    page1[NameObject("/Contents")] = writer._add_object(stream)
    with source.open("wb") as stream_out:
        writer.write(stream_out)

    monkeypatch.setattr(
        "services.ingestion.parser._ocr_pages",
        lambda path, page_numbers: {2: ""},
    )

    result = parse_pdf(source, min_chars_per_page=10)

    assert result.pages[0].ocr_attempted is False
    assert result.pages[0].ocr_used is False
    assert result.pages[1].ocr_attempted is True
    assert result.pages[1].ocr_used is False
    assert result.pages[1].text == ""


def test_invalid_text_threshold_is_rejected(tmp_path):
    source = tmp_path / "policy.pdf"
    _write_text_pdf(source)

    with pytest.raises(ValueError, match="positive"):
        parse_pdf(source, min_chars_per_page=0)


def test_reader_created_pdf_is_readable(tmp_path):
    source = tmp_path / "valid.pdf"
    _write_text_pdf(source)
    assert len(PdfReader(str(source)).pages) == 1

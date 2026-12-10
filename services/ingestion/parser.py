from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Protocol

from pypdf import PdfReader

from libs.ragcommon.config import from_env
from services.ingestion.errors import (
    CorruptPdfError,
    EmptyPdfError,
    EncryptedPdfError,
    ScannedNoTextError,
)

OCR_RENDER_SCALE = 3.0


@dataclass(frozen=True)
class PageText:
    number: int
    text: str
    ocr_used: bool = False
    ocr_attempted: bool = False


@dataclass(frozen=True)
class ParsedDocument:
    pages: list[PageText]


class OcrProtocol(Protocol):
    def __call__(self, image: object) -> tuple[list[list[object]] | None, object]: ...


def _minimum_chars_per_page() -> int:
    return from_env().pdf_min_chars_per_page


@lru_cache(maxsize=1)
def _ocr_engine() -> OcrProtocol:
    from rapidocr_onnxruntime import RapidOCR

    return RapidOCR()


def _ocr_pages(path: Path, page_numbers: list[int]) -> dict[int, str]:
    import numpy as np
    import pypdfium2

    document = pypdfium2.PdfDocument(str(path))
    engine = _ocr_engine()
    result: dict[int, str] = {}
    try:
        for page_number in page_numbers:
            page = document[page_number - 1]
            image = page.render(scale=OCR_RENDER_SCALE).to_pil()
            detections, _ = engine(np.asarray(image.convert("RGB")))
            result[page_number] = " ".join(
                str(detection[1]).strip()
                for detection in detections or []
                if str(detection[1]).strip()
            )
            page.close()
    finally:
        document.close()
    return result


def parse_pdf(
    path: str | Path,
    *,
    min_chars_per_page: int | None = None,
) -> ParsedDocument:
    source = Path(path)
    threshold = (
        _minimum_chars_per_page()
        if min_chars_per_page is None
        else min_chars_per_page
    )
    if threshold < 1:
        raise ValueError("min_chars_per_page must be a positive integer")

    try:
        reader = PdfReader(str(source), strict=True)
        if reader.is_encrypted:
            raise EncryptedPdfError(f"Encrypted PDF is not supported: {source.name}")
        if not reader.pages:
            raise EmptyPdfError(f"PDF has no pages: {source.name}")

        pages = [
            PageText(
                number=number,
                text=(page.extract_text() or "").strip(),
            )
            for number, page in enumerate(reader.pages, start=1)
        ]
    except (EncryptedPdfError, EmptyPdfError):
        raise
    except Exception as exc:
        raise CorruptPdfError(
            f"Could not parse PDF {source.name}: {type(exc).__name__}: {exc}"
        ) from exc

    average_chars = sum(len(page.text) for page in pages) / len(pages)
    ocr_page_numbers = [
        page.number for page in pages if len(page.text) < threshold
    ]
    if ocr_page_numbers:
        try:
            ocr_text = _ocr_pages(source, ocr_page_numbers)
        except Exception as exc:
            raise CorruptPdfError(
                f"OCR failed for PDF {source.name}: {type(exc).__name__}: {exc}"
            ) from exc
        updated_pages: list[PageText] = []
        for page in pages:
            attempted = page.number in ocr_page_numbers
            extracted_ocr = ocr_text.get(page.number, "").strip() if attempted else ""
            used = attempted and bool(extracted_ocr)
            updated_pages.append(
                PageText(
                    number=page.number,
                    text=extracted_ocr or page.text,
                    ocr_used=used,
                    ocr_attempted=attempted,
                )
            )
        pages = updated_pages
        average_chars = sum(len(page.text) for page in pages) / len(pages)
    if average_chars < threshold:
        raise ScannedNoTextError(
            f"PDF {source.name} averages {average_chars:.1f} text characters per "
            f"page after OCR; minimum is {threshold}"
        )

    return ParsedDocument(pages=pages)

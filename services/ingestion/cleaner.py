from __future__ import annotations

import re
import unicodedata
from collections import Counter

from services.ingestion.parser import PageText, ParsedDocument

_HYPHENATED_LINE_BREAK = re.compile(r"(?<=\w)-[ \t]*\r?\n[ \t]*(?=\w)")
_HORIZONTAL_SPACE = re.compile(r"[^\S\r\n]{2,}")
_EXCESS_NEWLINES = re.compile(r"\n{3,}")


def repeated_edge_lines(
    pages: list[PageText],
    fraction: float = 0.6,
) -> set[str]:
    if not 0 < fraction <= 1:
        raise ValueError("fraction must be greater than 0 and at most 1")
    if not pages:
        return set()

    occurrences: Counter[str] = Counter()
    for page in pages:
        lines = [line.strip() for line in page.text.splitlines() if line.strip()]
        occurrences.update(set(lines[:3] + lines[-3:]))
    minimum_pages = max(2, int(len(pages) * fraction + 0.999999))
    return {
        line
        for line, count in occurrences.items()
        if count >= minimum_pages
    }


def clean_page_text(text: str, repeated_lines: set[str] | None = None) -> str:
    safe_text = text.encode("utf-8", errors="ignore").decode("utf-8")
    normalized = unicodedata.normalize("NFKC", safe_text).replace("\x00", " ")
    normalized = "".join(
        char if char in "\n\r\t" or ord(char) >= 32 else " "
        for char in normalized
    )
    normalized = _HYPHENATED_LINE_BREAK.sub("", normalized)
    lines = [line.rstrip() for line in normalized.replace("\r\n", "\n").split("\n")]
    repeated = repeated_lines or set()
    nonempty_indices = [index for index, line in enumerate(lines) if line.strip()]
    kept: list[str] = []
    nonempty_index = 0
    for line_index, line in enumerate(lines):
        stripped = line.strip()
        is_edge_line = nonempty_index < 3 or nonempty_index >= len(nonempty_indices) - 3
        if stripped and stripped in repeated and is_edge_line:
            nonempty_index += 1
            continue
        if stripped:
            nonempty_index += 1
        kept.append(_HORIZONTAL_SPACE.sub(" ", line).strip())
    cleaned = "\n".join(kept)
    cleaned = _EXCESS_NEWLINES.sub("\n\n", cleaned)
    return cleaned.strip()


def clean_document(
    document: ParsedDocument,
    repeated_line_fraction: float = 0.6,
) -> ParsedDocument:
    edge_lines = repeated_edge_lines(document.pages, repeated_line_fraction)
    return ParsedDocument(
        pages=[
            PageText(
                number=page.number,
                text=clean_page_text(page.text, edge_lines),
                ocr_used=page.ocr_used,
                ocr_attempted=page.ocr_attempted,
            )
            for page in document.pages
        ]
    )

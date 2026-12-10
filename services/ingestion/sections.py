from __future__ import annotations

import re
from dataclasses import dataclass

from services.ingestion.parser import ParsedDocument

_NUMBERED_HEADING = re.compile(r"^\s*\d+(?:\.\d+)*(?:[.)])?\s+\S")
_UPPERCASE_HEADING = re.compile(r"^[A-Z0-9][A-Z0-9 /&(),.'-]{2,89}:?$")


@dataclass(frozen=True)
class SectionBlock:
    section: str
    text: str
    page: int


def _is_heading(line: str) -> bool:
    value = line.strip()
    if not value or len(value) > 90:
        return False
    if _NUMBERED_HEADING.match(value) or _UPPERCASE_HEADING.match(value):
        return True
    if value.endswith(":") and len(value.split()) <= 8:
        return True
    letters = [char for char in value if char.isalpha()]
    return (
        len(value.split()) <= 8
        and len(letters) >= 4
        and sum(char.isupper() for char in letters) / len(letters) >= 0.85
    )


def detect_sections(document: ParsedDocument) -> list[SectionBlock]:
    blocks: list[SectionBlock] = []
    current_section = "no_section"
    for page in document.pages:
        body_lines: list[str] = []

        def flush_body() -> None:
            body = "\n".join(body_lines).strip()
            if body:
                blocks.append(
                    SectionBlock(
                        section=current_section,
                        text=body,
                        page=page.number,
                    )
                )
            body_lines.clear()

        for line in page.text.splitlines():
            if _is_heading(line):
                flush_body()
                current_section = line.strip().rstrip(":") or "no_section"
            else:
                body_lines.append(line)
        flush_body()
    return blocks

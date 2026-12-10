from __future__ import annotations

import json
import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from libs.ragcommon.schemas import ABSTENTION_ANSWER

SYSTEM_PROMPT = (
    "You are an insurance policy assistant. Answer the user's question using ONLY "
    "the numbered policy context blocks provided below.\n"
    "Rules:\n"
    "1. Do NOT invent or assume policy terms, limits, exclusions, or coverage.\n"
    "2. High similarity alone does not mean a chunk answers the question.\n"
    "3. Distinguish between:\n"
    "   - answerable: the provided context directly supports an answer\n"
    "   - unanswerable: an insurance-related question not covered in the provided context\n"
    "   - irrelevant: an out-of-domain question unrelated to the insurance policies\n"
    "4. Every factual claim must cite the 1-based context block numbers.\n"
    "5. Respond ONLY with valid JSON matching:\n"
    '{"answerable": true|false, '
    '"abstention_reason": "none"|"unanswerable"|"irrelevant"|"insufficient_context", '
    '"answer": "string", '
    '"citations": [1, 2]}'
)

_CODE_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)


@dataclass(frozen=True)
class ParsedGeneration:
    answerable: bool
    abstained: bool
    abstention_reason: str
    answer: str
    citations: list[dict[str, Any]]


def _format_block(index: int, chunk: dict[str, Any]) -> str:
    doc_id = str(chunk.get("doc_id") or chunk.get("doc_key") or "unknown")
    filename = chunk.get("filename")
    page = chunk.get("page", 0)
    section = str(chunk.get("section") or "no_section")
    text = str(chunk.get("text") or "").strip()
    source_parts = [f"doc_id={doc_id}"]
    if filename:
        source_parts.append(f"filename={filename}")
    source_parts.append(f"page={page}")
    source_parts.append(f"section={section}")
    header = f"[{index}] ({', '.join(source_parts)})"
    return f"{header}\n{text}"


def build_prompt(
    question: str,
    chunks: Sequence[dict[str, Any]],
    *,
    max_context_chars: int = 12000,
) -> tuple[list[dict[str, str]], list[dict[str, Any]]]:
    blocks: list[str] = []
    included: list[dict[str, Any]] = []
    used_chars = 0

    for chunk in chunks:
        block = _format_block(len(included) + 1, chunk)
        if included and used_chars + len(block) + 2 > max_context_chars:
            break
        if not included and len(block) > max_context_chars:
            block = block[:max_context_chars]
        blocks.append(block)
        included.append(chunk)
        used_chars += len(block) + 2

    context_text = "\n\n".join(blocks)
    user_prompt = (
        f"Question: {question}\n\n"
        f"Policy Context:\n{context_text}\n\n"
        "Return strict JSON only."
    )
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_prompt},
    ]
    return messages, included


def _extract_json(raw_text: str) -> dict[str, Any] | None:
    cleaned = _CODE_FENCE.sub("", raw_text.strip()).strip()
    try:
        parsed = json.loads(cleaned)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start == -1 or end <= start:
            return None
        try:
            parsed = json.loads(cleaned[start : end + 1])
            return parsed if isinstance(parsed, dict) else None
        except json.JSONDecodeError:
            return None


def parse_generation_output(
    raw_text: str,
    included_chunks: Sequence[dict[str, Any]],
) -> ParsedGeneration:
    payload = _extract_json(raw_text)
    if payload is None:
        return ParsedGeneration(
            answerable=False,
            abstained=True,
            abstention_reason="insufficient_context",
            answer=ABSTENTION_ANSWER,
            citations=[],
        )

    answerable = bool(payload.get("answerable", False))
    reason = str(payload.get("abstention_reason") or "").strip().lower()
    answer = str(payload.get("answer") or "").strip()
    raw_citations = payload.get("citations") or []

    citations: list[dict[str, Any]] = []
    seen: set[tuple[str, int, str]] = set()
    if isinstance(raw_citations, list):
        for item in raw_citations:
            if not isinstance(item, int) or isinstance(item, bool):
                continue
            if not 1 <= item <= len(included_chunks):
                continue
            chunk = included_chunks[item - 1]
            doc_id = str(chunk.get("doc_id") or chunk.get("doc_key") or "")
            page = int(chunk.get("page") or 0)
            section = str(chunk.get("section") or "")
            key = (doc_id, page, section)
            if key in seen:
                continue
            seen.add(key)
            citation: dict[str, Any] = {
                "doc_id": doc_id,
                "document_id": doc_id,
                "page": page,
                "section": section,
                "snippet": str(chunk.get("text") or "")[:300],
                "score": float(chunk.get("score") or 0.0),
            }
            if chunk.get("filename"):
                citation["filename"] = chunk["filename"]
            citations.append(citation)

    if not answerable or not citations or not answer:
        if reason not in {"unanswerable", "irrelevant", "insufficient_context"}:
            reason = "insufficient_context"
        return ParsedGeneration(
            answerable=False,
            abstained=True,
            abstention_reason=reason,
            answer=answer if (not answerable and answer) else ABSTENTION_ANSWER,
            citations=[],
        )

    return ParsedGeneration(
        answerable=True,
        abstained=False,
        abstention_reason="none",
        answer=answer,
        citations=citations,
    )

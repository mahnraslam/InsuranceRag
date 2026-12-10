from __future__ import annotations

import os
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Callable

from tokenizers import Tokenizer

from services.ingestion.parser import ParsedDocument
from services.ingestion.sections import detect_sections

SentenceCounter = Callable[[str], int]
_SENTENCE_BOUNDARY = re.compile(r"(?<=[.!?])\s+")


@dataclass(frozen=True)
class DocumentChunk:
    text: str
    page: int
    page_end: int
    section: str
    chunk_index: int


@lru_cache(maxsize=1)
def _bge_tokenizer() -> Tokenizer:
    cache_dir = Path(
        os.getenv("FASTEMBED_CACHE_PATH", str(Path.home() / ".cache" / "fastembed"))
    )
    tokenizer_files = sorted(cache_dir.rglob("tokenizer.json"))
    matching = [
        path for path in tokenizer_files if "bge-small-en-v1.5" in str(path).lower()
    ]
    if len(matching) == 1:
        return Tokenizer.from_file(str(matching[0]))
    if len(tokenizer_files) == 1:
        return Tokenizer.from_file(str(tokenizer_files[0]))
    raise FileNotFoundError(
        f"Could not uniquely identify the BGE tokenizer under {cache_dir}: "
        f"{[str(path) for path in tokenizer_files]}"
    )


def count_bge_tokens(text: str) -> int:
    return len(_bge_tokenizer().encode(text, add_special_tokens=False).ids)


def _split_long_sentence(
    sentence: str,
    max_tokens: int,
    count_tokens: SentenceCounter,
) -> list[str]:
    words = sentence.split()
    pieces: list[str] = []
    current: list[str] = []
    for word in words:
        candidate = " ".join([*current, word])
        if current and count_tokens(candidate) > max_tokens:
            pieces.append(" ".join(current))
            current = [word]
        else:
            current.append(word)
        if count_tokens(" ".join(current)) > max_tokens:
            raise ValueError("A single token exceeds the available chunk token budget")
    if current:
        pieces.append(" ".join(current))
    return pieces


def _sentence_units(text: str, max_tokens: int, count_tokens: SentenceCounter) -> list[str]:
    sentences = [
        sentence.strip()
        for sentence in _SENTENCE_BOUNDARY.split(text)
        if sentence.strip()
    ]
    units: list[str] = []
    for sentence in sentences or [text.strip()]:
        if count_tokens(sentence) <= max_tokens:
            units.append(sentence)
        else:
            units.extend(_split_long_sentence(sentence, max_tokens, count_tokens))
    return units


def _overlap_start(
    units: list[str],
    current_start: int,
    current_end: int,
    target_tokens: int,
    count_tokens: SentenceCounter,
) -> int:
    if target_tokens <= 0:
        return current_end
    overlap_tokens = 0
    next_start = current_end
    for index in range(current_end - 1, current_start - 1, -1):
        unit_tokens = count_tokens(units[index])
        if overlap_tokens + unit_tokens > target_tokens:
            break
        overlap_tokens += unit_tokens
        next_start = index
    return max(current_start + 1, next_start)


def chunk_document(
    parsed: ParsedDocument,
    size: int,
    overlap: int,
    count_tokens: SentenceCounter,
    doc_title: str = "document",
) -> list[DocumentChunk]:
    if size not in (256, 512):
        raise ValueError("size must be 256 or 512 tokens")
    if overlap not in (0, 10, 20):
        raise ValueError("overlap must be 0, 10, or 20 percent")

    chunks: list[DocumentChunk] = []
    for block in detect_sections(parsed):
        header = f"{doc_title} > {block.section}\n"
        body_budget = size - count_tokens(header)
        if body_budget <= 0:
            raise ValueError("Document title and section exceed the chunk token budget")
        units = _sentence_units(block.text, body_budget, count_tokens)
        start = 0
        while start < len(units):
            end = start
            body: list[str] = []
            while end < len(units):
                candidate = " ".join([*body, units[end]])
                if count_tokens(header + candidate) > size:
                    break
                body.append(units[end])
                end += 1
            if end == start:
                raise ValueError("Unable to fit sentence within the configured chunk size")
            text = header + " ".join(body)
            if count_tokens(text) > size:
                raise AssertionError("Chunk exceeded configured token budget")
            chunks.append(
                DocumentChunk(
                    text=text,
                    page=block.page,
                    page_end=block.page,
                    section=block.section,
                    chunk_index=len(chunks),
                )
            )
            if end >= len(units):
                break
            start = _overlap_start(
                units,
                start,
                end,
                int(size * overlap / 100),
                count_tokens,
            )
    return chunks

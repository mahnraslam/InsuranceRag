"""Page text for the policy PDFs, produced by the ingestion parser (with OCR).

Both the converter and the validator read pages through this module so that a
supporting quote is checked against exactly the text the RAG pipeline indexes.
OCR is slow, so parsed pages are cached under ``.cache/eval_pages`` keyed by the
PDF's SHA-256 and the parser's OCR render scale.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POLICY_DIR = ROOT / "data" / "policies"
CACHE_DIR = ROOT / ".cache" / "eval_pages"

_QUOTE_MAP = str.maketrans(
    {
        "‘": "'",
        "’": "'",
        "“": '"',
        "”": '"',
        "–": "-",
        "—": "-",
        " ": " ",
    }
)
_WHITESPACE = re.compile(r"\s+")


def normalize(text: str) -> str:
    """Whitespace-insensitive form used for quote matching.

    OCR of the scanned wordings frequently drops the spaces between words
    ("thenearestrepairers"), so all whitespace is removed rather than collapsed.
    Typographic quotes and dashes are folded to ASCII. Case and every other
    character are kept, so the match is otherwise verbatim.
    """
    text = unicodedata.normalize("NFKC", text).translate(_QUOTE_MAP)
    return _WHITESPACE.sub("", text)


def quote_on_page(quote: str, page_text: str) -> bool:
    needle = normalize(quote)
    return bool(needle) and needle in normalize(page_text)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _ensure_root_on_path() -> None:
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))


def _parse(path: Path) -> list[dict]:
    _ensure_root_on_path()
    from services.ingestion.parser import parse_pdf

    document = parse_pdf(path)
    return [
        {"page": page.number, "ocr_used": page.ocr_used, "text": page.text}
        for page in document.pages
    ]


def load_pages(doc: str, *, policy_dir: Path = POLICY_DIR, use_cache: bool = True) -> list[dict]:
    """Return ``[{page, ocr_used, text}]`` (1-based page numbers) for a policy PDF."""
    path = policy_dir / doc
    if not path.exists():
        raise FileNotFoundError(f"Policy PDF not found: {path}")
    if not use_cache:
        return _parse(path)

    _ensure_root_on_path()
    from services.ingestion.parser import OCR_RENDER_SCALE

    key = f"{path.stem}-{_sha256(path)[:16]}-s{OCR_RENDER_SCALE}.json"
    cache_file = CACHE_DIR / key
    if cache_file.exists():
        return json.loads(cache_file.read_text(encoding="utf-8"))
    pages = _parse(path)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    # ensure_ascii keeps lone surrogates that pypdf occasionally emits serialisable.
    cache_file.write_text(json.dumps(pages), encoding="utf-8")
    return pages


class PageIndex:
    """Lazy per-document page lookup shared by converter and validator."""

    def __init__(self, policy_dir: Path = POLICY_DIR, *, use_cache: bool = True) -> None:
        self.policy_dir = policy_dir
        self.use_cache = use_cache
        self._docs: dict[str, list[dict]] = {}

    def pages(self, doc: str) -> list[dict]:
        if doc not in self._docs:
            self._docs[doc] = load_pages(doc, policy_dir=self.policy_dir, use_cache=self.use_cache)
        return self._docs[doc]

    def page(self, doc: str, number: int) -> dict | None:
        for page in self.pages(doc):
            if page["page"] == number:
                return page
        return None

    def corpus_text(self) -> str:
        return " ".join(
            page["text"]
            for pdf in sorted(self.policy_dir.glob("*.pdf"))
            for page in self.pages(pdf.name)
        )

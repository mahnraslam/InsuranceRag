from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from services.ingestion.cleaner import repeated_edge_lines  # noqa: E402
from services.ingestion.parser import parse_pdf  # noqa: E402


def _table_like_pages(pages) -> list[int]:
    return [
        page.number
        for page in pages
        if sum(
            bool(re.search(r"\S(?: {2,}|\s\|\s)\S", line))
            for line in page.text.splitlines()
        )
        >= 3
    ]


def inspect(directory: Path, output: Path) -> None:
    pdf_paths = sorted(directory.glob("*.pdf"))
    if not pdf_paths:
        raise FileNotFoundError(f"No PDF files found in {directory}")

    rows: list[str] = [
        "# PDF parsing inspection",
        "",
        "Automated extraction inspection. OCR-derived wording still requires human review.",
        "",
        (
            "| PDF | Pages | Avg chars/page | OCR attempted | OCR succeeded | "
            "Repeated header/footer candidates | Table-like pages |"
        ),
        "|---|---:|---:|---|---|---|---|",
    ]
    for path in pdf_paths:
        parsed = parse_pdf(path)
        average_chars = sum(len(page.text) for page in parsed.pages) / len(parsed.pages)
        edge_lines = sorted(repeated_edge_lines(parsed.pages))
        ocr_attempted_pages = [
            str(page.number) for page in parsed.pages if page.ocr_attempted
        ]
        ocr_succeeded_pages = [
            str(page.number) for page in parsed.pages if page.ocr_used
        ]
        table_pages = _table_like_pages(parsed.pages)
        rows.append(
            f"| {path.name} | {len(parsed.pages)} | {average_chars:.1f} | "
            f"{', '.join(ocr_attempted_pages) or 'none'} | "
            f"{', '.join(ocr_succeeded_pages) or 'none'} | "
            f"{'; '.join(edge_lines) or 'none'} | "
            f"{', '.join(map(str, table_pages)) or 'none'} |"
        )

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n".join(rows) + "\n", encoding="utf-8")
    print(f"parse inspection: PASS ({len(pdf_paths)} PDFs)")
    print(f"report: {output}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Inspect parsing of policy PDFs.")
    parser.add_argument("directory", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    try:
        inspect(args.directory, args.out)
    except (FileNotFoundError, ValueError, RuntimeError) as exc:
        print(f"parse inspection failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

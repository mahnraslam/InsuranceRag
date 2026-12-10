"""Convert the Markdown benchmark plus curated evidence into the JSONL datasets.

    python eval/convert_benchmark.py

Reads ``eval/dataset/InsuranceRAG_Evaluation_Benchmark_FINAL_REVIEWED.md`` and
``eval/benchmark_evidence.py``, re-checks every supporting quote against the
parser/OCR text of its cited PDF page, and writes ``questions.jsonl`` (50) and
``dev_questions.jsonl`` (10). Exits non-zero if any quote is not found.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parent
if str(EVAL_DIR) not in sys.path:
    sys.path.insert(0, str(EVAL_DIR))

import benchmark_evidence as ev  # noqa: E402
from pdf_pages import PageIndex, normalize, quote_on_page  # noqa: E402

MARKDOWN = EVAL_DIR / "dataset" / "InsuranceRAG_Evaluation_Benchmark_FINAL_REVIEWED.md"
OUT_TEST = EVAL_DIR / "dataset" / "questions.jsonl"
OUT_DEV = EVAL_DIR / "dataset" / "dev_questions.jsonl"

CATEGORY_HEADINGS = {
    "simple factual": "simple_factual",
    "complex / conditional": "complex_conditional",
    "cross-document reasoning": "cross_document",
    "exclusions / limitations": "exclusions_limitations",
    "unanswerable": "unanswerable",
    "irrelevant": "irrelevant",
}
ABSTAIN_CATEGORIES = {"unanswerable", "irrelevant"}


def parse_markdown(path: Path = MARKDOWN) -> dict[str, dict]:
    records: dict[str, dict] = {}
    category: str | None = None
    current: dict | None = None
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if line.startswith("### "):
            category = CATEGORY_HEADINGS.get(line[4:].strip().lower())
            continue
        match = re.match(r"#### (Q\d{3}): (.+)", line)
        if match:
            if category is None:
                raise ValueError(f"Question outside a category section: {line}")
            current = {"id": match.group(1), "category": category, "question": match.group(2)}
            records[current["id"]] = current
            continue
        if current is None:
            continue
        field = re.match(r"(?:- )?\*\*(.+?):\*\* (.+)", line)
        if field:
            key = field.group(1).strip().lower()
            mapping = {
                "reference answer": "answer",
                "verification status": "status",
                "reviewer notes": "reviewer_notes",
            }
            if key in mapping:
                current[mapping[key]] = field.group(2).strip()
    return records


def _method(spec: dict, category: str) -> str:
    if spec.get("contexts"):
        visual = any("visual" in note for note in spec.get("notes", [])) or spec.get(
            "manual_review"
        )
        return "quote_match+model_visual_page_check" if visual else "quote_match"
    if spec.get("absent_terms"):
        return "corpus_absence_check"
    if category in ABSTAIN_CATEGORIES:
        return "scope_review"
    return "none"


def build_record(record_id: str, spec: dict, markdown: dict[str, dict], pages: PageIndex) -> dict:
    base = markdown[spec["src"]] if spec.get("src") else {}
    category = spec.get("category") or base["category"]
    question = spec.get("question") or base["question"]
    answer = spec.get("answer") or base["answer"]
    contexts = [dict(ctx) for ctx in spec.get("contexts", [])]

    failures = []
    for ctx in contexts:
        page = pages.page(ctx["doc"], ctx["page"])
        if page is None or not quote_on_page(ctx["quote"], page["text"]):
            failures.append(f"{ctx['doc']} p{ctx['page']}: {ctx['quote'][:60]!r}")
    absent_terms = spec.get("absent_terms", [])
    corpus = normalize(pages.corpus_text()).lower() if absent_terms else ""
    present = [term for term in absent_terms if normalize(term).lower() in corpus]
    failures += [f"term unexpectedly present in corpus: {term!r}" for term in present]

    manual_reason = spec.get("manual_review")
    if failures:
        manual_reason = "; ".join(filter(None, [manual_reason, *failures]))

    if contexts:
        quote_check = "fail" if failures else "pass"
    elif absent_terms:
        quote_check = "fail" if failures else "absent_terms_pass"
    else:
        quote_check = "not_applicable"

    notes = list(spec.get("notes", []))
    if spec.get("replaces"):
        notes.append(
            f"Added to cover assignment sample query {spec['sample']}; replaces benchmark "
            f"{spec['replaces']} (moved to the dev split) to keep category counts."
        )
    human = spec.get("human_review")
    verified_by = ev.VERIFIED_BY
    if human:
        verified_by = (
            f"human: {human['reviewer']} (reviewed against the cited PDF page); quotes also "
            "matched automatically against parser/OCR page text"
        )
    return {
        "id": record_id,
        "category": category,
        "question": question,
        "answer": answer,
        "answerable": category not in ABSTAIN_CATEGORIES,
        "reference_contexts": contexts,
        "absent_terms": absent_terms,
        "source": {
            "benchmark_id": spec.get("src"),
            "assignment_sample_query": spec.get("sample"),
            "benchmark_status_before": base.get("status"),
        },
        "verified_by": verified_by,
        "verified_at": human["reviewed_at"] if human else ev.VERIFIED_AT,
        "verification": {
            "method": "human_review+quote_match" if human else _method(spec, category),
            "human_verified": bool(human),
            "human_reviewer": human["reviewer"] if human else None,
            "human_review_decision": human["decision"] if human else None,
            "quote_check": quote_check,
            "answer_changed": spec.get("answer_changed"),
            "page_corrected": spec.get("page_corrected"),
            "notes": notes,
            "needs_manual_review": bool(manual_reason),
            "manual_review_reason": manual_reason,
        },
    }, failures


def build(pages: PageIndex | None = None) -> tuple[list[dict], list[dict], list[str]]:
    pages = pages or PageIndex()
    markdown = parse_markdown()
    test, dev, problems = [], [], []
    for index, spec in enumerate(ev.TEST, 1):
        record, failures = build_record(f"q{index:03d}", spec, markdown, pages)
        test.append(record)
        problems += [f"{record['id']}: {failure}" for failure in failures]
    for index, spec in enumerate(ev.DEV, 1):
        record, failures = build_record(f"dev{index:03d}", spec, markdown, pages)
        dev.append(record)
        problems += [f"{record['id']}: {failure}" for failure in failures]
    used = {spec["src"] for spec in ev.TEST if spec.get("src")} | {
        spec["src"] for spec in ev.DEV if spec.get("src")
    }
    unused = sorted(set(markdown) - used)
    if unused:
        problems.append(f"benchmark items not placed in either split: {unused}")
    return test, dev, problems


def write_jsonl(path: Path, records: list[dict]) -> None:
    path.write_text(
        "".join(json.dumps(record, ensure_ascii=False) + "\n" for record in records),
        encoding="utf-8",
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=OUT_TEST)
    parser.add_argument("--dev-out", type=Path, default=OUT_DEV)
    args = parser.parse_args(argv)

    test, dev, problems = build()
    write_jsonl(args.out, test)
    write_jsonl(args.dev_out, dev)
    flagged = [r["id"] for r in test + dev if r["verification"]["needs_manual_review"]]
    quotes = sum(len(r["reference_contexts"]) for r in test + dev)
    print(f"wrote {len(test)} questions -> {args.out}")
    print(f"wrote {len(dev)} dev questions -> {args.dev_out}")
    print(f"quotes checked: {quotes}; failures: {len(problems)}")
    print(f"needs manual review: {', '.join(flagged) or 'none'}")
    for problem in problems:
        print(f"FAIL {problem}")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())

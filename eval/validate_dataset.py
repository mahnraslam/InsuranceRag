"""Validate the evaluation dataset (T-P8-01).

    python eval/validate_dataset.py [--dataset ...] [--dev ...] [--skip-pdf]

Checks record counts, exact category distribution, required fields, unique ids
and questions (within and across splits), placeholders, verification metadata,
and that every supporting quote occurs on its cited PDF page in the text produced
by the ingestion parser (whitespace-insensitive). ``absent_terms`` must not occur
anywhere in the corpus.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from datetime import date
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parent
if str(EVAL_DIR) not in sys.path:
    sys.path.insert(0, str(EVAL_DIR))

from pdf_pages import POLICY_DIR, PageIndex, normalize, quote_on_page  # noqa: E402

EXPECTED = {
    "simple_factual": 15,
    "complex_conditional": 10,
    "cross_document": 10,
    "exclusions_limitations": 5,
    "unanswerable": 5,
    "irrelevant": 5,
}
EXPECTED_TOTAL = 50
EXPECTED_DEV = 10
ABSTAIN_CATEGORIES = {"unanswerable", "irrelevant"}
REQUIRED_FIELDS = {
    "id",
    "category",
    "question",
    "answer",
    "answerable",
    "reference_contexts",
    "source",
    "verified_by",
    "verified_at",
    "verification",
}
VERIFICATION_FIELDS = {
    "method",
    "human_verified",
    "quote_check",
    "needs_manual_review",
    "manual_review_reason",
}
HUMAN_CLAIM = re.compile(r"(?<!not )\b(human|manually)[- ]verified", re.IGNORECASE)
PLACEHOLDER = re.compile(r"\bPENDING|P0 scaffold|\bTODO\b|\bTBD\b|\bPLACEHOLDER\b", re.IGNORECASE)


def load_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        raise FileNotFoundError(f"Missing dataset: {path}")
    records = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            records.append(json.loads(line))
        except json.JSONDecodeError as exc:
            raise ValueError(f"{path.name}:{line_number}: invalid JSON: {exc}") from exc
    return records


def _norm_question(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def check_record(record: dict, *, policy_dir: Path = POLICY_DIR) -> list[str]:
    """Schema, metadata and consistency checks that need no PDF text."""
    rid = record.get("id", "<no id>")
    errors = []
    missing = REQUIRED_FIELDS - record.keys()
    if missing:
        return [f"{rid}: missing fields {sorted(missing)}"]
    if record["category"] not in EXPECTED:
        errors.append(f"{rid}: unknown category {record['category']!r}")
    for field in ("question", "answer", "verified_by"):
        if not isinstance(record[field], str) or not record[field].strip():
            errors.append(f"{rid}: empty {field}")
    for field in ("question", "answer", "verified_by"):
        if isinstance(record[field], str) and PLACEHOLDER.search(record[field]):
            errors.append(f"{rid}: placeholder text in {field}")
    try:
        date.fromisoformat(str(record["verified_at"]))
    except ValueError:
        errors.append(f"{rid}: verified_at is not an ISO date")

    abstain = record["category"] in ABSTAIN_CATEGORIES
    if record["answerable"] is not (not abstain):
        errors.append(f"{rid}: answerable={record['answerable']} inconsistent with category")

    contexts = record["reference_contexts"]
    if not isinstance(contexts, list):
        errors.append(f"{rid}: reference_contexts must be a list")
        contexts = []
    if not abstain and not contexts:
        errors.append(f"{rid}: answerable record has no reference_contexts")
    for ctx in contexts:
        if not {"doc", "page", "quote"} <= set(ctx):
            errors.append(f"{rid}: reference_context missing doc/page/quote")
            continue
        if not (policy_dir / ctx["doc"]).exists():
            errors.append(f"{rid}: unknown document {ctx['doc']!r}")
        if not isinstance(ctx["page"], int) or ctx["page"] < 1:
            errors.append(f"{rid}: invalid page {ctx['page']!r}")
        if len(normalize(str(ctx["quote"]))) < 15:
            errors.append(f"{rid}: quote too short to be evidence: {ctx['quote']!r}")

    verification = record["verification"]
    if not isinstance(verification, dict) or VERIFICATION_FIELDS - verification.keys():
        errors.append(f"{rid}: verification metadata incomplete")
        return errors
    if not isinstance(verification["human_verified"], bool):
        errors.append(f"{rid}: human_verified must be a boolean")
    elif verification["human_verified"] and not verification.get("human_reviewer"):
        errors.append(f"{rid}: human_verified is true but no human_reviewer is recorded")
    elif not verification["human_verified"] and HUMAN_CLAIM.search(record["verified_by"]):
        errors.append(f"{rid}: verified_by claims human verification but human_verified is false")
    if verification["needs_manual_review"] and not verification["manual_review_reason"]:
        errors.append(f"{rid}: needs_manual_review without manual_review_reason")
    if not verification["needs_manual_review"] and verification["manual_review_reason"]:
        errors.append(f"{rid}: manual_review_reason set but needs_manual_review is false")
    if verification["quote_check"] == "fail":
        errors.append(f"{rid}: recorded quote_check is 'fail'")
    if contexts and verification["quote_check"] != "pass":
        errors.append(f"{rid}: quote_check must be 'pass' for records with quotes")
    return errors


def check_quotes(record: dict, pages: PageIndex) -> list[str]:
    errors = []
    for ctx in record.get("reference_contexts", []):
        try:
            page = pages.page(ctx["doc"], ctx["page"])
        except FileNotFoundError:
            continue  # reported by check_record
        if page is None:
            errors.append(f"{record['id']}: {ctx['doc']} has no page {ctx['page']}")
        elif not quote_on_page(ctx["quote"], page["text"]):
            errors.append(
                f"{record['id']}: quote not found on {ctx['doc']} p{ctx['page']}: "
                f"{ctx['quote'][:70]!r}"
            )
    return errors


def check_absent_terms(records: list[dict], pages: PageIndex) -> list[str]:
    wanted = [(r["id"], t) for r in records for t in r.get("absent_terms") or []]
    if not wanted:
        return []
    corpus = normalize(pages.corpus_text()).lower()
    return [
        f"{rid}: absent term {term!r} occurs in the corpus"
        for rid, term in wanted
        if normalize(term).lower() in corpus
    ]


def validate(
    records: list[dict],
    dev: list[dict],
    *,
    pages: PageIndex | None = None,
    check_pdf: bool = True,
    policy_dir: Path = POLICY_DIR,
) -> list[str]:
    errors = []
    if len(records) != EXPECTED_TOTAL:
        errors.append(f"dataset: {len(records)} questions; expected {EXPECTED_TOTAL}")
    if len(dev) != EXPECTED_DEV:
        errors.append(f"dev: {len(dev)} questions; expected {EXPECTED_DEV}")
    counts = Counter(r.get("category") for r in records)
    for category, expected in EXPECTED.items():
        if counts[category] != expected:
            errors.append(f"category {category}={counts[category]} expected={expected}")

    ids = Counter(r.get("id") for r in records + dev)
    errors += [f"duplicate id {rid}" for rid, n in ids.items() if n > 1]
    for split in (records, dev):
        questions = Counter(_norm_question(r.get("question", "")) for r in split)
        errors += [f"duplicate question: {q!r}" for q, n in questions.items() if n > 1]
    overlap = {_norm_question(r.get("question", "")) for r in records} & {
        _norm_question(r.get("question", "")) for r in dev
    }
    errors += [f"dev question also in test set: {q!r}" for q in sorted(overlap)]
    overlap_src = {
        r["source"].get("benchmark_id") for r in records if isinstance(r.get("source"), dict)
    } & {r["source"].get("benchmark_id") for r in dev if isinstance(r.get("source"), dict)}
    overlap_src.discard(None)
    errors += [f"benchmark item {s} used in both splits" for s in sorted(overlap_src)]

    for record in records + dev:
        errors += check_record(record, policy_dir=policy_dir)
    if check_pdf:
        pages = pages or PageIndex(policy_dir)
        for record in records + dev:
            errors += check_quotes(record, pages)
        errors += check_absent_terms(records + dev, pages)
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate the evaluation dataset.")
    parser.add_argument("--dataset", type=Path, default=EVAL_DIR / "dataset" / "questions.jsonl")
    parser.add_argument("--dev", type=Path, default=EVAL_DIR / "dataset" / "dev_questions.jsonl")
    parser.add_argument(
        "--skip-pdf", action="store_true", help="skip quote-on-page checks (schema only)"
    )
    args = parser.parse_args(argv)

    try:
        records = load_jsonl(args.dataset)
        dev = load_jsonl(args.dev)
    except (FileNotFoundError, ValueError) as exc:
        print(f"dataset: FAIL ({exc})")
        return 1
    errors = validate(records, dev, check_pdf=not args.skip_pdf)
    if errors:
        print(f"dataset: FAIL ({len(errors)} problems)")
        for error in errors:
            print(f"  - {error}")
        return 1

    quotes = sum(len(r["reference_contexts"]) for r in records + dev)
    flagged = [r["id"] for r in records + dev if r["verification"]["needs_manual_review"]]
    human = sum(r["verification"]["human_verified"] for r in records + dev)
    print(f"dataset: PASS; {len(records)} questions; category counts exact")
    print(f"dev split: {len(dev)} questions, none shared with the {len(records)}")
    if args.skip_pdf:
        print("quote check: SKIPPED (--skip-pdf)")
    else:
        print(
            f"every answerable record has a verbatim quote that occurs on the cited PDF page "
            f"({quotes} quotes checked)"
        )
    print("no PENDING_HUMAN_VERIFICATION anywhere; verified_by and verified_at present")
    flagged_text = ", ".join(flagged) or "none"
    print(f"human-verified records: {human}; flagged for manual review: {flagged_text}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

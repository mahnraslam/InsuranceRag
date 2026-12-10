from __future__ import annotations

import copy
import json
import sys
from collections import Counter
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
EVAL_DIR = ROOT / "eval"
sys.path.insert(0, str(EVAL_DIR))

import benchmark_evidence as ev  # noqa: E402
import convert_benchmark  # noqa: E402
import validate_dataset as vd  # noqa: E402
from pdf_pages import CACHE_DIR, PageIndex, normalize, quote_on_page  # noqa: E402

DATASET = EVAL_DIR / "dataset" / "questions.jsonl"
DEV = EVAL_DIR / "dataset" / "dev_questions.jsonl"
DOC = "Domestic-Air-Travel-Policy-Wording.pdf"


class FakePages(PageIndex):
    """In-memory page text so unit tests never run OCR."""

    def __init__(self, docs: dict[str, dict[int, str]]) -> None:
        super().__init__(ROOT / "data" / "policies")
        self._fake = docs

    def pages(self, doc: str) -> list[dict]:
        return [
            {"page": number, "ocr_used": False, "text": text}
            for number, text in self._fake.get(doc, {}).items()
        ]

    def corpus_text(self) -> str:
        return " ".join(t for pages in self._fake.values() for t in pages.values())


def _record(rid: str = "q1", category: str = "simple_factual", **overrides) -> dict:
    answerable = category not in vd.ABSTAIN_CATEGORIES
    record = {
        "id": rid,
        "category": category,
        "question": f"Question {rid}?",
        "answer": "An answer.",
        "answerable": answerable,
        "reference_contexts": (
            [{"doc": DOC, "page": 2, "quote": "maximum of 7 consecutive days"}]
            if answerable
            else []
        ),
        "absent_terms": [],
        "source": {"benchmark_id": None},
        "verified_by": "automated quote match; not human-verified",
        "verified_at": "2026-12-10",
        "verification": {
            "method": "quote_match" if answerable else "scope_review",
            "human_verified": False,
            "quote_check": "pass" if answerable else "not_applicable",
            "needs_manual_review": False,
            "manual_review_reason": None,
        },
    }
    record.update(overrides)
    return record


def _split() -> tuple[list[dict], list[dict]]:
    records, n = [], 0
    for category, count in vd.EXPECTED.items():
        for _ in range(count):
            n += 1
            records.append(_record(f"q{n:03d}", category))
    dev = [_record(f"dev{i:03d}", "irrelevant") for i in range(1, 11)]
    return records, dev


FAKE = FakePages(
    {DOC: {2: "Period of cover: up to a maximum of 7\nconsecutive  days within Pakistan"}}
)


# --- quote matching ---------------------------------------------------------------


def test_quote_matching_ignores_whitespace_and_typographic_quotes():
    assert quote_on_page("the nearest repairers", "thenearestrepairers and")
    assert quote_on_page("Insured’s Driver", "Insured's  Driver")
    assert not quote_on_page("Rs.700", "not exceeding Rs.70o")
    assert not quote_on_page("", "anything")
    assert normalize("a \n b\tc") == "abc"


# --- validator ------------------------------------------------------------------------


def test_valid_synthetic_dataset_passes():
    records, dev = _split()
    assert vd.validate(records, dev, pages=FAKE) == []


@pytest.mark.parametrize(
    "mutate, expected",
    [
        (lambda r, d: r.pop(), "50"),
        (lambda r, d: d.pop(), "dev: 9"),
        (lambda r, d: r[0].update(category="cross_document"), "category simple_factual=14"),
        (lambda r, d: r[1].update(question=r[0]["question"]), "duplicate question"),
        (lambda r, d: d[0].update(question=r[0]["question"]), "dev question also in test"),
        (lambda r, d: r[1].update(id=r[0]["id"]), "duplicate id"),
        (lambda r, d: r[0].pop("verified_at"), "missing fields"),
        (lambda r, d: r[0].update(answer="PENDING_HUMAN_VERIFICATION"), "placeholder"),
        (lambda r, d: r[0].update(reference_contexts=[]), "no reference_contexts"),
        (lambda r, d: r[-1].update(answerable=True), "inconsistent with category"),
    ],
)
def test_validator_rejects_structural_problems(mutate, expected):
    records, dev = _split()
    mutate(records, dev)
    errors = vd.validate(records, dev, pages=FAKE)
    assert any(expected in error for error in errors), errors


def test_validator_rejects_quote_not_on_cited_page():
    records, dev = _split()
    records[0]["reference_contexts"][0]["quote"] = "maximum of 92 consecutive days"
    errors = vd.validate(records, dev, pages=FAKE)
    assert any("quote not found" in e for e in errors), errors


def test_validator_rejects_wrong_page():
    records, dev = _split()
    records[0]["reference_contexts"][0]["page"] = 3
    errors = vd.validate(records, dev, pages=FAKE)
    assert any("has no page 3" in e for e in errors), errors


def test_validator_rejects_unknown_document():
    records, dev = _split()
    records[0]["reference_contexts"][0]["doc"] = "Missing.pdf"
    errors = vd.validate(records, dev, pages=FAKE)
    assert any("unknown document" in e for e in errors), errors


def test_validator_rejects_absent_term_found_in_corpus():
    records, dev = _split()
    records[-6]["absent_terms"] = ["Pakistan"]
    errors = vd.validate(records, dev, pages=FAKE)
    assert any("absent term 'Pakistan'" in e for e in errors), errors


def test_validator_rejects_dishonest_verification_metadata():
    records, dev = _split()
    records[0]["verification"]["human_verified"] = True
    records[1]["verified_by"] = "human-verified by reviewer"
    records[2]["verification"]["needs_manual_review"] = True
    records[3]["verification"]["quote_check"] = "fail"
    errors = vd.validate(records, dev, pages=FAKE)
    for rid, text in [
        ("q001", "no human_reviewer"),
        ("q002", "claims human verification"),
        ("q003", "without manual_review_reason"),
        ("q004", "quote_check is 'fail'"),
    ]:
        assert any(e.startswith(rid) and text in e for e in errors), (rid, errors)


def test_load_jsonl_reports_bad_json(tmp_path):
    path = tmp_path / "bad.jsonl"
    path.write_text('{"id": 1}\n{not json}\n', encoding="utf-8")
    with pytest.raises(ValueError, match="bad.jsonl:2"):
        vd.load_jsonl(path)


# --- committed dataset ------------------------------------------------------------


@pytest.fixture(scope="module")
def committed() -> tuple[list[dict], list[dict]]:
    return vd.load_jsonl(DATASET), vd.load_jsonl(DEV)


def test_committed_dataset_passes_schema_checks(committed):
    records, dev = committed
    assert vd.validate(records, dev, check_pdf=False) == []
    assert Counter(r["category"] for r in records) == Counter(vd.EXPECTED)


def test_human_verification_only_where_a_reviewer_is_recorded(committed):
    human = {r["id"] for r in committed[0] + committed[1] if r["verification"]["human_verified"]}
    assert human == {"q015", "q024"}
    for record in committed[0] + committed[1]:
        verification = record["verification"]
        if record["id"] in human:
            assert verification["human_reviewer"] == ev.HUMAN_REVIEWER
            assert ev.HUMAN_REVIEWER in record["verified_by"]
        else:
            assert verification["human_reviewer"] is None
            assert "not human-verified" in record["verified_by"]


def test_all_assignment_sample_queries_are_in_the_test_set(committed):
    questions = {r["question"] for r in committed[0]}
    covered = {r["source"]["assignment_sample_query"] for r in committed[0]}
    assert set(ev.SAMPLE_QUERIES) <= covered
    assert set(ev.SAMPLE_QUERIES.values()) <= questions


def test_no_records_left_awaiting_manual_review(committed):
    records = committed[0] + committed[1]
    flagged = [r["id"] for r in records if r["verification"]["needs_manual_review"]]
    assert flagged == []


def test_converter_output_matches_committed_files(committed):
    """Rebuild from the Markdown + evidence (quotes checked against fake pages that
    contain every quote) and compare with the committed JSONL, so edits to the
    evidence module cannot silently diverge from the dataset."""
    docs: dict[str, dict[int, str]] = {}
    for spec in ev.TEST + ev.DEV:
        for ctx in spec.get("contexts", []):
            docs.setdefault(ctx["doc"], {}).setdefault(ctx["page"], "")
            docs[ctx["doc"]][ctx["page"]] += " " + ctx["quote"]
    test, dev, problems = convert_benchmark.build(FakePages(docs))
    assert problems == []
    assert test == committed[0]
    assert dev == committed[1]


def test_converter_flags_quote_missing_from_page():
    spec = copy.deepcopy(ev.TEST[0])
    markdown = convert_benchmark.parse_markdown()
    record, failures = convert_benchmark.build_record("x", spec, markdown, FakePages({}))
    assert failures
    assert record["verification"]["quote_check"] == "fail"
    assert record["verification"]["needs_manual_review"] is True


def test_markdown_parser_reads_all_fifty_items():
    markdown = convert_benchmark.parse_markdown()
    assert len(markdown) == 50
    assert Counter(r["category"] for r in markdown.values()) == Counter(vd.EXPECTED)
    assert all(r.get("answer") for r in markdown.values())


@pytest.mark.skipif(
    len(list(CACHE_DIR.glob("*.json"))) < 5,
    reason="parsed page cache absent; run eval/validate_dataset.py to build it (OCR)",
)
def test_committed_quotes_occur_on_cited_pages_in_cached_parser_text(committed):
    errors = vd.validate(*committed, pages=PageIndex())
    assert errors == []


def test_jsonl_is_one_object_per_line():
    for path in (DATASET, DEV):
        for line in path.read_text(encoding="utf-8").splitlines():
            assert isinstance(json.loads(line), dict)

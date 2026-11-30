from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

EXPECTED = {
    "simple_factual": 15,
    "complex_conditional": 10,
    "cross_document": 10,
    "exclusions_limitations": 5,
    "unanswerable": 5,
    "irrelevant": 5,
}


def load_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        raise SystemExit(f"Missing dataset: {path}")
    records = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        record = json.loads(line)
        missing = {"id", "category", "question", "answer", "reference_contexts"} - record.keys()
        if missing:
            raise SystemExit(f"{path}:{line_number}: missing fields {sorted(missing)}")
        records.append(record)
    return records


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", default="eval/dataset/questions.jsonl")
    parser.add_argument("--dev", default="eval/dataset/dev_questions.jsonl")
    args = parser.parse_args()

    records = load_jsonl(Path(args.dataset))
    dev = load_jsonl(Path(args.dev))
    counts = Counter(record["category"] for record in records)
    if len(records) != 50:
        print(f"dataset: FAIL ({len(records)} questions; expected 50)")
        return 1
    if len(dev) != 10:
        print(f"dev: FAIL ({len(dev)} questions; expected 10)")
        return 1
    for category, minimum in EXPECTED.items():
        if counts[category] != minimum:
            print(f"category: FAIL {category}={counts[category]} expected={minimum}")
            return 1
    print("dataset: PASS")
    print("50 questions")
    print("10 dev questions")
    print("categories: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

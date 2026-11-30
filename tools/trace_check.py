from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ACCEPTANCE = ROOT / "docs" / "ACCEPTANCE_R01-R13.md"
TESTS = ROOT / "tests"
SUBCRITERION = re.compile(r"\bR\d{2}\.[a-z]\b")
MARKER = re.compile(r'req\(["\'](R\d{2}\.[a-z])["\']\)')


def main() -> int:
    if not ACCEPTANCE.exists():
        print("MISSING ACCEPTANCE_R01-R13.md")
        return 1

    text = ACCEPTANCE.read_text(encoding="utf-8")
    required = sorted(set(SUBCRITERION.findall(text)))
    markers: set[str] = set()
    for path in TESTS.rglob("*.py"):
        markers.update(MARKER.findall(path.read_text(encoding="utf-8")))

    exit_code = 0
    for req_id in required:
        status = "COVERED" if req_id in markers else "MISSING"
        print(f"{req_id}  {status}")
    print(f"sub-criteria: {len(required)}")
    print(f"tagged tests: {len(markers & set(required))}")
    return exit_code


if __name__ == "__main__":
    sys.exit(main())

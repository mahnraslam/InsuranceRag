from __future__ import annotations

import argparse
import re
from pathlib import Path

SUSPICIOUS = re.compile(
    r"(?i)(gsk_[A-Za-z0-9_-]{20,}|sk-[A-Za-z0-9_-]{20,}|AIza[A-Za-z0-9_-]{20,})"
)
SKIP = {".git", ".venv", "__pycache__", "node_modules"}
SKIP_FILES = {".env"}


def scan(root: Path) -> list[tuple[Path, int]]:
    findings = []
    for path in root.rglob("*"):
        if (
            not path.is_file()
            or path.name in SKIP_FILES
            or any(part in SKIP for part in path.parts)
        ):
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, PermissionError):
            continue
        if SUSPICIOUS.search(text):
            line = text[: SUSPICIOUS.search(text).start()].count("\n") + 1
            findings.append((path, line))
    return findings


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=".")
    args = parser.parse_args()
    findings = scan(Path(args.root).resolve())
    if findings:
        for path, line in findings:
            print(f"SECRET {path}:{line}")
        return 1
    print("redaction: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

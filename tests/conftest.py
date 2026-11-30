from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
ACCEPTANCE = ROOT / "docs" / "ACCEPTANCE_R01-R13.md"
SUBCRITERION = re.compile(r"\bR\d{2}\.[a-z]\b")


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line(
        "markers",
        'req(id): traceability marker for an R01-R13 acceptance sub-criterion',
    )


def pytest_collection_modifyitems(
    session: pytest.Session,
    config: pytest.Config,
    items: list[pytest.Item],
) -> None:
    del session
    valid = set(SUBCRITERION.findall(ACCEPTANCE.read_text(encoding="utf-8")))
    for item in items:
        for marker in item.iter_markers(name="req"):
            req_id = marker.args[0] if marker.args else None
            if req_id not in valid:
                pytest.exit(
                    f"Unknown requirement marker {req_id!r} in {item.nodeid}",
                    returncode=4,
                )

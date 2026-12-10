from __future__ import annotations

from types import SimpleNamespace

import pytest
from pypdf import PdfWriter

from tools.ingest_bulk import _write_inventory
from tools.reindex import _dry_run


@pytest.mark.req("R12.b")
def test_inventory_reports_size_pages_type_chunks_and_status(tmp_path):
    manifest_path = tmp_path / "manifest.json"
    document = tmp_path / "policy.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    with document.open("wb") as target:
        writer.write(target)
    output = tmp_path / "reports" / "inventory.md"

    _write_inventory(
        manifest_path,
        [{"path": "policy.pdf", "doc_type": "home"}],
        {
            "policy.pdf": {
                "status": "indexed",
                "chunk_count": 3,
            }
        },
        output,
    )

    report = output.read_text(encoding="utf-8")
    assert "| policy.pdf | home |" in report
    assert "| 1 | 3 | indexed |" in report
    assert "Documents: 1" in report


def test_reindex_dry_run_reports_atomic_alias_and_retention_plan(capsys):
    client = SimpleNamespace(
        get_aliases=lambda: SimpleNamespace(
            aliases=[
                SimpleNamespace(
                    alias_name="policies_live",
                    collection_name="policies__c512_o10",
                )
            ]
        )
    )

    assert _dry_run(client, 256, 20) == 0

    output = capsys.readouterr().out
    assert "policies__c256_o20__reindex_<run-id>" in output
    assert "policies_live -> policies__c512_o10" in output
    assert "atomically switch" in output
    assert "no collection will be deleted" in output

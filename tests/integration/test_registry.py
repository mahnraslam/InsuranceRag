from pathlib import Path


def test_registry_schema_contains_dedup_and_version_fields():
    sql = (
        Path(__file__).resolve().parents[2]
        / "services"
        / "postgres"
        / "init"
        / "001_registry.sql"
    ).read_text(encoding="utf-8")
    assert "sha256 TEXT NOT NULL UNIQUE" in sql
    assert "doc_key TEXT PRIMARY KEY" in sql
    assert "doc_version INTEGER" in sql
    assert "active BOOLEAN" in sql

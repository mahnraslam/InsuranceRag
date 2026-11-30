from tools.redaction_check import scan


def test_redaction_scanner_finds_no_test_files(tmp_path):
    (tmp_path / "safe.txt").write_text("GROQ_API_KEY=", encoding="utf-8")
    assert scan(tmp_path) == []

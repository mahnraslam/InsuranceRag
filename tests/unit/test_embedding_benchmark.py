import pytest

from tools.bench_embedding import _find_tokenizer, normalize_pdf_text


def test_normalize_pdf_text_replaces_controls_and_normalizes_unicode():
    assert normalize_pdf_text("Ａ\u0000B\x01\nC\t") == "A B \nC\t"


def test_find_tokenizer_prefers_bge_and_rejects_ambiguous_cache(tmp_path):
    bge = tmp_path / "models--bge-small-en-v1.5" / "tokenizer.json"
    other = tmp_path / "other-model" / "tokenizer.json"
    another = tmp_path / "another-model" / "tokenizer.json"
    bge.parent.mkdir(parents=True)
    other.parent.mkdir(parents=True)
    another.parent.mkdir(parents=True)
    bge.touch()
    other.touch()
    another.touch()

    assert _find_tokenizer(tmp_path) == bge

    bge.rename(bge.with_name("tokenizer.bak"))
    with pytest.raises(FileNotFoundError, match="uniquely identify"):
        _find_tokenizer(tmp_path)

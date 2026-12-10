import pytest

from services.ingestion.chunker import chunk_document
from services.ingestion.parser import PageText, ParsedDocument


def _words(text: str) -> int:
    return len(text.split())


@pytest.mark.req("R02.a")
def test_chunks_respect_section_boundaries_and_token_budget():
    document = ParsedDocument(
        pages=[
            PageText(
                1,
                "COVERAGE\n"
                + " ".join(f"coverage sentence {index}." for index in range(40))
                + "\nEXCLUSIONS\n"
                + " ".join(f"exclusion sentence {index}." for index in range(20)),
            )
        ]
    )

    chunks = chunk_document(document, 256, 0, _words, doc_title="Policy")

    assert len(chunks) == 2
    assert all(_words(chunk.text) <= 256 for chunk in chunks)
    assert all(chunk.page == chunk.page_end == 1 for chunk in chunks)
    assert {chunk.section for chunk in chunks} == {"COVERAGE", "EXCLUSIONS"}


@pytest.mark.req("R02.c")
@pytest.mark.parametrize(
    ("size", "overlap", "expected_count"),
    [
        (256, 0, 20),
        (256, 10, 21),
        (256, 20, 24),
        (512, 0, 10),
        (512, 10, 11),
        (512, 20, 12),
    ],
)
def test_supported_configurations_produce_expected_chunk_counts(
    size,
    overlap,
    expected_count,
):
    text = " ".join(f"Policy sentence number {index}." for index in range(1200))
    document = ParsedDocument(pages=[PageText(1, text)])

    chunks = chunk_document(document, size, overlap, _words, doc_title="Policy")

    assert chunks
    assert len(chunks) == expected_count
    assert all(_words(chunk.text) <= size for chunk in chunks)
    assert [chunk.chunk_index for chunk in chunks] == list(range(len(chunks)))


def test_long_sentences_are_split_without_crossing_token_budget():
    document = ParsedDocument(
        pages=[PageText(1, "HEADING\n" + " ".join(["term"] * 400))]
    )
    chunks = chunk_document(document, 256, 10, _words, doc_title="Policy")
    assert len(chunks) > 1
    assert all(_words(chunk.text) <= 256 for chunk in chunks)


def test_chunker_rejects_unsupported_parameters_and_header_budget():
    document = ParsedDocument(pages=[PageText(1, "Some policy text.")])
    with pytest.raises(ValueError, match="size"):
        chunk_document(document, 1024, 0, _words)
    with pytest.raises(ValueError, match="overlap"):
        chunk_document(document, 256, 5, _words)
    with pytest.raises(ValueError, match="section exceed"):
        chunk_document(document, 256, 0, _words, doc_title="x " * 300)

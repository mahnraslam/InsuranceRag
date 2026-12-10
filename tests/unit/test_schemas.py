import pytest

from libs.ragcommon.schemas import Citation, QueryResponse, to_dict


@pytest.mark.req("R09.b")
def test_citation_serializes_with_provenance():
    response = QueryResponse(
        answerable=True,
        answer="Covered",
        citations=[Citation("doc-1", 4, "Coverage", "Verbatim excerpt", 0.91)],
    )
    payload = to_dict(response)
    assert payload["citations"][0] == {
        "doc_id": "doc-1",
        "page": 4,
        "section": "Coverage",
        "snippet": "Verbatim excerpt",
        "score": 0.91,
    }

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from libs.ragcommon.config import Settings
from libs.ragcommon.llm import LLMResult, LLMUnavailableError
from services.generation.main import GenerationDependencies, create_app
from services.generation.prompt import build_prompt, parse_generation_output


class FakeLLMClient:
    def __init__(self, content: str = "", fail: bool = False) -> None:
        self.content = content
        self.fail = fail
        self.calls = 0

    def generate(self, messages, *, max_tokens: int, temperature: float) -> LLMResult:
        self.calls += 1
        if self.fail:
            raise LLMUnavailableError("upstream timeout")
        return LLMResult(
            content=self.content,
            input_tokens=40,
            output_tokens=15,
            model="llama-3.1-8b-instant",
        )


@pytest.mark.req("R08.b")
def test_build_prompt_numbers_blocks_and_bounds_context():
    chunks = [
        {"doc_id": "doc-a", "page": 1, "section": "Cover", "text": "A" * 80},
        {"doc_id": "doc-b", "page": 2, "section": "Excl", "text": "B" * 80},
    ]
    messages, included = build_prompt("What is covered?", chunks, max_context_chars=140)
    assert len(included) == 1
    assert "[1]" in messages[1]["content"]
    assert "[2]" not in messages[1]["content"]


@pytest.mark.req("R09.a")
@pytest.mark.req("R10.b")
def test_parse_generation_output_validates_citations_and_abstains_when_unsupported():
    chunks = [
        {
            "doc_id": "motor",
            "page": 5,
            "section": "Flood",
            "text": "Flood is covered.",
            "score": 0.9,
        }
    ]
    valid = parse_generation_output(
        '```json\n{"answerable": true, "abstention_reason": "none", '
        '"answer": "Flood is covered [1].", "citations": [1, 99]}\n```',
        chunks,
    )
    assert valid.answerable is True
    assert valid.abstained is False
    assert len(valid.citations) == 1
    assert valid.citations[0]["doc_id"] == "motor"
    assert valid.citations[0]["page"] == 5

    no_valid_citation = parse_generation_output(
        '{"answerable": true, "answer": "Supported?", "citations": [99]}',
        chunks,
    )
    assert no_valid_citation.answerable is False
    assert no_valid_citation.abstained is True
    assert no_valid_citation.citations == []

    unanswerable = parse_generation_output(
        '{"answerable": false, "abstention_reason": "unanswerable", '
        '"answer": "Spacecraft are not covered in the provided policy.", "citations": []}',
        chunks,
    )
    assert unanswerable.answerable is False
    assert unanswerable.abstained is True
    assert unanswerable.abstention_reason == "unanswerable"


def test_generate_endpoint_handles_empty_chunks_and_llm_errors():
    fake_llm = FakeLLMClient(fail=True)
    app = create_app(
        settings=Settings(),
        deps=GenerationDependencies(llm_client=fake_llm),
    )
    with TestClient(app) as client:
        empty_resp = client.post("/v1/generate", json={"question": "Bitcoin?", "chunks": []})
        assert empty_resp.status_code == 200
        assert empty_resp.json()["abstained"] is True
        assert fake_llm.calls == 0

        err_resp = client.post(
            "/v1/generate",
            headers={"X-Request-ID": "req-gen-err"},
            json={
                "question": "Is flood covered?",
                "chunks": [{"doc_id": "motor", "page": 5, "section": "Cover", "text": "Flood"}],
            },
        )
        assert err_resp.status_code == 503
        assert err_resp.json()["code"] == "llm_unavailable"
        assert err_resp.json()["request_id"] == "req-gen-err"

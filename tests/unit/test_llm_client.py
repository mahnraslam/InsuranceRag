from __future__ import annotations

from types import SimpleNamespace

import httpx
import pytest
from openai import APITimeoutError, RateLimitError

from libs.ragcommon.config import from_env
from libs.ragcommon.llm import (
    LLMConfigurationError,
    LLMUnavailableError,
    OpenAICompatibleLLMClient,
)


def test_config_loads_p4_groq_and_retrieval_defaults(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "gsk-test-secret")
    monkeypatch.setenv("GROQ_MODEL", "llama-3.1-8b-instant")
    monkeypatch.delenv("LLM_BASE_URL", raising=False)
    monkeypatch.delenv("LLM_MODEL", raising=False)
    monkeypatch.setenv("TOP_K", "7")
    monkeypatch.setenv("MAX_OUTPUT_TOKENS", "256")
    monkeypatch.setenv("LLM_TIMEOUT", "15.5")
    monkeypatch.setenv("LLM_MAX_RETRIES", "3")

    cfg = from_env()
    assert cfg.groq_api_key == "gsk-test-secret"
    assert cfg.groq_model == "llama-3.1-8b-instant"
    assert cfg.llm_base_url == "https://api.groq.com/openai/v1"
    assert cfg.top_k == 7
    assert cfg.max_output_tokens == 256
    assert cfg.llm_timeout == 15.5
    assert cfg.llm_max_retries == 3


def test_config_empty_llm_vars_fall_back_to_groq_and_preserve_custom_url(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "gsk-from-groq")
    monkeypatch.setenv("GROQ_MODEL", "llama-3.3-70b-versatile")
    monkeypatch.setenv("LLM_API_KEY", "")
    monkeypatch.setenv("LLM_MODEL", "")
    monkeypatch.delenv("LLM_BASE_URL", raising=False)

    cfg = from_env()
    assert cfg.llm_api_key == "gsk-from-groq"
    assert cfg.llm_model == "llama-3.3-70b-versatile"
    assert cfg.llm_base_url == "https://api.groq.com/openai/v1"

    monkeypatch.setenv("LLM_BASE_URL", "http://custom-vllm:9000/v1")
    custom_cfg = from_env()
    assert custom_cfg.llm_base_url == "http://custom-vllm:9000/v1"


def test_config_does_not_default_to_mock_when_groq_key_set_without_model(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "gsk-only")
    monkeypatch.delenv("GROQ_MODEL", raising=False)
    monkeypatch.delenv("LLM_MODEL", raising=False)
    monkeypatch.delenv("LLM_BASE_URL", raising=False)

    cfg = from_env()
    assert cfg.llm_model == ""
    client = OpenAICompatibleLLMClient.from_settings(cfg)
    with pytest.raises(LLMConfigurationError, match="GROQ_MODEL"):
        client.generate([{"role": "user", "content": "hi"}], max_tokens=16, temperature=0.0)


def test_config_preserves_mock_llm_defaults(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_MODEL", raising=False)
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.delenv("LLM_MODEL", raising=False)
    monkeypatch.delenv("LLM_BASE_URL", raising=False)

    cfg = from_env()
    assert cfg.llm_base_url == "http://mock-llm:8080/v1"
    assert cfg.llm_model == "mock"


def test_llm_client_requires_key_and_model():
    client = OpenAICompatibleLLMClient(
        base_url="https://api.groq.com/openai/v1",
        api_key="",
        model="llama-3.1-8b-instant",
    )
    with pytest.raises(LLMConfigurationError, match="GROQ_API_KEY"):
        client.generate([{"role": "user", "content": "hi"}], max_tokens=10, temperature=0.0)

    no_model = OpenAICompatibleLLMClient(
        base_url="http://mock-llm:8080/v1",
        api_key="k",
        model="",
    )
    with pytest.raises(LLMConfigurationError, match="GROQ_MODEL"):
        no_model.generate([{"role": "user", "content": "hi"}], max_tokens=10, temperature=0.0)


def test_llm_client_retries_transient_errors_and_redacts_secrets():
    attempts = 0
    sleeps: list[float] = []

    class FakeCompletions:
        def create(self, **_):
            nonlocal attempts
            attempts += 1
            if attempts < 2:
                req = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
                raise RateLimitError(
                    "rate limit with api_key=secret-value",
                    response=httpx.Response(429, request=req),
                    body=None,
                )
            return SimpleNamespace(
                model="llama-3.1-8b-instant",
                choices=[SimpleNamespace(message=SimpleNamespace(content='{"answerable": false}'))],
                usage=SimpleNamespace(prompt_tokens=12, completion_tokens=5),
            )

    fake_openai = SimpleNamespace(chat=SimpleNamespace(completions=FakeCompletions()))
    client = OpenAICompatibleLLMClient(
        base_url="https://api.groq.com/openai/v1",
        api_key="gsk-secret",
        model="llama-3.1-8b-instant",
        max_retries=2,
        client_factory=lambda **_: fake_openai,
        sleep=sleeps.append,
    )

    result = client.generate([{"role": "user", "content": "hi"}], max_tokens=64, temperature=0.0)
    assert attempts == 2
    assert sleeps == [0.5]
    assert result.input_tokens == 12
    assert result.output_tokens == 5

    class AlwaysTimeoutCompletions:
        def create(self, **_):
            req = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
            raise APITimeoutError(request=req)

    failing = OpenAICompatibleLLMClient(
        base_url="https://api.groq.com/openai/v1",
        api_key="gsk-secret",
        model="llama-3.1-8b-instant",
        max_retries=1,
        client_factory=lambda **_: SimpleNamespace(
            chat=SimpleNamespace(completions=AlwaysTimeoutCompletions())
        ),
        sleep=lambda _: None,
    )
    with pytest.raises(LLMUnavailableError, match="2 attempt"):
        failing.generate([{"role": "user", "content": "hi"}], max_tokens=64, temperature=0.0)

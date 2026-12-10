from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Protocol

from openai import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    OpenAI,
    RateLimitError,
)

from libs.ragcommon.config import Settings
from libs.ragcommon.logging import redact


class LLMConfigurationError(RuntimeError):
    """Raised when required LLM credentials or model settings are missing."""


class LLMUnavailableError(RuntimeError):
    """Raised when the upstream LLM fails or times out after bounded retries."""


@dataclass(frozen=True)
class LLMResult:
    content: str
    input_tokens: int
    output_tokens: int
    model: str


class LLMClientProtocol(Protocol):
    def generate(
        self,
        messages: list[dict[str, str]],
        *,
        max_tokens: int,
        temperature: float,
    ) -> LLMResult: ...


class OpenAICompatibleLLMClient:
    """OpenAI-compatible LLM client configured for Groq or mock-llm endpoints."""

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        model: str,
        timeout_seconds: float = 30.0,
        max_retries: int = 2,
        client_factory: Callable[..., Any] | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key
        self._model = model
        self._timeout_seconds = timeout_seconds
        self._max_retries = max(0, max_retries)
        self._sleep = sleep
        factory = client_factory or OpenAI
        self._client = (
            factory(
                base_url=self._base_url,
                api_key=self._api_key or "not-configured",
                timeout=self._timeout_seconds,
                max_retries=0,
            )
            if api_key or "groq.com" not in self._base_url
            else None
        )

    @classmethod
    def from_settings(cls, settings: Settings) -> OpenAICompatibleLLMClient:
        api_key = settings.groq_api_key.strip() or settings.llm_api_key.strip()
        model = settings.groq_model.strip() or settings.llm_model.strip()
        return cls(
            base_url=settings.llm_base_url,
            api_key=api_key,
            model=model,
            timeout_seconds=settings.llm_timeout,
            max_retries=settings.llm_max_retries,
        )

    def generate(
        self,
        messages: list[dict[str, str]],
        *,
        max_tokens: int,
        temperature: float,
    ) -> LLMResult:
        if not self._model:
            raise LLMConfigurationError("GROQ_MODEL (or LLM_MODEL) is not configured")
        if "groq.com" in self._base_url and not self._api_key:
            raise LLMConfigurationError("GROQ_API_KEY is not configured")
        if self._client is None:
            raise LLMConfigurationError("LLM client is not configured")

        last_error: Exception | None = None
        attempts = self._max_retries + 1
        for attempt in range(attempts):
            try:
                response = self._client.chat.completions.create(
                    model=self._model,
                    messages=messages,
                    max_tokens=max_tokens,
                    temperature=temperature,
                )
                choice = response.choices[0]
                content = choice.message.content or ""
                usage = getattr(response, "usage", None)
                input_tokens = int(getattr(usage, "prompt_tokens", 0) or 0)
                output_tokens = int(getattr(usage, "completion_tokens", 0) or 0)
                return LLMResult(
                    content=content,
                    input_tokens=input_tokens,
                    output_tokens=output_tokens,
                    model=getattr(response, "model", self._model) or self._model,
                )
            except (APITimeoutError, APIConnectionError, RateLimitError) as exc:
                last_error = exc
            except APIStatusError as exc:
                status = getattr(exc, "status_code", 500)
                if status not in {408, 429} and status < 500:
                    raise LLMUnavailableError(
                        f"LLM request rejected with HTTP {status}: {redact(str(exc))}"
                    ) from exc
                last_error = exc
            except Exception as exc:
                raise LLMUnavailableError(
                    f"LLM request failed: {redact(str(exc))}"
                ) from exc

            if attempt + 1 < attempts:
                self._sleep(min(2.0**attempt * 0.5, 4.0))

        raise LLMUnavailableError(
            f"LLM unavailable after {attempts} attempt(s): {redact(str(last_error))}"
        )

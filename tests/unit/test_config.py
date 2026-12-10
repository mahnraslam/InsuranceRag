from libs.ragcommon.config import from_env


def test_config_defaults_to_query_logging_disabled(monkeypatch):
    monkeypatch.delenv("LOG_QUERY_TEXT", raising=False)
    settings = from_env()
    assert settings.log_query_text is False


def test_config_service_urls_and_limits_are_environment_driven(monkeypatch):
    monkeypatch.setenv("EMBEDDING_URL", "http://embedding.internal/")
    monkeypatch.setenv("RETRIEVAL_URL", "http://retrieval.internal")
    monkeypatch.setenv("GENERATION_URL", "http://generation.internal")
    monkeypatch.setenv("REDIS_URL", "redis://cache.internal:6379/2")
    monkeypatch.setenv("ABSTAIN_MIN_SCORE", "0.42")
    monkeypatch.setenv("MAX_INFLIGHT", "12")
    monkeypatch.setenv("LLM_BASE_URL", "https://llm.example/v1/")
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("LLM_MODEL", "test-model")

    settings = from_env()

    assert settings.embedding_url == "http://embedding.internal"
    assert settings.retrieval_url == "http://retrieval.internal"
    assert settings.generation_url == "http://generation.internal"
    assert settings.redis_url == "redis://cache.internal:6379/2"
    assert settings.abstain_min_score == 0.42
    assert settings.max_inflight == 12
    assert settings.llm_base_url == "https://llm.example/v1"
    assert settings.llm_api_key == "test-key"
    assert settings.llm_model == "test-model"


def test_config_rejects_unsafe_limits(monkeypatch):
    monkeypatch.setenv("MAX_INFLIGHT", "0")
    try:
        from_env()
    except ValueError as exc:
        assert "MAX_INFLIGHT" in str(exc)
    else:
        raise AssertionError("Expected invalid MAX_INFLIGHT to be rejected")

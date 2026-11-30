from libs.ragcommon.config import from_env


def test_config_defaults_to_query_logging_disabled(monkeypatch):
    monkeypatch.delenv("LOG_QUERY_TEXT", raising=False)
    settings = from_env()
    assert settings.log_query_text is False

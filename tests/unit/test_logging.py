from libs.ragcommon.logging import redact


def test_redact_removes_secret_fields_and_strings():
    assert redact({"api_key": "secret", "message": "authorization=Bearer abc"}) == {
        "api_key": "[REDACTED]",
        "message": "authorization=[REDACTED]",
    }

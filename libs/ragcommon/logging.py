import logging
import re
from typing import Any

try:
    import structlog
except ImportError:  # Dependency is optional until observability phase starts.
    structlog = None

_AUTHORIZATION = re.compile(
    r"(?i)(authorization\s*[=:]\s*)(?:bearer\s+)?[^\s,]+"
)
_SENSITIVE = re.compile(
    r"(?i)(api[_-]?key|password|secret|token)\s*[=:]\s*[^\s,]+"
)


def redact(value: Any) -> Any:
    if isinstance(value, str):
        value = _AUTHORIZATION.sub(r"\1[REDACTED]", value)
        return _SENSITIVE.sub(r"\1=[REDACTED]", value)
    if isinstance(value, dict):
        result = {}
        for key, item in value.items():
            if re.search(r"(?i)(api[_-]?key|authorization|password|secret|token)", str(key)):
                result[key] = "[REDACTED]"
            else:
                result[key] = redact(item)
        return result
    if isinstance(value, (list, tuple)):
        return [redact(item) for item in value]
    return value


def configure_logging(level: str = "INFO") -> None:
    logging.basicConfig(level=getattr(logging, level.upper(), logging.INFO))
    if structlog is None:
        return
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.add_log_level,
            structlog.processors.StackInfoRenderer(),
            structlog.processors.JSONRenderer(serializer=_json_serializer),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(
            getattr(logging, level.upper(), logging.INFO)
        ),
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )


def _json_serializer(value: Any, **_: Any) -> str:
    import json

    return json.dumps(redact(value), ensure_ascii=False)

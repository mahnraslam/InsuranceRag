import os
from dataclasses import dataclass


def _positive_int(name: str, default: int) -> int:
    value = int(os.getenv(name, str(default)))
    if value <= 0:
        raise ValueError(f"{name} must be a positive integer")
    return value


def _score(name: str, default: float) -> float:
    value = float(os.getenv(name, str(default)))
    if not 0.0 <= value <= 1.0:
        raise ValueError(f"{name} must be between 0 and 1")
    return value


@dataclass(frozen=True)
class Settings:
    groq_api_key: str = ""
    groq_model: str = ""
    api_key: str = ""
    qdrant_url: str = "http://qdrant-node1:6333"
    postgres_dsn: str = "postgresql://rag:rag@postgres:5432/rag"
    rabbitmq_url: str = "amqp://guest:guest@rabbitmq:5672/"
    log_query_text: bool = False
    embedding_url: str = "http://embedding:8000"
    retrieval_url: str = "http://retrieval:8000"
    generation_url: str = "http://generation:8000"
    redis_url: str = "redis://redis:6379/0"
    abstain_min_score: float = 0.0
    max_inflight: int = 32
    llm_base_url: str = "http://mock-llm:8080/v1"
    llm_api_key: str = ""
    llm_model: str = "mock"


def from_env() -> Settings:
    return Settings(
        groq_api_key=os.getenv("GROQ_API_KEY", ""),
        groq_model=os.getenv("GROQ_MODEL", ""),
        api_key=os.getenv("API_KEY", ""),
        qdrant_url=os.getenv("QDRANT_URL", "http://qdrant-node1:6333"),
        postgres_dsn=os.getenv(
            "POSTGRES_DSN", "postgresql://rag:rag@postgres:5432/rag"
        ),
        rabbitmq_url=os.getenv(
            "RABBITMQ_URL", "amqp://guest:guest@rabbitmq:5672/"
        ),
        log_query_text=os.getenv("LOG_QUERY_TEXT", "false").lower() == "true",
        embedding_url=os.getenv("EMBEDDING_URL", "http://embedding:8000").rstrip("/"),
        retrieval_url=os.getenv("RETRIEVAL_URL", "http://retrieval:8000").rstrip("/"),
        generation_url=os.getenv("GENERATION_URL", "http://generation:8000").rstrip("/"),
        redis_url=os.getenv("REDIS_URL", "redis://redis:6379/0"),
        abstain_min_score=_score("ABSTAIN_MIN_SCORE", 0.0),
        max_inflight=_positive_int("MAX_INFLIGHT", 32),
        llm_base_url=os.getenv("LLM_BASE_URL", "http://mock-llm:8080/v1").rstrip("/"),
        llm_api_key=os.getenv("LLM_API_KEY", os.getenv("GROQ_API_KEY", "")),
        llm_model=os.getenv("LLM_MODEL", os.getenv("GROQ_MODEL", "mock")),
    )

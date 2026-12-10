import os
from dataclasses import dataclass


def _positive_int(name: str, default: int) -> int:
    value = int(os.getenv(name, str(default)))
    if value <= 0:
        raise ValueError(f"{name} must be a positive integer")
    return value


def _non_negative_int(name: str, default: int) -> int:
    value = int(os.getenv(name, str(default)))
    if value < 0:
        raise ValueError(f"{name} must be a non-negative integer")
    return value


def _positive_float(name: str, default: float) -> float:
    value = float(os.getenv(name, str(default)))
    if value <= 0.0:
        raise ValueError(f"{name} must be a positive number")
    return value


def _non_negative_float(name: str, default: float) -> float:
    value = float(os.getenv(name, str(default)))
    if value < 0.0:
        raise ValueError(f"{name} must be a non-negative number")
    return value


def _score(name: str, default: float) -> float:
    value = float(os.getenv(name, str(default)))
    if not 0.0 <= value <= 1.0:
        raise ValueError(f"{name} must be between 0 and 1")
    return value


def _choice(name: str, default: int, choices: set[int]) -> int:
    value = int(os.getenv(name, str(default)))
    if value not in choices:
        raise ValueError(f"{name} must be one of {sorted(choices)}")
    return value


@dataclass(frozen=True)
class Settings:
    log_level: str = "INFO"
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
    top_k: int = 5
    max_output_tokens: int = 512
    llm_timeout: float = 30.0
    llm_max_retries: int = 2
    llm_temperature: float = 0.0
    max_context_chars: int = 12000
    llm_base_url: str = "http://mock-llm:8080/v1"
    llm_api_key: str = ""
    llm_model: str = "mock"
    pdf_min_chars_per_page: int = 20
    embedding_batch_url: str = "http://embedding-batch:8000"
    raw_docs_path: str = "/data/raw_docs"
    max_upload_bytes: int = 25 * 1024 * 1024
    chunk_size: int = 512
    chunk_overlap: int = 10
    embedding_batch_size: int = 16


def from_env() -> Settings:
    groq_api_key = os.getenv("GROQ_API_KEY", "").strip()
    groq_model = os.getenv("GROQ_MODEL", "").strip()
    llm_base_url = (
        os.getenv("LLM_BASE_URL", "").strip()
        or ("https://api.groq.com/openai/v1" if groq_api_key else "http://mock-llm:8080/v1")
    ).rstrip("/")
    llm_api_key = os.getenv("LLM_API_KEY", "").strip() or groq_api_key
    llm_model = (
        os.getenv("LLM_MODEL", "").strip()
        or groq_model
        or ("" if groq_api_key or "groq.com" in llm_base_url else "mock")
    )

    return Settings(
        log_level=os.getenv("LOG_LEVEL", "INFO").strip().upper() or "INFO",
        groq_api_key=groq_api_key,
        groq_model=groq_model,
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
        top_k=_positive_int("TOP_K", 5),
        max_output_tokens=_positive_int("MAX_OUTPUT_TOKENS", 512),
        llm_timeout=_positive_float("LLM_TIMEOUT", 30.0),
        llm_max_retries=_non_negative_int("LLM_MAX_RETRIES", 2),
        llm_temperature=_non_negative_float("LLM_TEMPERATURE", 0.0),
        max_context_chars=_positive_int("MAX_CONTEXT_CHARS", 12000),
        llm_base_url=llm_base_url,
        llm_api_key=llm_api_key,
        llm_model=llm_model,
        pdf_min_chars_per_page=_positive_int("PDF_MIN_CHARS_PER_PAGE", 20),
        embedding_batch_url=os.getenv(
            "EMBEDDING_BATCH_URL",
            "http://embedding-batch:8000",
        ).rstrip("/"),
        raw_docs_path=os.getenv("RAW_DOCS_PATH", "/data/raw_docs"),
        max_upload_bytes=_positive_int("MAX_UPLOAD_BYTES", 25 * 1024 * 1024),
        chunk_size=_choice("CHUNK_SIZE", 512, {256, 512}),
        chunk_overlap=_choice("CHUNK_OVERLAP", 10, {0, 10, 20}),
        embedding_batch_size=_positive_int("EMBEDDING_BATCH_SIZE", 16),
    )

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    groq_api_key: str = ""
    groq_model: str = ""
    api_key: str = ""
    qdrant_url: str = "http://qdrant-node1:6333"
    postgres_dsn: str = "postgresql://rag:rag@postgres:5432/rag"
    rabbitmq_url: str = "amqp://guest:guest@rabbitmq:5672/"
    log_query_text: bool = False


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
    )

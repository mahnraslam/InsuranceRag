FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    FASTEMBED_CACHE_PATH=/app/.cache/fastembed \
    EMBEDDING_MODEL_NAME=BAAI/bge-small-en-v1.5 \
    PDF_MIN_CHARS_PER_PAGE=20

RUN apt-get update && apt-get install -y --no-install-recommends \
    libglib2.0-0 \
    libgl1 \
    libxcb1 \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir \
    fastapi==0.166.0 \
    uvicorn==0.56.0 \
    qdrant-client==1.12.1 \
    fastembed==0.9.1 \
    "tokenizers>=0.15,<1.0" \
    pypdf \
    "pypdfium2>=4.30,<6" \
    rapidocr-onnxruntime==1.2.3 \
    "psycopg[binary]>=3.2,<4" \
    "pika>=1.3,<2" \
    "httpx>=0.27,<1" \
    "python-multipart>=0.0.20,<1" \
    structlog==26.1.0 \
    "prometheus-client>=0.21,<1"

COPY libs /app/libs
COPY services/ingestion /app/services/ingestion
COPY tools /app/tools

EXPOSE 8000

CMD ["python", "-m", "services.ingestion.worker"]

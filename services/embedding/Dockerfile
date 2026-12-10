FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    FASTEMBED_CACHE_PATH=/app/.cache/fastembed \
    EMBEDDING_MODEL_NAME=BAAI/bge-small-en-v1.5 \
    EMBEDDING_DIMENSIONS=384

RUN pip install --no-cache-dir \
    fastapi==0.166.0 \
    uvicorn==0.56.0 \
    fastembed==0.9.1 \
    structlog==26.1.0 \
    prometheus-client==0.26.0

COPY libs /app/libs
COPY services/embedding /app/services/embedding

RUN python -c "import os; from fastembed import TextEmbedding; TextEmbedding(model_name=os.environ['EMBEDDING_MODEL_NAME'], cache_dir=os.environ['FASTEMBED_CACHE_PATH'])"

EXPOSE 8000

CMD ["uvicorn", "services.embedding.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]

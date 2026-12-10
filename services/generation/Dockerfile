FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN pip install --no-cache-dir \
    fastapi==0.166.0 \
    uvicorn==0.56.0 \
    openai \
    structlog==26.1.0 \
    "prometheus-client>=0.21,<1"

COPY libs /app/libs
COPY services/generation /app/services/generation

EXPOSE 8000

CMD ["uvicorn", "services.generation.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]

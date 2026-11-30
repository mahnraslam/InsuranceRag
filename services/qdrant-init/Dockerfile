FROM python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir qdrant-client==1.12.1
COPY services/qdrant-init/main.py /app/main.py
CMD ["python", "main.py"]

# Build context: project root (the API needs ml/ for training and model artifacts)
FROM python:3.11-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app/backend

RUN apt-get update && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*
COPY backend/requirements.txt .
RUN pip install -r requirements.txt

COPY ml /app/ml
COPY backend /app/backend
RUN rm -rf /app/backend/venv /app/backend/tests /app/backend/*.db \
    && useradd --uid 10001 --create-home appuser \
    && mkdir -p /app/ml/artifacts && chown -R appuser /app/ml/artifacts
USER appuser

ENV ENV=production BOOTSTRAP_ON_STARTUP=false MODEL_DIR=/app/ml/artifacts
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=3s --retries=5 CMD curl -fs http://localhost:8000/health || exit 1
ENTRYPOINT ["/app/backend/docker-entrypoint.sh"]
CMD ["api"]

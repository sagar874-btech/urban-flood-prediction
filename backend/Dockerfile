# Build context = repository root:  docker build -f backend/Dockerfile .
FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN apt-get update && apt-get install -y --no-install-recommends libpq5 curl && rm -rf /var/lib/apt/lists/*
WORKDIR /app/backend
COPY backend/requirements.txt backend/requirements-optional.txt backend/constraints-tested.txt ./
RUN pip install --no-cache-dir -r requirements.txt -r requirements-optional.txt -c constraints-tested.txt
COPY backend/ /app/backend/
COPY ml/ /app/ml/
COPY data/ /app/data/
COPY scripts/ /app/scripts/
RUN useradd -m app && chown -R app /app
USER app
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --retries=5 CMD curl -fs http://localhost:8000/api/v1/health || exit 1
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000"]

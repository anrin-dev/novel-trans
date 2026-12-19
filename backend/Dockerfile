FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_PROJECT_ENVIRONMENT=/app/.venv \
    DATABASE_URL=sqlite:////app/data/noveltrans.db

WORKDIR /app

RUN pip install --no-cache-dir uv
COPY pyproject.toml uv.lock ./
RUN uv sync --python 3.11 --no-dev --no-install-project

COPY app ./app
RUN mkdir -p /app/data

ENV PATH="/app/.venv/bin:${PATH}"
EXPOSE 8000

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]

FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app/backend

COPY backend/pyproject.toml backend/README.md ./
COPY backend/app ./app
COPY backend/alembic ./alembic
COPY infra/start.sh /app/start.sh

RUN python -m pip install --no-cache-dir . && chmod +x /app/start.sh

EXPOSE 8000

CMD ["/app/start.sh"]

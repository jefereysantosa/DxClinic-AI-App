#!/bin/sh
set -e

if [ -f "alembic.ini" ]; then
  echo "Running database migrations..."
  alembic upgrade head
else
  echo "alembic.ini not found yet, skipping migrations."
fi

exec python -m uvicorn app.main:app --host 0.0.0.0 --port 8000

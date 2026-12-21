# ==============================================================================
# Production Dockerfile for Backend API & Monitoring Service
# ==============================================================================
FROM python:3.11-slim-bookworm

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=off \
    PIP_DISABLE_PIP_VERSION_CHECK=on

WORKDIR /app

# Install system dependencies for cryptography, SSH, and PostgreSQL
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    openssh-client \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY backend/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r requirements.txt "celery[redis]>=5.4.0" "redis>=5.0.0"

COPY backend/app /app/app
COPY backend/agent /app/agent
COPY backend/alembic.ini /app/alembic.ini
COPY backend/alembic /app/alembic
COPY .env.example /app/.env.example

EXPOSE 8000

CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000"]

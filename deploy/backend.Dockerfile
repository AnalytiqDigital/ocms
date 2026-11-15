# Production image for the OCMS API and Celery processes.
#
# Build context is ../backend (see deploy/docker-compose.yml), so every COPY
# below is relative to the backend directory.
#
#   docker build -f deploy/backend.Dockerfile -t ocms-backend:latest backend
#
FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    TESSERACT_CMD=/usr/bin/tesseract

# Tesseract is an OS binary, not a Python package. tesseract-ocr-eng ships the
# English traineddata inside the image, so OCR never downloads anything at
# runtime. Without these packages legacy-document uploads answer 503.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        tesseract-ocr \
        tesseract-ocr-eng \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir --retries 5 --timeout 60 -r requirements.txt

COPY alembic.ini ./
COPY alembic ./alembic
COPY app ./app
COPY scripts ./scripts

# Celery beat keeps its schedule file here; created before dropping root so the
# named volume is initialised with the right owner.
RUN adduser --disabled-password --gecos "" --uid 10001 ocms \
    && mkdir -p /var/lib/ocms \
    && chown -R ocms:ocms /app /var/lib/ocms
USER ocms

EXPOSE 8000

# Gunicorn supervises and recycles workers; uvicorn-worker runs the ASGI app.
# WEB_CONCURRENCY and WEB_TIMEOUT come from the compose environment.
CMD ["sh", "-c", "exec gunicorn app.main:app \
    --worker-class uvicorn_worker.UvicornWorker \
    --workers ${WEB_CONCURRENCY:-4} \
    --bind 0.0.0.0:8000 \
    --timeout ${WEB_TIMEOUT:-120} \
    --graceful-timeout 30 \
    --keep-alive 5 \
    --access-logfile - \
    --error-logfile -"]

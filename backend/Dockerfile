FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY alembic.ini ./
COPY alembic ./alembic
COPY app ./app

RUN adduser --disabled-password --gecos "" --uid 10001 ocms \
    && chown -R ocms /app
USER ocms

CMD ["celery", "-A", "app.worker.celery_app", "worker", "--loglevel=INFO"]

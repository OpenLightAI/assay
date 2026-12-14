# syntax=docker/dockerfile:1.7
# Production container for OpenLightAssayNet v3 & Assay MAS Supervisory API
# Optimized for AWS Lightsail (Singapore ap-southeast-1) CPU inference (~5-30ms/request)

FROM python:3.11-slim AS builder

ENV PIP_NO_CACHE_DIR=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /build

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements-prod.txt .
RUN python -m venv /opt/venv \
    && /opt/venv/bin/pip install --upgrade pip \
    && /opt/venv/bin/pip install -r requirements-prod.txt


FROM python:3.11-slim AS runtime

ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    ASSAY_HOST="0.0.0.0" \
    ASSAY_PORT="8080" \
    ASSAY_OUTPUT_DIR="/app/outputs" \
    ASSAY_ALLOW_LOCAL_TARGETS="0" \
    ASSAY_REQUIRE_AUTH="1"

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    libpq5 \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --shell /bin/bash --uid 10001 assay

COPY --from=builder /opt/venv /opt/venv

# Copy application & lightweight OpenLightAssayNet v3 checkpoints (~1MB)
COPY assay/ ./assay/
COPY model/ ./model/
COPY openlight/ ./openlight/
COPY run_taskforce.py ./run_taskforce.py
COPY deploy/entrypoint.sh /usr/local/bin/assay-entrypoint.sh

# Create writable runtime directories for checkpoints, outputs, and training replay buffers
RUN mkdir -p /app/outputs /app/model/checkpoints/archive /app/training_data/taskforce \
    && chmod +x /usr/local/bin/assay-entrypoint.sh \
    && chown -R assay:assay /app

USER assay

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD curl -fsS http://127.0.0.1:8080/api/health || exit 1

ENTRYPOINT ["/usr/local/bin/assay-entrypoint.sh"]
CMD ["api"]

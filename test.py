# syntax=docker/dockerfile:1.7
FROM python:3.11-slim AS base

# Environment settings
ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

# Install minimal system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
      curl ca-certificates tini \
    && rm -rf /var/lib/apt/lists/*

# Create non-root user
RUN useradd -m -u 10001 appuser

WORKDIR /app

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy app source
COPY app ./app

# Create output directory for CSVs
RUN mkdir -p /data && chown -R appuser:appuser /data
VOLUME ["/data"]

# Streamlit settings
ENV STREAMLIT_SERVER_HEADLESS=true \
    STREAMLIT_SERVER_PORT=8501 \
    STREAMLIT_SERVER_ADDRESS=0.0.0.0 \
    STREAMLIT_BROWSER_GATHER_USAGE_STATS=false

USER appuser

EXPOSE 8501

# Healthcheck (optional)
HEALTHCHECK --interval=30s --timeout=3s --start-period=15s CMD curl -f http://127.0.0.1:8501/healthz || exit 1

ENTRYPOINT ["/usr/bin/tini", "--"]
CMD ["streamlit", "run", "app/topology_csv_builder.py"]


version: "3.9"

services:
  csv-builder:
    build: .
    image: csv-builder:latest
    ports:
      - "8501:8501"
    volumes:
      - ./dist:/data
    environment:
      # Uncomment if you need proxy
      # http_proxy:  http://proxy:8080
      # https_proxy: http://proxy:8080
      TZ: UTC
    restart: unless-stopped




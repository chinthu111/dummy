# syntax=docker/dockerfile:1
#
# sodens/runner — NetSim runner (Flask API on :5000) from components/runner.
#
# Build context: local-setup/   (make build-runner)
#
FROM python:3.12-slim-bookworm

ARG DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
        iputils-ping curl procps \
    && rm -rf /var/lib/apt/lists/*

# Dependencies first (better layer caching)
COPY components/runner/requirements.txt /tmp/requirements.txt
RUN sed -i 's/\r$//' /tmp/requirements.txt \
    && pip install --no-cache-dir -r /tmp/requirements.txt

# JSON schemas at the paths runner/app.py reads them from.
COPY components/runner/schemas/definition.schema.json /etc/netsim/definition.schema.json
COPY components/runner/schemas/ /etc/netsim/runner/

COPY components/runner /opt/sodens/runner
RUN find /opt/sodens/runner /etc/netsim -type f \( -name '*.py' -o -name '*.json' \) \
        -exec sed -i 's/\r$//' {} +

ENV PYTHONUNBUFFERED=1
WORKDIR /opt/sodens/runner
EXPOSE 5000
CMD ["python", "-m", "runner", "-p", "5000"]

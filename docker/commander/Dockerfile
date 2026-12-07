#
# sodens/commander — runs scenario_commander and link_behaviour_model, plus
# the DIS test sender (tools/dis_sender.py).
#
# Layout inside the image mirrors local-setup/:
#   /opt/sodens/scenario_commander     components/scenario_commander (+ inputFiles from config/)
#   /opt/sodens/link_behaviour_model   components/link_behaviour_model (finds ../scenario_commander)
#   /opt/sodens/config                 config/ (topology.json, run books)
#   /opt/sodens/tools                  tools/
#
# Build context: local-setup/   (make build-commander)
#
FROM python:3.12-slim-bookworm

ARG DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
        git iputils-ping curl procps \
    && rm -rf /var/lib/apt/lists/*

# Dependencies first (better layer caching)
COPY components/scenario_commander/requirements.txt /tmp/requirements/scenario_commander.txt
COPY components/link_behaviour_model/requirements.txt /tmp/requirements/link_behaviour_model.txt
# openbach-api is installed from a local clone of openbach-extra
# (docker/commander/openbach-extra) instead of from GitHub, so the build
# needs no git access. Its git+ line is dropped from the requirements.
COPY docker/commander/openbach-extra/apis /tmp/openbach-extra/apis
RUN sed -i 's/\r$//' /tmp/requirements/*.txt \
    && sed -i '/^[[:space:]]*openbach-api/d' /tmp/requirements/scenario_commander.txt \
    && pip install --no-cache-dir \
        /tmp/openbach-extra/apis \
        -r /tmp/requirements/scenario_commander.txt \
        -r /tmp/requirements/link_behaviour_model.txt

COPY components/scenario_commander /opt/sodens/scenario_commander
COPY components/link_behaviour_model /opt/sodens/link_behaviour_model
COPY config /opt/sodens/config
COPY tools /opt/sodens/tools

RUN find /opt/sodens -type f \
        \( -name '*.py' -o -name '*.json' -o -name '*.yml' -o -name '*.csv' -o -name '*.txt' \) \
        -exec sed -i 's/\r$//' {} + \
    # scenario_commander resolves bare run-book names against its inputFiles/
    && mkdir -p /opt/sodens/scenario_commander/inputFiles \
    && cp /opt/sodens/config/inputFiles/* /opt/sodens/scenario_commander/inputFiles/

ENV MPLBACKEND=Agg \
    PYTHONUNBUFFERED=1 \
    SCENARIO_COMMANDER_DIR=/opt/sodens/scenario_commander \
    LBM_CONFIG=/opt/sodens/link_behaviour_model/config/config.yml

WORKDIR /opt/sodens
CMD ["sleep", "infinity"]

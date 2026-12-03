#!/bin/bash
# Shared settings for local-setup scripts. Values must match
# topology/sodens.clab.yml and config/topology.json.

LOCAL_SETUP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LAB_NAME="sodens"
TOPOLOGY_JSON="${LOCAL_SETUP_DIR}/config/topology.json"

RUNNER_URL="${RUNNER_URL:-http://10.10.0.2:5000/api/v1_0}"
LINK_API_VERSION="1.5.2"
LINK_A_URL="http://10.10.0.21:8080/api/${LINK_API_VERSION}"
LINK_B_URL="http://10.10.0.22:8080/api/${LINK_API_VERSION}"
INFLUXDB_URL="http://10.10.0.3:8086"

NETWORK_ID=100
PLEXOS_A_ID=1
PLEXOS_B_ID=2
PLEXOS_B_DATA_IP="192.168.100.2"

DOCKER="${DOCKER:-docker}"

# Container names: docker compose uses "sodens-<node>", containerlab "clab-sodens-<node>".
# Detected from the running runner container; override with CONTAINER_PREFIX=...
if [ -z "${CONTAINER_PREFIX:-}" ]; then
    if ${DOCKER} inspect sodens-runner >/dev/null 2>&1; then
        CONTAINER_PREFIX="sodens-"
    else
        CONTAINER_PREFIX="clab-${LAB_NAME}-"
    fi
fi

info()  { echo -e "\033[1;34m[info]\033[0m $*"; }
ok()    { echo -e "\033[1;32m[ ok ]\033[0m $*"; }
warn()  { echo -e "\033[1;33m[warn]\033[0m $*"; }
fail()  { echo -e "\033[1;31m[fail]\033[0m $*"; }

dexec() {  # dexec <node> <command...>
    local node="$1"; shift
    ${DOCKER} exec "${CONTAINER_PREFIX}${node}" "$@"
}

runner_state() {
    curl -sf "${RUNNER_URL}/state" | python3 -c 'import json,sys; print(json.load(sys.stdin)["state"])'
}

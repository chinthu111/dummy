#!/bin/bash
# POST config/topology.json to the runner and wait until it reports READY.
#   usage: scripts/load-topology.sh [topology.json] [timeout_seconds]
set -uo pipefail
source "$(dirname "$0")/common.sh"

TOPO="${1:-${TOPOLOGY_JSON}}"
TIMEOUT="${2:-60}"

info "waiting for runner API at ${RUNNER_URL}"
for _ in $(seq 1 "${TIMEOUT}"); do
    curl -sf "${RUNNER_URL}/state" >/dev/null 2>&1 && break
    sleep 1
done
curl -sf "${RUNNER_URL}/state" >/dev/null 2>&1 || { fail "runner API not reachable"; exit 1; }

info "loading ${TOPO}"
http_code=$(curl -s -o /tmp/sodens-load.json -w '%{http_code}' -X POST \
                 -H 'Content-Type: application/json' --data @"${TOPO}" "${RUNNER_URL}/load")
if [ "${http_code}" != "200" ]; then
    fail "POST /load returned ${http_code}: $(cat /tmp/sodens-load.json)"
    exit 1
fi

info "waiting for state READY (runner pings every node's mgmt IP)"
for _ in $(seq 1 "${TIMEOUT}"); do
    state="$(runner_state 2>/dev/null || echo '?')"
    if [ "${state}" = "READY" ] || [ "${state}" = "RUNNING" ]; then
        ok "runner state: ${state}"
        exit 0
    fi
    sleep 1
done

fail "runner did not become READY (last state: ${state})"
curl -s "${RUNNER_URL}/state" | python3 -m json.tool
exit 1

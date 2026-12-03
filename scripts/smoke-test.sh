#!/bin/bash
# Quick health check of a deployed lab (no pytest needed). Read-only except
# for the final link up/down round trip, which leaves the link DOWN.
set -uo pipefail
source "$(dirname "$0")/common.sh"

errors=0
check() {  # check <description> <command...>
    local desc="$1"; shift
    if "$@" >/dev/null 2>&1; then ok "${desc}"; else fail "${desc}"; errors=$((errors + 1)); fi
}

info "containers"
for n in influxdb runner commander plexosA plexosB linkA linkB air; do
    check "container ${n} running" \
        bash -c "[ \"\$(${DOCKER} inspect -f '{{.State.Running}}' ${CONTAINER_PREFIX}${n})\" = true ]"
done

info "link nodes"
for n in linkA linkB; do
    url="${LINK_A_URL}"; [ "${n}" = linkB ] && url="${LINK_B_URL}"
    check "${n}: GET /ping"                curl -sf "${url}/ping"
    check "${n}: br0 has eth1 + eth2"      bash -c "${DOCKER} exec ${CONTAINER_PREFIX}${n} ip -o link show master br0 | grep -cE ' eth[12]@' | grep -qx 2"
    check "${n}: htb root qdisc on eth2"   bash -c "${DOCKER} exec ${CONTAINER_PREFIX}${n} tc qdisc show dev eth2 | grep -q htb"
    check "${n}: ebtables FORWARD DROP"    bash -c "${DOCKER} exec ${CONTAINER_PREFIX}${n} ebtables -L FORWARD | grep -q 'policy: DROP'"
done

info "runner"
check "runner: GET /state"                 curl -sf "${RUNNER_URL}/state"
state="$(runner_state 2>/dev/null || echo UNKNOWN)"
if [ "${state}" = "READY" ] || [ "${state}" = "RUNNING" ]; then
    ok "runner state ${state}"
else
    fail "runner state ${state} (run: make load)"; errors=$((errors + 1))
fi

info "influxdb"
check "influxdb: /ping"                    curl -sf "${INFLUXDB_URL}/ping"

if [ "${state}" = "READY" ] || [ "${state}" = "RUNNING" ]; then
    info "data path round trip (link up -> ping -> link down)"
    bash "$(dirname "$0")/link-cmd.sh" up 20000 5000000 >/dev/null
    check "plexosA -> plexosB ping with link UP" \
        ${DOCKER} exec ${CONTAINER_PREFIX}plexosA ping -c3 -W2 "${PLEXOS_B_DATA_IP}"
    bash "$(dirname "$0")/link-cmd.sh" down >/dev/null
    check "plexosA -> plexosB blocked with link DOWN" \
        bash -c "! ${DOCKER} exec ${CONTAINER_PREFIX}plexosA ping -c2 -W1 ${PLEXOS_B_DATA_IP}"
fi

echo
if [ "${errors}" -eq 0 ]; then ok "smoke test passed"; else fail "${errors} check(s) failed"; fi
exit "${errors}"

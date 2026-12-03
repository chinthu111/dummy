#!/bin/bash
# Collect logs and network state of every lab node into artifacts/<timestamp>/
set -uo pipefail
source "$(dirname "$0")/common.sh"

out="${LOCAL_SETUP_DIR}/artifacts/$(date +%Y%m%d-%H%M%S)"
mkdir -p "${out}"
info "collecting into ${out}"

for n in influxdb runner commander plexosA plexosB linkA linkB air; do
    c="${CONTAINER_PREFIX}${n}"
    ${DOCKER} inspect "${c}" >/dev/null 2>&1 || { warn "${c} not found"; continue; }
    ${DOCKER} logs "${c}" > "${out}/${n}.docker.log" 2>&1
    ${DOCKER} exec "${c}" sh -c 'ip -d addr; echo; ip -d link' > "${out}/${n}.ip.txt" 2>&1
done

for n in linkA linkB; do
    c="${CONTAINER_PREFIX}${n}"
    {
        echo "### tc qdisc";  ${DOCKER} exec "${c}" tc -s qdisc show dev eth2
        echo "### tc class";  ${DOCKER} exec "${c}" tc -s class show dev eth2
        echo "### tc filter"; ${DOCKER} exec "${c}" tc filter show dev eth2
        echo "### ebtables";  ${DOCKER} exec "${c}" ebtables -L FORWARD --Lc
        echo "### bridge fdb"; ${DOCKER} exec "${c}" bridge fdb show br br0
    } > "${out}/${n}.netstate.txt" 2>&1
    ${DOCKER} exec "${c}" sh -c 'cat /var/log/dlep_modem.log 2>/dev/null' > "${out}/${n}.dlep_modem.log" 2>&1
done

for n in plexosA plexosB; do
    ${DOCKER} exec "${CONTAINER_PREFIX}${n}" sh -c 'cat /var/log/dlep_router*.log /var/log/nomad.log 2>/dev/null' \
        > "${out}/${n}.services.log" 2>&1
done

curl -s "${RUNNER_URL}/state" > "${out}/runner.state.json" 2>&1
curl -s -G "${INFLUXDB_URL}/query" --data-urlencode "db=link_monitoring_db" \
     --data-urlencode "q=SELECT * FROM data_rate ORDER BY time DESC LIMIT 200" \
     > "${out}/influx.data_rate.json" 2>&1

ok "done: ${out}"

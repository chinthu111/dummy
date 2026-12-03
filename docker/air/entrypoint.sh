#!/bin/bash
# Entrypoint for the "air" node (sodens/air image): one Linux bridge that all
# NetSim:Link eth2 interfaces are plugged into (the shared radio segment).
#
#   AIR_PORTS  space separated list of ports to wait for and enslave (default "eth1 eth2")
set -uo pipefail

AIR_PORTS="${AIR_PORTS:-eth1 eth2}"
IFACE_WAIT="${IFACE_WAIT:-120}"

log() { echo "[air-entrypoint] $*"; }

# docker compose: name interfaces by subnet (no-op under containerlab, see iface-map.sh)
if [ -f /usr/local/lib/sodens/iface-map.sh ]; then
    # shellcheck source=/dev/null
    . /usr/local/lib/sodens/iface-map.sh
    apply_iface_map
fi

ip link show br-air >/dev/null 2>&1 || ip link add br-air type bridge
ip link set br-air type bridge forward_delay 0 stp_state 0 2>/dev/null || true
ip link set br-air up

for port in ${AIR_PORTS}; do
    for _ in $(seq 1 "${IFACE_WAIT}"); do
        ip link show "${port}" >/dev/null 2>&1 && break
        sleep 1
    done
    if ip link show "${port}" >/dev/null 2>&1; then
        ethtool -K "${port}" tso off gso off gro off >/dev/null 2>&1 || true
        ip link set "${port}" master br-air
        ip link set "${port}" up
        log "attached ${port} to br-air"
    else
        log "WARNING: ${port} did not appear within ${IFACE_WAIT}s"
    fi
done

log "ready (tcpdump -ni br-air to watch the air)"
exec sleep infinity

#!/bin/bash
# Entrypoint for a simulated Plexos node (sodens/plexos image).
#
#   eth1 = data interface towards its NetSim:Link node (veth from containerlab)
#
# Environment (set in topology/sodens.clab.yml):
#   DATA_MAC      MAC for eth1. MUST match "toModem.macAddr" in config/topology.json,
#                 because link_controller builds ebtables/tc rules from it.
#   DATA_IP       IP/prefix for eth1 (e.g. 192.168.100.1/24)
#   ENABLE_DLEP   1 = start the LL-DLEP router (peer of the link_controller DLEP modem)
#   ENABLE_NOMAD  1 = start a Nomad dev agent (target for scenario_commander traffic jobs)
set -uo pipefail

DATA_MAC="${DATA_MAC:-}"
DATA_IP="${DATA_IP:-}"
ENABLE_DLEP="${ENABLE_DLEP:-0}"
ENABLE_NOMAD="${ENABLE_NOMAD:-0}"
IFACE_WAIT="${IFACE_WAIT:-120}"

log() { echo "[plexos-entrypoint $(hostname)] $*"; }

# docker compose: name interfaces by subnet (no-op under containerlab, see iface-map.sh)
if [ -f /usr/local/lib/sodens/iface-map.sh ]; then
    # shellcheck source=/dev/null
    . /usr/local/lib/sodens/iface-map.sh
    apply_iface_map
fi

for _ in $(seq 1 "${IFACE_WAIT}"); do
    ip link show eth1 >/dev/null 2>&1 && break
    sleep 1
done
if ! ip link show eth1 >/dev/null 2>&1; then
    log "ERROR: eth1 did not appear within ${IFACE_WAIT}s"
    exit 1
fi

ip link set eth1 down
if [ -n "${DATA_MAC}" ]; then
    log "eth1 MAC -> ${DATA_MAC}"
    ip link set eth1 address "${DATA_MAC}"
fi
ip link set eth1 up
if [ -n "${DATA_IP}" ]; then
    log "eth1 IP -> ${DATA_IP}"
    ip addr replace "${DATA_IP}" dev eth1
fi
ethtool -K eth1 tso off gso off gro off >/dev/null 2>&1 || true

if [ "${ENABLE_DLEP}" = "1" ]; then
    log "starting LL-DLEP router on eth1"
    # Dlep opens an interactive CLI; keep its stdin open so it does not exit.
    ( sleep infinity | /usr/local/bin/Dlep config-file /etc/sodens/dlep/dlep-router.xml ) \
        > /var/log/dlep_router_console.log 2>&1 &
fi

if [ "${ENABLE_NOMAD}" = "1" ]; then
    if command -v nomad >/dev/null 2>&1; then
        log "starting Nomad dev agent (API on eth0:4646)"
        nomad agent -dev -bind 0.0.0.0 -network-interface eth0 \
            > /var/log/nomad.log 2>&1 &
    else
        log "WARNING: ENABLE_NOMAD=1 but nomad is not installed in this image"
    fi
fi

log "ready"
exec sleep infinity

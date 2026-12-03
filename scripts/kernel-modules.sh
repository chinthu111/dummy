#!/bin/bash
# Load the kernel modules used inside the lab. Containers share the host
# kernel (WSL2 kernel or the VM kernel), so these must be loaded on the host.
#   bridge/br_netfilter        br0 in link nodes, br-air in the air node
#   ebtables/ebtable_filter    link up/down (bridge_utils.cpp) + monitoring counters
#   sch_htb/sch_netem/cls_u32  bandwidth/latency/loss shaping (tc_flow_manager.cpp)
#   veth                       containerlab links
set -uo pipefail

MODULES=(bridge br_netfilter veth ebtables ebtable_filter ebtable_broute
         sch_htb sch_netem cls_u32 ip_tables iptable_filter)

SUDO=""
[ "$(id -u)" -ne 0 ] && SUDO="sudo"

missing=0
for m in "${MODULES[@]}"; do
    if ${SUDO} modprobe "$m" 2>/dev/null; then
        echo "  loaded  $m"
    elif grep -qw "^${m//-/_}" /proc/modules 2>/dev/null; then
        echo "  present $m"
    else
        echo "  WARNING could not load $m (built-in or unavailable)"
        missing=1
    fi
done

# Persist across reboots where modules-load.d is honoured (systemd hosts)
if [ -d /etc/modules-load.d ]; then
    printf '%s\n' "${MODULES[@]}" | ${SUDO} tee /etc/modules-load.d/sodens.conf >/dev/null
fi

exit 0

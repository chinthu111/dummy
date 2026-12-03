# shellcheck shell=bash
#
# Interface naming for docker compose deployments.
#
# containerlab plugs point-to-point veth cables into each container with fixed
# names (eth1, eth2). docker compose uses one Docker network per cable instead,
# and Docker does not guarantee which network becomes eth0/eth1/eth2. The
# entrypoints and link_controller rely on those names (link_controller shapes
# "eth2", hard-coded), so this helper renames interfaces by the IPv4 subnet
# Docker assigned to them:
#
#   IFACE_MAP="eth0=10.10.0. eth1=172.30.11. eth2=172.30.21."
#       <wanted name>=<IPv4 address prefix>, space separated
#   IFACE_FLUSH="eth1 eth2"
#       interfaces whose Docker-assigned IPv4 address is removed afterwards
#       (bridge ports and data interfaces get their real addresses elsewhere)
#   IFACE_GATEWAY="10.10.0.1"
#       the only default route afterwards (the mgmt network). Docker may have
#       picked one of the data "cable" networks as default gateway.
#
# All variables are unset under containerlab, so apply_iface_map is a no-op there.

apply_iface_map() {
    local map="${IFACE_MAP:-}" flush="${IFACE_FLUSH:-}" want_gw="${IFACE_GATEWAY:-}"
    [ -n "${map}" ] || return 0

    local gw entry want prefix cur tmp dev i=0
    local -A target=()
    gw="$(ip -4 route show default 2>/dev/null | awk '{print $3; exit}')"

    # Phase 1: move every matched interface to a temporary name, so a wanted
    # name is never taken by another interface we still have to rename.
    for entry in ${map}; do
        want="${entry%%=*}"
        prefix="${entry#*=}"
        cur="$(ip -o -4 addr show | awk -v p="${prefix}" 'index($4, p) == 1 {print $2; exit}')"
        cur="${cur%%@*}"
        if [ -z "${cur}" ]; then
            echo "[iface-map] WARNING: no interface has an address starting with ${prefix}" >&2
            continue
        fi
        ip link set "${cur}" down
        ip link set "${cur}" name "sodtmp${i}"
        target["sodtmp${i}"]="${want}"
        echo "[iface-map] ${cur} (${prefix}*) -> ${want}"
        i=$((i + 1))
    done

    # Phase 2: free wanted names still held by unmapped interfaces, then rename.
    for tmp in "${!target[@]}"; do
        want="${target[${tmp}]}"
        if ip link show "${want}" >/dev/null 2>&1; then
            ip link set "${want}" down
            ip link set "${want}" name "old-${want}"
        fi
        ip link set "${tmp}" name "${want}"
        ip link set "${want}" up
    done

    for dev in ${flush}; do
        ip -4 addr flush dev "${dev}" 2>/dev/null || true
    done

    # Taking the interfaces down removed the default route; set exactly one again.
    [ -n "${want_gw}" ] && gw="${want_gw}"
    while ip -4 route del default 2>/dev/null; do :; done
    if [ -n "${gw}" ]; then
        ip route add default via "${gw}" 2>/dev/null \
            || echo "[iface-map] WARNING: could not set default route via ${gw}" >&2
    fi
}

#!/bin/bash
# Send a link command for BOTH directions of plexosA <-> plexosB to the runner.
#
#   scripts/link-cmd.sh up     [latency_us] [bandwidth_bps] [loss_pct]
#   scripts/link-cmd.sh update [latency_us] [bandwidth_bps] [loss_pct]
#   scripts/link-cmd.sh down
#   scripts/link-cmd.sh mtu    <mtu>
#   scripts/link-cmd.sh state
#
# Units follow the runner API: latency in microseconds, bandwidth in bit/s.
set -uo pipefail
source "$(dirname "$0")/common.sh"

action="${1:-}"
latency="${2:-20000}"
bandwidth="${3:-5000000}"
loss="${4:-0}"

mk_cmd() {  # mk_cmd <type> <start> <end>
    case "$1" in
        linkUp)
            printf '{"type":"linkUp","networkId":%d,"startId":%d,"endId":%d,"bandwidth":%d,"latency":%d,"jitter":0,"loss":%d,"corruption":0,"resources":100,"relativeLinkQualityReceive":100,"relativeLinkQualityTransmit":100}' \
                "${NETWORK_ID}" "$2" "$3" "${bandwidth}" "${latency}" "${loss}" ;;
        linkUpdate)
            printf '{"type":"linkUpdate","networkId":%d,"startId":%d,"endId":%d,"bandwidth":%d,"latency":%d,"loss":%d}' \
                "${NETWORK_ID}" "$2" "$3" "${bandwidth}" "${latency}" "${loss}" ;;
        linkDown)
            printf '{"type":"linkDown","networkId":%d,"startId":%d,"endId":%d}' "${NETWORK_ID}" "$2" "$3" ;;
    esac
}

send() {
    local body="$1"
    echo "POST ${RUNNER_URL}/commands"
    echo "  ${body}"
    curl -s -w '\nHTTP %{http_code}\n' -X POST -H 'Content-Type: application/json' \
         --data "${body}" "${RUNNER_URL}/commands"
}

case "${action}" in
    up)     send "[$(mk_cmd linkUp ${PLEXOS_A_ID} ${PLEXOS_B_ID}),$(mk_cmd linkUp ${PLEXOS_B_ID} ${PLEXOS_A_ID})]" ;;
    update) send "[$(mk_cmd linkUpdate ${PLEXOS_A_ID} ${PLEXOS_B_ID}),$(mk_cmd linkUpdate ${PLEXOS_B_ID} ${PLEXOS_A_ID})]" ;;
    down)   send "[$(mk_cmd linkDown ${PLEXOS_A_ID} ${PLEXOS_B_ID}),$(mk_cmd linkDown ${PLEXOS_B_ID} ${PLEXOS_A_ID})]" ;;
    mtu)    send "[{\"type\":\"updateMtu\",\"networkId\":${NETWORK_ID},\"mtu\":${2:?mtu value missing}}]" ;;
    state)  curl -s "${RUNNER_URL}/state" | python3 -m json.tool ;;
    *)      sed -n '2,11p' "$0"; exit 2 ;;
esac

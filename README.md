services:
  meshlab:
    image: meshlab:local
    container_name: meshlab
    privileged: true            # needed to create namespaces / bridges
    network_mode: host          # needed for meshnet-lab's sysctl settings; viewer on VM port 8000
    restart: unless-stopped
    stop_grace_period: 30s      # time for runner.sh to clear the network on stop
    environment:
      POLL_INTERVAL: "2"        # seconds between inbox checks
      VIEWER_PORT: "8000"
    volumes:
      - ./runner.sh:/runner.sh:ro
      - ./tests:/tests
      - ./results:/results
    command: ["bash", "/runner.sh"]


    #!/bin/bash
# Watches /tests/inbox and runs every file dropped there, once, in name order.
#   *.sh   -> executed in /opt/meshnet-lab (env: GRAPH, RESULTS)
#   *.json -> copied to the viewer graph and applied with network.py
# Output goes to /results/<time>_<name>.log; the file is then moved to /tests/done.
set -u
INBOX=/tests/inbox; DONE=/tests/done; RESULTS=/results
LAB=/opt/meshnet-lab
GRAPH=$RESULTS/graph.json
POLL=${POLL_INTERVAL:-2}
PORT=${VIEWER_PORT:-8000}

mkdir -p "$INBOX" "$DONE" "$RESULTS"
[ -s "$GRAPH" ] || echo '{"links": []}' > "$GRAPH"

log() { echo "[runner $(date +%H:%M:%S)] $*" | tee -a "$RESULTS/runner.log"; }

cleanup() {
    log "stopping: clearing meshnet-lab network"
    cd "$LAB" && { ./software.py clear; ./network.py clear; } >/dev/null 2>&1
    kill "$VIEWER_PID" 2>/dev/null
    exit 0
}
trap cleanup TERM INT

/opt/MeshGraphViewer/graph-viewer --webserver-address "0.0.0.0:$PORT" "$GRAPH" \
    > "$RESULTS/viewer.log" 2>&1 &
VIEWER_PID=$!
log "viewer: http://localhost:$PORT (shows $GRAPH)"
log "waiting for *.sh / *.json files in tests/inbox"

run_file() {
    local f="$1" name base stamp out rc
    name=$(basename "$f"); base="${name%.*}"; stamp=$(date +%Y%m%d-%H%M%S)
    out="$RESULTS/${stamp}_${base}.log"
    log "running $name -> $(basename "$out")"
    cd "$LAB"
    case "$name" in
        *.json) cp "$f" "$GRAPH"; ./network.py apply "$GRAPH" > "$out" 2>&1; rc=$? ;;
        *.sh)   GRAPH="$GRAPH" RESULTS="$RESULTS" bash "$f" > "$out" 2>&1; rc=$? ;;
        *)      log "skipping $name (only .sh and .json are run)"; rc=99 ;;
    esac
    mv "$f" "$DONE/${stamp}_${name}"
    log "finished $name (exit code $rc)"
}

while true; do
    for f in "$INBOX"/*; do
        [ -f "$f" ] || continue
        case "$(basename "$f")" in .*|*~|*.tmp|*.swp) continue ;; esac   # editor temp files
        # only take files that haven't changed for 2 s (copy finished)
        [ $(( $(date +%s) - $(stat -c %Y "$f") )) -ge 2 ] || continue
        run_file "$f"
    done
    sleep "$POLL"
done

./topology.py grid4 3 3 > "$GRAPH"     # writing $GRAPH updates the viewer
./network.py apply "$GRAPH"
./software.py start babel
sleep 20
echo "namespaces:"; ip netns list






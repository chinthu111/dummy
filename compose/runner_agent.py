#!/usr/bin/env python3
"""runner-agent for the docker compose deployment.

1. Auto-load: whenever the runner reports state UNLOADED (first start, or after
   the runner container restarted), POST the mounted topology file to /load.
2. Export: every EXPORT_INTERVAL seconds, write the runner's view of every link
   and node into InfluxDB, next to link_controller's measured "data_rate":
     link_state,network=<id>,start=<id>,end=<id>,link=<a>-><b>
         up, bandwidth, max_bandwidth, latency, jitter, loss, corruption, mtu
     node_state,node=<id>   active
   Grafana's "SODENS link monitoring" dashboard reads both measurements.

Environment (set in docker-compose.yml):
  RUNNER_URL       http://10.10.0.2:5000/api/v1_0
  INFLUXDB_URL     http://10.10.0.3:8086
  INFLUXDB_DB      link_monitoring_db
  TOPOLOGY_JSON    /opt/sodens/config/topology.json   (mounted input)
  AUTO_LOAD        1 = load the topology automatically, 0 = never
  EXPORT_INTERVAL  seconds between exports (default 5)
"""
import json
import os
import time

import requests

RUNNER = os.environ.get("RUNNER_URL", "http://10.10.0.2:5000/api/v1_0")
INFLUX = os.environ.get("INFLUXDB_URL", "http://10.10.0.3:8086")
DB = os.environ.get("INFLUXDB_DB", "link_monitoring_db")
TOPOLOGY = os.environ.get("TOPOLOGY_JSON", "/opt/sodens/config/topology.json")
AUTO_LOAD = os.environ.get("AUTO_LOAD", "1") == "1"
INTERVAL = float(os.environ.get("EXPORT_INTERVAL", "5"))

LINK_FIELDS = {  # runner /state key -> InfluxDB field
    "bandwidth": "bandwidth",
    "maximumBandwidth": "max_bandwidth",
    "latency": "latency",
    "jitter": "jitter",
    "loss": "loss",
    "corruption": "corruption",
    "mtu": "mtu",
}


def log(msg):
    print(f"{time.strftime('%H:%M:%S')} [runner-agent] {msg}", flush=True)


def runner_state():
    resp = requests.get(f"{RUNNER}/state", timeout=5)
    resp.raise_for_status()
    return resp.json()


def load_topology():
    try:
        with open(TOPOLOGY, encoding="utf-8") as fh:
            topology = json.load(fh)
    except (OSError, ValueError) as exc:
        log(f"cannot read {TOPOLOGY}: {exc}")
        return
    resp = requests.post(f"{RUNNER}/load", json=topology, timeout=30)
    log(f"POST /load {TOPOLOGY} -> HTTP {resp.status_code} {resp.text[:200]}")


def ensure_database():
    requests.post(f"{INFLUX}/query", params={"q": f'CREATE DATABASE "{DB}"'}, timeout=5)


def to_lines(state):
    lines = []
    for link in state.get("links", []):
        tags = (f"network={link['networkId']},start={link['startId']},end={link['endId']},"
                f"link={link['startId']}->{link['endId']}")
        # every numeric field is written as float so its InfluxDB type never changes
        fields = [f"up={1 if str(link.get('state')) == 'UP' else 0}i"]
        for key, name in LINK_FIELDS.items():
            value = link.get(key)
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                fields.append(f"{name}={float(value)}")
        lines.append(f"link_state,{tags} {','.join(fields)}")
    for node in state.get("nodes", []):
        active = 1 if str(node.get("state")) == "ACTIVE" else 0
        lines.append(f"node_state,node={node['id']} active={active}i")
    return lines


def export(state):
    lines = to_lines(state)
    if not lines:
        return
    resp = requests.post(f"{INFLUX}/write", params={"db": DB, "precision": "s"},
                         data="\n".join(lines).encode(), timeout=5)
    if resp.status_code == 404:  # database missing (InfluxDB volume wiped)
        ensure_database()
    elif resp.status_code >= 300:
        log(f"InfluxDB write failed: HTTP {resp.status_code} {resp.text[:200]}")


def main():
    log(f"runner {RUNNER}, influxdb {INFLUX}/{DB}, topology {TOPOLOGY}, auto-load {AUTO_LOAD}")
    last_state = None
    while True:
        try:
            state = runner_state()
            if state.get("state") != last_state:
                log(f"runner state: {state.get('state')}")
                last_state = state.get("state")
            if state.get("state") == "UNLOADED" and AUTO_LOAD:
                load_topology()
            else:
                export(state)
        except requests.RequestException as exc:
            if last_state != "unreachable":
                log(f"waiting for runner / influxdb: {exc.__class__.__name__}")
                last_state = "unreachable"
        time.sleep(INTERVAL)


if __name__ == "__main__":
    main()

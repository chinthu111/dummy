"""Shared fixtures/helpers for the SODENS local-setup end-to-end tests.

The tests run on the WSL/VM host against a lab deployed with `make deploy`.
They talk to the REST APIs over the containerlab mgmt network and inspect
node state with `docker exec`.
"""
import json
import os
import re
import subprocess
import time
from pathlib import Path

import pytest
import requests

LOCAL_SETUP = Path(__file__).resolve().parents[1]
TOPOLOGY_JSON = LOCAL_SETUP / "config" / "topology.json"

DOCKER = os.environ.get("DOCKER", "docker").split()


def _detect_prefix() -> str:
    """docker compose names containers "sodens-<node>", containerlab "clab-sodens-<node>"."""
    if "CONTAINER_PREFIX" in os.environ:
        return os.environ["CONTAINER_PREFIX"]
    res = subprocess.run([*DOCKER, "inspect", "sodens-runner"], capture_output=True)
    return "sodens-" if res.returncode == 0 else "clab-sodens-"


PREFIX = _detect_prefix()

RUNNER_URL = os.environ.get("RUNNER_URL", "http://10.10.0.2:5000/api/v1_0")
LINK_URLS = {
    "linkA": "http://10.10.0.21:8080/api/1.5.2",
    "linkB": "http://10.10.0.22:8080/api/1.5.2",
}
INFLUXDB_URL = "http://10.10.0.3:8086"

NETWORK_ID = 100
A, B = 1, 2                      # plexosA / plexosB node ids
MAC_A, MAC_B = "02:00:00:00:01:01", "02:00:00:00:01:02"
IP_B = "192.168.100.2"

DLEP_ENABLED = os.environ.get("SODENS_DLEP", "0") == "1"


# --------------------------------------------------------------- helpers ----
def dexec(node: str, *cmd: str, check: bool = False, timeout: int = 60) -> subprocess.CompletedProcess:
    return subprocess.run([*DOCKER, "exec", PREFIX + node, *cmd], capture_output=True,
                          text=True, check=check, timeout=timeout)


def runner_state() -> dict:
    resp = requests.get(f"{RUNNER_URL}/state", timeout=5)
    resp.raise_for_status()
    return resp.json()


def link_state(start: int, end: int, network: int = NETWORK_ID) -> dict:
    for link in runner_state()["links"]:
        if (link["startId"], link["endId"], link["networkId"]) == (start, end, network):
            return link
    raise KeyError(f"link {start}->{end} on network {network} not in runner state")


def link_up_cmd(start: int, end: int, *, bandwidth=5_000_000, latency=20_000, jitter=0,
                loss=0, corruption=0) -> dict:
    return {"type": "linkUp", "networkId": NETWORK_ID, "startId": start, "endId": end,
            "bandwidth": bandwidth, "latency": latency, "jitter": jitter, "loss": loss,
            "corruption": corruption, "resources": 100,
            "relativeLinkQualityReceive": 100, "relativeLinkQualityTransmit": 100}


def link_update_cmd(start: int, end: int, **values) -> dict:
    return {"type": "linkUpdate", "networkId": NETWORK_ID, "startId": start, "endId": end, **values}


def link_down_cmd(start: int, end: int) -> dict:
    return {"type": "linkDown", "networkId": NETWORK_ID, "startId": start, "endId": end}


def send_commands(commands: list) -> requests.Response:
    return requests.post(f"{RUNNER_URL}/commands", json=commands, timeout=30)


def both_up(**kw) -> requests.Response:
    return send_commands([link_up_cmd(A, B, **kw), link_up_cmd(B, A, **kw)])


def both_update(**kw) -> requests.Response:
    return send_commands([link_update_cmd(A, B, **kw), link_update_cmd(B, A, **kw)])


def both_down() -> requests.Response:
    return send_commands([link_down_cmd(A, B), link_down_cmd(B, A)])


def ping(src: str, dst_ip: str, count: int = 5, interval: float = 0.2, wait: int = 2) -> dict:
    """Ping inside a container; returns {'loss': percent, 'avg': ms or None}."""
    res = dexec(src, "ping", "-n", "-c", str(count), "-i", str(interval), "-W", str(wait), dst_ip)
    loss_m = re.search(r"(\d+(?:\.\d+)?)% packet loss", res.stdout)
    rtt_m = re.search(r"= [\d.]+/([\d.]+)/[\d.]+/[\d.]+ ms", res.stdout)
    return {"loss": float(loss_m.group(1)) if loss_m else 100.0,
            "avg": float(rtt_m.group(1)) if rtt_m else None,
            "raw": res.stdout + res.stderr}


def norm_mac(mac: str) -> str:
    """ebtables prints MACs without leading zeros (2:0:0:0:1:1)."""
    return ":".join(f"{int(octet, 16):x}" for octet in mac.split(":"))


def wait_until(predicate, timeout: float = 30, interval: float = 1):
    deadline = time.time() + timeout
    last = None
    while time.time() < deadline:
        last = predicate()
        if last:
            return last
        time.sleep(interval)
    return last


# -------------------------------------------------------------- fixtures ----
@pytest.fixture(scope="session")
def lab_up():
    """Fail fast with a clear message if the lab is not deployed."""
    res = subprocess.run([*DOCKER, "ps", "--format", "{{.Names}}"], capture_output=True, text=True)
    names = set(res.stdout.split())
    missing = [n for n in ("runner", "linkA", "linkB", "plexosA", "plexosB", "air")
               if PREFIX + n not in names]
    if missing:
        pytest.exit(f"lab not deployed (missing {[PREFIX + n for n in missing]}); "
                    "run `docker compose up -d` or `make deploy` first", returncode=2)


@pytest.fixture(scope="session")
def loaded_runner(lab_up):
    """Load config/topology.json into the runner (once) and wait for READY."""
    state = runner_state()["state"]
    if state not in ("READY", "RUNNING"):
        topology = json.loads(TOPOLOGY_JSON.read_text())
        resp = requests.post(f"{RUNNER_URL}/load", json=topology, timeout=30)
        assert resp.status_code == 200, resp.text
    final = wait_until(lambda: runner_state()["state"] in ("READY", "RUNNING"), timeout=60)
    assert final, f"runner not READY: {json.dumps(runner_state(), indent=1)}"
    return runner_state()


@pytest.fixture()
def links_down(loaded_runner):
    """Start (and finish) each test with both directions down."""
    both_down()
    yield
    both_down()

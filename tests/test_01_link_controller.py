"""Phase 1: each link_controller is up and prepared its networking."""
import pytest
import requests

from conftest import LINK_URLS, dexec

NODES = list(LINK_URLS)


@pytest.mark.parametrize("node", NODES)
def test_api_ping(lab_up, node):
    resp = requests.get(f"{LINK_URLS[node]}/ping", timeout=5)
    assert resp.status_code == 200
    assert resp.json() == {"ping": "pong"}


@pytest.mark.parametrize("node", NODES)
def test_api_state(lab_up, node):
    resp = requests.get(f"{LINK_URLS[node]}/state", timeout=5)
    assert resp.status_code == 200
    body = resp.json()
    assert "Link Controller Version" in body
    assert body["Hostname"]


@pytest.mark.parametrize("node", NODES)
def test_bridge_br0(lab_up, node):
    out = dexec(node, "ip", "-o", "link", "show", "master", "br0").stdout
    assert " eth1@" in out and " eth2@" in out, out


@pytest.mark.parametrize("node", NODES)
def test_tc_root_qdisc_on_eth2(lab_up, node):
    out = dexec(node, "tc", "qdisc", "show", "dev", "eth2").stdout
    assert "htb 1: root" in out, out


@pytest.mark.parametrize("node", NODES)
def test_ebtables_default_drop(lab_up, node):
    out = dexec(node, "ebtables", "-L", "FORWARD").stdout
    assert "policy: DROP" in out, out

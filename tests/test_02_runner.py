"""Phase 2: runner loads the topology, sees every node and the managed links."""
from conftest import A, B, NETWORK_ID, runner_state


def test_runner_ready(loaded_runner):
    assert runner_state()["state"] in ("READY", "RUNNING")


def test_all_nodes_active(loaded_runner):
    nodes = {n["id"]: n["state"] for n in runner_state()["nodes"]}
    # plexosA, plexosB, linkA, linkB (the netsim_runner node is not monitored)
    assert set(nodes) == {1, 2, 101, 102}, nodes
    assert all(state == "ACTIVE" for state in nodes.values()), nodes


def test_managed_links_known(loaded_runner):
    keys = {(l["networkId"], l["startId"], l["endId"]) for l in runner_state()["links"]}
    assert keys == {(NETWORK_ID, A, B), (NETWORK_ID, B, A)}, keys


def test_link_defaults_from_topology(loaded_runner):
    for link in runner_state()["links"]:
        assert link["maximumBandwidth"] == 10_000_000
        assert link["mtu"] == 1500

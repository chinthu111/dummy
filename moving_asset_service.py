import pandas as pd

from scripts.validate_topology_csvs import validate_csv_bundle


def _valid_frames():
    networks = pd.DataFrame([{"id": 500, "name": "mgmt", "cidr": "10.0.0.0/24"}])
    nodes = pd.DataFrame(
        [{"id": 1000, "name": "n1", "type": "compute_node", "templateName": "t", "osType": "linux"}]
    )
    interfaces = pd.DataFrame([{"node_id": 1000, "name": "eth0", "networkId": 500}])
    return networks, nodes, interfaces


def test_validate_csv_bundle_success():
    networks, nodes, interfaces = _valid_frames()
    ok, issues = validate_csv_bundle(networks=networks, nodes=nodes, interfaces=interfaces)

    assert ok is True
    assert issues == {"networks": [], "nodes": [], "interfaces": []}


def test_validate_csv_bundle_missing_required_column():
    networks, nodes, interfaces = _valid_frames()
    networks = networks.drop(columns=["cidr"])

    ok, issues = validate_csv_bundle(networks=networks, nodes=nodes, interfaces=interfaces)

    assert ok is False
    assert "Missing column: cidr" in issues["networks"]


def test_validate_csv_bundle_duplicate_ids_and_bad_refs():
    networks, nodes, interfaces = _valid_frames()
    networks = pd.concat([networks, networks], ignore_index=True)
    nodes = pd.concat([nodes, nodes], ignore_index=True)
    interfaces = pd.DataFrame(
        [
            {"node_id": 9999, "name": "eth0", "networkId": 500},
            {"node_id": 1000, "name": "eth1", "networkId": 9999},
        ]
    )

    ok, issues = validate_csv_bundle(networks=networks, nodes=nodes, interfaces=interfaces)

    assert ok is False
    assert "Duplicate network id" in issues["networks"]
    assert "Duplicate node id" in issues["nodes"]
    assert "Interfaces reference unknown node_id(s)." in issues["interfaces"]
    assert "Interfaces reference unknown networkId(s)." in issues["interfaces"]

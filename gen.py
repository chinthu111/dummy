import pandas as pd

from scripts.generate_topology import generate_topology


def test_generate_topology_groups_interfaces_and_sorts():
    networks = pd.DataFrame(
        [
            {"id": 501, "name": "lan", "cidr": "10.0.1.0/24"},
            {"id": 500, "name": "mgmt", "cidr": "10.0.0.0/24"},
        ]
    )
    nodes = pd.DataFrame(
        [
            {"id": 1001, "name": "n2", "type": "compute_node", "templateName": "", "osType": "linux", "tags": "b;a"},
            {"id": 1000, "name": "n1", "type": "compute_node", "templateName": "", "osType": "linux", "tags": "x ; y"},
        ]
    )
    interfaces = pd.DataFrame(
        [
            {"node_id": 1000, "name": "eth1", "networkId": 501, "ipv4Address": "10.0.1.10/24", "macAddress": "aa:bb:cc:00:00:01"},
            {"node_id": 1000, "name": "eth0", "networkId": 500, "ipv4Address": "10.0.0.10/24", "macAddress": "aa:bb:cc:00:00:02"},
        ]
    )

    topo = generate_topology(networks=networks, nodes=nodes, interfaces=interfaces, schema_url="https://example/schema.json")

    assert topo["$schema"] == "https://example/schema.json"
    assert [n["id"] for n in topo["nodes"]] == [1000, 1001]
    assert [n["id"] for n in topo["networks"]] == [500, 501]
    assert topo["nodes"][0]["tags"] == ["x", "y"]
    assert "interfaces" in topo["nodes"][0]
    assert [i["name"] for i in topo["nodes"][0]["interfaces"]] == ["eth0", "eth1"]


def test_generate_topology_ignores_unparseable_node_id_and_blank_network():
    networks = pd.DataFrame([{"id": 500, "name": "mgmt", "cidr": "10.0.0.0/24"}])
    nodes = pd.DataFrame([{"id": 1000, "name": "n1", "type": "compute_node", "templateName": "", "osType": "linux"}])
    interfaces = pd.DataFrame(
        [
            {"node_id": "abc", "name": "eth0", "networkId": 500, "ipv4Address": "", "macAddress": ""},
            {"node_id": 1000, "name": "eth1", "networkId": "", "ipv4Address": "", "macAddress": ""},
        ]
    )

    topo = generate_topology(networks=networks, nodes=nodes, interfaces=interfaces)

    node = topo["nodes"][0]
    assert node["id"] == 1000
    assert node["interfaces"][0]["networkId"] == ""

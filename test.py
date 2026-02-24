import pytest
from fastapi.testclient import TestClient

import api.server as server


@pytest.fixture(autouse=True)
def reset_services():
    server.net_service.networks.clear()
    server.net_service.id_alloc.reset()
    server.node_service.nodes.clear()
    server.node_service.id_alloc.reset()
    yield


def test_health():
    client = TestClient(server.app)
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_create_and_list_networks():
    client = TestClient(server.app)
    create = client.post("/networks", json={"name": "mgmt", "cidr": "10.0.0.0/24", "type": "lan"})
    listed = client.get("/networks")

    assert create.status_code == 200
    assert create.json()["id"] == 500
    assert listed.status_code == 200
    assert len(listed.json()) == 1
    assert listed.json()[0]["name"] == "mgmt"


def test_create_network_invalid_returns_400():
    client = TestClient(server.app)
    response = client.post("/networks", json={"name": "bad", "cidr": "bad-cidr"})

    assert response.status_code == 400
    assert "Invalid CIDR" in response.json()["detail"]


def test_create_and_list_nodes():
    client = TestClient(server.app)
    create = client.post("/nodes", json={"hostname": "node-1"})
    listed = client.get("/nodes")

    assert create.status_code == 200
    assert create.json()["id"] == 1000
    assert create.json()["hostname"] == "node-1"
    assert listed.status_code == 200
    assert len(listed.json()) == 1


def test_topology_contains_created_objects():
    client = TestClient(server.app)
    client.post("/networks", json={"name": "mgmt", "cidr": "10.0.0.0/24"})
    client.post("/nodes", json={"hostname": "node-1"})

    response = client.get("/topology")
    data = response.json()

    assert response.status_code == 200
    assert len(data["networks"]) == 1
    assert len(data["nodes"]) == 1

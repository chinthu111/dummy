import pytest

from core.services.node_service import NodeService


def test_create_node_defaults():
    svc = NodeService()
    svc.id_alloc.reset()
    svc.nodes.clear()

    node = svc.create_node(hostname="node-1")

    assert node.id == 1000
    assert node.hostname == "node-1"
    assert node.type == "compute_node"
    assert node.os_type == "linux"
    assert node.interfaces == []


def test_add_interface_missing_node_raises():
    svc = NodeService()
    svc.id_alloc.reset()
    svc.nodes.clear()

    with pytest.raises(KeyError, match="Node 9999 not found"):
        svc.add_interface(node_id=9999, name="eth0", family="data", network_id=500)

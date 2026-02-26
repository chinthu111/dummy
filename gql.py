import pytest

from core.services.network_service import NetworkService


def test_create_network_valid_cidr():
    svc = NetworkService()
    svc.id_alloc.reset()
    svc.networks.clear()

    net = svc.create_network(name="mgmt", cidr="10.0.0.1/24", type="lan")

    assert net.id == 500
    assert net.name == "mgmt"
    assert net.cidr == "10.0.0.0/24"
    assert svc.list_networks()[0].id == 500


def test_create_network_invalid_cidr_raises():
    svc = NetworkService()
    svc.id_alloc.reset()
    svc.networks.clear()

    with pytest.raises(ValueError, match="Invalid CIDR"):
        svc.create_network(name="bad", cidr="not-a-cidr")

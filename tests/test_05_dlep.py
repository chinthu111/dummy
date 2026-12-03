"""Phase 5: DLEP sessions between link_controller (modem) and Plexos (router).

Only runs when the lab was deployed with SODENS_DLEP=1 and the tests are
started with SODENS_DLEP=1 (make test-dlep).
"""
import pytest
import requests

from conftest import DLEP_ENABLED, LINK_URLS, MAC_B, both_up, wait_until

pytestmark = pytest.mark.skipif(not DLEP_ENABLED, reason="SODENS_DLEP!=1")


@pytest.mark.parametrize("node", list(LINK_URLS))
def test_dlep_peer_session(lab_up, node):
    peers = wait_until(lambda: requests.get(f"{LINK_URLS[node]}/peers", timeout=5).json(),
                       timeout=60, interval=2)
    assert peers, f"{node}: no DLEP peer (is the LL-DLEP router running on its Plexos node?)"


def test_dlep_destination_up(links_down):
    resp = both_up(latency=10_000)
    assert resp.status_code == 200, resp.text
    destinations = requests.get(f"{LINK_URLS['linkA']}/get_destinations", timeout=5).json()
    assert destinations, "linkA reports no DLEP destinations after linkUp"

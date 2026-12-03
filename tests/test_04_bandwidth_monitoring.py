"""Phase 4+6: bandwidth shaping with iperf3, then link monitoring in InfluxDB."""
import json
import time

import pytest
import requests

from conftest import IP_B, INFLUXDB_URL, LINK_URLS, both_up, dexec


@pytest.fixture()
def iperf_server(links_down):
    dexec("plexosB", "pkill", "-f", "iperf3 -s")
    dexec("plexosB", "iperf3", "-s", "-D", check=True)
    time.sleep(1)
    yield
    dexec("plexosB", "pkill", "-f", "iperf3 -s")


@pytest.mark.parametrize("bandwidth", [2_000_000, 8_000_000])
def test_bandwidth_is_shaped(iperf_server, bandwidth):
    resp = both_up(bandwidth=bandwidth, latency=1_000)
    assert resp.status_code == 200, resp.text

    res = dexec("plexosA", "iperf3", "-c", IP_B, "-t", "6", "-O", "1", "-J", timeout=60)
    assert res.returncode == 0, res.stderr or res.stdout
    received = json.loads(res.stdout)["end"]["sum_received"]["bits_per_second"]
    assert 0.6 * bandwidth <= received <= 1.15 * bandwidth, \
        f"shaped to {bandwidth} bit/s, iperf3 measured {received:.0f} bit/s"


def test_monitoring_writes_to_influxdb(iperf_server):
    state = requests.get(f"{LINK_URLS['linkA']}/state", timeout=5).json()
    if state.get("Monitoring Available") != "True":
        pytest.skip("link monitoring disabled (SODENS_MONITORING=0 or InfluxDB unreachable)")

    assert both_up(bandwidth=5_000_000, latency=1_000).status_code == 200
    dexec("plexosA", "iperf3", "-c", IP_B, "-t", str(int(state.get("Sampling Interval", 5)) * 2 + 2),
          timeout=120)

    resp = requests.get(f"{INFLUXDB_URL}/query",
                        params={"db": "link_monitoring_db",
                                "q": "SELECT count(*) FROM data_rate WHERE time > now() - 5m"},
                        timeout=10)
    assert resp.status_code == 200, resp.text
    series = resp.json()["results"][0].get("series")
    assert series, f"no data_rate points in link_monitoring_db: {resp.text}"

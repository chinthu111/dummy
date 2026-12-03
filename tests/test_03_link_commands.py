"""Phase 3+4: runner commands -> link_controller -> ebtables/tc -> real traffic."""
from conftest import (A, B, IP_B, MAC_A, MAC_B, both_down, both_up, both_update,
                      dexec, link_state, norm_mac, ping)


def assert_all_success(resp):
    assert resp.status_code == 200, f"HTTP {resp.status_code}: {resp.text}"
    assert all(status == "SUCCESS" for status in resp.json()), resp.text


def test_link_down_blocks_traffic(links_down):
    result = ping("plexosA", IP_B, count=3, wait=1)
    assert result["loss"] == 100.0, result["raw"]


def test_link_up_installs_rules(links_down):
    assert_all_success(both_up(latency=50_000, bandwidth=5_000_000))

    rules = dexec("linkA", "ebtables", "-L", "FORWARD").stdout
    assert norm_mac(MAC_A) in rules and norm_mac(MAC_B) in rules, rules

    qdisc = dexec("linkA", "tc", "qdisc", "show", "dev", "eth2").stdout
    assert "netem" in qdisc and "delay 50ms" in qdisc, qdisc

    assert link_state(A, B)["state"] == "UP"
    assert link_state(B, A)["state"] == "UP"


def test_latency_is_applied(links_down):
    # 50 ms on linkA eth2 (A->B) + 50 ms on linkB eth2 (B->A) = ~100 ms RTT
    assert_all_success(both_up(latency=50_000, bandwidth=5_000_000))
    result = ping("plexosA", IP_B, count=6)
    assert result["loss"] == 0.0, result["raw"]
    assert 85.0 <= result["avg"] <= 140.0, result["raw"]


def test_link_update_changes_latency(links_down):
    assert_all_success(both_up(latency=50_000, bandwidth=5_000_000))
    assert_all_success(both_update(latency=10_000))

    result = ping("plexosA", IP_B, count=6)
    assert result["loss"] == 0.0, result["raw"]
    assert 15.0 <= result["avg"] <= 45.0, result["raw"]
    assert link_state(A, B)["latency"] == 10_000


def test_link_down_after_up(links_down):
    assert_all_success(both_up(latency=10_000))
    assert ping("plexosA", IP_B, count=3)["loss"] == 0.0

    assert_all_success(both_down())
    assert ping("plexosA", IP_B, count=3, wait=1)["loss"] == 100.0
    assert link_state(A, B)["state"] == "DOWN"


def test_packet_loss_is_applied(links_down):
    # 30 % per direction -> roughly 50 % ping loss; allow a wide band
    assert_all_success(both_up(latency=1_000, loss=30))
    result = ping("plexosA", IP_B, count=60, interval=0.05, wait=1)
    assert 20.0 <= result["loss"] <= 80.0, result["raw"]

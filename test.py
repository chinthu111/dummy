# app/state/alloc.py
import ipaddress
import streamlit as st


def _ensure_alloc_state():
    ss = st.session_state
    ss.setdefault("id_alloc", {"network_ids": set(), "node_ids": set()})
    ss.setdefault("mac_counter", 0)
    ss.setdefault("ip_pools", {})  # net_id -> {"hosts": [ipaddress.IPv4Address], "idx": int}


def reset_allocation(ss=None):
    """
    Reset runtime allocation state (used when Apply mode = Replace).
    """
    ss = ss or st.session_state
    _ensure_alloc_state()
    ss["ip_pools"] = {}
    ss["mac_counter"] = 0
    ss["id_alloc"]["node_ids"] = set()
    # NOTE: we do NOT reset network_ids here; they are read from nets_df.


def register_existing_ids_from_tables():
    """
    Initialize allocator sets from current nets_df / nodes_df tables.
    Call this once when the app starts or after loading CSVs.
    """
    _ensure_alloc_state()
    ss = st.session_state
    nets = ss.get("nets_df")
    nodes = ss.get("nodes_df")

    if nets is not None and not nets.empty:
        try:
            ss["id_alloc"]["network_ids"] = set(nets["id"].astype(int).tolist())
        except Exception:
            ss["id_alloc"]["network_ids"] = set()

    if nodes is not None and not nodes.empty:
        try:
            ss["id_alloc"]["node_ids"] = set(nodes["id"].astype(int).tolist())
        except Exception:
            ss["id_alloc"]["node_ids"] = set()


def alloc_network_id(prefer: int | None = None) -> int:
    """
    Allocate a unique network ID. If `prefer` is given, try that first then bump.
    """
    _ensure_alloc_state()
    used = st.session_state["id_alloc"]["network_ids"]
    if prefer is None:
        nid = max(used) + 1 if used else 500
    else:
        nid = int(prefer)

    while nid in used:
        nid += 1

    used.add(nid)
    return nid


def alloc_node_id(prefer: int | None = None) -> int:
    """
    Allocate a unique node ID. If `prefer` is given, try that first then bump.
    """
    _ensure_alloc_state()
    used = st.session_state["id_alloc"]["node_ids"]
    if prefer is None:
        nid = max(used) + 1 if used else 1000
    else:
        nid = int(prefer)

    while nid in used:
        nid += 1

    used.add(nid)
    return nid


def _make_hosts_for_cidr(cidr: str, reserve_first: int, reserve_last: int):
    """
    Build host list for a CIDR with reserved first/last.
    """
    try:
        net = ipaddress.ip_network(cidr, strict=False)
    except Exception:
        return []

    hosts = list(net.hosts())
    rf = int(reserve_first or 0)
    rl = int(reserve_last or 0)

    if rf + rl >= len(hosts):
        return []

    if rf > 0:
        hosts = hosts[rf:]
    if rl > 0:
        hosts = hosts[:-rl]

    return hosts


def build_ip_pools(nets_df, ss=None):
    """
    Build IP pools for all networks from scratch.
    Used once at the beginning of Apply.
    """
    ss = ss or st.session_state
    _ensure_alloc_state()

    ss["ip_pools"] = {}
    if nets_df is None or nets_df.empty:
        return

    for _, r in nets_df.iterrows():
        cidr = str(r.get("cidr") or "").strip()
        if not cidr:
            continue
        hosts = _make_hosts_for_cidr(
            cidr,
            r.get("reserve.first", 0),
            r.get("reserve.last", 0),
        )
        if not hosts:
            continue
        try:
            nid = int(r["id"])
        except Exception:
            continue
        ss["ip_pools"][nid] = {"hosts": hosts, "idx": 0}


def ensure_ip_pool_for(net_id: int, cidr: str, reserve_first: int = 0, reserve_last: int = 0):
    """
    Ensure that ip_pools has an entry for this net_id.
    IMPORTANT: This does NOT reset other pools or indexes.
    Used when we auto-create a new non-MGMT network mid-Apply.
    """
    _ensure_alloc_state()
    pools = st.session_state["ip_pools"]
    net_id = int(net_id)

    if net_id in pools:
        return

    cidr = str(cidr or "").strip()
    if not cidr:
        return

    hosts = _make_hosts_for_cidr(cidr, reserve_first, reserve_last)
    if not hosts:
        return

    pools[net_id] = {"hosts": hosts, "idx": 0}


def alloc_ip_for(net_id: int, pools, prefix_lookup: dict[int, int]):
    """
    Allocate the next IP for a given network ID.
    `pools` is st.session_state.ip_pools.
    `prefix_lookup` maps net_id -> prefix length.
    Returns (ip_cidr_string, error) where error is None or 'no_hosts' or 'exhausted'.
    """
    net_id = int(net_id)
    pool = pools.get(net_id)
    if not pool:
        return ("", "no_hosts")

    idx = pool["idx"]
    hosts = pool["hosts"]

    if idx >= len(hosts):
        return ("", "exhausted")

    ip = hosts[idx]
    pool["idx"] += 1

    plen = prefix_lookup.get(net_id, ip.max_prefixlen)
    return (f"{ip}/{plen}", None)

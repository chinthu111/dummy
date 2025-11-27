# app/state/alloc.py

import ipaddress
import streamlit as st


def _ensure_alloc_state():
    """
    Make sure session_state has the structures we need for allocation.
    """
    ss = st.session_state
    ss.setdefault("id_alloc", {"network_ids": set(), "node_ids": set()})
    ss.setdefault("mac_counter", 0)
    ss.setdefault("ip_pools", {})  # net_id -> {"hosts": [IPv4Address], "idx": int}


# ---------- public helpers ----------

def reset_allocation(ss=None):
    """
    Reset IP pools and MAC counter. Used in 'Replace' mode before regeneration.
    """
    ss = ss or st.session_state
    _ensure_alloc_state()
    ss["ip_pools"] = {}
    ss["mac_counter"] = 0


def register_existing_ids_from_tables():
    """
    Optionally populate id_alloc network_ids/node_ids from current DFS.
    Useful if you want allocator to respect existing CSV content.
    """
    _ensure_alloc_state()
    ss = st.session_state
    nets = ss.get("nets_df")
    nodes = ss.get("nodes_df")

    if nets is not None and not nets.empty and "id" in nets.columns:
        try:
            ss["id_alloc"]["network_ids"] = set(nets["id"].astype(int).tolist())
        except Exception:
            ss["id_alloc"]["network_ids"] = set(nets["id"].tolist())

    if nodes is not None and not nodes.empty and "id" in nodes.columns:
        try:
            ss["id_alloc"]["node_ids"] = set(nodes["id"].astype(int).tolist())
        except Exception:
            ss["id_alloc"]["node_ids"] = set(nodes["id"].tolist())


def alloc_network_id(prefer: int | None = None) -> int:
    """
    Allocate a unique network ID.
    If 'prefer' is given, try that and bump until free.
    Otherwise, start from 500 or max+1.
    """
    _ensure_alloc_state()
    used = st.session_state["id_alloc"]["network_ids"]

    if prefer is not None:
        nid = int(prefer)
    else:
        nid = max(used) + 1 if used else 500

    while nid in used:
        nid += 1

    used.add(nid)
    return nid


def alloc_node_id(prefer: int | None = None) -> int:
    """
    Allocate a unique node ID.
    If 'prefer' is given, try that and bump until free.
    Otherwise, start from 1000 or max+1.
    """
    _ensure_alloc_state()
    used = st.session_state["id_alloc"]["node_ids"]

    if prefer is not None:
        nid = int(prefer)
    else:
        nid = max(used) + 1 if used else 1000

    while nid in used:
        nid += 1

    used.add(nid)
    return nid


# ---------- IP pool management ----------

def build_ip_pools(nets_df, ss=None):
    """
    Build IP pools for ALL networks from a networks DataFrame.
    Overwrites existing ip_pools.
    """
    ss = ss or st.session_state
    _ensure_alloc_state()

    ss["ip_pools"] = {}

    if nets_df is None or nets_df.empty:
        return

    for _, r in nets_df.iterrows():
        _add_single_ip_pool_from_row(r, ss)


def add_ip_pool_for_network(net_row, ss=None):
    """
    Option A: helper called when a NEW network row is created dynamically
    (e.g. when duplicating assets and auto-creating a non-MGMT network).

    This updates session_state.ip_pools only for that one network, without
    rebuilding all pools.
    """
    ss = ss or st.session_state
    _ensure_alloc_state()
    _add_single_ip_pool_from_row(net_row, ss)


def _add_single_ip_pool_from_row(net_row, ss):
    """
    Internal helper: given a single network row (Series or dict-like),
    compute its host list considering CIDR and reserve.first/reserve.last,
    and store it into ss['ip_pools'][id].
    """
    try:
        net_id = int(net_row.get("id"))
    except Exception:
        return

    cidr = str(net_row.get("cidr") or "").strip()
    if not cidr:
        # no CIDR => no hosts
        return

    try:
        net = ipaddress.ip_network(cidr, strict=False)
        hosts = list(net.hosts())
    except Exception:
        return

    try:
        reserve_first = int(net_row.get("reserve.first", 0) or 0)
    except Exception:
        reserve_first = 0
    try:
        reserve_last = int(net_row.get("reserve.last", 0) or 0)
    except Exception:
        reserve_last = 0

    # adjust for reserved edges
    if reserve_first + reserve_last >= len(hosts):
        usable_hosts = []
    else:
        usable_hosts = hosts[reserve_first: len(hosts) - reserve_last]

    ss["ip_pools"][net_id] = {"hosts": usable_hosts, "idx": 0}


def alloc_ip_for(net_id: int, pools, prefix_lookup: dict[int, int]):
    """
    Allocate the next IP for the given network id from pools.

    pools: st.session_state.ip_pools (or a compatible dict)
    prefix_lookup: map net_id -> prefix length (e.g., 24)

    Returns (addr, err):
      - addr: "10.20.0.2/24" or "" on error
      - err: None, "no_hosts", or "exhausted"
    """
    try:
        net_id = int(net_id)
    except Exception:
        return ("", "no_hosts")

    pool = pools.get(net_id)
    if not pool:
        # no pool built for this network => treat as "no hosts"
        return ("", "no_hosts")

    hosts = pool.get("hosts") or []
    idx = int(pool.get("idx", 0))

    if idx >= len(hosts):
        return ("", "exhausted")

    ip = hosts[idx]
    pool["idx"] = idx + 1

    # Use provided prefix if known, else default from the IP object
    plen = prefix_lookup.get(net_id, ip.max_prefixlen)
    return (f"{ip}/{plen}", None)

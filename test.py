# app/state/alloc.py
import ipaddress
import streamlit as st

def _ensure_alloc_state():
    ss = st.session_state
    ss.setdefault("id_alloc", {"network_ids": set(), "node_ids": set()})
    ss.setdefault("mac_counter", 0)
    ss.setdefault("ip_pools", {})  # net_id -> iterator of hosts(as strings)

def reset_allocation(ss=None):
    (ss or st.session_state)["ip_pools"] = {}
    (ss or st.session_state)["mac_counter"] = 0

def register_existing_ids_from_tables():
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
    _ensure_alloc_state()
    used = st.session_state["id_alloc"]["network_ids"]
    nid = prefer if prefer is not None else (max(used) + 1 if used else 500)
    while nid in used:
        nid += 1
    used.add(nid)
    return nid

def alloc_node_id(prefer: int | None = None) -> int:
    _ensure_alloc_state()
    used = st.session_state["id_alloc"]["node_ids"]
    nid = prefer if prefer is not None else (max(used) + 1 if used else 1000)
    while nid in used:
        nid += 1
    used.add(nid)
    return nid

def build_ip_pools(nets_df, ss=None):
    ss = ss or st.session_state
    ss["ip_pools"] = {}
    if nets_df is None or nets_df.empty:
        return
    for _, r in nets_df.iterrows():
        cidr = str(r.get("cidr") or "").strip()
        if not cidr:
            continue
        try:
            net = ipaddress.ip_network(cidr, strict=False)
            hosts = list(net.hosts())
        except Exception:
            continue
        reserve_first = int(r.get("reserve.first", 0) or 0)
        reserve_last = int(r.get("reserve.last", 0) or 0)
        if reserve_first + reserve_last >= len(hosts):
            hosts = []
        else:
            hosts = hosts[reserve_first: len(hosts) - reserve_last]
        ss["ip_pools"][int(r["id"])] = {"hosts": hosts, "idx": 0}

def alloc_ip_for(net_id: int, pools, prefix_lookup: dict[int, int]):
    pool = pools.get(int(net_id))
    if not pool:
        return ("", "no_hosts")
    idx = pool["idx"]
    hosts = pool["hosts"]
    if idx >= len(hosts):
        return ("", "exhausted")
    ip = hosts[idx]
    pool["idx"] += 1
    plen = prefix_lookup.get(int(net_id), ip.max_prefixlen)
    return (f"{ip}/{plen}", None)

import ipaddress
import streamlit as st

def reset_allocation(ss=None):
    ss = ss or st.session_state
    ss.ip_pools = {}
    ss.mac_counter = 0

def build_ip_pools(nets_df, ss=None):
    ss = ss or st.session_state
    pools = {}
    for _, r in nets_df.iterrows():
        try:
            nid = int(r["id"])
        except Exception:
            continue
        cidr = str(r.get("cidr","") or "")
        if not cidr:
            pools[nid] = []
            continue
        try:
            net = ipaddress.ip_network(cidr, strict=False)
            hosts = list(net.hosts())
        except Exception:
            hosts = []
        first_res = int(r.get("reserve.first", 0) or 0)
        last_res  = int(r.get("reserve.last", 0) or 0)
        usable = hosts[first_res: len(hosts)-last_res if last_res>0 else None]
        pools[nid] = [str(h) + f"/{net.prefixlen}" for h in usable]
    ss.ip_pools = pools
    return pools

def alloc_ip_for(net_id: int, pools: dict, prefix_lookup: dict[int,int]):
    if net_id not in pools:
        return "", "no_hosts"
    pool = pools[net_id]
    if not pool:
        return "", "exhausted"
    return pool.pop(0), None

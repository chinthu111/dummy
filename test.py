import pandas as pd
from app.utils.ip import network_available_hosts

def reset_allocation(state):
    state["ip_pools"] = {}
    state["mac_counter"] = 0

def build_ip_pools(nets_df: pd.DataFrame, state):
    pools = {}
    if nets_df is None or nets_df.empty:
        state["ip_pools"] = pools
        return pools
    for _, row in nets_df.iterrows():
        try:
            nid = int(row["id"])
        except Exception:
            continue
        hosts = network_available_hosts(
            str(row.get("cidr","") or ""),
            int(row.get("reserve.first",0) or 0),
            int(row.get("reserve.last",0) or 0)
        )
        pools[nid] = {"hosts": hosts, "next": 0}
    state["ip_pools"] = pools
    return pools

def alloc_ip_for(net_id: int, pools, prefix_lookup):
    pool = pools.get(net_id)
    if pool is None or not pool["hosts"]:
        return None, "no_hosts"
    if pool["next"] >= len(pool["hosts"]):
        return None, "exhausted"
    host = pool["hosts"][pool["next"]]
    pool["next"] += 1
    prefix = prefix_lookup.get(net_id, 24)
    return f"{host}/{prefix}", None

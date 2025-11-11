# scripts/generate_topology.py
import pandas as pd

def _ensure_df(df, name):
    if isinstance(df, pd.DataFrame):
        return df
    raise ValueError(f"{name} must be a pandas.DataFrame")

def _as_dfs(arg=None, **kwargs):
    if isinstance(arg, dict):
        return arg["networks"], arg["nodes"], arg["interfaces"]
    return kwargs["networks"], kwargs["nodes"], kwargs["interfaces"]

def generate_topology(arg=None, sort_keys=False, **kwargs):
    """
    Returns a dict with keys: nodes, networks, interfaces (ordering preserved by caller if needed).
    Caller may wrap this in an OrderedDict to prepend `$schema`.
    """
    networks, nodes, interfaces = _as_dfs(arg, **kwargs)

    # Sanitize dataframes
    networks = networks.copy()
    nodes = nodes.copy()
    interfaces = interfaces.copy()

    # Build nodes list
    nodes_list = []
    if not nodes.empty:
        try:
            nodes["id"] = nodes["id"].astype(int)
        except Exception:
            pass
        for _, r in nodes.sort_values(by=["id"]).iterrows():
            nodes_list.append({
                "id": int(r["id"]),
                "name": r.get("name",""),
                "type": r.get("type",""),
                "templateName": r.get("templateName",""),
                "osType": r.get("osType",""),
                "tags": [t.strip() for t in str(r.get("tags","")).split(";") if t.strip()],
                "description": r.get("description",""),
            })

    # Build networks list
    nets_list = []
    if not networks.empty:
        try:
            networks["id"] = networks["id"].astype(int)
        except Exception:
            pass
        for _, r in networks.sort_values(by=["id"]).iterrows():
            nets_list.append({
                "id": int(r["id"]),
                "name": r.get("name",""),
                "type": r.get("type",""),
                "maximumBandwidth": r.get("maximumBandwidth",""),
                "defaults": {
                    "bandwidth": r.get("defaults.bandwidth",""),
                    "latency": r.get("defaults.latency",""),
                    "jitter": r.get("defaults.jitter",""),
                    "loss": r.get("defaults.loss",""),
                    "corruption": r.get("defaults.corruption",""),
                    "mtu": r.get("defaults.mtu",""),
                },
                "cidr": r.get("cidr",""),
                "reserve": {
                    "first": int(r.get("reserve.first",0) or 0),
                    "last": int(r.get("reserve.last",0) or 0),
                },
                "is_mgmt": bool(r.get("is_mgmt", False)),
            })

    # Build interfaces list
    ifaces_list = []
    if not interfaces.empty:
        try:
            interfaces["node_id"] = interfaces["node_id"].astype(int)
        except Exception:
            pass
        for _, r in interfaces.sort_values(by=["node_id","name"]).iterrows():
            net_val = r.get("networkId","")
            try:
                net_val = int(net_val)
            except Exception:
                net_val = ""
            ifaces_list.append({
                "node_id": int(r["node_id"]),
                "node_name": r.get("node_name",""),
                "name": r.get("name",""),
                "networkId": net_val,
                "ipv4Address": r.get("ipv4Address",""),
                "macAddress": r.get("macAddress",""),
            })

    return {
        "nodes": nodes_list,
        "networks": nets_list,
        "interfaces": ifaces_list,
    }

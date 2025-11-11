# scripts/generate_topology.py
import pandas as pd
import json

def _ensure_df(df, name):
    if isinstance(df, pd.DataFrame):
        return df
    raise TypeError(f"{name} must be a pandas DataFrame")

def _norm_inputs(arg, **kwargs):
    if isinstance(arg, dict):
        nets = _ensure_df(arg["networks"], "networks")
        nodes = _ensure_df(arg["nodes"], "nodes")
        ifaces = _ensure_df(arg["interfaces"], "interfaces")
        return nets, nodes, ifaces
    nets = _ensure_df(kwargs["networks"], "networks")
    nodes = _ensure_df(kwargs["nodes"], "nodes")
    ifaces = _ensure_df(kwargs["interfaces"], "interfaces")
    return nets, nodes, ifaces

def generate_topology(arg=None, sort_keys=True, **kwargs):
    nets, nodes, ifaces = _norm_inputs(arg, **kwargs)

    # normalize NaNs to empty strings
    nets = nets.fillna("")
    nodes = nodes.fillna("")
    ifaces = ifaces.fillna("")

    # Nodes dict
    nodes_list = []
    for _, r in nodes.sort_values(by=["id"]).iterrows():
        node = {
            "id": int(r["id"]),
            "name": r["name"],
            "type": r.get("type",""),
            "templateName": r.get("templateName",""),
            "osType": r.get("osType",""),
            "tags": [t.strip() for t in str(r.get("tags","")).split(";") if t.strip()],
            "description": r.get("description",""),
        }
        nodes_list.append(node)

    # Networks dict
    nets_list = []
    for _, r in nets.sort_values(by=["id"]).iterrows():
        n = {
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
        }
        nets_list.append(n)

    # Interfaces
    ifaces_list = []
    # ensure numeric where possible
    try:
        ifaces = ifaces.copy()
        ifaces["node_id"] = ifaces["node_id"].astype(int)
    except Exception:
        pass
    for _, r in ifaces.sort_values(by=["node_id","name"]).iterrows():
        ent = {
            "node_id": int(r["node_id"]),
            "node_name": r.get("node_name",""),
            "name": r.get("name",""),
            "networkId": int(r["networkId"]) if str(r.get("networkId","")).strip().isdigit() else "",
            "ipv4Address": r.get("ipv4Address",""),
            "macAddress": r.get("macAddress",""),
        }
        ifaces_list.append(ent)

    topo = {
        "nodes": nodes_list,
        "networks": nets_list,
        "interfaces": ifaces_list,
    }
    # return dict (Streamlit takes care of JSON dump)
    return topo

# scripts/generate_topology.py
import pandas as pd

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

def generate_topology(arg=None, sort_keys=True, schema_uri: str | None = None, **kwargs):
    nets, nodes, ifaces = _norm_inputs(arg, **kwargs)

    nets = nets.fillna("")
    nodes = nodes.fillna("")
    ifaces = ifaces.fillna("")

    nodes_list = []
    for _, r in nodes.sort_values(by=["id"]).iterrows():
        nodes_list.append({
            "id": int(r["id"]),
            "name": r["name"],
            "type": r.get("type",""),
            "templateName": r.get("templateName",""),
            "osType": r.get("osType",""),
            "tags": [t.strip() for t in str(r.get("tags","")).split(";") if t.strip()],
            "description": r.get("description",""),
        })

    nets_list = []
    for _, r in nets.sort_values(by=["id"]).iterrows():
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

    ifaces_list = []
    try:
        ifaces = ifaces.copy()
        ifaces["node_id"] = ifaces["node_id"].astype(int)
    except Exception:
        pass
    for _, r in ifaces.sort_values(by=["node_id","name"]).iterrows():
        ifaces_list.append({
            "node_id": int(r["node_id"]),
            "node_name": r.get("node_name",""),
            "name": r.get("name",""),
            "networkId": int(r["networkId"]) if str(r.get("networkId","")).strip().isdigit() else "",
            "ipv4Address": r.get("ipv4Address",""),
            "macAddress": r.get("macAddress",""),
        })

    topo = {
        "nodes": nodes_list,
        "networks": nets_list,
        "interfaces": ifaces_list,
    }
    if schema_uri:
        topo["$schema"] = schema_uri  # <-- append schema reference

    return topo

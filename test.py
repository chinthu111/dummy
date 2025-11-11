# scripts/validate_topology_csvs.py
import pandas as pd

REQUIRED_NET = ["id", "name", "cidr"]
REQUIRED_NODE = ["id", "name", "type", "templateName", "osType"]
REQUIRED_IFACE = ["node_id", "name", "networkId"]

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

def validate_csv_bundle(arg=None, **kwargs):
    nets, nodes, ifaces = _norm_inputs(arg, **kwargs)
    issues = {"networks": [], "nodes": [], "interfaces": []}

    # required cols
    for col in REQUIRED_NET:
        if col not in nets.columns:
            issues["networks"].append(f"Missing column: {col}")
    for col in REQUIRED_NODE:
        if col not in nodes.columns:
            issues["nodes"].append(f"Missing column: {col}")
    for col in REQUIRED_IFACE:
        if col not in ifaces.columns:
            issues["interfaces"].append(f"Missing column: {col}")

    # uniqueness
    try:
        if nets["id"].astype(int).duplicated().any():
            issues["networks"].append("Duplicate network id")
    except Exception:
        pass
    try:
        if nodes["id"].astype(int).duplicated().any():
            issues["nodes"].append("Duplicate node id")
    except Exception:
        pass

    # referential integrity
    try:
        node_ids = set(nodes["id"].astype(int).tolist())
        bad_if_node = ifaces[~ifaces["node_id"].astype(int).isin(node_ids)]
        if not bad_if_node.empty:
            issues["interfaces"].append("Interfaces reference unknown node_id(s).")
    except Exception:
        pass
    try:
        net_ids = set(nets["id"].astype(int).tolist())
        bad_if_net = ifaces[ifaces["networkId"].astype(str).str.strip() != ""]
        bad_if_net = bad_if_net[~bad_if_net["networkId"].astype(int).isin(net_ids)]
        if not bad_if_net.empty:
            issues["interfaces"].append("Interfaces reference unknown networkId(s).")
    except Exception:
        pass

    ok = not any(issues[k] for k in issues)
    return ok, issues

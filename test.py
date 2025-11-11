import pandas as pd
import ipaddress

REQUIRED_NET_COLS = {"id","name","cidr","is_mgmt","reserve.first","reserve.last"}
REQUIRED_NODE_COLS = {"id","name","type","templateName","osType","tags","description"}
REQUIRED_IF_COLS = {"node_id","name","networkId","ipv4Addr","macAddr"}

def _to_int_set(series):
    try:
        return set(series.astype(int).tolist())
    except Exception:
        return set()

def _is_valid_cidr(c):
    try:
        ipaddress.ip_network(str(c), strict=False)
        return True
    except Exception:
        return False

def validate_csv_bundle(arg, **kwargs):
    """
    Accepts:
      - dict with keys: networks, nodes, interfaces (DataFrames)
      - or named args networks=..., nodes=..., interfaces=...
    Returns (ok: bool, issues: dict)
    """
    if isinstance(arg, dict):
        nets = arg["networks"]; nodes = arg["nodes"]; ifs = arg["interfaces"]
    else:
        nets = kwargs["networks"]; nodes = kwargs["nodes"]; ifs = kwargs["interfaces"]

    issues = {"networks": [], "nodes": [], "interfaces": []}
    ok = True

    # Required columns
    def req(df, need, name):
        missing = [c for c in need if c not in df.columns]
        return missing

    miss = req(nets, REQUIRED_NET_COLS, "networks")
    if miss: ok=False; issues["networks"].append(f"Missing columns: {miss}")

    miss = req(nodes, REQUIRED_NODE_COLS, "nodes")
    if miss: ok=False; issues["nodes"].append(f"Missing columns: {miss}")

    miss = req(ifs, REQUIRED_IF_COLS, "interfaces")
    if miss: ok=False; issues["interfaces"].append(f"Missing columns: {miss}")

    # Network IDs unique and CIDR valid
    if not nets.empty and "id" in nets.columns:
        ids = nets["id"]
        if ids.duplicated().any():
            ok=False; issues["networks"].append("Duplicate network IDs found.")
        for i, r in nets.iterrows():
            if not _is_valid_cidr(r.get("cidr","")):
                ok=False; issues["networks"].append(f"Row {i}: invalid CIDR {r.get('cidr')}")
            rf = int(r.get("reserve.first",0) or 0)
            rl = int(r.get("reserve.last",0) or 0)
            if rf < 0 or rl < 0:
                ok=False; issues["networks"].append(f"Row {i}: negative reserves not allowed.")

    # Node IDs unique
    if not nodes.empty and "id" in nodes.columns:
        if nodes["id"].duplicated().any():
            ok=False; issues["nodes"].append("Duplicate node IDs found.")

    # Interfaces refer to existing nodes and networks (when non-empty)
    if not ifs.empty:
        node_ids = _to_int_set(nodes["id"]) if not nodes.empty else set()
        net_ids  = _to_int_set(nets["id"])  if not nets.empty else set()
        for i, r in ifs.iterrows():
            nid = r.get("networkId")
            nnode = r.get("node_id")
            if pd.notna(nnode) and int(nnode) not in node_ids:
                ok=False; issues["interfaces"].append(f"Row {i}: node_id {nnode} not in nodes table.")
            if pd.notna(nid) and str(nid).strip()!="" and int(nid) not in net_ids:
                ok=False; issues["interfaces"].append(f"Row {i}: networkId {nid} not in networks table.")

    # Drop empty sections from issues
    issues = {k:v for k,v in issues.items() if v}
    return ok, issues

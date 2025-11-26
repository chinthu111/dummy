# scripts/generate_topology.py
import pandas as pd


def _ensure_df(df, name):
    if isinstance(df, pd.DataFrame):
        return df
    raise TypeError(f"{name} must be a pandas DataFrame")


def _norm_inputs(arg, **kwargs):
    """
    Accepts either:
      - dict {'networks': df, 'nodes': df, 'interfaces': df}
      - or networks=..., nodes=..., interfaces=...
    """
    if isinstance(arg, dict):
        nets = _ensure_df(arg["networks"], "networks")
        nodes = _ensure_df(arg["nodes"], "nodes")
        ifaces = _ensure_df(arg["interfaces"], "interfaces")
        return nets, nodes, ifaces
    nets = _ensure_df(kwargs["networks"], "networks")
    nodes = _ensure_df(kwargs["nodes"], "nodes")
    ifaces = _ensure_df(kwargs["interfaces"], "interfaces")
    return nets, nodes, ifaces


def generate_topology(arg=None, schema_url=None, sort_keys=True, **kwargs):
    """
    Build topology JSON-like dict with structure:

    {
      "$schema": "...",       # optional
      "nodes": [
        {
          "id": ...,
          "name": "...",
          "type": "...",
          "templateName": "...",
          "osType": "...",
          "tags": [...],
          "description": "...",
          "interfaces": [
            {
              "name": "eth0",
              "networkId": 500,
              "ipv4Address": "10.0.0.2/24",
              "macAddress": "52:54:00:...",
            },
            ...
          ]
        },
        ...
      ],
      "networks": [
        { "id": 500, "name": "...", ... },
        ...
      ]
    }

    - No top-level "interfaces" array.
    - Interfaces are grouped under their respective node.
    """
    nets, nodes, ifaces = _norm_inputs(arg, **kwargs)

    # Normalize NaNs to empty strings
    nets = nets.fillna("")
    nodes = nodes.fillna("")
    ifaces = ifaces.fillna("")

    # Build map: node_id -> list of interface dicts
    iface_map = {}
    if not ifaces.empty:
        # try ensure numeric node_id
        try:
            ifaces = ifaces.copy()
            ifaces["node_id"] = ifaces["node_id"].astype(int)
        except Exception:
            pass

        # Sort for determinism
        ifaces_sorted = ifaces.sort_values(by=["node_id", "name", "networkId"])

        for _, r in ifaces_sorted.iterrows():
            try:
                nid = int(r["node_id"])
            except Exception:
                continue
            iface_entry = {
                "name": r.get("name", ""),
                "networkId": int(r["networkId"]) if str(r.get("networkId", "")).strip().isdigit() else "",
                "ipv4Address": r.get("ipv4Address", ""),
                "macAddress": r.get("macAddress", ""),
            }
            iface_map.setdefault(nid, []).append(iface_entry)

    # Nodes list
    nodes_list = []
    nodes_sorted = nodes.sort_values(by=["id"])
    for _, r in nodes_sorted.iterrows():
        nid = int(r["id"])
        node = {
            "id": nid,
            "name": r["name"],
            "type": r.get("type", ""),
            "templateName": r.get("templateName", ""),
            "osType": r.get("osType", ""),
            "tags": [t.strip() for t in str(r.get("tags", "")).split(";") if t.strip()],
            "description": r.get("description", ""),
        }
        # Attach interfaces if any
        if nid in iface_map:
            node["interfaces"] = iface_map[nid]
        nodes_list.append(node)

    # Networks list
    nets_list = []
    nets_sorted = nets.sort_values(by=["id"])
    for _, r in nets_sorted.iterrows():
        n = {
            "id": int(r["id"]),
            "name": r.get("name", ""),
            "type": r.get("type", ""),
            "maximumBandwidth": r.get("maximumBandwidth", ""),
            "defaults": {
                "bandwidth": r.get("defaults.bandwidth", ""),
                "latency": r.get("defaults.latency", ""),
                "jitter": r.get("defaults.jitter", ""),
                "loss": r.get("defaults.loss", ""),
                "corruption": r.get("defaults.corruption", ""),
                "mtu": r.get("defaults.mtu", ""),
            },
            "cidr": r.get("cidr", ""),
            "reserve": {
                "first": int(r.get("reserve.first", 0) or 0),
                "last": int(r.get("reserve.last", 0) or 0),
            },
            "is_mgmt": bool(r.get("is_mgmt", False)),
        }
        nets_list.append(n)

    topo = {
        "nodes": nodes_list,
        "networks": nets_list,
    }

    # Add schema if provided
    if schema_url:
        topo["$schema"] = schema_url

    # No top-level "interfaces" key at all.
    return topo

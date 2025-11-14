# scripts/generate_topology.py
import pandas as pd


SCHEMA_URL = "https://test.com/schema-01/schema#"


def _ensure_df(df, name):
    if isinstance(df, pd.DataFrame):
        return df
    raise TypeError(f"{name} must be a pandas DataFrame")


def _norm_inputs(arg, **kwargs):
    """
    Accept either:
      - dict {"networks": df, "nodes": df, "interfaces": df}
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


def generate_topology(arg=None, sort_keys=True, **kwargs):
    """
    Build topology JSON-like dict from CSV DataFrames.

    Output shape (top-level):
    {
      "$schema": "https://test.com/schema-01/schema#",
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
              "name": "...",
              "networkId": ...,
              "ipv4Address": "...",
              "macAddress": "..."
            },
            ...
          ]
        },
        ...
      ],
      "networks": [
        {
          "id": ...,
          "name": "...",
          "type": "...",
          ...
        },
        ...
      ]
    }

    Note: no top-level "interfaces" key anymore.
    """
    nets, nodes, ifaces = _norm_inputs(arg, **kwargs)

    # Normalize NaNs to empty strings
    nets = nets.fillna("")
    nodes = nodes.fillna("")
    ifaces = ifaces.fillna("")

    # --- Build interfaces grouped by node_id ---
    grouped_ifaces = {}
    if not ifaces.empty:
        # Ensure node_id is int when possible
        try:
            ifaces = ifaces.copy()
            ifaces["node_id"] = ifaces["node_id"].astype(int)
        except Exception:
            pass

        # Sort for deterministic ordering
        ifaces_sorted = ifaces.sort_values(by=["node_id", "name"])

        for _, r in ifaces_sorted.iterrows():
            try:
                nid = int(r["node_id"])
            except Exception:
                # skip interface without a valid node_id
                continue

            iface_entry = {
                "name": r.get("name", ""),
                "networkId": int(r["networkId"])
                if str(r.get("networkId", "")).strip().isdigit()
                else "",
                "ipv4Address": r.get("ipv4Address", ""),
                "macAddress": r.get("macAddress", ""),
            }

            grouped_ifaces.setdefault(nid, []).append(iface_entry)

    # --- Nodes list with embedded interfaces ---
    nodes_list = []
    for _, r in nodes.sort_values(by=["id"]).iterrows():
        try:
            node_id = int(r["id"])
        except Exception:
            # skip if node id cannot be interpreted as int
            continue

        node = {
            "id": node_id,
            "name": r["name"],
            "type": r.get("type", ""),
            "templateName": r.get("templateName", ""),
            "osType": r.get("osType", ""),
            "tags": [
                t.strip()
                for t in str(r.get("tags", "")).split(";")
                if t.strip()
            ],
            "description": r.get("description", ""),
            "interfaces": grouped_ifaces.get(node_id, []),
        }
        nodes_list.append(node)

    # --- Networks list ---
    networks_list = []
    for _, r in nets.sort_values(by=["id"]).iterrows():
        try:
            net_id = int(r["id"])
        except Exception:
            # skip if network id cannot be interpreted as int
            continue

        n = {
            "id": net_id,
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
        networks_list.append(n)

    topology = {
        "$schema": SCHEMA_URL,
        "nodes": nodes_list,
        "networks": networks_list,
    }

    # sort_keys is honored when dumping to JSON (e.g. json.dumps(..., sort_keys=True))
    # Here we just return the dict.
    return topology

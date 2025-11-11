import pandas as pd
import json

def _row_to_network(r):
    return {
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

def _row_to_node(r):
    return {
        "id": int(r["id"]),
        "name": r.get("name",""),
        "type": r.get("type",""),
        "templateName": r.get("templateName",""),
        "osType": r.get("osType",""),
        "tags": [t.strip() for t in str(r.get("tags","")).split(";") if str(t).strip()],
        "description": r.get("description",""),
    }

def _row_to_iface(r):
    netid = r.get("networkId")
    netid = int(netid) if str(netid).strip().isdigit() else None
    return {
        "node_id": int(r["node_id"]),
        "node_name": r.get("node_name",""),
        "name": r.get("name",""),
        "networkId": netid,
        "ipv4Addr": r.get("ipv4Addr",""),
        "macAddr": r.get("macAddr",""),
    }

def generate_topology(arg, sort_keys=True, **kwargs) -> dict:
    """
    Accepts dict of DataFrames or named args; returns topology dict.
    """
    if isinstance(arg, dict):
        nets = arg["networks"]; nodes = arg["nodes"]; ifs = arg["interfaces"]
    else:
        nets = kwargs["networks"]; nodes = kwargs["nodes"]; ifs = kwargs["interfaces"]

    networks = [_row_to_network(r) for _, r in nets.iterrows()]
    nodes_l  = [_row_to_node(r) for _, r in nodes.iterrows()]
    ifaces   = [_row_to_iface(r) for _, r in ifs.iterrows()]

    topo = {
        "version": "1.0",
        "networks": sorted(networks, key=lambda x: x["id"]) if sort_keys else networks,
        "nodes": sorted(nodes_l, key=lambda x: x["id"]) if sort_keys else nodes_l,
        "interfaces": sorted(ifaces, key=lambda x: (x["node_id"], x["name"])) if sort_keys else ifaces,
    }
    return topo

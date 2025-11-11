
---

# 🧠 app/models/schema.py

```python
# app/models/schema.py
import pandas as pd

# CSV headers
NETWORK_HEADERS = [
    "id", "name", "type",
    "maximumBandwidth",
    "defaults.bandwidth", "defaults.latency", "defaults.jitter",
    "defaults.loss", "defaults.corruption", "defaults.mtu",
    "cidr", "reserve.first", "reserve.last",
    "is_mgmt",
]
NODE_HEADERS = [
    "id", "name", "type", "templateName", "osType", "tags", "description",
]
IFACE_HEADERS = [
    "node_id", "node_name", "name", "networkId", "ipv4Address", "macAddress",
]

def empty_networks_df():
    return pd.DataFrame(columns=NETWORK_HEADERS)

def empty_nodes_df():
    return pd.DataFrame(columns=NODE_HEADERS)

def empty_ifaces_df():
    return pd.DataFrame(columns=IFACE_HEADERS)

# Defaults for UI
DEFAULT_ASSET = {
    "label": "Asset1",
    "replicas": 1,
    "nodes": [],   # list[DEFAULT_NODE-like]
    "append_asset_index_to_name": True,
}

DEFAULT_NODE = {
    "label": "1",            # suffix for display
    "nameBase": "node",      # prefix
    "type": "compute_node",
    "templateName": "Linux-ubuntu-22.04lts-v24.01.template",
    "osType": "linux",
    "tags": "designed",
    "include_node_name": True,
    "ifaces": [              # families
        {"family": "mgmt", "network_id": "", "iface_base": "eth", "count": 1}
    ],
}

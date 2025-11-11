

import pandas as pd

NETWORK_HEADERS = [
    "id", "name", "type",
    "maximumBandwidth",
    "defaults.bandwidth", "defaults.latency", "defaults.jitter",
    "defaults.loss", "defaults.corruption", "defaults.mtu",
    "cidr", "reserve.first", "reserve.last",
    "is_mgmt"
]

NODE_HEADERS = [
    "id", "name", "type", "templateName", "osType", "tags", "description"
]

IFACE_HEADERS = [
    "node_id", "node_name", "name", "networkId", "ipv4Addr", "macAddr"
]

def empty_networks_df() -> pd.DataFrame:
    return pd.DataFrame(columns=NETWORK_HEADERS)

def empty_nodes_df() -> pd.DataFrame:
    return pd.DataFrame(columns=NODE_HEADERS)

def empty_ifaces_df() -> pd.DataFrame:
    return pd.DataFrame(columns=IFACE_HEADERS)

DEFAULT_ASSET = {
    "label": "Asset1",
    "replicas": 1,
    "append_asset_index_to_name": True,
    "nodes": []  # each: DEFAULT NODE like a empty dict
}

DEFAULT_NODE = {
    "label": "1",
    "nameBase": "node",
    "type": "compute_node",
    "templateName": "Linux-ubuntu-22.04lts-v24.01.template",
    "osType": "linux",
    "tags": "designed",
    "include_node_name": True,
    # families:
    "ifaces": [
        # {"family":"mgmt","network_id": "", "iface_base":"eth","count":1}
    ]
}

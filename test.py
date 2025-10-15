import pandas as pd
from copy import deepcopy

NODE_HEADERS  = ["id","name","type","templateName","osType","tags","description"]
IFACE_HEADERS = ["node_id","node_name","name","networkId","ipv4Addr","macAddr"]
NET_HEADERS   = [
    "id","name","type","maximumBandwidth",
    "defaults.bandwidth","defaults.latency","defaults.jitter",
    "defaults.loss","defaults.corruption","defaults.mtu",
    "cidr","reserve.first","reserve.last","is_mgmt"
]

def empty_nodes_df():      return pd.DataFrame(columns=NODE_HEADERS)
def empty_ifaces_df():     return pd.DataFrame(columns=IFACE_HEADERS)
def empty_networks_df():   return pd.DataFrame(columns=NET_HEADERS)

DEFAULT_NODE = {
    "label": "1",
    "id_first_replica": 1000,
    "include_node_name": True,
    "type": "compute_node",
    "templateName": "Linux-ubuntu-22.04lts-v24.01.template",
    "osType": "linux",
    "nameBase": "node",
    "tags": "designed",
    "ifaces": [
        {"family":"mgmt","network_id":"","iface_base":"mgmt","count":1}
    ]
}

DEFAULT_ASSET = {
    "label": "Asset1",
    "replicas": 1,
    "append_asset_index_to_name": True,
    "suffix_template": "-{asset_label}{replica}",
    # NEW: remap non-MGMT network IDs per replica
    "remap_non_mgmt_ids": True,
    "network_id_stride": 1,  # how much to add per replica for non-MGMT nets
    "nodes": [deepcopy(DEFAULT_NODE)]
}

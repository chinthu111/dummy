#!/usr/bin/env python3
# Run with: streamlit run topology_csv_builder.py

import streamlit as st
import pandas as pd
import io
import re
import ipaddress

st.set_page_config(page_title="Topology CSV Builder", layout="wide")

# ---- CSV Headers ----
NODE_HEADERS = ["id","name","type","templateName","osType","tags","description"]
IFACE_HEADERS = ["node_id","node_name","name","networkId","ipv4Addr","macAddr"]
NET_HEADERS   = ["id","name","type","maximumBandwidth",
                 "defaults.bandwidth","defaults.latency","defaults.jitter",
                 "defaults.loss","defaults.corruption","defaults.mtu"]

# ---- Helpers ----
def normalize_mac(mac: str) -> str:
    mac = mac.strip()
    if not mac:
        return ""
    mac = mac.lower().replace("-", ":")
    mac = re.sub(r'[^0-9a-fA-F:]', '', mac)
    parts = mac.split(":")
    parts = [p.zfill(2) for p in parts if p]
    if len(parts) < 6:
        parts += ["00"] * (6 - len(parts))
    return ":".join(parts[:6])

def inc_mac(mac: str, n: int) -> str:
    if not mac:
        return ""
    base = int(mac.replace(":", ""), 16)
    val = (base + n) & ((1 << 48) - 1)
    s = f"{val:012x}"
    return ":".join(s[i:i+2] for i in range(0, 12, 2))

def ip_sequence(base_cidr: str, count: int):
    out = []
    try:
        addr, prefix = base_cidr.split("/")
        network = ipaddress.ip_network(f"{addr}/{prefix}", strict=False)
        start_ip = ipaddress.ip_address(addr)
        hosts = list(network.hosts()) if network.prefixlen <= 30 else [ipaddress.ip_address(ip) for ip in network]
        start_idx = hosts.index(start_ip) if start_ip in hosts else 0
        for i in range(count):
            idx = start_idx + i
            if idx < len(hosts):
                out.append(f"{hosts[idx]}/{network.prefixlen}")
            else:
                out.append("")
        return out
    except Exception:
        return [""] * count

def to_csv_download(df: pd.DataFrame) -> bytes:
    buf = io.StringIO()
    df.to_csv(buf, index=False)
    return buf.getvalue().encode()

def add_rows(df: pd.DataFrame, rows: list, headers: list) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(rows, columns=headers)
    return pd.concat([df, pd.DataFrame(rows, columns=headers)], ignore_index=True)

def parse_int_list(s: str):
    return [int(x.strip()) for x in s.split(",") if x.strip().isdigit()]

# ---- Session state ----
if "nodes_df" not in st.session_state:
    st.session_state.nodes_df = pd.DataFrame(columns=NODE_HEADERS)
if "ifaces_df" not in st.session_state:
    st.session_state.ifaces_df = pd.DataFrame(columns=IFACE_HEADERS)
if "nets_df" not in st.session_state:
    st.session_state.nets_df = pd.DataFrame(columns=NET_HEADERS)

st.title("Topology CSV Builder")
st.caption("💡 Recommended workflow: Create networks first, then assign assets and interfaces to them. Advanced users may still override manually.")

# ---- Tabs ----
tabs = st.tabs(["Networks", "Assets", "Interfaces", "Preview & Download"])

# ==== Networks Tab ====
with tabs[0]:
    st.subheader("Add Networks")
    coln1, coln2, coln3 = st.columns(3)
    with coln1:
        net_id_base = st.number_input("Base Network ID", min_value=0, value=500, step=1, key="nw_net_id_base")
        net_count   = st.number_input("How many networks?", min_value=1, value=5, step=1, key="nw_net_count")
        net_name_base = st.text_input("Network name base", value="net", key="nw_net_name_base")
        net_name_start = st.number_input("Network name counter start", min_value=1, value=1, step=1, key="nw_net_name_start")
    with coln2:
        net_type = st.text_input("type", value="unmanaged", key="nw_net_type")
        max_bw = st.number_input("maximumBandwidth", min_value=0, value=0, step=1000, key="nw_max_bw")
        def_bw = st.number_input("defaults.bandwidth", min_value=0, value=0, step=1000, key="nw_def_bw")
        def_lat = st.number_input("defaults.latency", min_value=0, value=0, step=1, key="nw_def_lat")
    with coln3:
        def_jit = st.number_input("defaults.jitter", min_value=0, value=0, step=1, key="nw_def_jit")
        def_loss = st.number_input("defaults.loss", min_value=0, value=0, step=1, key="nw_def_loss")
        def_cor = st.number_input("defaults.corruption", min_value=0, value=0, step=1, key="nw_def_cor")
        def_mtu = st.number_input("defaults.mtu", min_value=0, value=0, step=1, key="nw_def_mtu")

    if st.button("➕ Add networks", key="nw_add_networks_btn"):
        rows = []
        for i in range(int(net_count)):
            rows.append([
                int(net_id_base) + i,
                f"{net_name_base}{int(net_name_start) + i}",
                net_type,
                int(max_bw) if max_bw > 0 else "",
                int(def_bw) if def_bw > 0 else "",
                int(def_lat) if def_lat > 0 else "",
                int(def_jit) if def_jit > 0 else "",
                int(def_loss) if def_loss > 0 else "",
                int(def_cor) if def_cor > 0 else "",
                int(def_mtu) if def_mtu > 0 else "",
            ])
        st.session_state.nets_df = add_rows(st.session_state.nets_df, rows, NET_HEADERS)
        st.success(f"Added {net_count} network(s).")

# ==== Assets Tab ====
with tabs[1]:
    st.subheader("Create Assets (groups of nodes)")

    cA, cB, cC = st.columns(3)
    with cA:
        asset_size  = st.number_input("Asset size (nodes per asset)", min_value=1, value=1, step=1, key="as_asset_size")
        asset_count = st.number_input("How many assets?", min_value=1, value=1, step=1, key="as_asset_count")
        base_node_id = st.number_input("Base Node ID", min_value=0, value=1000, step=1, key="as_base_node_id")
    with cB:
        node_name_base = st.text_input("Node name base", value="node", key="as_node_name_base")
        node_name_start = st.number_input("Name counter start", min_value=1, value=1, step=1, key="as_node_name_start")
        ntype = st.text_input("Node type", value="compute_node", key="as_ntype")
    with cC:
        template = st.selectbox("Template", [
            "Linux-ubuntu-20.04lts-v24.01.template",
            "Linux-ubuntu-22.04lts-v24.01.template",
            "SODENS-VYOS-1.5-v23.11.28.11.13.template"
        ], index=0, key="as_template")
        os_type = st.selectbox("OS Type", ["linux", "windows", "bsd", "other"], index=0, key="as_os_type")
        tags = st.text_input("tags (semicolon separated)", value="", key="as_tags")

    st.markdown("**Interface Networks (select one or more — each adds an interface per node)**")
    available_networks = st.session_state.nets_df["id"].astype(str).tolist()
    selected_networks = st.multiselect(
        "Select networks for this asset (recommended)",
        options=available_networks,
        default=available_networks[:1] if available_networks else [],
        key="as_selected_networks"
    )
    manual_network_ids = st.text_input(
        "Manual Network IDs (comma-separated, advanced override)",
        value="",
        key="as_manual_networks"
    )
    network_ids = list(map(int, selected_networks)) + parse_int_list(manual_network_ids)

    # For each network, ask for interface base name
    iface_bases = {}
    for net_id in network_ids:
        iface_bases[net_id] = st.text_input(
            f"Interface base name for network {net_id}",
            value="eth",
            key=f"iface_base_{net_id}"
        )

    include_node_name = st.checkbox("Include node_name column", value=True, key="as_include_node_name")
    ipv4_base = st.text_input("Base IPv4/CIDR (for all interfaces)", value="10.0.0.1/24", key="as_ipv4_base")
    mac_base  = st.text_input("Base MAC (for all interfaces)", value="52:54:00:00:00:01", key="as_mac_base")

    if st.button("➕ Add assets", key="as_add_assets_btn"):
        if not network_ids:
            st.error("Please provide at least one network (from dropdown or manual override).")
        else:
            total_nodes = int(asset_size) * int(asset_count)
            total_ifaces = total_nodes * len(network_ids)
            ip_seq_all = ip_sequence(ipv4_base, total_ifaces)
            mac_norm = normalize_mac(mac_base)

            node_rows, iface_rows = [], []
            next_node_id = int(base_node_id)
            name_counter = int(node_name_start)

            for a in range(int(asset_count)):
                for k in range(int(asset_size)):
                    node_id = next_node_id
                    node_name = f"{node_name_base}{name_counter}"
                    node_rows.append([
                        node_id,
                        node_name,
                        ntype,
                        template,
                        os_type,
                        tags,
                        f"asset-{a+1}"
                    ])

                    # Reset counters per node
                    iface_counters = {net_id: 0 for net_id in network_ids}

                    for idx, net_id in enumerate(network_ids):
                        base = iface_bases.get(net_id, "eth")
                        iface_name = f"{base}{iface_counters[net_id]}"
                        iface_counters[net_id] += 1
                        ip1 = ip_seq_all[(a * asset_size + k) * len(network_ids) + idx] if ip_seq_all else ""
                        mac1 = inc_mac(mac_norm, (a * asset_size + k) * len(network_ids) + idx) if mac_norm else ""
                        iface_rows.append([
                            node_id,
                            node_name if include_node_name else "",
                            iface_name,
                            net_id,
                            ip1,
                            mac1
                        ])

                    next_node_id += 1
                    name_counter += 1

            st.session_state.nodes_df = add_rows(st.session_state.nodes_df, node_rows, NODE_HEADERS)
            st.session_state.ifaces_df = add_rows(st.session_state.ifaces_df, iface_rows, IFACE_HEADERS)
            st.success(f"Added {asset_count} asset(s) × {asset_size} node(s) = {total_nodes} nodes; {len(iface_rows)} interfaces.")

# ==== Interfaces Tab ====
with tabs[2]:
    st.subheader("Add Interfaces (manual)")

    available_networks = st.session_state.nets_df["id"].astype(str).tolist()
    selected_networks_if = st.multiselect(
        "Select networks for interfaces (recommended)",
        options=available_networks,
        default=available_networks[:1] if available_networks else [],
        key="if_selected_networks"
    )
    manual_network_ids_if = st.text_input(
        "Manual Network IDs (comma-separated, advanced override)",
        value="",
        key="if_manual_networks"
    )
    network_ids_if = list(map(int, selected_networks_if)) + parse_int_list(manual_network_ids_if)

    node_id_base = st.number_input("Base node_id", min_value=0, value=1, step=1, key="if_node_id_base")
    iface_name_base = st.text_input("Interface name base", value="eth", key="if_iface_name_base")
    iface_name_start = st.number_input("Interface name counter start", min_value=0, value=0, step=1, key="if_iface_name_start")
    count_if = st.number_input("How many interfaces?", min_value=1, value=10, step=1, key="if_count_if")

    ipv4_base_manual = st.text_input("Base IPv4/CIDR", value="10.0.0.1/24", key="if_ipv4_base_manual")
    mac_base_manual = st.text_input("Base MAC", value="52:54:00:00:00:01", key="if_mac_base_manual")
    include_node_name_manual = st.checkbox("Include node_name column", value=True, key="if_include_node_name")

    if st.button("➕ Add interfaces", key="if_add_btn"):
        if not network_ids_if:
            st.error("Please select or enter at least one network ID.")
        else:
            rows = []
            ip_seq = ip_sequence(ipv4_base_manual, int(count_if))
            mac_norm = normalize_mac(mac_base_manual)
            for i in range(int(count_if)):
                node_id = int(node_id_base) + i
                node_name = f"node{node_id}" if include_node_name_manual else ""
                iface_name = f"{iface_name_base}{int(iface_name_start) + i}"
                net_id = network_ids_if[i % len(network_ids_if)]
                ip = ip_seq[i] if i < len(ip_seq) else ""
                mac = inc_mac(mac_norm, i) if mac_norm else ""
                rows.append([node_id, node_name, iface_name, net_id, ip, mac])
            st.session_state.ifaces_df = add_rows(st.session_state.ifaces_df, rows, IFACE_HEADERS)
            st.success(f"Added {count_if} interface(s).")

# ==== Preview & Download Tab ====
with tabs[3]:
    st.subheader("Preview & Download")
    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown("**nodes.csv**")
        st.dataframe(st.session_state.nodes_df, use_container_width=True, hide_index=True)
        st.download_button("⬇️ Download nodes.csv",
                           data=to_csv_download(st.session_state.nodes_df),
                           file_name="nodes.csv",
                           mime="text/csv",
                           key="dl_nodes")
    with c2:
        st.markdown("**interfaces.csv**")
        st.dataframe(st.session_state.ifaces_df, use_container_width=True, hide_index=True)
        st.download_button("⬇️ Download interfaces.csv",
                           data=to_csv_download(st.session_state.ifaces_df),
                           file_name="interfaces.csv",
                           mime="text/csv",
                           key="dl_interfaces")
    with c3:
        st.markdown("**networks.csv**")
        st.dataframe(st.session_state.nets_df, use_container_width=True, hide_index=True)
        st.download_button("⬇️ Download networks.csv",
                           data=to_csv_download(st.session_state.nets_df),
                           file_name="networks.csv",
                           mime="text/csv",
                           key="dl_networks")

st.info("✅ Each selected network in the Assets tab adds one interface per node. Interface names use per-base counters (mgmt0, eth0, …).")

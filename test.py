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
    """Generate count IP addresses starting from base_cidr."""
    out = []
    try:
        addr, prefix = base_cidr.split("/")
        network = ipaddress.ip_network(f"{addr}/{prefix}", strict=False)
        start_ip = ipaddress.ip_address(addr)
        hosts = list(network.hosts()) if network.prefixlen <= 30 else [ipaddress.ip_address(ip) for ip in network]
        if start_ip in hosts:
            start_idx = hosts.index(start_ip)
        else:
            start_idx = 0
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
st.caption("Generate nodes.csv, interfaces.csv, and networks.csv with counters and auto-unique IDs/IPs/MACs.")

tabs = st.tabs(["Nodes", "Interfaces", "Networks", "Bubbles", "Preview & Download"])

# ---- Nodes Tab ----
with tabs[0]:
    st.subheader("Add Nodes (bulk)")
    colA, colB, colC = st.columns(3)
    with colA:
        base_id = st.number_input("Base Node ID", min_value=0, value=1, step=1)
        count   = st.number_input("How many nodes?", min_value=1, value=10, step=1)
        name_base = st.text_input("Node Name base", value="node")
        name_suffix_start = st.number_input("Name counter start", min_value=1, value=1, step=1)
    with colB:
        ntype = st.text_input("Type", value="compute_node")
        template = st.selectbox("Template", [
            "Linux-ubuntu-20.04lts-v24.01.template",
            "Linux-ubuntu-22.04lts-v24.01.template",
            "SODENS-VYOS-1.5-v23.11.28.11.13.template"
        ], index=0)
        os_type = st.selectbox("OS Type", ["linux", "windows", "bsd", "other"], index=0)
    with colC:
        tags = st.text_input("tags (semicolon separated)", value="")
        description = st.text_area("description", value="")

    if st.button("➕ Add nodes"):
        rows = []
        for i in range(count):
            rows.append([
                int(base_id) + i,
                f"{name_base}{name_suffix_start + i}",
                ntype,
                template,
                os_type,
                tags,
                description
            ])
        st.session_state.nodes_df = add_rows(st.session_state.nodes_df, rows, NODE_HEADERS)
        st.success(f"Added {count} node(s).")

# ---- Interfaces Tab ----
with tabs[1]:
    st.subheader("Add Interfaces (bulk)")
    col1, col2, col3 = st.columns(3)
    with col1:
        node_id_base = st.number_input("Base node_id", min_value=0, value=1, step=1, key="if_node_id_base")
        iface_name_base = st.text_input("Interface name base", value="eth", key="if_name_base")
        iface_name_start = st.number_input("Interface name counter start", min_value=0, value=0, step=1, key="if_name_start")
        count_if = st.number_input("How many interfaces?", min_value=1, value=10, step=1, key="if_count")
    with col2:
        network_id_base = st.number_input("Base networkId", min_value=0, value=500, step=1, key="base_netid")
        network_id_step = st.number_input("NetworkId step per interface", min_value=0, value=0, step=1, help="0 keeps the same networkId for all", key="netid_step")
        ipv4_base = st.text_input("Base IPv4/CIDR (e.g., 10.0.0.1/24)", value="10.0.0.1/24")
    with col3:
        mac_base = st.text_input("Base MAC (e.g., 52:54:00:00:00:01)", value="52:54:00:00:00:01")
        include_node_name = st.checkbox("Include node_name column", value=True)

    if st.button("➕ Add interfaces"):
        rows = []
        ip_seq = ip_sequence(ipv4_base, count_if)
        mac_norm = normalize_mac(mac_base)
        for i in range(count_if):
            node_id = int(node_id_base) + i
            node_name = f"node{node_id}" if include_node_name else ""
            iface_name = f"{iface_name_base}{iface_name_start + i}"
            net_id = int(network_id_base) + i * int(network_id_step)
            ip = ip_seq[i] if i < len(ip_seq) else ""
            mac = inc_mac(mac_norm, i) if mac_norm else ""
            rows.append([
                node_id,
                node_name,
                iface_name,
                net_id,
                ip,
                mac
            ])
        st.session_state.ifaces_df = add_rows(st.session_state.ifaces_df, rows, IFACE_HEADERS)
        st.success(f"Added {count_if} interface(s).")

# ---- Networks Tab ----
with tabs[2]:
    st.subheader("Add Networks (bulk)")
    coln1, coln2, coln3 = st.columns(3)
    with coln1:
        net_id_base = st.number_input("Base Network ID", min_value=0, value=500, step=1, key="n_id_base")
        net_count   = st.number_input("How many networks?", min_value=1, value=5, step=1, key="n_count")
        net_name_base = st.text_input("Network name base", value="net", key="n_name_base")
        net_name_start = st.number_input("Network name counter start", min_value=1, value=1, step=1, key="n_name_start")
    with coln2:
        net_type = st.text_input("type", value="unmanaged", key="n_type")
        max_bw = st.number_input("maximumBandwidth", min_value=0, value=0, step=1000, key="n_maxbw")
        def_bw = st.number_input("defaults.bandwidth", min_value=0, value=0, step=1000, key="n_def_bw")
        def_lat = st.number_input("defaults.latency", min_value=0, value=0, step=1, key="n_def_lat")
    with coln3:
        def_jit = st.number_input("defaults.jitter", min_value=0, value=0, step=1, key="n_def_jit")
        def_loss = st.number_input("defaults.loss", min_value=0, value=0, step=1, key="n_def_loss")
        def_cor = st.number_input("defaults.corruption", min_value=0, value=0, step=1, key="n_def_cor")
        def_mtu = st.number_input("defaults.mtu", min_value=0, value=0, step=1, key="n_def_mtu")

    if st.button("➕ Add networks"):
        rows = []
        for i in range(net_count):
            rows.append([
                int(net_id_base) + i,
                f"{net_name_base}{net_name_start + i}",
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

# ---- Bubbles Tab ----
with tabs[3]:
    st.subheader("Generate Bubbles (clusters of nodes)")

    cA, cB, cC = st.columns(3)
    with cA:
        bubble_count = st.number_input("How many bubbles?", min_value=1, value=10, step=1)
        bubble_size  = st.number_input("Bubble size (nodes per bubble)", min_value=1, value=3, step=1)
    with cB:
        base_node_id = st.number_input("Base Node ID (for first node in first bubble)", min_value=0, value=1000, step=1)
        node_name_base = st.text_input("Node name base", value="node")
        node_name_start = st.number_input("Name counter start", min_value=1, value=1, step=1)
    with cC:
        ntype = st.text_input("Node type", value="compute_node")
        template = st.selectbox("Template", [
            "Linux-ubuntu-20.04lts-v24.01.template",
            "Linux-ubuntu-22.04lts-v24.01.template",
            "SODENS-VYOS-1.5-v23.11.28.11.13.template"
        ], index=0)
        os_type = st.selectbox("OS Type", ["linux", "windows", "bsd", "other"], index=0)

    st.markdown("**Interface policy (at least one per node):**")
    i1, i2, i3 = st.columns(3)
    with i1:
        iface_name_base = st.text_input("Interface name base", value="eth")
        iface_name_start = st.number_input("Interface name counter start", min_value=0, value=0, step=1)
        include_node_name = st.checkbox("Include node_name column", value=True)
    with i2:
        network_ids_str = st.text_input("Network IDs (comma-separated)", value="500,601")
        network_ids = parse_int_list(network_ids_str)
        network_rr = st.checkbox("Round-robin networks per interface", value=True)
    with i3:
        ipv4_base = st.text_input("Base IPv4/CIDR", value="10.0.0.1/24")
        mac_base  = st.text_input("Base MAC", value="52:54:00:00:00:01")

    st.markdown("**Optional second interface per node**")
    j1, j2 = st.columns(2)
    with j1:
        add_second_if = st.checkbox("Add second interface per node", value=False)
        iface2_name_base = st.text_input("2nd iface name base", value="mgmt", disabled=not add_second_if)
    with j2:
        network2_ids_str = st.text_input("2nd iface Network IDs (comma-separated)", value="500", disabled=not add_second_if)
        network2_ids = parse_int_list(network2_ids_str) if add_second_if else []
        ipv4_2_base = st.text_input("2nd iface Base IPv4/CIDR", value="10.10.0.1/24", disabled=not add_second_if)

    if st.button("🧪 Generate bubbles"):
        if not network_ids:
            st.error("Please provide at least one valid Network ID.")
        else:
            total_nodes = bubble_count * bubble_size
            ip_seq1 = ip_sequence(ipv4_base, total_nodes)
            mac_norm = normalize_mac(mac_base)
            ip_seq2 = ip_sequence(ipv4_2_base, total_nodes) if add_second_if else []

            node_rows, iface_rows = [], []
            next_node_id = int(base_node_id)
            name_counter = int(node_name_start)
            iface_counter = int(iface_name_start)

            for b in range(bubble_count):
                for k in range(bubble_size):
                    node_id = next_node_id
                    node_name = f"{node_name_base}{name_counter}"
                    node_rows.append([
                        node_id,
                        node_name,
                        ntype,
                        template,
                        os_type,
                        "",
                        f"bubble-{b+1}"
                    ])

                    if network_rr:
                        net_id_1 = network_ids[(b * bubble_size + k) % len(network_ids)]
                    else:
                        net_id_1 = network_ids[0]

                    ip1 = ip_seq1[(b * bubble_size + k)] if ip_seq1 else ""
                    mac1 = inc_mac(mac_norm, (b * bubble_size + k)) if mac_norm else ""
                    iface_rows.append([
                        node_id,
                        node_name if include_node_name else "",
                        f"{iface_name_base}{iface_counter}",
                        net_id_1,
                        ip1,
                        mac1
                    ])
                    iface_counter += 1

                    if add_second_if and network2_ids:
                        net_id_2 = network2_ids[(b * bubble_size + k) % len(network2_ids)]
                        ip2 = ip_seq2[(b * bubble_size + k)] if ip_seq2 else ""
                        mac2 = inc_mac(mac_norm, total_nodes + (b * bubble_size + k)) if mac_norm else ""
                        iface_rows.append([
                            node_id,
                            node_name if include_node_name else "",
                            f"{iface2_name_base}{iface_counter}",
                            net_id_2,
                            ip2,
                            mac2
                        ])
                        iface_counter += 1

                    next_node_id += 1
                    name_counter += 1

            st.session_state.nodes_df = add_rows(st.session_state.nodes_df, node_rows, NODE_HEADERS)
            st.session_state.ifaces_df = add_rows(st.session_state.ifaces_df, iface_rows, IFACE_HEADERS)

            st.success(f"Generated {bubble_count} bubble(s) × {bubble_size} node(s) = {total_nodes} nodes, {len(iface_rows)} interface rows added.")

# ---- Preview & Download ----
with tabs[4]:
    st.subheader("Preview & Download")
    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown("**nodes.csv**")
        st.dataframe(st.session_state.nodes_df, use_container_width=True, hide_index=True)
        st.download_button("⬇️ Download nodes.csv",
                           data=to_csv_download(st.session_state.nodes_df),
                           file_name="nodes.csv",
                           mime="text/csv")
    with c2:
        st.markdown("**interfaces.csv**")
        st.dataframe(st.session_state.ifaces_df, use_container_width=True, hide_index=True)
        st.download_button("⬇️ Download interfaces.csv",
                           data=to_csv_download(st.session_state.ifaces_df),
                           file_name="interfaces.csv",
                           mime="text/csv")
    with c3:
        st.markdown("**networks.csv**")
        st.dataframe(st.session_state.nets_df, use_container_width=True, hide_index=True)
        st.download_button("⬇️ Download networks.csv",
                           data=to_csv_download(st.session_state.nets_df),
                           file_name="networks.csv",
                           mime="text/csv")

st.info("Tip: Generate in batches (e.g., 1000 at a time). IDs, IPs, and MACs will auto-increment.")

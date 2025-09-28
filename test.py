#!/usr/bin/env python3
# streamlit run topology_csv_builder.py
import streamlit as st
import pandas as pd
import io
import re
import ipaddress
from copy import deepcopy

st.set_page_config(page_title="Topology CSV Builder", layout="wide")

# ===== CSV headers =====
NODE_HEADERS = ["id","name","type","templateName","osType","tags","description"]
IFACE_HEADERS = ["node_id","node_name","name","networkId","ipv4Addr","macAddr"]
NET_HEADERS   = ["id","name","type","maximumBandwidth",
                 "defaults.bandwidth","defaults.latency","defaults.jitter",
                 "defaults.loss","defaults.corruption","defaults.mtu"]

# ===== Helpers =====
def normalize_mac(mac: str) -> str:
    mac = (mac or "").strip()
    if not mac:
        return ""
    mac = mac.lower().replace("-", ":")
    mac = re.sub(r'[^0-9a-fA-F:]', '', mac)
    parts = [p.zfill(2) for p in mac.split(":") if p]
    parts += ["00"] * max(0, 6 - len(parts))
    return ":".join(parts[:6])

def inc_mac(mac: str, n: int) -> str:
    if not mac:
        return ""
    base = int(mac.replace(":", ""), 16)
    v = (base + n) & ((1 << 48) - 1)
    s = f"{v:012x}"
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
            out.append(f"{hosts[idx]}/{network.prefixlen}" if idx < len(hosts) else "")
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
    return [int(x.strip()) for x in (s or "").split(",") if x.strip().isdigit()]

# ===== Session state init =====
if "nodes_df" not in st.session_state:
    st.session_state.nodes_df = pd.DataFrame(columns=NODE_HEADERS)
if "ifaces_df" not in st.session_state:
    st.session_state.ifaces_df = pd.DataFrame(columns=IFACE_HEADERS)
if "nets_df" not in st.session_state:
    st.session_state.nets_df = pd.DataFrame(columns=NET_HEADERS)

# A mutable in-memory "design model"
DEFAULT_DESIGN = {
    "asset_label": "Asset-1",
    "base_node_id": 1000,
    "include_node_name": True,
    "defaults": {
        "node": {
            "type": "compute_node",
            "templateName": "Linux-ubuntu-22.04lts-v24.01.template",
            "osType": "linux",
            "nameBase": "node",
            "tags": "designed",
        },
        "ip_base": "10.0.0.1/24",             # default IP base if iface family doesn't set one
        "mac_base": "52:54:00:00:00:01",      # default MAC base if iface family doesn't set one
    },
    # A list of nodes where each has label + interface families
    "nodes": [
        {
            "label": "nodeA",
            # optional per-node override fields could go here in the future
            "ifaces": [
                {"family": "mgmt", "network_id": "", "iface_base": "mgmt", "count": 1, "ip_base": ""},
                {"family": "data", "network_id": "", "iface_base": "eth",  "count": 1, "ip_base": ""},
            ]
        }
    ]
}

if "design" not in st.session_state:
    st.session_state.design = deepcopy(DEFAULT_DESIGN)

# ===== UI TABS =====
tabs = st.tabs(["Networks", "Assets (simple)", "Design (per-node)", "Interfaces (manual)", "Preview & Download"])

# ---------------- Networks ----------------
with tabs[0]:
    st.subheader("Add Networks (recommended first)")
    c1, c2, c3 = st.columns(3)
    with c1:
        net_id_base = st.number_input("Base Network ID", min_value=0, value=500, step=1, key="nw_id_base")
        net_count   = st.number_input("How many networks?", min_value=1, value=3, step=1, key="nw_count")
        net_name_base = st.text_input("Network name base", value="net", key="nw_name_base")
        net_name_start = st.number_input("Network name counter start", min_value=1, value=1, step=1, key="nw_name_start")
    with c2:
        net_type = st.text_input("type", value="unmanaged", key="nw_type")
        max_bw = st.number_input("maximumBandwidth", min_value=0, value=0, step=1000, key="nw_maxbw")
        def_bw = st.number_input("defaults.bandwidth", min_value=0, value=0, step=1000, key="nw_defbw")
        def_lat = st.number_input("defaults.latency", min_value=0, value=0, step=1, key="nw_deflat")
    with c3:
        def_jit = st.number_input("defaults.jitter", min_value=0, value=0, step=1, key="nw_defjit")
        def_loss = st.number_input("defaults.loss", min_value=0, value=0, step=1, key="nw_defloss")
        def_cor = st.number_input("defaults.corruption", min_value=0, value=0, step=1, key="nw_defcor")
        def_mtu = st.number_input("defaults.mtu", min_value=0, value=0, step=1, key="nw_defmtu")

    if st.button("➕ Add networks", key="nw_add_btn"):
        rows = []
        for i in range(int(net_count)):
            rows.append([
                int(net_id_base) + i,
                f"{net_name_base}{int(net_name_start)+i}",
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

# ---------------- Assets (simple bulk) ----------------
with tabs[1]:
    st.subheader("Assets (bulk/uniform) — optional if you use Design tab")
    st.caption("This is the earlier simple generator: each selected network adds one interface per node.")
    # Keep minimal version to avoid confusion
    available_networks = st.session_state.nets_df["id"].astype(str).tolist()
    selected_networks = st.multiselect("Select networks", options=available_networks,
                                       default=available_networks[:1] if available_networks else [],
                                       key="as_sel_nets")
    manual_network_ids = st.text_input("Manual Network IDs (comma-separated)", value="", key="as_manual_nets")
    network_ids = list(map(int, selected_networks)) + parse_int_list(manual_network_ids)

    c1, c2, c3 = st.columns(3)
    with c1:
        asset_size  = st.number_input("Asset size (nodes per asset)", min_value=1, value=1, step=1, key="as_size")
        asset_count = st.number_input("How many assets?", min_value=1, value=1, step=1, key="as_count")
        base_node_id = st.number_input("Base Node ID", min_value=0, value=1000, step=1, key="as_base_id")
    with c2:
        name_base = st.text_input("Node name base", value="node", key="as_name_base")
        name_start = st.number_input("Name counter start", min_value=1, value=1, step=1, key="as_name_start")
        ntype = st.text_input("Node type", value="compute_node", key="as_ntype")
    with c3:
        template = st.selectbox("Template", [
            "Linux-ubuntu-20.04lts-v24.01.template",
            "Linux-ubuntu-22.04lts-v24.01.template",
            "SODENS-VYOS-1.5-v23.11.28.11.13.template"
        ], index=0, key="as_tmpl")
        os_type = st.selectbox("OS Type", ["linux","windows","bsd","other"], index=0, key="as_ostype")
        tags = st.text_input("tags (; separated)", value="", key="as_tags")

    # interface naming per-network base names
    iface_bases = {}
    for nid in network_ids:
        iface_bases[nid] = st.text_input(f"Interface base for network {nid}", value="eth", key=f"as_ifbase_{nid}")

    include_node_name = st.checkbox("Include node_name", value=True, key="as_inc_name")
    ipv4_base = st.text_input("Global IP base (CIDR)", value="10.0.0.1/24", key="as_ip_base")
    mac_base  = st.text_input("Global MAC base", value="52:54:00:00:00:01", key="as_mac_base")

    if st.button("➕ Add assets (simple)", key="as_add_simple"):
        if not network_ids:
            st.error("Please select or enter at least one network.")
        else:
            total_nodes = int(asset_size) * int(asset_count)
            total_ifaces = total_nodes * len(network_ids)
            ip_seq_all = ip_sequence(ipv4_base, total_ifaces)
            mac_norm = normalize_mac(mac_base)
            node_rows, iface_rows = [], []
            next_id = int(base_node_id)
            name_ctr = int(name_start)
            for a in range(int(asset_count)):
                for k in range(int(asset_size)):
                    node_id = next_id
                    node_name = f"{name_base}{name_ctr}"
                    node_rows.append([node_id, node_name, ntype, template, os_type, tags, f"asset-{a+1}"])
                    # per-node reset counters
                    counters = {nid: 0 for nid in network_ids}
                    for idx, nid in enumerate(network_ids):
                        base = iface_bases.get(nid, "eth")
                        iface = f"{base}{counters[nid]}"; counters[nid]+=1
                        pos = (a*asset_size + k)*len(network_ids) + idx
                        ip = ip_seq_all[pos] if ip_seq_all else ""
                        mac = inc_mac(mac_norm, pos) if mac_norm else ""
                        iface_rows.append([node_id, node_name if include_node_name else "", iface, nid, ip, mac])
                    next_id += 1; name_ctr += 1
            st.session_state.nodes_df = add_rows(st.session_state.nodes_df, node_rows, NODE_HEADERS)
            st.session_state.ifaces_df = add_rows(st.session_state.ifaces_df, iface_rows, IFACE_HEADERS)
            st.success(f"Added {asset_count} asset(s) × {asset_size} node(s).")

# ---------------- Design (per-node) ----------------
with tabs[2]:
    st.subheader("Design an Asset (per-node & per-interface)")

    # ---- Header & defaults
    d = st.session_state.design
    c0, c1, c2 = st.columns([2,1,1])
    with c0:
        d["asset_label"] = st.text_input("Asset label", value=d["asset_label"], key="dz_label")
    with c1:
        d["base_node_id"] = st.number_input("Base Node ID", min_value=0, value=int(d["base_node_id"]), step=1, key="dz_base_id")
    with c2:
        d["include_node_name"] = st.checkbox("Include node_name", value=bool(d["include_node_name"]), key="dz_inc_name")

    st.markdown("**Defaults for nodes & addressing**")
    e1, e2, e3 = st.columns(3)
    with e1:
        d["defaults"]["node"]["type"] = st.text_input("Node type (default)", value=d["defaults"]["node"]["type"], key="dz_def_type")
        d["defaults"]["node"]["nameBase"] = st.text_input("Node name base (default)", value=d["defaults"]["node"]["nameBase"], key="dz_def_namebase")
        d["defaults"]["node"]["tags"] = st.text_input("Default tags (; separated)", value=d["defaults"]["node"]["tags"], key="dz_def_tags")
    with e2:
        d["defaults"]["node"]["templateName"] = st.selectbox("Template (default)", [
            "Linux-ubuntu-20.04lts-v24.01.template",
            "Linux-ubuntu-22.04lts-v24.01.template",
            "SODENS-VYOS-1.5-v23.11.28.11.13.template"
        ], index=1, key="dz_def_tmpl")
        d["defaults"]["node"]["osType"] = st.selectbox("OS Type (default)", ["linux","windows","bsd","other"], index=0, key="dz_def_os")
    with e3:
        d["defaults"]["ip_base"]  = st.text_input("Default IP base (CIDR)", value=d["defaults"]["ip_base"], key="dz_def_ip")
        d["defaults"]["mac_base"] = st.text_input("Default MAC base", value=d["defaults"]["mac_base"], key="dz_def_mac")

    st.divider()

    # ---- Nodes editor
    st.markdown("### Nodes in this Asset")
    networks_available = st.session_state.nets_df["id"].astype(str).tolist()

    # Buttons to add/clear nodes
    b0, b1, b2 = st.columns([1,1,6])
    if b0.button("➕ Add node", key="dz_add_node"):
        d["nodes"].append({"label": f"node{len(d['nodes'])+1}", "ifaces": [{"family":"mgmt","network_id":"", "iface_base":"mgmt","count":1,"ip_base":""}]})
    if b1.button("🧹 Clear nodes", key="dz_clear_nodes"):
        d["nodes"] = []

    # Render each node as an expander card
    for idx, node in enumerate(d["nodes"]):
        with st.expander(f"Node {idx+1}: {node.get('label','')}", expanded=True):
            n1, n2 = st.columns([2,1])
            with n1:
                node["label"] = st.text_input("Node label (used for name suffixing)", value=node.get("label",""), key=f"dz_node_label_{idx}")
            with n2:
                if st.button("🗑️ Remove this node", key=f"dz_rm_node_{idx}"):
                    d["nodes"].pop(idx)
                    st.experimental_rerun()

            st.markdown("Interfaces for this node (families)")
            # Controls to add iface family
            if st.button("➕ Add interface family", key=f"dz_add_ifrow_{idx}"):
                node["ifaces"].append({"family":"data","network_id":"", "iface_base":"eth","count":1,"ip_base":""})

            # Render iface rows
            to_delete = None
            for j, row in enumerate(node["ifaces"]):
                st.write(f"**Family {j+1}**")
                r1, r2, r3, r4, r5, r6 = st.columns([1,2,2,1,2,1])
                with r1:
                    row["family"] = st.text_input("Name", value=row.get("family",""), key=f"dz_if_family_{idx}_{j}")
                with r2:
                    # dropdown first
                    choice = st.selectbox("Bind network (existing)", options=[""] + networks_available,
                                          index=0, key=f"dz_if_bind_{idx}_{j}")
                with r3:
                    manual = st.text_input("OR manual network ID", value=str(row.get("network_id","")), key=f"dz_if_manual_{idx}_{j}")
                    # resolve chosen network id (manual overrides)
                    row["network_id"] = int(manual) if manual.strip().isdigit() else (int(choice) if choice else "")
                with r4:
                    row["iface_base"] = st.text_input("Iface base", value=row.get("iface_base","eth"), key=f"dz_if_base_{idx}_{j}")
                with r5:
                    row["ip_base"] = st.text_input("IP base (opt)", value=row.get("ip_base",""), key=f"dz_if_ip_{idx}_{j}")
                with r6:
                    row["count"] = st.number_input("Count", min_value=1, value=int(row.get("count",1)), step=1, key=f"dz_if_count_{idx}_{j}")
                # remove row
                if st.button("Remove family", key=f"dz_if_rm_{idx}_{j}"):
                    to_delete = j
                st.markdown("---")
            if to_delete is not None:
                node["ifaces"].pop(to_delete)
                st.experimental_rerun()

    st.divider()

    # ---- Preflight summary
    # Compute totals
    total_nodes = len(d["nodes"])
    total_ifaces = sum(sum(int(r.get("count",1)) for r in n["ifaces"]) for n in d["nodes"])
    refs = [r["network_id"] for n in d["nodes"] for r in n["ifaces"] if r.get("network_id")!=""]
    st.markdown(f"**Summary**: Nodes = {total_nodes}, Interfaces = {total_ifaces}, Referenced networks = {sorted(set(refs)) if refs else '—'}")

    # ---- Apply Design
    if st.button("✅ Apply Design → Generate rows", key="dz_apply"):
        # Build sequences for IP/MAC across all interfaces needing allocation
        # We'll allocate per-row: if iface family has ip_base use that, else use default ip_base
        default_ip_base = d["defaults"]["ip_base"]
        default_mac_base = normalize_mac(d["defaults"]["mac_base"])
        include_node_name = bool(d["include_node_name"])

        node_rows, iface_rows = [], []
        next_node_id = int(d["base_node_id"])
        name_base = d["defaults"]["node"]["nameBase"]
        ntype = d["defaults"]["node"]["type"]
        template = d["defaults"]["node"]["templateName"]
        os_type = d["defaults"]["node"]["osType"]
        tags = d["defaults"]["node"]["tags"]

        # For MAC allocation: monotonically increasing counter across all ifaces
        mac_base_norm = normalize_mac(default_mac_base)
        mac_counter = 0

        for idx, node in enumerate(d["nodes"]):
            node_id = next_node_id
            node_name = f"{name_base}{node.get('label', idx+1)}"
            node_rows.append([node_id, node_name, ntype, template, os_type, tags, d["asset_label"]])

            # Reset per-base counters PER NODE
            per_base_counter = {}

            # For IPs: precompute sequences per iface family for this node
            family_ip_sequences = {}
            for fam in node["ifaces"]:
                fam_count = int(fam.get("count", 1))
                fam_ip_base = fam.get("ip_base") or default_ip_base
                family_ip_sequences[id(fam)] = ip_sequence(fam_ip_base, fam_count) if fam_ip_base else [""]*fam_count

            # Emit interfaces for this node
            for fam in node["ifaces"]:
                net_id = fam.get("network_id", "")
                base = fam.get("iface_base", "eth")
                cnt = int(fam.get("count", 1))
                if base not in per_base_counter:
                    per_base_counter[base] = 0
                ip_seq_rows = family_ip_sequences[id(fam)]
                for i in range(cnt):
                    iface_name = f"{base}{per_base_counter[base]}"
                    per_base_counter[base] += 1
                    ip = ip_seq_rows[i] if i < len(ip_seq_rows) else ""
                    mac = inc_mac(mac_base_norm, mac_counter) if mac_base_norm else ""
                    mac_counter += 1
                    iface_rows.append([node_id, node_name if include_node_name else "", iface_name, net_id, ip, mac])

            next_node_id += 1

        st.session_state.nodes_df = add_rows(st.session_state.nodes_df, node_rows, NODE_HEADERS)
        st.session_state.ifaces_df = add_rows(st.session_state.ifaces_df, iface_rows, IFACE_HEADERS)
        st.success(f"Applied design: {len(d['nodes'])} node(s), {len(iface_rows)} interface(s) added.")

# ---------------- Interfaces (manual) ----------------
with tabs[3]:
    st.subheader("Interfaces (manual bulk, optional)")
    nets = st.session_state.nets_df["id"].astype(str).tolist()
    sel_nets = st.multiselect("Select networks", options=nets, default=nets[:1] if nets else [], key="if_sel_nets")
    man_nets = st.text_input("Manual Network IDs (comma-separated)", value="", key="if_man_nets")
    network_ids_if = list(map(int, sel_nets)) + parse_int_list(man_nets)

    c1, c2, c3 = st.columns(3)
    with c1:
        node_id_base = st.number_input("Base node_id", min_value=0, value=1, step=1, key="if_node_id_base")
        count_if = st.number_input("How many interfaces?", min_value=1, value=5, step=1, key="if_count")
    with c2:
        iface_base = st.text_input("Interface name base", value="eth", key="if_name_base")
        iface_start = st.number_input("Interface counter start", min_value=0, value=0, step=1, key="if_name_start")
    with c3:
        include_name = st.checkbox("Include node_name", value=True, key="if_inc_name")

    ipv4_base_manual = st.text_input("IP base (CIDR)", value="10.0.0.1/24", key="if_ip_base")
    mac_base_manual  = st.text_input("MAC base", value="52:54:00:00:00:01", key="if_mac_base")

    if st.button("➕ Add interfaces (manual)", key="if_add_btn"):
        if not network_ids_if:
            st.error("Please provide at least one network.")
        else:
            rows = []
            ip_seq = ip_sequence(ipv4_base_manual, int(count_if))
            mac_norm = normalize_mac(mac_base_manual)
            for i in range(int(count_if)):
                node_id = int(node_id_base) + i
                node_name = f"node{node_id}" if include_name else ""
                iface_name = f"{iface_base}{int(iface_start)+i}"
                net_id = network_ids_if[i % len(network_ids_if)]
                ip = ip_seq[i] if i < len(ip_seq) else ""
                mac = inc_mac(mac_norm, i) if mac_norm else ""
                rows.append([node_id, node_name, iface_name, net_id, ip, mac])
            st.session_state.ifaces_df = add_rows(st.session_state.ifaces_df, rows, IFACE_HEADERS)
            st.success(f"Added {count_if} interface(s).")

# ---------------- Preview & Download ----------------
with tabs[4]:
    st.subheader("Preview & Download")
    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown("**nodes.csv**")
        st.dataframe(st.session_state.nodes_df, use_container_width=True, hide_index=True)
        st.download_button("⬇️ Download nodes.csv", data=to_csv_download(st.session_state.nodes_df),
                           file_name="nodes.csv", mime="text/csv", key="dl_nodes")
    with c2:
        st.markdown("**interfaces.csv**")
        st.dataframe(st.session_state.ifaces_df, use_container_width=True, hide_index=True)
        st.download_button("⬇️ Download interfaces.csv", data=to_csv_download(st.session_state.ifaces_df),
                           file_name="interfaces.csv", mime="text/csv", key="dl_ifaces")
    with c3:
        st.markdown("**networks.csv**")
        st.dataframe(st.session_state.nets_df, use_container_width=True, hide_index=True)
        st.download_button("⬇️ Download networks.csv", data=to_csv_download(st.session_state.nets_df),
                           file_name="networks.csv", mime="text/csv", key="dl_nets")

st.info("Design tab lets you pick an asset, add nodes, and per-node interface families (each bound to a network). Apply the design to generate rows, then download CSVs.")

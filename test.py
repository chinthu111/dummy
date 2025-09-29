#!/usr/bin/env python3
# streamlit run topology_csv_builder.py

import streamlit as st
import pandas as pd
import io, re, ipaddress
from copy import deepcopy

st.set_page_config(page_title="Topology CSV Builder (Assets Designer)", layout="wide")

# ---------- CSV headers ----------
NODE_HEADERS  = ["id","name","type","templateName","osType","tags","description"]
IFACE_HEADERS = ["node_id","node_name","name","networkId","ipv4Addr","macAddr"]
NET_HEADERS   = ["id","name","type","maximumBandwidth",
                 "defaults.bandwidth","defaults.latency","defaults.jitter",
                 "defaults.loss","defaults.corruption","defaults.mtu"]

# ---------- helpers ----------
def normalize_mac(mac: str) -> str:
    mac = (mac or "").strip()
    if not mac: return ""
    mac = mac.lower().replace("-", ":")
    mac = re.sub(r"[^0-9a-f:]", "", mac)
    parts = [p.zfill(2) for p in mac.split(":") if p]
    parts += ["00"] * max(0, 6-len(parts))
    return ":".join(parts[:6])

def inc_mac(mac: str, n: int) -> str:
    if not mac: return ""
    base = int(mac.replace(":", ""), 16)
    v = (base + n) & ((1<<48)-1)
    s = f"{v:012x}"
    return ":".join(s[i:i+2] for i in range(0,12,2))

def ip_sequence(base_cidr: str, count: int):
    out = []
    try:
        addr, prefix = base_cidr.split("/")
        nw = ipaddress.ip_network(f"{addr}/{prefix}", strict=False)
        start = ipaddress.ip_address(addr)
        hosts = list(nw.hosts()) if nw.prefixlen <= 30 else [ipaddress.ip_address(ip) for ip in nw]
        start_idx = hosts.index(start) if start in hosts else 0
        for i in range(count):
            idx = start_idx + i
            out.append(f"{hosts[idx]}/{nw.prefixlen}" if idx < len(hosts) else "")
        return out
    except Exception:
        return [""]*count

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

# ---------- session init ----------
if "nodes_df" not in st.session_state:
    st.session_state.nodes_df = pd.DataFrame(columns=NODE_HEADERS)
if "ifaces_df" not in st.session_state:
    st.session_state.ifaces_df = pd.DataFrame(columns=IFACE_HEADERS)
if "nets_df" not in st.session_state:
    st.session_state.nets_df = pd.DataFrame(columns=NET_HEADERS)

DEFAULT_NODE = {
    "label": "node1",
    "overrides": {  # all optional; fallback to asset defaults
        "type": "", "templateName": "", "osType": "", "nameBase": "", "tags": "",
        "ip_base": "", "mac_base": ""
    },
    "ifaces": [
        {"family":"mgmt","network_id":"","iface_base":"mgmt","count":1,"ip_base":"","mac_base":""}
    ]
}

DEFAULT_ASSET = {
    "label": "Asset1",
    "replicas": 1,               # how many copies of this asset to generate
    "base_node_id": 1000,        # starting node id for first replica
    "append_asset_index_to_name": False,  # node name suffix like -a2
    "reset_ip_per_asset": False, # if true, IP pool resets per replica (risk of duplicates!)
    "defaults": {
        "node": {
            "type": "compute_node",
            "templateName": "Linux-ubuntu-22.04lts-v24.01.template",
            "osType": "linux",
            "nameBase": "node",
            "tags": "designed"
        },
        "include_node_name": True,
        "ip_base": "10.0.0.1/24",           # global fallback IP base
        "mac_base": "52:54:00:00:00:01"     # global fallback MAC base
    },
    "nodes": [deepcopy(DEFAULT_NODE)]
}

if "assets" not in st.session_state:
    st.session_state.assets = [deepcopy(DEFAULT_ASSET)]
if "asset_sel" not in st.session_state:
    st.session_state.asset_sel = 0

# ---------- UI ----------
st.title("Topology CSV Builder — Assets Designer")
st.caption("Create **any number of assets** (each a group of nodes). Each node can have **multiple interface families** bound to networks. Generate nodes.csv / interfaces.csv / networks.csv.")

tabs = st.tabs(["Networks", "Design (Assets)", "Preview & Download"])

# ===== Networks tab =====
with tabs[0]:
    st.subheader("Add Networks (recommended first)")
    c1, c2, c3 = st.columns(3)
    with c1:
        net_id_base = st.number_input("Base Network ID", min_value=0, value=500, step=1, key="nw_id_base")
        net_count   = st.number_input("How many networks?", min_value=1, value=3, step=1, key="nw_count")
        net_name_base = st.text_input("Network name base", value="net", key="nw_name_base")
        net_name_start= st.number_input("Network name counter start", min_value=1, value=1, step=1, key="nw_name_start")
    with c2:
        net_type = st.text_input("type", value="unmanaged", key="nw_type")
        max_bw = st.number_input("maximumBandwidth", min_value=0, value=0, step=1000, key="nw_maxbw")
        def_bw = st.number_input("defaults.bandwidth", min_value=0, value=0, step=1000, key="nw_defbw")
        def_lat= st.number_input("defaults.latency", min_value=0, value=0, step=1, key="nw_deflat")
    with c3:
        def_jit= st.number_input("defaults.jitter", min_value=0, value=0, step=1, key="nw_defjit")
        def_loss=st.number_input("defaults.loss", min_value=0, value=0, step=1, key="nw_defloss")
        def_cor= st.number_input("defaults.corruption", min_value=0, value=0, step=1, key="nw_defcor")
        def_mtu= st.number_input("defaults.mtu", min_value=0, value=0, step=1, key="nw_defmtu")

    if st.button("➕ Add networks", key="nw_add_btn"):
        rows = []
        for i in range(int(net_count)):
            rows.append([
                int(net_id_base)+i,
                f"{net_name_base}{int(net_name_start)+i}",
                net_type,
                int(max_bw) if max_bw>0 else "",
                int(def_bw) if def_bw>0 else "",
                int(def_lat)if def_lat>0 else "",
                int(def_jit)if def_jit>0 else "",
                int(def_loss)if def_loss>0 else "",
                int(def_cor) if def_cor>0 else "",
                int(def_mtu) if def_mtu>0 else "",
            ])
        st.session_state.nets_df = add_rows(st.session_state.nets_df, rows, NET_HEADERS)
        st.success(f"Added {net_count} network(s).")

# ===== Design tab =====
with tabs[1]:
    st.subheader("Design Assets (per-node, per-interface)")

    # Sidebar-like controls for asset list
    left, main, right = st.columns([1.2, 3.2, 1.6])

    with left:
        st.markdown("**Assets**")
        labels = [a["label"] for a in st.session_state.assets]
        if not labels:
            st.session_state.assets.append(deepcopy(DEFAULT_ASSET))
            labels = [st.session_state.assets[0]["label"]]
            st.session_state.asset_sel = 0
        st.session_state.asset_sel = st.selectbox("Select asset", options=list(range(len(labels))),
                                                  format_func=lambda i: labels[i], key="asset_select")
        if st.button("➕ Add asset", key="asset_add"):
            st.session_state.assets.append(deepcopy(DEFAULT_ASSET))
            st.session_state.asset_sel = len(st.session_state.assets)-1
            st.rerun()
        if st.button("🗐 Duplicate asset", key="asset_dup"):
            st.session_state.assets.append(deepcopy(st.session_state.assets[st.session_state.asset_sel]))
            st.session_state.asset_sel = len(st.session_state.assets)-1
            st.rerun()
        if st.button("🗑️ Remove asset", key="asset_rm"):
            if len(st.session_state.assets) > 1:
                st.session_state.assets.pop(st.session_state.asset_sel)
                st.session_state.asset_sel = max(0, st.session_state.asset_sel-1)
                st.rerun()
        if st.button("🧹 Clear all assets", key="asset_clear"):
            st.session_state.assets = [deepcopy(DEFAULT_ASSET)]
            st.session_state.asset_sel = 0
            st.rerun()

    # Active asset
    asset = st.session_state.assets[st.session_state.asset_sel]

    with main:
        st.markdown(f"### Editing: **{asset['label']}**")
        c0, c1, c2, c3 = st.columns([1.4, 1, 1, 1])
        with c0:
            asset["label"] = st.text_input("Asset label", value=asset["label"], key=f"aset_lbl_{st.session_state.asset_sel}")
        with c1:
            asset["replicas"] = st.number_input("How many of this asset?", min_value=1, value=int(asset["replicas"]),
                                                step=1, key=f"aset_reps_{st.session_state.asset_sel}")
        with c2:
            asset["base_node_id"] = st.number_input("Base Node ID", min_value=0, value=int(asset["base_node_id"]),
                                                    step=1, key=f"aset_baseid_{st.session_state.asset_sel}")
        with c3:
            asset["append_asset_index_to_name"] = st.checkbox("Append asset index to node name", value=bool(asset["append_asset_index_to_name"]),
                                                              key=f"aset_name_suf_{st.session_state.asset_sel}")

        cc1, cc2, cc3 = st.columns(3)
        with cc1:
            asset["defaults"]["node"]["type"] = st.text_input("Default node.type", value=asset["defaults"]["node"]["type"],
                                                              key=f"aset_def_type_{st.session_state.asset_sel}")
            asset["defaults"]["node"]["nameBase"] = st.text_input("Default node.nameBase", value=asset["defaults"]["node"]["nameBase"],
                                                                  key=f"aset_def_namebase_{st.session_state.asset_sel}")
            asset["defaults"]["node"]["tags"] = st.text_input("Default node.tags (; separated)", value=asset["defaults"]["node"]["tags"],
                                                              key=f"aset_def_tags_{st.session_state.asset_sel}")
        with cc2:
            asset["defaults"]["node"]["templateName"] = st.selectbox("Default template",
                ["Linux-ubuntu-20.04lts-v24.01.template",
                 "Linux-ubuntu-22.04lts-v24.01.template",
                 "SODENS-VYOS-1.5-v23.11.28.11.13.template"],
                index=1 if asset["defaults"]["node"]["templateName"].startswith("Linux-ubuntu-22") else 0,
                key=f"aset_def_tmpl_{st.session_state.asset_sel}")
            asset["defaults"]["node"]["osType"] = st.selectbox("Default osType", ["linux","windows","bsd","other"],
                index=0 if asset["defaults"]["node"]["osType"]=="linux" else 0,
                key=f"aset_def_os_{st.session_state.asset_sel}")
        with cc3:
            asset["defaults"]["ip_base"]  = st.text_input("Default IP base (CIDR)", value=asset["defaults"]["ip_base"],
                                                          key=f"aset_def_ip_{st.session_state.asset_sel}")
            asset["defaults"]["mac_base"] = st.text_input("Default MAC base", value=asset["defaults"]["mac_base"],
                                                          key=f"aset_def_mac_{st.session_state.asset_sel}")
            asset["defaults"]["include_node_name"] = st.checkbox("Include node_name in interfaces",
                                                                 value=bool(asset["defaults"]["include_node_name"]),
                                                                 key=f"aset_def_incname_{st.session_state.asset_sel}")
        st.checkbox("Reset IP pool per asset replica (⚠ duplicates risk)", value=bool(asset["reset_ip_per_asset"]),
                    key=f"aset_reset_ip_{st.session_state.asset_sel}")
        asset["reset_ip_per_asset"] = st.session_state[f"aset_reset_ip_{st.session_state.asset_sel}"]

        st.divider()
        st.markdown("### Nodes in this asset")
        networks_available = st.session_state.nets_df["id"].astype(str).tolist()

        # add/clear nodes
        nbtn1, nbtn2, nsp = st.columns([1,1,6])
        if nbtn1.button("➕ Add node", key=f"node_add_{st.session_state.asset_sel}"):
            asset["nodes"].append(deepcopy(DEFAULT_NODE))
            st.rerun()
        if nbtn2.button("🧹 Clear nodes", key=f"node_clr_{st.session_state.asset_sel}"):
            asset["nodes"] = []
            st.rerun()

        # render each node card
        for ni, node in enumerate(asset["nodes"]):
            with st.expander(f"Node {ni+1}: {node.get('label','')}", expanded=True):
                r1, r2, r3 = st.columns([2,1,1])
                with r1:
                    node["label"] = st.text_input("Node label / suffix (used in name)", value=node.get("label",""),
                                                  key=f"node_lbl_{st.session_state.asset_sel}_{ni}")
                with r2:
                    if st.button("Duplicate node", key=f"node_dup_{st.session_state.asset_sel}_{ni}"):
                        asset["nodes"].insert(ni+1, deepcopy(node))
                        st.rerun()
                with r3:
                    if st.button("Remove node", key=f"node_rm_{st.session_state.asset_sel}_{ni}"):
                        asset["nodes"].pop(ni)
                        st.rerun()

                st.markdown("**Overrides (optional; fallback to asset defaults)**")
                o1, o2, o3 = st.columns(3)
                with o1:
                    node["overrides"]["type"] = st.text_input("node.type", value=node["overrides"].get("type",""),
                                                              key=f"node_ov_type_{st.session_state.asset_sel}_{ni}")
                    node["overrides"]["nameBase"] = st.text_input("node.nameBase", value=node["overrides"].get("nameBase",""),
                                                                  key=f"node_ov_namebase_{st.session_state.asset_sel}_{ni}")
                    node["overrides"]["tags"] = st.text_input("node.tags", value=node["overrides"].get("tags",""),
                                                              key=f"node_ov_tags_{st.session_state.asset_sel}_{ni}")
                with o2:
                    node["overrides"]["templateName"] = st.text_input("templateName", value=node["overrides"].get("templateName",""),
                                                                       key=f"node_ov_tmpl_{st.session_state.asset_sel}_{ni}")
                    node["overrides"]["osType"] = st.text_input("osType", value=node["overrides"].get("osType",""),
                                                                key=f"node_ov_os_{st.session_state.asset_sel}_{ni}")
                with o3:
                    node["overrides"]["ip_base"]  = st.text_input("IP base (fallback for families)", value=node["overrides"].get("ip_base",""),
                                                                   key=f"node_ov_ip_{st.session_state.asset_sel}_{ni}")
                    node["overrides"]["mac_base"] = st.text_input("MAC base (fallback for families)", value=node["overrides"].get("mac_base",""),
                                                                   key=f"node_ov_mac_{st.session_state.asset_sel}_{ni}")

                st.markdown("**Interface families for this node**")
                if st.button("➕ Add family", key=f"fam_add_{st.session_state.asset_sel}_{ni}"):
                    node["ifaces"].append({"family":"data","network_id":"","iface_base":"eth","count":1,"ip_base":"","mac_base":""})
                    st.rerun()

                del_idx = None
                for fi, fam in enumerate(node["ifaces"]):
                    st.write(f"Family {fi+1}")
                    f1,f2,f3,f4,f5,f6,f7 = st.columns([1,2,2,1,2,2,1])
                    with f1:
                        fam["family"] = st.text_input("Name", value=fam.get("family",""), key=f"fam_name_{st.session_state.asset_sel}_{ni}_{fi}")
                    with f2:
                        choice = st.selectbox("Bind network (existing)", options=[""]+networks_available,
                                              index=0, key=f"fam_selnet_{st.session_state.asset_sel}_{ni}_{fi}")
                    with f3:
                        manual = st.text_input("OR manual network ID", value=str(fam.get("network_id","")),
                                               key=f"fam_manualnet_{st.session_state.asset_sel}_{ni}_{fi}")
                        fam["network_id"] = int(manual) if manual.strip().isdigit() else (int(choice) if choice else "")
                    with f4:
                        fam["iface_base"] = st.text_input("iface base", value=fam.get("iface_base","eth"),
                                                          key=f"fam_base_{st.session_state.asset_sel}_{ni}_{fi}")
                    with f5:
                        fam["ip_base"] = st.text_input("IP base (opt)", value=fam.get("ip_base",""),
                                                       key=f"fam_ip_{st.session_state.asset_sel}_{ni}_{fi}")
                    with f6:
                        fam["mac_base"] = st.text_input("MAC base (opt)", value=fam.get("mac_base",""),
                                                        key=f"fam_mac_{st.session_state.asset_sel}_{ni}_{fi}")
                    with f7:
                        fam["count"] = st.number_input("count", min_value=1, value=int(fam.get("count",1)), step=1,
                                                       key=f"fam_cnt_{st.session_state.asset_sel}_{ni}_{fi}")
                    if st.button("Remove family", key=f"fam_rm_{st.session_state.asset_sel}_{ni}_{fi}"):
                        del_idx = fi
                    st.markdown("---")
                if del_idx is not None:
                    node["ifaces"].pop(del_idx)
                    st.rerun()

    with right:
        # Preflight summary & actions
        st.markdown("### Preflight / Summary")
        # simple totals
        total_nodes = sum(len(a["nodes"]) * int(a["replicas"]) for a in st.session_state.assets)
        total_ifaces = 0
        ref_nets = set()
        for a in st.session_state.assets:
            per_asset_if = sum(sum(int(f["count"]) for f in n["ifaces"]) for n in a["nodes"])
            total_ifaces += per_asset_if * int(a["replicas"])
            for n in a["nodes"]:
                for f in n["ifaces"]:
                    if f.get("network_id") != "": ref_nets.add(f["network_id"])
        st.write(f"• Assets: {len(st.session_state.assets)}")
        st.write(f"• Total nodes to generate: {total_nodes}")
        st.write(f"• Total interfaces to generate: {total_ifaces}")
        st.write(f"• Networks referenced: {sorted(ref_nets) if ref_nets else '—'}")

        # Quick warnings
        if st.session_state.nets_df.empty:
            st.warning("No networks created yet. You can still bind by manual ID, but dropdowns will be empty.")
        # simple ID collision check (heuristic)
        planned_ids = []
        for a in st.session_state.assets:
            nid = int(a["base_node_id"])
            per_asset_nodes = len(a["nodes"])
            for _r in range(int(a["replicas"])):
                planned_ids.extend(list(range(nid, nid+per_asset_nodes)))
                nid += per_asset_nodes
        existing_ids = set(st.session_state.nodes_df["id"].astype(int).tolist()) if not st.session_state.nodes_df.empty else set()
        clash = existing_ids.intersection(set(planned_ids))
        if clash:
            st.error(f"Node ID collision possible with existing nodes: {sorted(list(clash))[:10]}...")

        # buttons
        if st.button("✅ Apply selected asset", key="apply_one"):
            idx = st.session_state.asset_sel
            _apply_assets([st.session_state.assets[idx]])
        if st.button("✅ Apply ALL assets", key="apply_all"):
            _apply_assets(st.session_state.assets)

# ===== Preview tab =====
with tabs[2]:
    st.subheader("Preview & Download")
    c1,c2,c3 = st.columns(3)
    with c1:
        st.markdown("**nodes.csv**")
        st.dataframe(st.session_state.nodes_df, hide_index=True, use_container_width=True)
        st.download_button("⬇️ Download nodes.csv", data=to_csv_download(st.session_state.nodes_df),
                           file_name="nodes.csv", mime="text/csv", key="dl_nodes")
    with c2:
        st.markdown("**interfaces.csv**")
        st.dataframe(st.session_state.ifaces_df, hide_index=True, use_container_width=True)
        st.download_button("⬇️ Download interfaces.csv", data=to_csv_download(st.session_state.ifaces_df),
                           file_name="interfaces.csv", mime="text/csv", key="dl_ifaces")
    with c3:
        st.markdown("**networks.csv**")
        st.dataframe(st.session_state.nets_df, hide_index=True, use_container_width=True)
        st.download_button("⬇️ Download networks.csv", data=to_csv_download(st.session_state.nets_df),
                           file_name="networks.csv", mime="text/csv", key="dl_nets")

st.info("Tip: Give each asset a distinct base node ID range to avoid collisions. MACs are globally unique; IPs follow family/node/asset bases depending on what you set.")

# ---------- generator function (kept at bottom for clarity) ----------
def _apply_assets(assets):
    nodes_rows, if_rows = [], []

    # Global MAC allocator
    global_mac_base = normalize_mac(assets[0]["defaults"]["mac_base"] if assets else "52:54:00:00:00:01")
    mac_counter = 0

    # Precompute network list for warnings (optional)
    valid_nets = set(st.session_state.nets_df["id"].astype(int).tolist()) if not st.session_state.nets_df.empty else set()

    for aset in assets:
        defaults = aset["defaults"]
        def_node = defaults["node"]
        def_ip_base = defaults["ip_base"]
        def_mac_base = defaults["mac_base"]

        replicas = int(aset["replicas"])
        next_node_id = int(aset["base_node_id"])

        # If resetting IP per asset, we’ll start IP sequences fresh for each replica
        for r in range(replicas):
            # count interfaces in this replica to build a big IP sequence when using default base
            # (families/node may override with their own bases)
            # We will build sequences per family base lazily below to avoid waste.

            for n_idx, node in enumerate(aset["nodes"]):
                # Resolve node attributes (overrides -> defaults)
                ov = node.get("overrides", {})
                n_type = ov.get("type") or def_node["type"]
                n_tmpl = ov.get("templateName") or def_node["templateName"]
                n_os   = ov.get("osType") or def_node["osType"]
                n_name_base = ov.get("nameBase") or def_node["nameBase"]
                n_tags = ov.get("tags") or def_node["tags"]
                node_ip_base  = ov.get("ip_base") or def_ip_base
                node_mac_base = normalize_mac(ov.get("mac_base") or def_mac_base)

                node_id = next_node_id
                # node name uses label; optional asset index suffix
                label = node.get("label", f"{n_idx+1}")
                node_name = f"{n_name_base}{label}"
                if aset.get("append_asset_index_to_name"):
                    node_name = f"{node_name}-a{r+1}"

                nodes_rows.append([node_id, node_name, n_type, n_tmpl, n_os, n_tags, aset["label"]])

                # per-node, per-base counters for iface names
                per_base_counter = {}

                # For IPs: prepare per-family sequences for this node
                fam_ip_seqs = []
                for fam in node["ifaces"]:
                    fam_cnt = int(fam.get("count",1))
                    fam_ipb = fam.get("ip_base") or node_ip_base or ""
                    fam_ip_seqs.append(ip_sequence(fam_ipb, fam_cnt) if fam_ipb else [""]*fam_cnt)

                # Emit interfaces
                for fam, fam_ips in zip(node["ifaces"], fam_ip_seqs):
                    net_id = fam.get("network_id","")
                    # (Optional) warn if not in created networks and not manual empty
                    if net_id != "" and isinstance(net_id,int) and valid_nets and net_id not in valid_nets:
                        st.warning(f"Network {net_id} not found in Networks tab; using manual ID.", icon="⚠️")

                    base = fam.get("iface_base","eth")
                    cnt  = int(fam.get("count",1))
                    # iface MAC base: family -> node -> asset default
                    fam_mac_base = normalize_mac(fam.get("mac_base") or node_mac_base or def_mac_base)

                    if base not in per_base_counter:
                        per_base_counter[base] = 0
                    for i in range(cnt):
                        if_name = f"{base}{per_base_counter[base]}"
                        per_base_counter[base] += 1
                        ip_val = fam_ips[i] if i < len(fam_ips) else ""
                        # global unique mac allocation (monotonic across all)
                        mac_val = inc_mac(global_mac_base if fam_mac_base=="" else fam_mac_base, mac_counter)
                        mac_counter += 1

                        if_rows.append([node_id, node_name if defaults["include_node_name"] else "",
                                        if_name, net_id, ip_val, mac_val])

                next_node_id += 1
        # end replicas

    st.session_state.nodes_df = add_rows(st.session_state.nodes_df, nodes_rows, NODE_HEADERS)
    st.session_state.ifaces_df = add_rows(st.session_state.ifaces_df, if_rows, IFACE_HEADERS)
    st.success(f"Generated: {len(nodes_rows)} node(s), {len(if_rows)} interface(s).")

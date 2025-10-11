#!/usr/bin/env python3
# streamlit run topology_csv_builder.py

import streamlit as st
import pandas as pd
import io, re, ipaddress
from copy import deepcopy

st.set_page_config(page_title="Topology CSV Builder — Networks with IP Allocation", layout="wide")

# ===== CSV headers =====
NODE_HEADERS  = ["id","name","type","templateName","osType","tags","description"]
IFACE_HEADERS = ["node_id","node_name","name","networkId","ipv4Addr","macAddr"]
# NOTE: we extended Networks with CIDR + reserve fields
NET_HEADERS   = [
    "id","name","type","maximumBandwidth",
    "defaults.bandwidth","defaults.latency","defaults.jitter",
    "defaults.loss","defaults.corruption","defaults.mtu",
    "cidr","reserve.first","reserve.last"
]

# ===== helpers =====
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

def to_csv_download(df: pd.DataFrame) -> bytes:
    buf = io.StringIO()
    df.to_csv(buf, index=False)
    return buf.getvalue().encode()

def add_rows(df: pd.DataFrame, rows: list, headers: list) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(rows, columns=headers)
    return pd.concat([df, pd.DataFrame(rows, columns=headers)], ignore_index=True)

def safe_replica_offset(node_ids_in_asset):
    """Safe Node-ID stride for replicas (avoid collisions)."""
    if not node_ids_in_asset:
        return 1000
    mx = max(node_ids_in_asset)
    digits = max(3, len(str(abs(mx))))
    return 10 ** digits

def sanitize_label(s: str) -> str:
    s = (s or "").strip()
    s = re.sub(r"\s+", "_", s)
    s = re.sub(r"[^A-Za-z0-9_\-\.]", "", s)
    return s or "asset"

def suffix_from_template(tmpl: str, asset_label: str, replica: int, asset_index: int) -> str:
    safe = sanitize_label(asset_label)
    return tmpl.replace("{asset_label}", safe).replace("{replica}", str(replica)).replace("{asset_index}", str(asset_index))

def network_available_hosts(cidr: str, reserve_first: int = 0, reserve_last: int = 0):
    """Return a list of host IP strings (no /prefix), respecting reserves."""
    if not cidr: return []
    try:
        net = ipaddress.ip_network(cidr, strict=False)
        hosts = list(net.hosts()) if net.prefixlen <= 30 else [ipaddress.ip_address(ip) for ip in net]
        # Apply reserves
        first_cut = max(0, int(reserve_first or 0))
        last_cut  = max(0, int(reserve_last or 0))
        if last_cut == 0:
            usable = hosts[first_cut:]
        else:
            usable = hosts[first_cut:len(hosts)-last_cut]
        return [str(h) for h in usable]
    except Exception:
        return []

# ===== generator (defined BEFORE UI so buttons can call it) =====
def _apply_assets(assets, mode: str = "Replace", only_index: int | None = None):
    """
    mode:
      - 'Replace'      -> remove all previously generated rows (start fresh allocation)
      - 'Append'       -> always append (continues IP/MAC allocation from last pointers if present)
    only_index: if not None, apply only that asset; else apply all assets.
    """
    # Initialize / reset allocation pointers depending on mode
    if "ip_pools" not in st.session_state:
        st.session_state.ip_pools = {}  # net_id -> {hosts: [...], next: 0}
    if "mac_counter" not in st.session_state:
        st.session_state.mac_counter = 0

    if mode == "Replace":
        # start fresh
        st.session_state.nodes_df  = pd.DataFrame(columns=NODE_HEADERS)
        st.session_state.ifaces_df = pd.DataFrame(columns=IFACE_HEADERS)
        st.session_state.ip_pools  = {}
        st.session_state.mac_counter = 0

    # Build IP pools from networks_df if not built yet (or re-build in Replace)
    nets_df = st.session_state.nets_df
    if not nets_df.empty:
        for _, row in nets_df.iterrows():
            try:
                nid = int(row["id"])
            except Exception:
                continue
            cidr = str(row.get("cidr","") or "")
            r1 = int(row.get("reserve.first", 0) or 0)
            r2 = int(row.get("reserve.last", 0) or 0)
            hosts = network_available_hosts(cidr, r1, r2) if cidr else []
            if nid not in st.session_state.ip_pools or mode == "Replace":
                st.session_state.ip_pools[nid] = {"hosts": hosts, "next": 0}
            else:
                # Append mode keeps existing pointer; but refresh hosts if definition changed
                st.session_state.ip_pools[nid]["hosts"] = hosts

    # Simple capacity pre-check: compute required IPs per network across what we're about to generate
    required_per_net = {}
    asset_iter = enumerate(assets) if only_index is None else [(only_index, assets[only_index])]
    for _, aset in asset_iter:
        reps = int(aset.get("replicas", 1))
        for node in aset["nodes"]:
            for fam in node["ifaces"]:
                nid = fam.get("network_id","")
                cnt = int(fam.get("count",1))
                if nid != "" and isinstance(nid, int):
                    required_per_net[nid] = required_per_net.get(nid, 0) + cnt * reps

    # Check each required network capacity vs remaining hosts
    capacity_errors = []
    for nid, need in required_per_net.items():
        pool = st.session_state.ip_pools.get(nid, {"hosts": [], "next": 0})
        remaining = max(0, len(pool["hosts"]) - pool["next"])
        if remaining < need:
            capacity_errors.append((nid, need, remaining))
    if capacity_errors:
        msgs = [f"network {nid}: need {need}, available {avail}" for nid, need, avail in capacity_errors]
        st.error("IP capacity insufficient:\n- " + "\n- ".join(msgs))
        return

    node_rows, iface_rows = [], []
    existing_desc = st.session_state.nodes_df["description"] if not st.session_state.nodes_df.empty else pd.Series(dtype=str)

    # Apply
    for a_idx, aset in (enumerate(assets) if only_index is None else [(only_index, assets[only_index])]):
        asset_label = aset.get("label","Asset")
        safe_label = sanitize_label(asset_label)
        replicas = int(aset.get("replicas", 1))
        ids_first = [int(n["id_first_replica"]) for n in aset["nodes"]]
        stride = safe_replica_offset(ids_first)

        # name suffix
        append_suffix = bool(aset.get("append_asset_index_to_name", True))
        suffix_tmpl  = aset.get("suffix_template", "-{asset_label}{replica}")

        for r in range(1, replicas+1):
            for n_idx, node in enumerate(aset["nodes"]):
                node_id = int(node["id_first_replica"]) + ((r-1) * stride)
                node_name = f"{node.get('nameBase','node')}{node.get('label', n_idx+1)}"
                if append_suffix:
                    node_name = f"{node_name}{suffix_from_template(suffix_tmpl, asset_label, r, a_idx+1)}"

                n_type = node.get("type","compute_node")
                n_tmpl = node.get("templateName","Linux-ubuntu-22.04lts-v24.01.template")
                n_os   = node.get("osType","linux")
                n_tags = node.get("tags","designed")
                include_node_name = bool(node.get("include_node_name", True))

                description = f"asset={safe_label};replica={r}"
                node_rows.append([node_id, node_name, n_type, n_tmpl, n_os, n_tags, description])

                # per-node, per-base iface counters for names
                base_ctr = {}

                for fam in node["ifaces"]:
                    net_id = fam.get("network_id","")
                    base   = fam.get("iface_base","eth")
                    cnt    = int(fam.get("count",1))

                    if base not in base_ctr:
                        base_ctr[base] = 0

                    for _ in range(cnt):
                        if_name = f"{base}{base_ctr[base]}"; base_ctr[base] += 1

                        # ---- IP allocation from network pool ----
                        ip_val = ""
                        if net_id != "" and isinstance(net_id, int):
                            pool = st.session_state.ip_pools.get(net_id)
                            if pool is None or not pool["hosts"]:
                                st.error(f"[{asset_label}] network {net_id} has no CIDR/hosts configured.")
                                return
                            if pool["next"] >= len(pool["hosts"]):
                                st.error(f"[{asset_label}] network {net_id} out of IPs while allocating.")
                                return
                            host_ip = pool["hosts"][pool["next"]]
                            # find prefix len from nets_df
                            try:
                                cidr = str(nets_df.loc[nets_df["id"].astype(int)==int(net_id), "cidr"].values[0])
                                prefix = ipaddress.ip_network(cidr, strict=False).prefixlen
                            except Exception:
                                prefix = 24
                            ip_val = f"{host_ip}/{prefix}"
                            pool["next"] += 1

                        # ---- MAC allocation (global monotonic) ----
                        mac_base = "52:54:00:00:00:01"
                        mac_val = inc_mac(mac_base, st.session_state.mac_counter)
                        st.session_state.mac_counter += 1

                        iface_rows.append([node_id, node_name if include_node_name else "", if_name, net_id, ip_val, mac_val])

    # Append to previews
    st.session_state.nodes_df  = add_rows(st.session_state.nodes_df,  node_rows, NODE_HEADERS)
    st.session_state.ifaces_df = add_rows(st.session_state.ifaces_df, iface_rows, IFACE_HEADERS)
    st.success(f"Generated: {len(node_rows)} node(s), {len(iface_rows)} interface(s).")

# ===== session init =====
if "nodes_df" not in st.session_state:
    st.session_state.nodes_df = pd.DataFrame(columns=NODE_HEADERS)
if "ifaces_df" not in st.session_state:
    st.session_state.ifaces_df = pd.DataFrame(columns=IFACE_HEADERS)
if "nets_df" not in st.session_state:
    st.session_state.nets_df = pd.DataFrame(columns=NET_HEADERS)

DEFAULT_NODE = {
    "label": "1",                    # nameBase + label => node name
    "id_first_replica": 1000,        # node ID for replica #1
    "include_node_name": True,       # include in interfaces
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
    "replicas": 1,                       # how many copies
    "append_asset_index_to_name": True,  # add suffix to node name
    "suffix_template": "-{asset_label}{replica}",
    "nodes": [deepcopy(DEFAULT_NODE)]
}

if "assets" not in st.session_state:
    st.session_state.assets = [deepcopy(DEFAULT_ASSET)]
if "asset_sel" not in st.session_state:
    st.session_state.asset_sel = 0

# ===== UI =====
st.title("Topology CSV Builder — Networks with IP Allocation")
st.caption("Define networks with CIDR ranges, then design assets/nodes. IPs auto-allocate per network; MACs are globally unique.")

tabs = st.tabs(["Networks", "Design (Assets)", "Preview & Download"])

# ---- Networks tab ----
with tabs[0]:
    st.subheader("Add Networks (with CIDR & reserves)")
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

    st.markdown("**CIDR & reserves**")
    c4, c5, c6 = st.columns(3)
    with c4:
        cidr = st.text_input("CIDR (e.g., 10.20.0.0/24)", value="10.20.0.0/24", key="nw_cidr")
    with c5:
        reserve_first = st.number_input("Reserve FIRST hosts", min_value=0, value=1, step=1, key="nw_res_first",
                                        help="Commonly reserve .1 for gateway, etc.")
    with c6:
        reserve_last  = st.number_input("Reserve LAST hosts", min_value=0, value=0, step=1, key="nw_res_last")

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
                cidr, int(reserve_first), int(reserve_last)
            ])
        st.session_state.nets_df = add_rows(st.session_state.nets_df, rows, NET_HEADERS)
        st.success(f"Added {net_count} network(s).")

    if not st.session_state.nets_df.empty:
        st.markdown("**Current networks**")
        st.dataframe(st.session_state.nets_df, hide_index=True, use_container_width=True)
        # Show quick capacity
        cap_info = []
        for _, r in st.session_state.nets_df.iterrows():
            try:
                hosts = network_available_hosts(str(r.get("cidr","") or ""),
                                                int(r.get("reserve.first",0) or 0),
                                                int(r.get("reserve.last",0) or 0))
                cap_info.append({"id": int(r["id"]), "cidr": r.get("cidr",""), "usable_hosts": len(hosts)})
            except Exception:
                cap_info.append({"id": r.get("id",""), "cidr": r.get("cidr",""), "usable_hosts": 0})
        st.table(pd.DataFrame(cap_info))

# ---- Design tab ----
with tabs[1]:
    st.subheader("Design Assets")

    left, main, right = st.columns([1.2, 3.2, 1.6])

    # Asset list & actions
    with left:
        st.markdown("**Assets**")
        display_labels = [f'{a.get("label","Asset") } (x{int(a.get("replicas",1))})' for a in st.session_state.assets]
        st.session_state.asset_sel = st.selectbox("Select asset",
                                                  options=list(range(len(st.session_state.assets))),
                                                  format_func=lambda i: display_labels[i],
                                                  key="asset_select")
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
        if st.button("🧹 Clear all", key="asset_clear"):
            st.session_state.assets = [deepcopy(DEFAULT_ASSET)]
            st.session_state.asset_sel = 0
            st.rerun()

    asset = st.session_state.assets[st.session_state.asset_sel]

    with main:
        st.markdown(f"### Editing: **{asset['label']}**")
        a1, a2, a3 = st.columns([1.5,1,1])
        with a1:
            asset["label"] = st.text_input("Asset label", value=asset["label"], key=f"aset_lbl_{st.session_state.asset_sel}")
        with a2:
            asset["replicas"] = st.number_input("How many of this asset?", min_value=1, value=int(asset["replicas"]),
                                                step=1, key=f"aset_reps_{st.session_state.asset_sel}")
        with a3:
            asset["append_asset_index_to_name"] = st.checkbox("Append name suffix", value=bool(asset.get("append_asset_index_to_name", True)),
                                                              key=f"aset_name_suf_{st.session_state.asset_sel}")
        st.text_input("Suffix template (use {asset_label}, {replica}, {asset_index})",
                      value=asset.get("suffix_template","-{asset_label}{replica}"),
                      key=f"aset_suf_tpl_{st.session_state.asset_sel}")
        asset["suffix_template"] = st.session_state[f"aset_suf_tpl_{st.session_state.asset_sel}"]

        st.divider()
        st.markdown("### Nodes in this asset")
        networks_available = st.session_state.nets_df["id"].astype(str).tolist()

        nbtn1, nbtn2, _ = st.columns([1,1,6])
        if nbtn1.button("➕ Add node", key=f"node_add_{st.session_state.asset_sel}"):
            if asset["nodes"]:
                last_node = asset["nodes"][-1]
                new_node = deepcopy(DEFAULT_NODE)
                try:
                    last_id = int(last_node.get("id_first_replica", 1000))
                except Exception:
                    last_id = 1000
                new_node["id_first_replica"] = last_id + 1
            else:
                new_node = deepcopy(DEFAULT_NODE)
            asset["nodes"].append(new_node); st.rerun()

        if nbtn2.button("🧹 Clear nodes", key=f"node_clr_{st.session_state.asset_sel}"):
            asset["nodes"] = []; st.rerun()

        for ni, node in enumerate(asset["nodes"]):
            with st.expander(f"Node {ni+1}: {node.get('label','')}", expanded=True):
                r0, r1, r2, r3 = st.columns([1.2,1,1,1])
                with r0:
                    node["label"] = st.text_input("Name suffix / label", value=node.get("label",""),
                                                  key=f"node_lbl_{st.session_state.asset_sel}_{ni}")
                with r1:
                    node["id_first_replica"] = st.number_input("Node ID (first replica)", min_value=0,
                                                               value=int(node.get("id_first_replica",1000)),
                                                               step=1, key=f"node_id_{st.session_state.asset_sel}_{ni}")
                with r2:
                    node["include_node_name"] = st.checkbox("Include node_name", value=bool(node.get("include_node_name",True)),
                                                            key=f"node_incname_{st.session_state.asset_sel}_{ni}")
                with r3:
                    if st.button("Remove node", key=f"node_rm_{st.session_state.asset_sel}_{ni}"):
                        asset["nodes"].pop(ni); st.rerun()

                o1, o2, o3 = st.columns(3)
                with o1:
                    node["type"] = st.text_input("node.type", value=node.get("type","compute_node"),
                                                 key=f"node_type_{st.session_state.asset_sel}_{ni}")
                    node["nameBase"] = st.text_input("node.nameBase", value=node.get("nameBase","node"),
                                                     key=f"node_namebase_{st.session_state.asset_sel}_{ni}")
                    node["tags"] = st.text_input("node.tags (; separated)", value=node.get("tags","designed"),
                                                 key=f"node_tags_{st.session_state.asset_sel}_{ni}")
                with o2:
                    node["templateName"] = st.selectbox("templateName", [
                        "Linux-ubuntu-20.04lts-v24.01.template",
                        "Linux-ubuntu-22.04lts-v24.01.template",
                        "SODENS-VYOS-1.5-v23.11.28.11.13.template"
                    ], index=1 if node.get("templateName","").startswith("Linux-ubuntu-22") else 0,
                    key=f"node_tmpl_{st.session_state.asset_sel}_{ni}")
                    node["osType"] = st.selectbox("osType", ["linux","windows","bsd","other"],
                                                  index=0 if node.get("osType","linux")=="linux" else 0,
                                                  key=f"node_os_{st.session_state.asset_sel}_{ni}")
                with o3:
                    st.write("IPs are auto-assigned from the bound network’s CIDR.")
                    st.write("MACs are global-unique.")

                st.markdown("**Interface families**")
                if st.button("➕ Add family", key=f"fam_add_{st.session_state.asset_sel}_{ni}"):
                    node["ifaces"].append({"family":"data","network_id":"","iface_base":"eth","count":1})
                    st.rerun()

                del_idx = None
                for fi, fam in enumerate(node["ifaces"]):
                    st.write(f"Family {fi+1}")
                    f1,f2,f3,f4 = st.columns([1,3,2,1])
                    with f1:
                        fam["family"] = st.text_input("Name", value=fam.get("family",""),
                                                      key=f"fam_name_{st.session_state.asset_sel}_{ni}_{fi}")
                    with f2:
                        choice = st.selectbox("Bind network (existing)", options=[""]+networks_available,
                                              index=0, key=f"fam_selnet_{st.session_state.asset_sel}_{ni}_{fi}")
                        # manual override (optional): you can type an ID if you know it
                        manual = st.text_input("OR manual network ID (integer)", value=str(fam.get("network_id","")),
                                               key=f"fam_manualnet_{st.session_state.asset_sel}_{ni}_{fi}")
                        fam["network_id"] = int(manual) if manual.strip().isdigit() else (int(choice) if choice else "")
                    with f3:
                        fam["iface_base"] = st.text_input("iface base", value=fam.get("iface_base","eth"),
                                                          key=f"fam_base_{st.session_state.asset_sel}_{ni}_{fi}")
                    with f4:
                        fam["count"] = st.number_input("count", min_value=1, value=int(fam.get("count",1)), step=1,
                                                       key=f"fam_cnt_{st.session_state.asset_sel}_{ni}_{fi}")
                    if st.button("Remove family", key=f"fam_rm_{st.session_state.asset_sel}_{ni}_{fi}"):
                        del_idx = fi
                    st.markdown("---")
                if del_idx is not None:
                    node["ifaces"].pop(del_idx); st.rerun()

    # Summary / Apply
    with right:
        st.markdown("### Summary / Apply")

        total_nodes = sum(len(a["nodes"]) * int(a["replicas"]) for a in st.session_state.assets)
        total_ifaces = 0; ref_nets = set()
        for a in st.session_state.assets:
            per_asset_if = sum(sum(int(f["count"]) for f in n["ifaces"]) for n in a["nodes"])
            total_ifaces += per_asset_if * int(a["replicas"])
            for n in a["nodes"]:
                for f in n["ifaces"]:
                    if f.get("network_id") != "": ref_nets.add(f["network_id"])
        st.write(f"Assets: **{len(st.session_state.assets)}**")
        st.write(f"Total nodes: **{total_nodes}**")
        st.write(f"Total interfaces: **{total_ifaces}**")
        st.write(f"Networks referenced: **{sorted(ref_nets) if ref_nets else '—'}**")

        # Show quick remaining capacity per referenced network (based on current pools if any)
        if "ip_pools" in st.session_state and st.session_state.ip_pools:
            caps = []
            for nid in sorted(ref_nets):
                pool = st.session_state.ip_pools.get(nid, {"hosts": [], "next": 0})
                caps.append({"networkId": nid, "remaining": max(0, len(pool["hosts"])-pool["next"]), "total": len(pool["hosts"])})
            if caps:
                st.table(pd.DataFrame(caps))

        mode = st.selectbox("Apply mode", ["Replace", "Append"], index=0, help="""
- Replace: clears previews and resets IP/MAC allocation; generates fresh.
- Append: appends rows; continues allocation from where it left off.
""")
        cA, cB = st.columns(2)
        if cA.button("✅ Apply selected asset"):
            _apply_assets(st.session_state.assets, mode=mode, only_index=st.session_state.asset_sel)
        if cB.button("✅ Apply ALL assets"):
            _apply_assets(st.session_state.assets, mode=mode, only_index=None)

# ---- Preview tab ----
with tabs[2]:
    st.subheader("Preview & Download")
    c1,c2,c3 = st.columns(3)
    with c1:
        st.markdown("**nodes.csv**")
        st.dataframe(st.session_state.nodes_df, hide_index=True, use_container_width=True)
        c1a, c1b = st.columns(2)
        with c1a:
            st.download_button("⬇️ Download nodes.csv", data=to_csv_download(st.session_state.nodes_df),
                               file_name="nodes.csv", mime="text/csv", key="dl_nodes")
        with c1b:
            if st.button("🧹 Clear nodes preview", key="clr_nodes"):
                st.session_state.nodes_df = pd.DataFrame(columns=NODE_HEADERS); st.rerun()
    with c2:
        st.markdown("**interfaces.csv**")
        st.dataframe(st.session_state.ifaces_df, hide_index=True, use_container_width=True)
        c2a, c2b = st.columns(2)
        with c2a:
            st.download_button("⬇️ Download interfaces.csv", data=to_csv_download(st.session_state.ifaces_df),
                               file_name="interfaces.csv", mime="text/csv", key="dl_ifaces")
        with c2b:
            if st.button("🧹 Clear interfaces preview", key="clr_ifaces"):
                st.session_state.ifaces_df = pd.DataFrame(columns=IFACE_HEADERS); st.rerun()
    with c3:
        st.markdown("**networks.csv**")
        st.dataframe(st.session_state.nets_df, hide_index=True, use_container_width=True)
        st.download_button("⬇️ Download networks.csv", data=to_csv_download(st.session_state.nets_df),
                           file_name="networks.csv", mime="text/csv", key="dl_nets")

st.info("Tip: Give each network a CIDR and reserves. IPs auto-allocate per network; MACs are globally unique. Use Apply mode = Replace to regenerate deterministically.")

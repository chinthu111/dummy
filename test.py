import streamlit as st
import pandas as pd
from copy import deepcopy

from app.models.schema import DEFAULT_ASSET, DEFAULT_NODE, NODE_HEADERS, IFACE_HEADERS
from app.state.alloc import reset_allocation, build_ip_pools, alloc_ip_for
from app.state.ids import get_id_allocator
from app.utils.ip import sanitize_label
from app.utils.mac import inc_mac

def _add_rows(df: pd.DataFrame, rows: list, headers: list) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(rows, columns=headers)
    return pd.concat([df, pd.DataFrame(rows, columns=headers)], ignore_index=True)

def render_design_tab():
    st.subheader("Design (Assets → Nodes → Interfaces)")

    left, main, right = st.columns([1.2, 3.2, 1.2])

    # Asset sidebar
    with left:
        st.session_state.asset_sel = st.selectbox(
            "Select asset",
            options=list(range(len(st.session_state.assets))),
            format_func=lambda i: st.session_state.assets[i].get("label","Asset"),
            key="asset_select"
        )
        if st.button("➕ Add asset"):
            st.session_state.assets.append(deepcopy(DEFAULT_ASSET))
            st.session_state.asset_sel = len(st.session_state.assets)-1
            st.rerun()
        if st.button("🗐 Duplicate asset"):
            st.session_state.assets.append(deepcopy(st.session_state.assets[st.session_state.asset_sel]))
            st.session_state.asset_sel = len(st.session_state.assets)-1
            st.rerun()
        if st.button("🗑️ Remove asset"):
            if len(st.session_state.assets) > 1:
                st.session_state.assets.pop(st.session_state.asset_sel)
                st.session_state.asset_sel = max(0, st.session_state.asset_sel-1)
                st.rerun()

    asset = st.session_state.assets[st.session_state.asset_sel]

    # Asset editor
    with main:
        st.markdown(f"### Editing: **{asset['label']}**")
        a1, a2 = st.columns([2,1])
        with a1:
            asset["label"] = st.text_input("Asset label", value=asset["label"], key=f"aset_lbl_{st.session_state.asset_sel}")
        with a2:
            asset["replicas"] = st.number_input("How many replicas?", min_value=1, value=int(asset.get("replicas",1)), step=1)

        st.divider()
        st.markdown("### Nodes")

        # Build network selector map
        nets = st.session_state.nets_df.copy()
        id_list = []
        id_to_label = {}
        if not nets.empty:
            for _, r in nets.iterrows():
                try:
                    nid = int(r["id"])
                except Exception:
                    continue
                dot = "🟢" if bool(r.get("is_mgmt", False)) else "⚪"
                label = f"{dot} {nid} — {r.get('name','net')} — {r.get('cidr','')}"
                id_list.append(nid); id_to_label[nid] = label
        id_list.sort()

        btn_add, btn_clear, _ = st.columns([1,1,6])
        if btn_add.button("➕ Add node", key=f"node_add_{st.session_state.asset_sel}"):
            asset["nodes"].append(deepcopy(DEFAULT_NODE))
            st.rerun()
        if btn_clear.button("🧹 Clear nodes", key=f"node_clr_{st.session_state.asset_sel}"):
            asset["nodes"] = []; st.rerun()

        for ni, node in enumerate(asset["nodes"]):
            with st.expander(f"Node {ni+1}: {node.get('label','')}", expanded=True):
                r0, r1, r2 = st.columns([1.2,1.2,1])
                with r0:
                    node["label"] = st.text_input("Name suffix / label", value=node.get("label",""), key=f"node_lbl_{st.session_state.asset_sel}_{ni}")
                    node["nameBase"] = st.text_input("nameBase", value=node.get("nameBase","node"), key=f"node_base_{st.session_state.asset_sel}_{ni}")
                with r1:
                    node["type"] = st.text_input("node.type", value=node.get("type","compute_node"), key=f"node_type_{st.session_state.asset_sel}_{ni}")
                    node["templateName"] = st.selectbox("templateName", [
                        "Linux-ubuntu-20.04lts-v24.01.template",
                        "Linux-ubuntu-22.04lts-v24.01.template",
                        "SODENS-VYOS-1.5-v23.11.28.11.13.template"
                    ], index=1 if node.get("templateName","").startswith("Linux-ubuntu-22") else 0,
                    key=f"node_tmpl_{st.session_state.asset_sel}_{ni}")
                with r2:
                    node["osType"] = st.selectbox("osType", ["linux","windows","bsd","other"],
                                                  index=0 if node.get("osType","linux")=="linux" else 0,
                                                  key=f"node_os_{st.session_state.asset_sel}_{ni}")
                    if st.button("Remove node", key=f"node_rm_{st.session_state.asset_sel}_{ni}"):
                        asset["nodes"].pop(ni); st.rerun()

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
                        current_id = fam.get("network_id", "")
                        current_id = int(current_id) if str(current_id).isdigit() else None
                        try:
                            idx = 0 if (current_id is None or current_id not in id_list) else (1 + id_list.index(current_id))
                        except Exception:
                            idx = 0
                        sel_id = st.selectbox(
                            "Bind network (existing)",
                            options=[None] + id_list,
                            index=idx,
                            format_func=lambda v: ("—" if v is None else id_to_label.get(v, str(v))),
                            key=f"fam_selnet_{st.session_state.asset_sel}_{ni}_{fi}"
                        )
                        manual = st.text_input(
                            "OR manual network ID (int)",
                            value=(str(fam.get("network_id","")) if current_id is None else ""),
                            key=f"fam_manualnet_{st.session_state.asset_sel}_{ni}_{fi}"
                        )
                        if manual.strip().isdigit():
                            fam["network_id"] = int(manual)
                        else:
                            fam["network_id"] = sel_id if sel_id is not None else ""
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

    # Apply
    with right:
        st.markdown("### Summary / Apply")
        total_nodes = sum(len(a["nodes"]) * int(a.get("replicas",1)) for a in st.session_state.assets)
        per_asset_if = lambda a: sum(sum(int(f["count"]) for f in n["ifaces"]) for n in a["nodes"])
        total_ifaces = sum(per_asset_if(a) * int(a.get("replicas",1)) for a in st.session_state.assets)
        st.write(f"Assets: **{len(st.session_state.assets)}**  |  Nodes: **{total_nodes}**  |  Interfaces: **{total_ifaces}**")

        mode = st.selectbox("Apply mode", ["Replace", "Append"], index=0)
        if st.button("✅ Apply (all assets)"):
            _apply_all_assets(mode)

def _apply_all_assets(mode: str):
    # Reset CSVs if requested
    if mode == "Replace":
        st.session_state.nodes_df = pd.DataFrame(columns=NODE_HEADERS)
        st.session_state.ifaces_df = pd.DataFrame(columns=IFACE_HEADERS)
        reset_allocation(st.session_state)

    # Prepare allocators
    alloc = get_id_allocator()
    # Seed with already-generated node IDs for Append
    try:
        existing = set(st.session_state.nodes_df["id"].astype(int).tolist())
        alloc.reserve_nodes(existing)
    except Exception:
        pass

    # Build IP pools
    build_ip_pools(st.session_state.nets_df, st.session_state)

    # MGMT set
    MGMT_IDS = set()
    if not st.session_state.nets_df.empty:
        for _, r in st.session_state.nets_df.iterrows():
            try:
                if bool(r.get("is_mgmt", False)):
                    MGMT_IDS.add(int(r["id"]))
            except Exception:
                pass

    node_rows, iface_rows = [], []
    mac_base = "52:54:00:00:00:01"

    # Generate rows
    for a_idx, aset in enumerate(st.session_state.assets):
        label = aset.get("label","Asset")
        label_san = sanitize_label(label)
        replicas = int(aset.get("replicas",1))
        for r in range(1, replicas+1):
            for n_idx, node in enumerate(aset["nodes"]):
                node_id = alloc.alloc_node_id()  # AUTO node id
                node_name = f"{node.get('nameBase','node')}{node.get('label',n_idx+1)}-{label_san}{r}"
                n_type = node.get("type","compute_node")
                tmpl = node.get("templateName","Linux-ubuntu-22.04lts-v24.01.template")
                os_t = node.get("osType","linux")
                tags = node.get("tags","designed")
                desc = f"asset={label_san};replica={r}"
                node_rows.append([node_id, node_name, n_type, tmpl, os_t, tags, desc])

                # Families -> interfaces
                base_ctr = {}
                for fam in node["ifaces"]:
                    base = fam.get("iface_base","eth")
                    cnt  = int(fam.get("count",1))
                    fam_nid = fam.get("network_id","")
                    # For MGMT keep selected ID; for non-MGMT if blank, skip
                    net_effective = fam_nid if (fam_nid != "" and isinstance(fam_nid, int)) else None

                    if base not in base_ctr:
                        base_ctr[base] = 0
                    for _ in range(cnt):
                        if_name = f"{base}{base_ctr[base]}"; base_ctr[base] += 1
                        # IP
                        if isinstance(net_effective, int):
                            ip_val, err = alloc_ip_for(net_effective, st.session_state.ip_pools, {})
                            if err == "no_hosts":
                                st.error(f"[{label}] network {net_effective} has no hosts/CIDR.")
                                return
                            if err == "exhausted":
                                st.error(f"[{label}] network {net_effective} ran out of IPs.")
                                return
                        else:
                            ip_val = ""
                        # MAC
                        mac_val = inc_mac(mac_base, st.session_state.mac_counter)
                        st.session_state.mac_counter += 1
                        iface_rows.append([node_id, node_name, if_name, net_effective, ip_val, mac_val])

    st.session_state.nodes_df  = _add_rows(st.session_state.nodes_df, node_rows, NODE_HEADERS)
    st.session_state.ifaces_df = _add_rows(st.session_state.ifaces_df, iface_rows, IFACE_HEADERS)
    st.success(f"Generated: {len(node_rows)} node(s), {len(iface_rows)} interface(s).")

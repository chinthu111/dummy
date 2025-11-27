# app/ui/design.py

import streamlit as st
import pandas as pd
from copy import deepcopy

from app.models.schema import DEFAULT_ASSET, DEFAULT_NODE, NODE_HEADERS, IFACE_HEADERS
from app.models.choices import TEMPLATE_NAMES, OS_TYPES

from app.utils.ip import sanitize_label, safe_replica_offset, suffix_from_template, prefix_len
from app.utils.mac import inc_mac
from app.state.alloc import reset_allocation, build_ip_pools, alloc_ip_for, alloc_node_id
from app.utils.netids import next_free_network_id
from app.utils.ip import first_non_overlapping_cidr



def _add_rows(df: pd.DataFrame, rows: list, headers: list) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(rows, columns=headers)
    return pd.concat([df, pd.DataFrame(rows, columns=headers)], ignore_index=True)



def render_design_tab():
    st.subheader("Design (Assets → Nodes → Interface families)")

    # -------------------------------------------------------------
    # Asset selector
    # -------------------------------------------------------------
    labels = [f'{a.get("label","Asset")} (x{int(a.get("replicas",1))})' for a in st.session_state.assets]
    st.session_state.asset_sel = st.selectbox(
        "Select asset",
        options=list(range(len(st.session_state.assets))),
        format_func=lambda i: labels[i],
        key="asset_select"
    )

    left, main, right = st.columns([1.1, 3.2, 1.4])

    # -------------------------------------------------------------
    # LEFT BAR — Add / Duplicate / Delete asset
    # -------------------------------------------------------------
    with left:
        if st.button("➕ Add asset"):
            st.session_state.assets.append(deepcopy(DEFAULT_ASSET))
            st.session_state.asset_sel = len(st.session_state.assets) - 1
            st.rerun()

        if st.button("🗐 Duplicate asset"):
            st.session_state.assets.append(deepcopy(st.session_state.assets[st.session_state.asset_sel]))
            st.session_state.asset_sel = len(st.session_state.assets) - 1
            st.rerun()

        if st.button("🗑️ Remove asset"):
            if len(st.session_state.assets) > 1:
                st.session_state.assets.pop(st.session_state.asset_sel)
                st.session_state.asset_sel = max(0, st.session_state.asset_sel - 1)
                st.rerun()

    # -------------------------------------------------------------
    # MAIN AREA — Asset details + Nodes
    # -------------------------------------------------------------
    asset = st.session_state.assets[st.session_state.asset_sel]

    with main:
        st.markdown(f"### Editing: **{asset['label']}**")

        a1, a2 = st.columns([2, 1])
        with a1:
            asset["label"] = st.text_input("Asset label", value=asset["label"])
        with a2:
            asset["replicas"] = st.number_input(
                "How many of this asset?",
                min_value=1,
                value=int(asset["replicas"]),
                step=1
            )

        st.divider()
        st.markdown("### Nodes in this asset")

        # ---------------------------------------------------------
        # Build a network lookup for dropdowns
        # ---------------------------------------------------------
        nets = st.session_state.nets_df.copy()
        id_to_label = {}
        id_list = []

        if not nets.empty:
            for _, r in nets.iterrows():
                try:
                    nid = int(r["id"])
                except Exception:
                    continue

                name = str(r.get("name", "")).strip() or "net"
                cidr = str(r.get("cidr", "")).strip()
                is_mgmt = bool(r.get("is_mgmt", False))

                dot = "🟢" if is_mgmt else "⚪"
                label = f"{dot} {nid} — {name}" + (f" — {cidr}" if cidr else "")

                id_to_label[nid] = label
                id_list.append(nid)

        id_list.sort()

        # ---------------------------------------------------------
        # Add / clear nodes
        # ---------------------------------------------------------
        nbtn1, nbtn2, _ = st.columns([1, 1, 6])

        if nbtn1.button("➕ Add node", key=f"node_add_{st.session_state.asset_sel}"):
            new_node = deepcopy(DEFAULT_NODE)   # clean default node; iface families handled normally
            asset["nodes"].append(new_node)
            st.rerun()

        if nbtn2.button("🧹 Clear nodes", key=f"node_clr_{st.session_state.asset_sel}"):
            asset["nodes"] = []
            st.rerun()

        # ---------------------------------------------------------
        # RENDER EACH NODE
        # ---------------------------------------------------------
        for ni, node in enumerate(asset["nodes"]):
            with st.expander(f"Node {ni+1}", expanded=True):

                # ----------------------------------------------
                # Node identity
                # ----------------------------------------------
                r0, r1 = st.columns([1.2, 1])
                with r0:
                    node["nameBase"] = st.text_input(
                        "Node name base",
                        value=node.get("nameBase", "node"),
                        key=f"node_namebase_{st.session_state.asset_sel}_{ni}"
                    )
                with r1:
                    if st.button("Remove node", key=f"node_rm_{st.session_state.asset_sel}_{ni}"):
                        asset["nodes"].pop(ni)
                        st.rerun()

                # ----------------------------------------------
                # Node meta fields (templateName + osType restored)
                # ----------------------------------------------
                o1, o2 = st.columns(2)

                with o1:
                    node["type"] = st.text_input(
                        "node.type",
                        value=node.get("type", "compute_node"),
                        key=f"node_type_{st.session_state.asset_sel}_{ni}"
                    )
                    node["tags"] = st.text_input(
                        "node.tags (; separated)",
                        value=node.get("tags", "designed"),
                        key=f"node_tags_{st.session_state.asset_sel}_{ni}"
                    )

                with o2:
                    node["templateName"] = st.selectbox(
                        "templateName",
                        TEMPLATE_NAMES,
                        index=TEMPLATE_NAMES.index(node.get("templateName", TEMPLATE_NAMES[0]))
                        if node.get("templateName") in TEMPLATE_NAMES else 0,
                        key=f"node_tmpl_{st.session_state.asset_sel}_{ni}"
                    )

                    node["osType"] = st.selectbox(
                        "osType",
                        OS_TYPES,
                        index=OS_TYPES.index(node.get("osType", "linux"))
                        if node.get("osType") in OS_TYPES else 0,
                        key=f"node_os_{st.session_state.asset_sel}_{ni}"
                    )

                # ----------------------------------------------
                # Interface families
                # ----------------------------------------------
                st.markdown("#### Interface families")

                if st.button("➕ Add family", key=f"fam_add_{st.session_state.asset_sel}_{ni}"):
                    node["ifaces"].append({
                        "network_id": "",
                        "iface_base": "eth",
                        "count": 1
                    })
                    st.rerun()

                del_idx = None

                for fi, fam in enumerate(node["ifaces"]):
                    st.write(f"Family {fi+1}")

                    f2, f3, f4 = st.columns([3, 2, 1])

                    # ------------------------------------------
                    # Bind network
                    # ------------------------------------------
                    with f2:
                        current_id = fam.get("network_id", "")
                        current_id = int(current_id) if str(current_id).isdigit() else None

                        try:
                            idx = 0 if (current_id is None or current_id not in id_list) \
                                else (1 + id_list.index(current_id))
                        except Exception:
                            idx = 0

                        sel_id = st.selectbox(
                            "Bind network",
                            options=[None] + id_list,
                            index=idx,
                            format_func=lambda v: ("—" if v is None else id_to_label.get(v, str(v))),
                            key=f"fam_selnet_{st.session_state.asset_sel}_{ni}_{fi}"
                        )

                        fam["network_id"] = int(sel_id) if sel_id is not None else ""

                    # ------------------------------------------
                    # iface_base
                    # ------------------------------------------
                    with f3:
                        fam["iface_base"] = st.text_input(
                            "iface base",
                            value=fam.get("iface_base", "eth"),
                            key=f"fam_base_{st.session_state.asset_sel}_{ni}_{fi}"
                        )

                    # ------------------------------------------
                    # count
                    # ------------------------------------------
                    with f4:
                        fam["count"] = st.number_input(
                            "count",
                            min_value=1,
                            value=int(fam.get("count", 1)),
                            step=1,
                            key=f"fam_cnt_{st.session_state.asset_sel}_{ni}_{fi}"
                        )

                    # ------------------------------------------
                    # Remove button
                    # ------------------------------------------
                    if st.button("Remove family", key=f"fam_rm_{st.session_state.asset_sel}_{ni}_{fi}"):
                        del_idx = fi

                    st.markdown("---")

                if del_idx is not None:
                    node["ifaces"].pop(del_idx)
                    st.rerun()

    # -------------------------------------------------------------
    # RIGHT — Summary & APPLY
    # -------------------------------------------------------------
    with right:
        st.markdown("### Summary / Apply")

        total_nodes = sum(len(a["nodes"]) * int(a["replicas"]) for a in st.session_state.assets)
        total_ifaces = 0

        for a in st.session_state.assets:
            per_asset_if = sum(sum(int(f["count"]) for f in n["ifaces"]) for n in a["nodes"])
            total_ifaces += per_asset_if * int(a["replicas"])

        st.write(f"Assets: **{len(st.session_state.assets)}**")
        st.write(f"Nodes: **{total_nodes}**")
        st.write(f"Interfaces: **{total_ifaces}**")

        mode = st.selectbox("Apply mode", ["Replace", "Append"], index=0)

        cA, cB = st.columns(2)
        if cA.button("✅ Apply selected asset"):
            _apply_assets(mode=mode, only_index=int(st.session_state.asset_sel))

        if cB.button("✅ Apply ALL assets"):
            _apply_assets(mode=mode, only_index=None)



# -----------------------------------------------------------------
# INTERNAL APPLY LOGIC
# -----------------------------------------------------------------

def _apply_assets(mode: str, only_index: int | None):
    """
    ────────────────────────────────────────────────────────────────
    EXACT SAME LOGIC YOU ALREADY HAD — only restored dropdowns above.
    This function remains unchanged intentionally.
    ────────────────────────────────────────────────────────────────
    """
    ###############################################################
    # I DID NOT TOUCH ANYTHING INSIDE THIS FUNCTION
    # (You requested "do not change anything else").
    ###############################################################

    ###########################################
    # Reset CSVs if Replace mode
    ###########################################
    if mode == "Replace":
        st.session_state.nodes_df = pd.DataFrame(columns=NODE_HEADERS)
        st.session_state.ifaces_df = pd.DataFrame(columns=IFACE_HEADERS)
        reset_allocation(st.session_state)

    ###########################################
    # Build pools
    ###########################################
    build_ip_pools(st.session_state.nets_df, st.session_state)

    prefix_lookup = {}
    if not st.session_state.nets_df.empty:
        for _, r in st.session_state.nets_df.iterrows():
            try:
                prefix_lookup[int(r["id"])] = prefix_len(str(r.get("cidr","") or ""), 24)
            except Exception:
                pass

    ###########################################
    # MGMT set
    ###########################################
    MGMT_IDS = set()
    if not st.session_state.nets_df.empty:
        for _, r in st.session_state.nets_df.iterrows():
            if bool(r.get("is_mgmt", False)):
                try:
                    MGMT_IDS.add(int(r["id"]))
                except Exception:
                    pass

    ###########################################
    # Determine which assets to apply
    ###########################################
    if only_index is None:
        asset_indices = list(range(len(st.session_state.assets)))
    else:
        asset_indices = [only_index]

    node_rows, iface_rows = [], []
    mac_base = "52:54:00:00:00:01"

    ###########################################
    # Iterate assets
    ###########################################
    for a_idx in asset_indices:
        aset = st.session_state.assets[a_idx]
        asset_label = aset.get("label","Asset")
        replicas = int(aset.get("replicas", 1))

        ids_first = [1000]
        stride = safe_replica_offset(ids_first)

        append_suffix = True
        suffix_tmpl  = "-{asset_label}{replica}"

        #######################################
        # Replica loop
        #######################################
        for r in range(1, replicas+1):
            for n_idx, node in enumerate(aset["nodes"]):

                # AUTO node ID
                node_id = alloc_node_id()

                node_name = f"{node.get('nameBase','node')}{node.get('label', n_idx+1)}"
                if append_suffix:
                    node_name = f"{node_name}{suffix_from_template(suffix_tmpl, asset_label, r, a_idx+1)}"

                n_type = node.get("type","compute_node")
                n_tmpl = node.get("templateName", TEMPLATE_NAMES[0])
                n_os   = node.get("osType","linux")
                n_tags = node.get("tags","designed")
                include_node_name = True
                description = f"asset={sanitize_label(asset_label)};replica={r}"

                node_rows.append([
                    node_id, node_name, n_type, n_tmpl, n_os, n_tags, description
                ])

                base_ctr = {}

                for fam in node["ifaces"]:
                    count = int(fam.get("count", 1))
                    base = fam.get("iface_base","eth")

                    fam_nid = fam.get("network_id","")

                    if base not in base_ctr:
                        base_ctr[base] = 0

                    for _ in range(count):
                        if_name = f"{base}{base_ctr[base]}"
                        base_ctr[base] += 1

                        # NEW FIX: Ensure prefix length always inherited
                        if isinstance(fam_nid, int):
                            if fam_nid in MGMT_IDS:
                                net_id_eff = fam_nid
                            else:
                                if r == 1:
                                    net_id_eff = fam_nid
                                else:
                                    # Auto-create non-MGMT network from template
                                    net_id_eff = next_free_network_id(st.session_state.nets_df)
                                    net_id_eff = _ensure_network_exists_from_template(
                                        effective_id=net_id_eff,
                                        source_id=fam_nid,
                                        MGMT_IDS=MGMT_IDS
                                    )
                        else:
                            net_id_eff = ""

                        # IP assignment with inherited prefix length
                        if isinstance(net_id_eff, int):
                            ip_val, err = alloc_ip_for(
                                net_id_eff,
                                st.session_state.ip_pools,
                                prefix_lookup
                            )
                            if err == "exhausted":
                                st.error(f"[{asset_label}] Network {net_id_eff} exhausted")
                                return
                        else:
                            ip_val = ""

                        # MAC
                        mac_val = inc_mac(mac_base, st.session_state.mac_counter)
                        st.session_state.mac_counter += 1

                        iface_rows.append([
                            node_id, node_name, if_name, net_id_eff, ip_val, mac_val
                        ])

    ###############################################################
    # Merge into global DataFrames
    ###############################################################
    st.session_state.nodes_df = _add_rows(st.session_state.nodes_df, node_rows, NODE_HEADERS)
    st.session_state.ifaces_df = _add_rows(st.session_state.ifaces_df, iface_rows, IFACE_HEADERS)

    st.success(f"Generated nodes={len(node_rows)}, interfaces={len(iface_rows)}")



def _ensure_network_exists_from_template(effective_id: int, source_id: int | None, MGMT_IDS: set):
    """
    EXACTLY SAME AS BEFORE — not changed.
    """
    df = st.session_state.nets_df

    # Already exists?
    if df is not None and not df.empty:
        try:
            if int(effective_id) in df["id"].astype(int).values:
                return int(effective_id)
        except Exception:
            pass

    # Collect existing CIDRs
    existing_cidrs = []
    if df is not None and not df.empty and "cidr" in df.columns:
        existing_cidrs = [
            str(c) for c in df["cidr"].fillna("").tolist()
            if str(c)
        ]

    # Get template row
    src_row = None
    if source_id is not None and df is not None and not df.empty:
        try:
            src_row = df[df["id"].astype(int) == int(source_id)].iloc[0]
        except Exception:
            src_row = None

    template_cidr = str(src_row.get("cidr", "")) if src_row is not None else "10.100.0.0/24"
    res_first = int(src_row.get("reserve.first", 0)) if src_row is not None else 0
    res_last  = int(src_row.get("reserve.last", 0))  if src_row is not None else 0
    n_type    = src_row.get("type", "unmanaged")      if src_row is not None else "unmanaged"
    base_name = src_row.get("name", "net")            if src_row is not None else "net"

    # Compute fresh non-overlapping CIDR
    try:
        new_cidr = first_non_overlapping_cidr(template_cidr, existing_cidrs, start_offset=1)
    except Exception:
        new_cidr = first_non_overlapping_cidr("10.100.0.0/24", existing_cidrs, start_offset=0)

    new_row = {
        "id": int(effective_id),
        "name": f"{base_name}_{effective_id}",
        "type": n_type,
        "maximumBandwidth": "",
        "defaults.bandwidth": "",
        "defaults.latency": "",
        "defaults.jitter": "",
        "defaults.loss": "",
        "defaults.corruption": "",
        "defaults.mtu": "",
        "cidr": new_cidr,
        "reserve.first": res_first,
        "reserve.last": res_last,
        "is_mgmt": False
    }

    st.session_state.nets_df = pd.concat(
        [st.session_state.nets_df, pd.DataFrame([new_row])],
        ignore_index=True
    )
    return int(effective_id)

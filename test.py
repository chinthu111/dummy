# app/ui/design.py
import streamlit as st
import pandas as pd
from copy import deepcopy

from app.models.schema import DEFAULT_ASSET, DEFAULT_NODE, NODE_HEADERS, IFACE_HEADERS
from app.utils.ip import sanitize_label, safe_replica_offset, suffix_from_template, prefix_len, first_non_overlapping_cidr
from app.utils.mac import inc_mac
from app.state.alloc import reset_allocation, build_ip_pools, alloc_ip_for, alloc_node_id
from app.utils.netids import next_free_network_id

# ---------------- small helpers ----------------

def _add_rows(df: pd.DataFrame, rows: list, headers: list) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(rows, columns=headers)
    return pd.concat([df, pd.DataFrame(rows, columns=headers)], ignore_index=True)

def _current_network_choices():
    """
    Build a sorted list of existing network IDs and a display label map.
    """
    nets = st.session_state.nets_df.copy()
    id_to_label = {}; id_list = []
    if not nets.empty:
        for _, r in nets.iterrows():
            try:
                nid = int(r["id"])
            except Exception:
                continue
            name = str(r.get("name","")).strip() or "net"
            cidr = str(r.get("cidr","")).strip()
            is_mgmt = bool(r.get("is_mgmt", False))
            dot = "🟢" if is_mgmt else "⚪"
            label = f"{dot} {nid} — {name}" + (f" — {cidr}" if cidr else "")
            id_to_label[nid] = label
            id_list.append(nid)
    id_list.sort()
    return id_list, id_to_label

def _ensure_nonmgmt_network_auto(effective_id: int | None, source_id: int | None):
    """
    Ensure a NON-MGMT network row exists for 'effective_id'.
    - If effective_id is None: allocate next free id.
    - If source_id is given and exists: use its CIDR as a template, otherwise default "10.200.0.0/24".
    - CIDR auto-picks the first non-overlapping block across existing nets.
    Returns the final int network id.
    """
    df = st.session_state.nets_df

    # Decide the id
    if effective_id is None:
        new_id = next_free_network_id(df)
    else:
        # If this id is already present, return it
        try:
            if not df.empty and int(effective_id) in df["id"].astype(int).values:
                return int(effective_id)
        except Exception:
            pass
        new_id = int(effective_id)

    # Collect existing CIDRs
    existing_cidrs = []
    if df is not None and not df.empty and "cidr" in df.columns:
        existing_cidrs = [str(c) for c in df["cidr"].fillna("").tolist() if str(c)]

    # Try to template from source row if provided
    template_cidr = "10.200.0.0/24"
    res_first = 1
    res_last  = 0
    n_type    = "unmanaged"
    base_name = "net"

    if source_id is not None and df is not None and not df.empty:
        try:
            src_row = df[df["id"].astype(int) == int(source_id)].iloc[0]
            # Only if source is NON-MGMT
            if not bool(src_row.get("is_mgmt", False)):
                base_name = src_row.get("name", base_name) or base_name
                n_type    = src_row.get("type", n_type) or n_type
                res_first = int(src_row.get("reserve.first", res_first) or res_first)
                res_last  = int(src_row.get("reserve.last", res_last) or res_last)
                tc = str(src_row.get("cidr","")).strip()
                if tc:
                    template_cidr = tc
        except Exception:
            pass

    # Pick the first non-overlapping sibling of template_cidr
    try:
        new_cidr = first_non_overlapping_cidr(template_cidr, existing_cidrs, start_offset=1)
    except Exception:
        new_cidr = first_non_overlapping_cidr("10.200.0.0/24", existing_cidrs, start_offset=0)

    new_row = {
        "id": int(new_id),
        "name": f"{base_name}_{new_id}",
        "type": n_type,
        "maximumBandwidth": "",
        "defaults.bandwidth": "",
        "defaults.latency": "",
        "defaults.jitter": "",
        "defaults.loss": "",
        "defaults.corruption": "",
        "defaults.mtu": "",
        "cidr": new_cidr,
        "reserve.first": int(res_first),
        "reserve.last":  int(res_last),
        "is_mgmt": False
    }

    st.session_state.nets_df = pd.concat([st.session_state.nets_df, pd.DataFrame([new_row])], ignore_index=True)
    return int(new_id)

# ---------------- Design Tab (UI) ----------------

def render_design_tab():
    st.subheader("Design (Assets → Nodes → Interface families)")

    # Asset selector
    labels = [f'{a.get("label","Asset")} (x{int(a.get("replicas",1))})' for a in st.session_state.assets]
    st.session_state.asset_sel = st.selectbox(
        "Select asset",
        options=list(range(len(st.session_state.assets))),
        format_func=lambda i: labels[i],
        key="asset_select"
    )
    left, main, right = st.columns([1.1, 3.2, 1.4])

    # ---- Asset actions
    with left:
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

    # ---- Asset editor
    with main:
        st.markdown(f"### Editing: **{asset['label']}**")
        a1, a2 = st.columns([2,1])
        with a1:
            asset["label"] = st.text_input("Asset label", value=asset["label"])
        with a2:
            asset["replicas"] = st.number_input("How many of this asset?", min_value=1, value=int(asset["replicas"]), step=1)

        st.divider()
        st.markdown("### Nodes in this asset")

        id_list, id_to_label = _current_network_choices()

        # Add/Clear nodes
        nbtn1, nbtn2, _ = st.columns([1,1,6])
        if nbtn1.button("➕ Add node", key=f"node_add_{st.session_state.asset_sel}"):
            # Start with a clean node: NO default families (Answer A)
            new_node = deepcopy(DEFAULT_NODE)
            new_node["ifaces"] = []  # enforce no auto-families
            # Also remove any legacy name suffix/label usage downstream
            # (we only keep nameBase)
            asset["nodes"].append(new_node)
            st.rerun()
        if nbtn2.button("🧹 Clear nodes", key=f"node_clr_{st.session_state.asset_sel}"):
            asset["nodes"] = []; st.rerun()

        # Node list
        for ni, node in enumerate(asset["nodes"]):
            with st.expander(f"Node {ni+1}", expanded=True):
                r0, r1, r2 = st.columns([1.4,1,1])
                with r0:
                    # Removed "Name suffix/label" per your request
                    node["nameBase"] = st.text_input("Node name base", value=node.get("nameBase","node"), key=f"node_namebase_{st.session_state.asset_sel}_{ni}")
                with r1:
                    node["type"] = st.text_input("node.type", value=node.get("type","compute_node"), key=f"node_type_{st.session_state.asset_sel}_{ni}")
                with r2:
                    if st.button("Remove this node", key=f"node_rm_{st.session_state.asset_sel}_{ni}"):
                        asset["nodes"].pop(ni)
                        st.rerun()

                o1, o2 = st.columns(2)
                with o1:
                    node["templateName"] = st.selectbox("templateName", [
                        "Linux-ubuntu-20.04lts-v24.01.template",
                        "Linux-ubuntu-22.04lts-v24.01.template",
                        "SODENS-VYOS-1.5-v23.11.28.11.13.template"
                    ], index=1 if node.get("templateName","").startswith("Linux-ubuntu-22") else 0,
                    key=f"node_tmpl_{st.session_state.asset_sel}_{ni}")
                with o2:
                    node["osType"] = st.selectbox("osType", ["linux","windows","bsd","other"],
                                                  index=0 if node.get("osType","linux")=="linux" else 0,
                                                  key=f"node_os_{st.session_state.asset_sel}_{ni}")

                node["tags"] = st.text_input("node.tags (; separated)", value=node.get("tags","designed"), key=f"node_tags_{st.session_state.asset_sel}_{ni}")
                node["include_node_name"] = st.checkbox("Include node_name in iface rows", value=bool(node.get("include_node_name",True)), key=f"node_incname_{st.session_state.asset_sel}_{ni}")

                st.markdown("**Interface families**")
                if st.button("➕ Add family", key=f"fam_add_{st.session_state.asset_sel}_{ni}"):
                    # Family WITHOUT a 'name' field (removed per your request)
                    node["ifaces"].append({"network_id":"", "iface_base":"eth", "count":1})
                    st.rerun()

                # Draw families
                del_idx = None
                for fi, fam in enumerate(node["ifaces"]):
                    st.write(f"Family {fi+1}")
                    # Family fields: network selector, iface base, count; NO 'Name' field
                    f1, f2, f3 = st.columns([4,2,1])
                    with f1:
                        current_id = fam.get("network_id", "")
                        current_id = int(current_id) if str(current_id).isdigit() else None
                        try:
                            idx = 0 if (current_id is None or current_id not in id_list) else (1 + id_list.index(current_id))
                        except Exception:
                            idx = 0
                        sel_id = st.selectbox(
                            "Bind network (existing) — or leave empty to auto-create non-MGMT",
                            options=[None] + id_list,
                            index=idx,
                            format_func=lambda v: ("—" if v is None else id_to_label.get(v, str(v))),
                            key=f"fam_selnet_{st.session_state.asset_sel}_{ni}_{fi}"
                        )
                        fam["network_id"] = (int(sel_id) if sel_id is not None else "")
                    with f2:
                        fam["iface_base"] = st.text_input("iface base", value=fam.get("iface_base","eth"),
                                                          key=f"fam_base_{st.session_state.asset_sel}_{ni}_{fi}")
                    with f3:
                        fam["count"] = st.number_input("count", min_value=1, value=int(fam.get("count",1)), step=1,
                                                       key=f"fam_cnt_{st.session_state.asset_sel}_{ni}_{fi}")
                    # per-family delete
                    if st.button("Remove family", key=f"fam_rm_{st.session_state.asset_sel}_{ni}_{fi}"):
                        del_idx = fi
                    st.markdown("---")
                if del_idx is not None:
                    node["ifaces"].pop(del_idx); st.rerun()

    # ---- Summary + Apply
    with right:
        st.markdown("### Summary / Apply")
        total_nodes = sum(len(a["nodes"]) * int(a["replicas"]) for a in st.session_state.assets)
        total_ifaces = 0
        for a in st.session_state.assets:
            per_asset_if = sum(sum(int(f["count"]) for f in n["ifaces"]) for n in a["nodes"])
            total_ifaces += per_asset_if * int(a["replicas"])
        st.write(f"Assets: **{len(st.session_state.assets)}**  |  Nodes: **{total_nodes}**  |  Interfaces: **{total_ifaces}**")

        mode = st.selectbox("Apply mode", ["Replace", "Append"], index=0,
                            help="Replace clears existing CSVs; Append adds to them.")

        cA, cB = st.columns(2)
        if cA.button("✅ Apply selected asset"):
            _apply_assets(mode=mode, only_index=int(st.session_state.asset_sel))
        if cB.button("✅ Apply ALL assets"):
            _apply_assets(mode=mode, only_index=None)

# ---------------- internal apply ----------------

def _apply_assets(mode: str, only_index: int | None):
    """
    Apply assets into CSVs:
    - Node IDs auto-generated.
    - MGMT network IDs reused.
    - Non-MGMT network IDs:
        * r==1: reuse selected ID if present; if empty, auto-create a fresh non-MGMT network.
        * r>1: always auto-create a fresh non-MGMT network based on template (source_id = chosen ID if any).
    - Auto-create non-MGMT networks include an auto-picked non-overlapping CIDR.
    - No 'Define in Networks tab' errors.
    """
    # Reset CSVs if requested
    if mode == "Replace":
        st.session_state.nodes_df = pd.DataFrame(columns=NODE_HEADERS)
        st.session_state.ifaces_df = pd.DataFrame(columns=IFACE_HEADERS)
        reset_allocation(st.session_state)

    # Pools from current networks
    build_ip_pools(st.session_state.nets_df, st.session_state)
    prefix_lookup = {}
    if not st.session_state.nets_df.empty:
        for _, r in st.session_state.nets_df.iterrows():
            try:
                prefix_lookup[int(r["id"])] = prefix_len(str(r.get("cidr","") or ""), 24)
            except Exception:
                pass

    # MGMT set
    MGMT_IDS = set()
    if not st.session_state.nets_df.empty:
        for _, r in st.session_state.nets_df.iterrows():
            if bool(r.get("is_mgmt", False)):
                try: MGMT_IDS.add(int(r["id"]))
                except: pass

    # Target assets
    if only_index is None:
        asset_indices = list(range(len(st.session_state.assets)))
    else:
        asset_indices = [only_index]

    node_rows, iface_rows = [], []
    mac_base = "52:54:00:00:00:01"

    for a_idx in asset_indices:
        aset = st.session_state.assets[a_idx]
        asset_label = aset.get("label","Asset")
        replicas = int(aset.get("replicas", 1))
        stride = safe_replica_offset([1000])  # legacy math irrelevant now

        append_suffix = True
        suffix_tmpl  = "-{asset_label}{replica}"

        for r in range(1, replicas+1):
            for n_idx, node in enumerate(aset["nodes"]):
                # AUTO node ID (unique)
                node_id = alloc_node_id()
                # Node name = base + optional suffix; no separate label field
                node_name = f"{node.get('nameBase','node')}"
                if append_suffix:
                    node_name = f"{node_name}{suffix_from_template(suffix_tmpl, asset_label, r, a_idx+1)}"

                n_type = node.get("type","compute_node")
                n_tmpl = node.get("templateName","Linux-ubuntu-22.04lts-v24.01.template")
                n_os   = node.get("osType","linux")
                n_tags = node.get("tags","designed")
                include_node_name = bool(node.get("include_node_name", True))
                description = f"asset={sanitize_label(asset_label)};replica={r}"

                node_rows.append([node_id, node_name, n_type, n_tmpl, n_os, n_tags, description])

                # Families
                base_ctr = {}
                for fam in node.get("ifaces", []):
                    base = fam.get("iface_base","eth")
                    cnt  = int(fam.get("count",1))
                    fam_nid = fam.get("network_id","")  # may be "", or an int pointing to an existing net

                    if base not in base_ctr:
                        base_ctr[base] = 0

                    for _ in range(cnt):
                        if_name = f"{base}{base_ctr[base]}"; base_ctr[base] += 1

                        # Decide effective network id for this interface
                        net_id_eff = ""
                        if fam_nid != "" and isinstance(fam_nid, int):
                            if fam_nid in MGMT_IDS:
                                # MGMT always reused
                                net_id_eff = fam_nid
                            else:
                                if r == 1:
                                    # reuse chosen non-MGMT id for first replica; if missing in table, create it with CIDR
                                    net_id_eff = _ensure_nonmgmt_network_auto(effective_id=fam_nid, source_id=fam_nid)
                                else:
                                    # replicas: always create a fresh non-MGMT derived from template
                                    net_id_eff = _ensure_nonmgmt_network_auto(effective_id=None, source_id=fam_nid)
                        else:
                            # No selection → auto-create a new non-MGMT network (fresh id, fresh CIDR)
                            net_id_eff = _ensure_nonmgmt_network_auto(effective_id=None, source_id=None)

                        # IP allocation
                        if isinstance(net_id_eff, int):
                            ip_val, err = alloc_ip_for(net_id_eff, st.session_state.ip_pools, prefix_lookup)
                            if err == "no_hosts":
                                # Because we always create with a valid CIDR, this shouldn't happen; guard anyway.
                                # Attempt a rebuild of pools and retry once.
                                build_ip_pools(st.session_state.nets_df, st.session_state)
                                ip_val, err = alloc_ip_for(net_id_eff, st.session_state.ip_pools, prefix_lookup)
                            if err == "exhausted":
                                st.error(f"[{asset_label}] network {net_id_eff} ran out of IPs.")
                                return
                        else:
                            ip_val = ""

                        # MAC allocation
                        mac_val = inc_mac(mac_base, st.session_state.mac_counter)
                        st.session_state.mac_counter += 1

                        iface_rows.append([node_id, node_name if include_node_name else "", if_name, net_id_eff, ip_val, mac_val])

    st.session_state.nodes_df  = _add_rows(st.session_state.nodes_df, node_rows, NODE_HEADERS)
    st.session_state.ifaces_df = _add_rows(st.session_state.ifaces_df, iface_rows, IFACE_HEADERS)
    st.success(f"Generated: {len(node_rows)} node(s), {len(iface_rows)} interface(s).")

# app/ui/design.py
import streamlit as st
import pandas as pd
from copy import deepcopy

from app.models.schema import DEFAULT_ASSET, DEFAULT_NODE, NODE_HEADERS, IFACE_HEADERS
from app.utils.ip import sanitize_label, safe_replica_offset, suffix_from_template, prefix_len, first_non_overlapping_cidr
from app.utils.mac import inc_mac
from app.state.alloc import reset_allocation, build_ip_pools, alloc_ip_for, alloc_node_id
from app.utils.netids import next_free_network_id


# -------------------- small helpers --------------------

def _add_rows(df: pd.DataFrame, rows: list, headers: list) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(rows, columns=headers)
    return pd.concat([df, pd.DataFrame(rows, columns=headers)], ignore_index=True)


def _existing_mgmt_ids() -> set[int]:
    mg = set()
    df = st.session_state.nets_df
    if df is None or df.empty:
        return mg
    for _, r in df.iterrows():
        try:
            if bool(r.get("is_mgmt", False)):
                mg.add(int(r["id"]))
        except Exception:
            pass
    return mg


def _cidr_of(net_id: int) -> str | None:
    df = st.session_state.nets_df
    if df is None or df.empty:
        return None
    try:
        row = df[df["id"].astype(int) == int(net_id)]
        if row.empty:
            return None
        c = str(row.iloc[0].get("cidr") or "").strip()
        return c or None
    except Exception:
        return None


def _template_row_for(net_id: int) -> dict:
    """
    Return a dict with template fields for cloning a non-MGMT network.
    If source not found or missing fields, supply safe defaults.
    """
    df = st.session_state.nets_df
    tpl = {
        "name": "net",
        "type": "unmanaged",
        "cidr": "10.100.0.0/24",
        "reserve.first": 1,
        "reserve.last": 0,
        "is_mgmt": False,
        "maximumBandwidth": "",
        "defaults.bandwidth": "",
        "defaults.latency": "",
        "defaults.jitter": "",
        "defaults.loss": "",
        "defaults.corruption": "",
        "defaults.mtu": "",
    }
    if df is None or df.empty:
        return tpl
    try:
        row = df[df["id"].astype(int) == int(net_id)]
        if row.empty:
            return tpl
        r = row.iloc[0]
        tpl.update({
            "name": r.get("name", tpl["name"]) or tpl["name"],
            "type": r.get("type", tpl["type"]) or tpl["type"],
            "cidr": r.get("cidr", tpl["cidr"]) or tpl["cidr"],
            "reserve.first": int(r.get("reserve.first", tpl["reserve.first"]) or tpl["reserve.first"]),
            "reserve.last": int(r.get("reserve.last", tpl["reserve.last"]) or tpl["reserve.last"]),
            "is_mgmt": bool(r.get("is_mgmt", False)),
            "maximumBandwidth": r.get("maximumBandwidth", ""),
            "defaults.bandwidth": r.get("defaults.bandwidth", ""),
            "defaults.latency": r.get("defaults.latency", ""),
            "defaults.jitter": r.get("defaults.jitter", ""),
            "defaults.loss": r.get("defaults.loss", ""),
            "defaults.corruption": r.get("defaults.corruption", ""),
            "defaults.mtu": r.get("defaults.mtu", ""),
        })
        return tpl
    except Exception:
        return tpl


def _ensure_network_exists_from_template(effective_id: int, source_id: int | None, MGMT_IDS: set[int]) -> int:
    """
    If 'effective_id' is absent in nets_df, create it:
      - For non-MGMT only (MGMT should always exist and be reused),
      - Clone template fields from 'source_id' if present, else use safe defaults,
      - Compute a first non-overlapping CIDR of the same size as the template,
      - Append to nets_df, then return the effective_id.
    """
    df = st.session_state.nets_df

    # If already exists: return as-is
    if df is not None and not df.empty:
        try:
            if int(effective_id) in df["id"].astype(int).values:
                return int(effective_id)
        except Exception:
            pass

    # Source/template fields
    tpl = _template_row_for(source_id if source_id is not None else -1)
    # Never mark auto-created as MGMT
    tpl["is_mgmt"] = False

    # Build non-overlapping CIDR of same prefix length
    existing_cidrs = []
    if df is not None and not df.empty and "cidr" in df.columns:
        existing_cidrs = [str(c) for c in df["cidr"].fillna("").tolist() if str(c)]

    try:
        base_cidr = tpl["cidr"] or "10.100.0.0/24"
        new_cidr = first_non_overlapping_cidr(base_cidr, existing_cidrs, start_offset=1)
    except Exception:
        new_cidr = first_non_overlapping_cidr("10.100.0.0/24", existing_cidrs, start_offset=0)

    new_row = {
        "id": int(effective_id),
        "name": f"{tpl['name']}_{effective_id}",
        "type": tpl["type"],
        "maximumBandwidth": tpl.get("maximumBandwidth", ""),
        "defaults.bandwidth": tpl.get("defaults.bandwidth", ""),
        "defaults.latency": tpl.get("defaults.latency", ""),
        "defaults.jitter": tpl.get("defaults.jitter", ""),
        "defaults.loss": tpl.get("defaults.loss", ""),
        "defaults.corruption": tpl.get("defaults.corruption", ""),
        "defaults.mtu": tpl.get("defaults.mtu", ""),
        "cidr": new_cidr,
        "reserve.first": int(tpl["reserve.first"] or 0),
        "reserve.last":  int(tpl["reserve.last"] or 0),
        "is_mgmt": False
    }

    st.session_state.nets_df = pd.concat([st.session_state.nets_df, pd.DataFrame([new_row])], ignore_index=True)
    return int(effective_id)


# -------------------- main tab --------------------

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

    with main:
        st.markdown(f"### Editing: **{asset['label']}**")
        a1, a2 = st.columns([2,1])
        with a1:
            asset["label"] = st.text_input("Asset label", value=asset["label"])
        with a2:
            asset["replicas"] = st.number_input("How many of this asset?", min_value=1, value=int(asset["replicas"]), step=1)

        st.divider()
        st.markdown("### Nodes in this asset")

        # Build friendly network selector (by existing IDs)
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

        # Add/Clear nodes toolbar
        nbtn1, nbtn2, _ = st.columns([1,1,6])
        if nbtn1.button("➕ Add node", key=f"node_add_{st.session_state.asset_sel}"):
            new_node = deepcopy(DEFAULT_NODE)
            asset["nodes"].append(new_node)
            st.rerun()
        if nbtn2.button("🧹 Clear all nodes", key=f"node_clr_{st.session_state.asset_sel}"):
            asset["nodes"] = []
            st.rerun()

        # Per-node editor with single-node Remove button
        for ni, node in enumerate(asset["nodes"]):
            with st.expander(f"Node {ni+1}: {node.get('nameBase','node')}{node.get('label','')}", expanded=True):
                # First row: basic identity + single-node remove
                r0, r1, r2, r3 = st.columns([1.6,1,1,1])
                with r0:
                    node["nameBase"] = st.text_input("nameBase", value=node.get("nameBase","node"),
                                                     key=f"node_namebase_{st.session_state.asset_sel}_{ni}")
                with r1:
                    node["label"] = st.text_input("Label (suffix)", value=node.get("label",""),
                                                  key=f"node_lbl_{st.session_state.asset_sel}_{ni}")
                with r2:
                    node["include_node_name"] = st.checkbox("Include node_name in iface rows",
                                                            value=bool(node.get("include_node_name",True)),
                                                            key=f"node_incname_{st.session_state.asset_sel}_{ni}")
                with r3:
                    if st.button("🗑️ Remove this node", key=f"node_rm_{st.session_state.asset_sel}_{ni}"):
                        asset["nodes"].pop(ni)
                        st.rerun()

                # Second row: type/template/os/tags
                o1, o2, _ = st.columns(3)
                with o1:
                    node["type"] = st.text_input("node.type", value=node.get("type","compute_node"),
                                                 key=f"node_type_{st.session_state.asset_sel}_{ni}")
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

                st.markdown("**Interface families**")
                if st.button("➕ Add family", key=f"fam_add_{st.session_state.asset_sel}_{ni}"):
                    node["ifaces"].append({"family":"data","network_id":"","iface_base":"eth","count":1})
                    st.rerun()

                del_idx = None
                for fi, fam in enumerate(node["ifaces"]):
                    st.write(f"Family {fi+1}")
                    f1,f2,f3,f4 = st.columns([1,3,2,1])
                    with f1:
                        fam["family"] = st.text_input("Family label (optional)", value=fam.get("family",""),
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
                        if sel_id is None:
                            fam["network_id"] = ""
                        else:
                            fam["network_id"] = int(sel_id)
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
                    node["ifaces"].pop(del_idx)
                    st.rerun()

    # Apply section
    with right:
        st.markdown("### Summary / Apply")
        total_nodes = sum(len(a["nodes"]) * int(a["replicas"]) for a in st.session_state.assets)
        total_ifaces = 0
        for a in st.session_state.assets:
            per_asset_if = sum(sum(int(f["count"]) for f in n["ifaces"]) for n in a["nodes"])
            total_ifaces += per_asset_if * int(a["replicas"])
        st.write(f"Assets: **{len(st.session_state.assets)}**  |  Nodes: **{total_nodes}**  |  Interfaces: **{total_ifaces}**")

        mode = st.selectbox("Apply mode", ["Replace", "Append"], index=0)

        cA, cB = st.columns(2)
        if cA.button("✅ Apply selected asset"):
            _apply_assets(mode=mode, only_index=int(st.session_state.asset_sel))
        if cB.button("✅ Apply ALL assets"):
            _apply_assets(mode=mode, only_index=None)


# -------------------- apply pipeline --------------------

def _apply_assets(mode: str, only_index: int | None):
    # Reset CSVs if requested
    if mode == "Replace":
        st.session_state.nodes_df = pd.DataFrame(columns=NODE_HEADERS)
        st.session_state.ifaces_df = pd.DataFrame(columns=IFACE_HEADERS)
        reset_allocation(st.session_state)

    # Build IP pools from current networks
    build_ip_pools(st.session_state.nets_df, st.session_state)

    # prefix lookup for ipv4Address mask lengths
    prefix_lookup = {}
    if not st.session_state.nets_df.empty:
        for _, r in st.session_state.nets_df.iterrows():
            try:
                prefix_lookup[int(r["id"])] = prefix_len(str(r.get("cidr","") or ""), 24)
            except Exception:
                pass

    MGMT_IDS = _existing_mgmt_ids()

    # Which assets to apply now?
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
        # stride not used for IDs anymore; keep 1 to satisfy helper
        stride = safe_replica_offset([1000])

        append_suffix = True
        suffix_tmpl  = "-{asset_label}{replica}"

        for r in range(1, replicas+1):
            for n_idx, node in enumerate(aset["nodes"]):
                # AUTO node ID (unique, allocator ensures global uniqueness)
                node_id = alloc_node_id()
                node_name = f"{node.get('nameBase','node')}{node.get('label', n_idx+1)}"
                if append_suffix:
                    node_name = f"{node_name}{suffix_from_template(suffix_tmpl, asset_label, r, a_idx+1)}"

                n_type = node.get("type","compute_node")
                n_tmpl = node.get("templateName","Linux-ubuntu-22.04lts-v24.01.template")
                n_os   = node.get("osType","linux")
                n_tags = node.get("tags","designed")
                include_node_name = bool(node.get("include_node_name", True))
                description = f"asset={sanitize_label(asset_label)};replica={r}"

                node_rows.append([node_id, node_name, n_type, n_tmpl, n_os, n_tags, description])

                base_ctr = {}
                for fam in node["ifaces"]:
                    base = fam.get("iface_base","eth")
                    cnt  = int(fam.get("count",1))
                    fam_nid = fam.get("network_id","")

                    if base not in base_ctr:
                        base_ctr[base] = 0

                    for _ in range(cnt):
                        if_name = f"{base}{base_ctr[base]}"; base_ctr[base] += 1

                        # Effective network ID:
                        # - If MGMT selected, reuse as-is
                        # - If non-MGMT selected:
                        #       replica r==1 → reuse as-is
                        #       replica r>1  → allocate NEW id and auto-create from source template (CIDR/reserves)
                        # - If none selected → no network for this iface
                        if fam_nid != "" and isinstance(fam_nid, int):
                            if fam_nid in MGMT_IDS:
                                net_id_eff = fam_nid
                            else:
                                if r == 1:
                                    net_id_eff = fam_nid
                                else:
                                    # Allocate next free non-MGMT id and create from template (safe defaults if needed)
                                    new_id = next_free_network_id(st.session_state.nets_df)
                                    net_id_eff = _ensure_network_exists_from_template(
                                        effective_id=new_id,
                                        source_id=fam_nid,
                                        MGMT_IDS=MGMT_IDS
                                    )
                        else:
                            net_id_eff = ""

                        # IP allocation
                        if isinstance(net_id_eff, int):
                            ip_val, err = alloc_ip_for(net_id_eff, st.session_state.ip_pools, prefix_lookup)
                            if err == "no_hosts":
                                # Attempt recovery: if the network exists but has no CIDR, synthesize one and rebuild pools
                                if _cidr_of(net_id_eff) in (None, ""):
                                    # derive a compatible CIDR from the source (if any) or fall back
                                    # we can try to locate any row as template; here we just give a default
                                    st.session_state.nets_df.loc[
                                        st.session_state.nets_df["id"] == net_id_eff, "cidr"
                                    ] = first_non_overlapping_cidr("10.100.0.0/24",
                                                                   st.session_state.nets_df["cidr"].fillna("").tolist(),
                                                                   start_offset=1)
                                    build_ip_pools(st.session_state.nets_df, st.session_state)
                                    ip_val, err = alloc_ip_for(net_id_eff, st.session_state.ip_pools, prefix_lookup)
                                if err == "no_hosts":
                                    st.error(f"[{asset_label}] network {net_id_eff} has no CIDR/hosts. Define it in Networks tab.")
                                    return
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

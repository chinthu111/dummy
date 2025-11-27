# app/ui/design.py
import streamlit as st
import pandas as pd
from copy import deepcopy

from app.models.schema import DEFAULT_ASSET, DEFAULT_NODE, NODE_HEADERS, IFACE_HEADERS
from app.utils.ip import sanitize_label, safe_replica_offset, suffix_from_template, prefix_len, first_non_overlapping_cidr
from app.utils.mac import inc_mac
from app.state.alloc import reset_allocation, build_ip_pools, alloc_ip_for, alloc_node_id, ensure_ip_pool_for
from app.utils.netids import next_free_network_id


def _add_rows(df: pd.DataFrame, rows: list, headers: list) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(rows, columns=headers)
    return pd.concat([df, pd.DataFrame(rows, columns=headers)], ignore_index=True)


def render_design_tab():
    st.subheader("Design (Assets → Nodes → Interface families)")

    # --- Asset selector -----------------------------------------------------
    labels = [f'{a.get("label","Asset")} (x{int(a.get("replicas",1))})' for a in st.session_state.assets]
    st.session_state.asset_sel = st.selectbox(
        "Select asset",
        options=list(range(len(st.session_state.assets))),
        format_func=lambda i: labels[i],
        key="asset_select"
    )

    left, main, right = st.columns([1.1, 3.2, 1.4])

    # --- Asset controls (left) ---------------------------------------------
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

    asset = st.session_state.assets[st.session_state.asset_sel]

    # --- Main asset design --------------------------------------------------
    with main:
        st.markdown(f"### Editing: **{asset['label']}**")
        a1, a2 = st.columns([2, 1])
        with a1:
            asset["label"] = st.text_input("Asset label", value=asset["label"])
        with a2:
            asset["replicas"] = st.number_input(
                "How many of this asset?",
                min_value=1,
                value=int(asset.get("replicas", 1)),
                step=1,
            )

        st.divider()
        st.markdown("### Nodes in this asset")

        # Network dropdown lookup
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

        # Node-level controls
        nbtn1, nbtn2, _ = st.columns([1, 1, 6])
        if nbtn1.button("➕ Add node", key=f"node_add_{st.session_state.asset_sel}"):
            new_node = deepcopy(DEFAULT_NODE)
            asset["nodes"].append(new_node)
            st.rerun()

        if nbtn2.button("🧹 Clear nodes", key=f"node_clr_{st.session_state.asset_sel}"):
            asset["nodes"] = []
            st.rerun()

        # Render each node editor
        for ni, node in enumerate(asset["nodes"]):
            with st.expander(f"Node {ni+1}", expanded=True):
                # Header row with base name / node-level options
                r0, r1, r2 = st.columns([2, 2, 1])
                with r0:
                    node["nameBase"] = st.text_input(
                        "Node name base",
                        value=node.get("nameBase", "node"),
                        key=f"node_namebase_{st.session_state.asset_sel}_{ni}",
                    )
                with r1:
                    node["include_node_name"] = st.checkbox(
                        "Include node_name in iface rows",
                        value=bool(node.get("include_node_name", True)),
                        key=f"node_incname_{st.session_state.asset_sel}_{ni}",
                    )
                with r2:
                    if st.button("Remove this node", key=f"node_rm_{st.session_state.asset_sel}_{ni}"):
                        asset["nodes"].pop(ni)
                        st.rerun()

                o1, o2 = st.columns(2)
                with o1:
                    node["type"] = st.text_input(
                        "node.type",
                        value=node.get("type", "compute_node"),
                        key=f"node_type_{st.session_state.asset_sel}_{ni}",
                    )
                    node["tags"] = st.text_input(
                        "node.tags (; separated)",
                        value=node.get("tags", "designed"),
                        key=f"node_tags_{st.session_state.asset_sel}_{ni}",
                    )
                with o2:
                    node["templateName"] = st.text_input(
                        "templateName",
                        value=node.get("templateName", "Linux-ubuntu-22.04lts-v24.01.template"),
                        key=f"node_tmpl_{st.session_state.asset_sel}_{ni}",
                    )
                    node["osType"] = st.text_input(
                        "osType",
                        value=node.get("osType", "linux"),
                        key=f"node_os_{st.session_state.asset_sel}_{ni}",
                    )

                st.markdown("**Interface families**")

                if st.button("➕ Add family", key=f"fam_add_{st.session_state.asset_sel}_{ni}"):
                    node["ifaces"].append(
                        {"network_id": "", "iface_base": "eth", "count": 1}
                    )
                    st.rerun()

                del_idx = None
                for fi, fam in enumerate(node["ifaces"]):
                    st.write(f"Family {fi+1}")
                    f1, f2, f3, f4 = st.columns([1.5, 3, 1.5, 1])

                    with f1:
                        # Just iface base (no separate family name anymore)
                        fam["iface_base"] = st.text_input(
                            "iface base",
                            value=fam.get("iface_base", "eth"),
                            key=f"fam_base_{st.session_state.asset_sel}_{ni}_{fi}",
                        )

                    with f2:
                        current_id = fam.get("network_id", "")
                        current_id = int(current_id) if str(current_id).isdigit() else None
                        try:
                            idx = (
                                0
                                if (current_id is None or current_id not in id_list)
                                else (1 + id_list.index(current_id))
                            )
                        except Exception:
                            idx = 0

                        sel_id = st.selectbox(
                            "Bind network (existing)",
                            options=[None] + id_list,
                            index=idx,
                            format_func=lambda v: (
                                "—" if v is None else id_to_label.get(v, str(v))
                            ),
                            key=f"fam_selnet_{st.session_state.asset_sel}_{ni}_{fi}",
                        )
                        if sel_id is None:
                            fam["network_id"] = ""
                        else:
                            fam["network_id"] = int(sel_id)

                    with f3:
                        fam["count"] = st.number_input(
                            "How many ifaces",
                            min_value=1,
                            value=int(fam.get("count", 1)),
                            step=1,
                            key=f"fam_cnt_{st.session_state.asset_sel}_{ni}_{fi}",
                        )

                    with f4:
                        if st.button(
                            "Remove family",
                            key=f"fam_rm_{st.session_state.asset_sel}_{ni}_{fi}",
                        ):
                            del_idx = fi

                    st.markdown("---")

                if del_idx is not None:
                    node["ifaces"].pop(del_idx)
                    st.rerun()

    # --- Summary + Apply ----------------------------------------------------
    with right:
        st.markdown("### Summary / Apply")
        total_nodes = sum(len(a["nodes"]) * int(a.get("replicas", 1)) for a in st.session_state.assets)
        total_ifaces = 0
        for a in st.session_state.assets:
            per_asset_if = sum(
                sum(int(f["count"]) for f in n["ifaces"])
                for n in a["nodes"]
            )
            total_ifaces += per_asset_if * int(a.get("replicas", 1))

        st.write(
            f"Assets: **{len(st.session_state.assets)}**  |  "
            f"Nodes: **{total_nodes}**  |  Interfaces: **{total_ifaces}**"
        )

        mode = st.selectbox("Apply mode", ["Replace", "Append"], index=0)

        cA, cB = st.columns(2)
        if cA.button("✅ Apply selected asset"):
            _apply_assets(mode=mode, only_index=int(st.session_state.asset_sel))
        if cB.button("✅ Apply ALL assets"):
            _apply_assets(mode=mode, only_index=None)


# ======================================================================
# INTERNAL APPLY LOGIC
# ======================================================================

def _apply_assets(mode: str, only_index: int | None):
    """
    Turn the asset design into nodes_df + ifaces_df.
    This is where IDs, IPs, MACs, and auto non-MGMT networks are assigned.
    """

    # Reset tables & allocation state if Replace
    if mode == "Replace":
        st.session_state.nodes_df = pd.DataFrame(columns=NODE_HEADERS)
        st.session_state.ifaces_df = pd.DataFrame(columns=IFACE_HEADERS)
        reset_allocation(st.session_state)

    # Build initial IP pools from current networks
    build_ip_pools(st.session_state.nets_df, st.session_state)

    # Build prefix lookup (id -> prefix) from current networks
    prefix_lookup = {}
    if not st.session_state.nets_df.empty:
        for _, r in st.session_state.nets_df.iterrows():
            try:
                nid = int(r["id"])
            except Exception:
                continue
            cidr = str(r.get("cidr", "") or "")
            prefix_lookup[nid] = prefix_len(cidr, 24)

    # MGMT network IDs set
    MGMT_IDS = set()
    if not st.session_state.nets_df.empty:
        for _, r in st.session_state.nets_df.iterrows():
            try:
                nid = int(r["id"])
            except Exception:
                continue
            if bool(r.get("is_mgmt", False)):
                MGMT_IDS.add(nid)

    # Which assets to apply?
    if only_index is None:
        asset_indices = list(range(len(st.session_state.assets)))
    else:
        asset_indices = [only_index]

    node_rows, iface_rows = [], []
    mac_base = "52:54:00:00:00:01"

    for a_idx in asset_indices:
        aset = st.session_state.assets[a_idx]
        asset_label = aset.get("label", "Asset")
        replicas = int(aset.get("replicas", 1))

        # Stride is a legacy concept for replica spacing; here we just keep it
        # minimal but we don't rely on it for uniqueness (node_id is auto-alloc).
        ids_first = [1000]
        stride = safe_replica_offset(ids_first)

        append_suffix = True
        suffix_tmpl = "-{asset_label}{replica}"

        for r in range(1, replicas + 1):
            for n_idx, node in enumerate(aset["nodes"]):
                # AUTO node ID (unique)
                node_id = alloc_node_id()
                node_name = f"{node.get('nameBase', 'node')}{n_idx+1}"
                if append_suffix:
                    node_name = f"{node_name}{suffix_from_template(suffix_tmpl, asset_label, r, a_idx+1)}"

                n_type = node.get("type", "compute_node")
                n_tmpl = node.get("templateName", "Linux-ubuntu-22.04lts-v24.01.template")
                n_os = node.get("osType", "linux")
                n_tags = node.get("tags", "designed")
                include_node_name = bool(node.get("include_node_name", True))
                description = f"asset={sanitize_label(asset_label)};replica={r}"

                node_rows.append(
                    [node_id, node_name, n_type, n_tmpl, n_os, n_tags, description]
                )

                # Interface generation with per-base counters
                base_ctr = {}

                for fam in node["ifaces"]:
                    base = fam.get("iface_base", "eth")
                    cnt = int(fam.get("count", 1))
                    fam_nid = fam.get("network_id", "")

                    if base not in base_ctr:
                        base_ctr[base] = 0

                    for _ in range(cnt):
                        if_name = f"{base}{base_ctr[base]}"
                        base_ctr[base] += 1

                        # Effective network ID
                        net_id_eff = ""
                        if fam_nid != "" and isinstance(fam_nid, int):
                            # MGMT: always the same ID across replicas
                            if fam_nid in MGMT_IDS:
                                net_id_eff = fam_nid
                            else:
                                # Non-MGMT:
                                #  - replica 1 uses the chosen ID
                                #  - replicas > 1: auto-create a fresh network ID & CIDR (non-overlap)
                                if r == 1:
                                    net_id_eff = fam_nid
                                else:
                                    new_id = next_free_network_id(st.session_state.nets_df)
                                    net_id_eff = _ensure_network_exists_from_template(
                                        effective_id=new_id,
                                        source_id=fam_nid,
                                        MGMT_IDS=MGMT_IDS,
                                        prefix_lookup=prefix_lookup,
                                    )
                        # If no network bound, leave empty
                        # Allocate IP
                        if isinstance(net_id_eff, int):
                            ip_val, err = alloc_ip_for(net_id_eff, st.session_state.ip_pools, prefix_lookup)
                            if err == "no_hosts":
                                st.error(
                                    f"[{asset_label}] network {net_id_eff} has no CIDR/hosts. Define it in Networks tab."
                                )
                                return
                            if err == "exhausted":
                                st.error(f"[{asset_label}] network {net_id_eff} ran out of IPs.")
                                return
                        else:
                            ip_val = ""

                        # MAC allocation
                        mac_val = inc_mac(mac_base, st.session_state.mac_counter)
                        st.session_state.mac_counter += 1

                        iface_rows.append(
                            [
                                node_id,
                                node_name if include_node_name else "",
                                if_name,
                                net_id_eff,
                                ip_val,
                                mac_val,
                            ]
                        )

    st.session_state.nodes_df = _add_rows(
        st.session_state.nodes_df, node_rows, NODE_HEADERS
    )
    st.session_state.ifaces_df = _add_rows(
        st.session_state.ifaces_df, iface_rows, IFACE_HEADERS
    )
    st.success(f"Generated: {len(node_rows)} node(s), {len(iface_rows)} interface(s).")


def _ensure_network_exists_from_template(
    effective_id: int,
    source_id: int | None,
    MGMT_IDS: set[int],
    prefix_lookup: dict[int, int],
) -> int:
    """
    Ensure that a non-MGMT network with id=effective_id exists.
    If source_id exists, clone its properties with a new, non-overlapping CIDR.
    ALSO: create an IP pool for this network WITHOUT resetting others,
    and update prefix_lookup so we don't fall back to /32.
    """
    df = st.session_state.nets_df

    # If it already exists, just return
    if df is not None and not df.empty:
        try:
            if int(effective_id) in df["id"].astype(int).values:
                return int(effective_id)
        except Exception:
            pass

    # Collect existing CIDRs for non-overlap
    existing_cidrs = []
    if df is not None and not df.empty and "cidr" in df.columns:
        existing_cidrs = [
            str(c)
            for c in df["cidr"].fillna("").tolist()
            if str(c).strip()
        ]

    # Find template/source row (optional)
    src_row = None
    if source_id is not None and df is not None and not df.empty:
        try:
            src_row = df[df["id"].astype(int) == int(source_id)].iloc[0]
        except Exception:
            src_row = None

    # Template values
    template_cidr = str(src_row.get("cidr", "")) if src_row is not None else "10.100.0.0/24"
    res_first = int(src_row.get("reserve.first", 0)) if src_row is not None else 0
    res_last = int(src_row.get("reserve.last", 0)) if src_row is not None else 0
    n_type = src_row.get("type", "unmanaged") if src_row is not None else "unmanaged"
    base_name = src_row.get("name", "net") if src_row is not None else "net"

    # Choose next non-overlapping CIDR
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
        "is_mgmt": False,
    }

    # Append the new network row (without disturbing existing rows)
    st.session_state.nets_df = pd.concat(
        [st.session_state.nets_df, pd.DataFrame([new_row])],
        ignore_index=True,
    )

    # Create an IP pool for this new network WITHOUT resetting others
    ensure_ip_pool_for(
        net_id=effective_id,
        cidr=new_cidr,
        reserve_first=res_first,
        reserve_last=res_last,
    )

    # Update prefix lookup so alloc_ip_for uses the right /prefix instead of /32
    prefix_lookup[int(effective_id)] = prefix_len(new_cidr, 24)

    return int(effective_id)

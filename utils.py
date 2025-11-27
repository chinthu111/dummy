# app/ui/design.py
import streamlit as st
import pandas as pd
from copy import deepcopy

from app.models.schema import DEFAULT_ASSET, DEFAULT_NODE, NODE_HEADERS, IFACE_HEADERS
from app.models.choices import TEMPLATE_CHOICES_DEFAULT, OS_CHOICES_DEFAULT

from app.utils.ip import sanitize_label, safe_replica_offset, suffix_from_template, prefix_len
from app.utils.mac import inc_mac
from app.state.alloc import reset_allocation, build_ip_pools, alloc_ip_for, alloc_node_id
from app.utils.netids import next_free_network_id
from app.utils.ip import first_non_overlapping_cidr


# -------------------------------------------------------------------
# Helpers
# -------------------------------------------------------------------

def _ensure_choice_state():
    """
    Initialise template / OS choices in session_state from defaults,
    but only once. After that, users can extend these lists via the UI.
    """
    ss = st.session_state
    if "template_choices" not in ss:
        ss["template_choices"] = list(TEMPLATE_CHOICES_DEFAULT)
    if "os_choices" not in ss:
        ss["os_choices"] = list(OS_CHOICES_DEFAULT)


def _add_rows(df: pd.DataFrame, rows: list, headers: list) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(rows, columns=headers)
    return pd.concat([df, pd.DataFrame(rows, columns=headers)], ignore_index=True)


# -------------------------------------------------------------------
# Public entry point
# -------------------------------------------------------------------

def render_design_tab():
    _ensure_choice_state()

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

    # -------------------------------------------------------------------
    # Left column: asset-level operations
    # -------------------------------------------------------------------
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

    # -------------------------------------------------------------------
    # Main column: current asset details (label, replicas, nodes)
    # -------------------------------------------------------------------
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
                value=int(asset.get("replicas", 1)),
                step=1,
            )

        st.divider()
        st.markdown("### Nodes in this asset")

        # Networks lookup for interface families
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

        nbtn1, nbtn2, _ = st.columns([1, 1, 6])
        if nbtn1.button("➕ Add node", key=f"node_add_{st.session_state.asset_sel}"):
            new_node = deepcopy(DEFAULT_NODE)
            # Node IDs are auto-assigned at Apply time; we keep UI simple
            asset["nodes"].append(new_node)
            st.rerun()

        if nbtn2.button("🧹 Clear nodes", key=f"node_clr_{st.session_state.asset_sel}"):
            asset["nodes"] = []
            st.rerun()

        # Node editor
        for ni, node in enumerate(asset["nodes"]):
            with st.expander(f"Node {ni+1}", expanded=True):
                # --- Upper row: naming and node-level flags
                r0, r1, r2 = st.columns([1.5, 1.5, 1])
                with r0:
                    # Remove suffix/label field – we keep just nameBase for node name.
                    node["nameBase"] = st.text_input(
                        "Node name base",
                        value=node.get("nameBase", "node"),
                        key=f"node_namebase_{st.session_state.asset_sel}_{ni}",
                        help="Base to build node names (e.g., 'node' → node1, node2...).",
                    )
                with r1:
                    node["include_node_name"] = st.checkbox(
                        "Include node_name in interface CSV",
                        value=bool(node.get("include_node_name", True)),
                        key=f"node_incname_{st.session_state.asset_sel}_{ni}",
                    )
                with r2:
                    if st.button("Remove this node", key=f"node_rm_{st.session_state.asset_sel}_{ni}"):
                        asset["nodes"].pop(ni)
                        st.rerun()

                # --- Node properties & template / osType with dynamic choices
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
                    # Dynamic template choices
                    template_choices = st.session_state.template_choices
                    cur_tmpl = node.get("templateName", template_choices[0] if template_choices else "")
                    if cur_tmpl and cur_tmpl not in template_choices:
                        template_choices.append(cur_tmpl)

                    node["templateName"] = st.selectbox(
                        "templateName",
                        options=template_choices,
                        index=template_choices.index(cur_tmpl) if cur_tmpl in template_choices else 0,
                        key=f"node_tmpl_{st.session_state.asset_sel}_{ni}",
                    )

                    new_tmpl = st.text_input(
                        "➕ Add new template (optional)",
                        value="",
                        key=f"node_tmpl_add_{st.session_state.asset_sel}_{ni}",
                    )
                    if st.button("Add template", key=f"node_tmpl_add_btn_{st.session_state.asset_sel}_{ni}"):
                        val = new_tmpl.strip()
                        if val and val not in st.session_state.template_choices:
                            st.session_state.template_choices.append(val)
                            node["templateName"] = val
                            st.success(f"Added template '{val}'")
                            st.rerun()

                    # Dynamic OS choices
                    os_choices = st.session_state.os_choices
                    cur_os = node.get("osType", os_choices[0] if os_choices else "linux")
                    if cur_os and cur_os not in os_choices:
                        os_choices.append(cur_os)

                    node["osType"] = st.selectbox(
                        "osType",
                        options=os_choices,
                        index=os_choices.index(cur_os) if cur_os in os_choices else 0,
                        key=f"node_os_{st.session_state.asset_sel}_{ni}",
                    )

                    new_os = st.text_input(
                        "➕ Add new OS type (optional)",
                        value="",
                        key=f"node_os_add_{st.session_state.asset_sel}_{ni}",
                    )
                    if st.button("Add OS type", key=f"node_os_add_btn_{st.session_state.asset_sel}_{ni}"):
                        val = new_os.strip()
                        if val and val not in st.session_state.os_choices:
                            st.session_state.os_choices.append(val)
                            node["osType"] = val
                            st.success(f"Added OS type '{val}'")
                            st.rerun()

                # --- Interface families
                st.markdown("**Interface families**")

                if st.button("➕ Add family", key=f"fam_add_{st.session_state.asset_sel}_{ni}"):
                    node["ifaces"].append(
                        {"network_id": "", "iface_base": "eth", "count": 1}
                    )
                    st.rerun()

                del_idx = None
                for fi, fam in enumerate(node["ifaces"]):
                    st.write(f"Family {fi+1}")
                    f1, f2, f3 = st.columns([2.5, 3, 1])

                    with f1:
                        # Network binding
                        current_id = fam.get("network_id", "")
                        current_id = int(current_id) if str(current_id).isdigit() else None
                        try:
                            idx = 0 if (current_id is None or current_id not in id_list) else (1 + id_list.index(current_id))
                        except Exception:
                            idx = 0

                        sel_id = st.selectbox(
                            "Bind to network (existing)",
                            options=[None] + id_list,
                            index=idx,
                            format_func=lambda v: ("—" if v is None else id_to_label.get(v, str(v))),
                            key=f"fam_selnet_{st.session_state.asset_sel}_{ni}_{fi}",
                        )
                        if sel_id is None:
                            fam["network_id"] = ""
                        else:
                            fam["network_id"] = int(sel_id)

                    with f2:
                        fam["iface_base"] = st.text_input(
                            "Interface base name",
                            value=fam.get("iface_base", "eth"),
                            key=f"fam_base_{st.session_state.asset_sel}_{ni}_{fi}",
                            help="Base name for interfaces (e.g., 'eth' → eth0, eth1...).",
                        )

                    with f3:
                        fam["count"] = st.number_input(
                            "Count",
                            min_value=1,
                            value=int(fam.get("count", 1)),
                            step=1,
                            key=f"fam_cnt_{st.session_state.asset_sel}_{ni}_{fi}",
                            help="How many interfaces to create in this family.",
                        )

                    if st.button("Remove family", key=f"fam_rm_{st.session_state.asset_sel}_{ni}_{fi}"):
                        del_idx = fi
                    st.markdown("---")

                if del_idx is not None:
                    node["ifaces"].pop(del_idx)
                    st.rerun()

    # -------------------------------------------------------------------
    # Right column: summary + Apply
    # -------------------------------------------------------------------
    with right:
        st.markdown("### Summary / Apply")

        total_nodes = sum(len(a["nodes"]) * int(a["replicas"]) for a in st.session_state.assets)
        total_ifaces = 0
        for a in st.session_state.assets:
            per_asset_if = sum(sum(int(f["count"]) for f in n["ifaces"]) for n in a["nodes"])
            total_ifaces += per_asset_if * int(a["replicas"])

        st.write(
            f"Assets: **{len(st.session_state.assets)}**  |  "
            f"Nodes: **{total_nodes}**  |  "
            f"Interfaces: **{total_ifaces}**"
        )

        mode = st.selectbox("Apply mode", ["Replace", "Append"], index=0)

        cA, cB = st.columns(2)
        if cA.button("✅ Apply selected asset"):
            _apply_assets(mode=mode, only_index=int(st.session_state.asset_sel))
        if cB.button("✅ Apply ALL assets"):
            _apply_assets(mode=mode, only_index=None)


# -------------------------------------------------------------------
# Apply logic
# -------------------------------------------------------------------

def _apply_assets(mode: str, only_index: int | None):
    """
    Build nodes_df and ifaces_df from the current in-memory asset design.
    Behaviour:
      - MGMT networks: shared across assets; ID and pool reused.
      - Non-MGMT: reused as-is for first replica; for further replicas,
        new non-overlapping networks auto-created and CIDR stepped.
      - Node IDs: auto-allocated; unique across whole dataset.
      - IP pools: MGMT pools are continuous across all assets/replicas
                  (so management IPs never "rewind" when duplicating assets).
    """
    # Reset or append
    if mode == "Replace":
        st.session_state.nodes_df = pd.DataFrame(columns=NODE_HEADERS)
        st.session_state.ifaces_df = pd.DataFrame(columns=IFACE_HEADERS)
        reset_allocation(st.session_state)

    # Build IP pools based on current networks
    build_ip_pools(st.session_state.nets_df, st.session_state)
    prefix_lookup = {}
    if not st.session_state.nets_df.empty:
        for _, r in st.session_state.nets_df.iterrows():
            try:
                prefix_lookup[int(r["id"])] = prefix_len(str(r.get("cidr", "") or ""), 24)
            except Exception:
                pass

    # MGMT network IDs set
    MGMT_IDS = set()
    if not st.session_state.nets_df.empty:
        for _, r in st.session_state.nets_df.iterrows():
            if bool(r.get("is_mgmt", False)):
                try:
                    MGMT_IDS.add(int(r["id"]))
                except Exception:
                    pass

    # Which assets to apply?
    if only_index is None:
        asset_indices = list(range(len(st.session_state.assets)))
    else:
        asset_indices = [only_index]

    node_rows, iface_rows = [], []
    mac_base = "52:54:00:00:00:01"

    # Track which non-mgmt network templates have been remapped per (asset, template_id, replica)
    per_apply_mapping: dict[tuple[int, int, int], int] = {}

    # For generated auto non-mgmt networks, we want unique IDs and non-overlapping CIDRs.
    for a_idx in asset_indices:
        aset = st.session_state.assets[a_idx]
        asset_label = aset.get("label", "Asset")
        replicas = int(aset.get("replicas", 1))

        # Stride is no longer used for node IDs (we fully auto-allocate),
        # but we keep the helper for conceptual consistency.
        ids_first = [1000]
        stride = safe_replica_offset(ids_first)

        append_suffix = True
        suffix_tmpl = "-{asset_label}{replica}"

        for r in range(1, replicas + 1):
            for n_idx, node in enumerate(aset["nodes"]):
                # --- Node creation
                node_id = alloc_node_id()
                node_name_base = node.get("nameBase", "node")
                # For display we can append an index or let the CSV consumer handle uniqueness
                node_name = f"{node_name_base}{n_idx+1}"
                if append_suffix:
                    node_name = f"{node_name}{suffix_from_template(suffix_tmpl, asset_label, r, a_idx+1)}"

                n_type = node.get("type", "compute_node")
                n_tmpl = node.get("templateName", "Linux-ubuntu-22.04lts-v24.01.template")
                n_os = node.get("osType", "linux")
                n_tags = node.get("tags", "designed")
                include_node_name = bool(node.get("include_node_name", True))
                description = f"asset={sanitize_label(asset_label)};replica={r}"

                node_rows.append([
                    node_id,
                    node_name,
                    n_type,
                    n_tmpl,
                    n_os,
                    n_tags,
                    description,
                ])

                # --- Interfaces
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

                        # Effective network id:
                        #  - if MGMT -> reuse ID for all replicas (shared rail)
                        #  - if non-MGMT and r == 1 -> reuse chosen ID
                        #  - if non-MGMT and r > 1 -> allocate new ID based on template, new CIDR
                        net_id_eff = ""
                        if fam_nid != "" and isinstance(fam_nid, int):
                            if fam_nid in MGMT_IDS:
                                # Always reuse mgmt ID
                                net_id_eff = fam_nid
                            else:
                                if r == 1:
                                    net_id_eff = fam_nid
                                else:
                                    map_key = (a_idx, int(fam_nid), r)
                                    if map_key not in per_apply_mapping:
                                        new_id = next_free_network_id(st.session_state.nets_df)
                                        new_id = _ensure_network_exists_from_template(
                                            effective_id=new_id,
                                            source_id=fam_nid,
                                            MGMT_IDS=MGMT_IDS,
                                        )
                                        per_apply_mapping[map_key] = new_id
                                    net_id_eff = per_apply_mapping[map_key]

                        # IP allocation
                        if isinstance(net_id_eff, int):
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

                        iface_rows.append([
                            node_id,
                            node_name if include_node_name else "",
                            if_name,
                            net_id_eff,
                            ip_val,
                            mac_val,
                        ])

    st.session_state.nodes_df = _add_rows(st.session_state.nodes_df, node_rows, NODE_HEADERS)
    st.session_state.ifaces_df = _add_rows(st.session_state.ifaces_df, iface_rows, IFACE_HEADERS)
    st.success(f"Generated: {len(node_rows)} node(s), {len(iface_rows)} interface(s).")


def _ensure_network_exists_from_template(effective_id: int, source_id: int | None, MGMT_IDS: set[int]):
    """
    Ensure a non-MGMT network with id=effective_id exists.

    If not present:
      - Use source_id's row as a template (CIDR, reserve, type, name),
      - Find the next non-overlapping CIDR,
      - Append a new row to nets_df.

    MGMT_IDS is only used to ensure we never accidentally treat a MGMT network as a template here.
    """
    df = st.session_state.nets_df

    # Already present?
    if df is not None and not df.empty:
        try:
            if int(effective_id) in df["id"].astype(int).values:
                return int(effective_id)
        except Exception:
            pass

    # Current CIDRs for overlap checking
    existing_cidrs = []
    if df is not None and not df.empty and "cidr" in df.columns:
        existing_cidrs = [str(c) for c in df["cidr"].fillna("").tolist() if str(c)]

    # Find source template (non-MGMT)
    src_row = None
    if source_id is not None and df is not None and not df.empty:
        try:
            cand = df[df["id"].astype(int) == int(source_id)].iloc[0]
            if not bool(cand.get("is_mgmt", False)):
                src_row = cand
        except Exception:
            src_row = None

    template_cidr = str(src_row.get("cidr", "")) if src_row is not None else "10.100.0.0/24"
    res_first = int(src_row.get("reserve.first", 0)) if src_row is not None else 0
    res_last = int(src_row.get("reserve.last", 0)) if src_row is not None else 0
    n_type = src_row.get("type", "unmanaged") if src_row is not None else "unmanaged"
    base_name = src_row.get("name", "net") if src_row is not None else "net"

    # Next non-overlapping CIDR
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

    st.session_state.nets_df = pd.concat(
        [st.session_state.nets_df, pd.DataFrame([new_row])],
        ignore_index=True,
    )
    return int(effective_id)

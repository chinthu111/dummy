# app/ui/design.py
import streamlit as st
import pandas as pd
from copy import deepcopy

from app.models.schema import DEFAULT_ASSET, DEFAULT_NODE, NODE_HEADERS, IFACE_HEADERS
from app.models.options import get_template_options, add_template_option, get_os_options, add_os_option
from app.utils.ip import sanitize_label, safe_replica_offset, suffix_from_template, prefix_len, first_non_overlapping_cidr
from app.utils.mac import inc_mac
from app.state.alloc import reset_allocation, build_ip_pools, alloc_ip_for, alloc_node_id
from app.utils.netids import next_free_network_id

def _add_rows(df: pd.DataFrame, rows: list, headers: list) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(rows, columns=headers)
    return pd.concat([df, pd.DataFrame(rows, columns=headers)], ignore_index=True)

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

        # Build stable Network selector map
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

        # Template / OS options (from external config + inline add)
        tmpl_opts = get_template_options()
        os_opts = get_os_options()

        with st.expander("Templates & OS options", expanded=False):
            tcol, ocol = st.columns(2)
            with tcol:
                st.write("**templateName options**")
                st.write(", ".join(tmpl_opts) if tmpl_opts else "—")
                new_t = st.text_input("Add a new templateName")
                if st.button("Add templateName"):
                    add_template_option(new_t)
                    st.success("Added."); st.rerun()
            with ocol:
                st.write("**osType options**")
                st.write(", ".join(os_opts) if os_opts else "—")
                new_o = st.text_input("Add a new osType")
                if st.button("Add osType"):
                    add_os_option(new_o)
                    st.success("Added."); st.rerun()

        nbtn1, nbtn2, _ = st.columns([1,1,6])
        if nbtn1.button("➕ Add node", key=f"node_add_{st.session_state.asset_sel}"):
            new_node = deepcopy(DEFAULT_NODE)
            # Auto IDs handled at Apply; keep UI minimal
            asset["nodes"].append(new_node); st.rerun()
        if nbtn2.button("🧹 Clear nodes", key=f"node_clr_{st.session_state.asset_sel}"):
            asset["nodes"] = []; st.rerun()

        for ni, node in enumerate(asset["nodes"]):
            with st.expander(f"Node {ni+1}", expanded=True):
                r0, r1, r2, r3 = st.columns([1.2,1,1,1])
                with r0:
                    # (You previously asked to remove "name suffix/label"; if you want it gone, comment this line.)
                    node["label"] = st.text_input("Node label (optional)", value=node.get("label",""), key=f"node_lbl_{st.session_state.asset_sel}_{ni}")
                with r1:
                    node["nameBase"] = st.text_input("nameBase", value=node.get("nameBase","node"), key=f"node_namebase_{st.session_state.asset_sel}_{ni}")
                with r2:
                    node["include_node_name"] = st.checkbox("Include node_name in iface rows", value=bool(node.get("include_node_name",True)), key=f"node_incname_{st.session_state.asset_sel}_{ni}")
                with r3:
                    if st.button("Remove this node", key=f"node_rm_{st.session_state.asset_sel}_{ni}"):
                        asset["nodes"].pop(ni); st.rerun()

                o1, o2, _ = st.columns(3)
                with o1:
                    node["type"] = st.text_input("node.type", value=node.get("type","compute_node"), key=f"node_type_{st.session_state.asset_sel}_{ni}")
                    node["tags"] = st.text_input("node.tags (; separated)", value=node.get("tags","designed"), key=f"node_tags_{st.session_state.asset_sel}_{ni}")
                with o2:
                    # pull from external options
                    try:
                        idx = tmpl_opts.index(node.get("templateName",""))
                    except Exception:
                        idx = 0
                    node["templateName"] = st.selectbox("templateName", tmpl_opts, index=idx, key=f"node_tmpl_{st.session_state.asset_sel}_{ni}")

                    try:
                        oidx = os_opts.index(node.get("osType","linux"))
                    except Exception:
                        oidx = 0
                    node["osType"] = st.selectbox("osType", os_opts, index=oidx, key=f"node_os_{st.session_state.asset_sel}_{ni}")

                st.markdown("**Interface families**")
                if st.button("➕ Add family", key=f"fam_add_{st.session_state.asset_sel}_{ni}"):
                    # Family "name" removed per your request; keep only network bind, base, count
                    node["ifaces"].append({"network_id":"", "iface_base":"eth", "count":1})
                    st.rerun()

                del_idx = None
                for fi, fam in enumerate(node["ifaces"]):
                    st.write(f"Family {fi+1}")
                    f2,f3,f4,f5 = st.columns([3,2,1,1])
                    with f2:
                        # Select existing network (by ID only, label for clarity)
                        current_id = fam.get("network_id", "")
                        current_id = int(current_id) if str(current_id).isdigit() else None
                        try:
                            idx_sel = 0 if (current_id is None or current_id not in id_list) else (1 + id_list.index(current_id))
                        except Exception:
                            idx_sel = 0
                        sel_id = st.selectbox(
                            "Bind network (existing)",
                            options=[None] + id_list,
                            index=idx_sel,
                            format_func=lambda v: ("—" if v is None else id_to_label.get(v, str(v))),
                            key=f"fam_selnet_{st.session_state.asset_sel}_{ni}_{fi}"
                        )
                        fam["network_id"] = int(sel_id) if sel_id is not None else ""
                    with f3:
                        fam["iface_base"] = st.text_input("iface base", value=fam.get("iface_base","eth"), key=f"fam_base_{st.session_state.asset_sel}_{ni}_{fi}")
                    with f4:
                        fam["count"] = st.number_input("count", min_value=1, value=int(fam.get("count",1)), step=1, key=f"fam_cnt_{st.session_state.asset_sel}_{ni}_{fi}")
                    with f5:
                        if st.button("Remove family", key=f"fam_rm_{st.session_state.asset_sel}_{ni}_{fi}"):
                            del_idx = fi
                    st.markdown("---")
                if del_idx is not None:
                    node["ifaces"].pop(del_idx); st.rerun()

    with right:
        st.markdown("### Summary / Apply")
        total_nodes = sum(len(a["nodes"]) * int(a["replicas"]) for a in st.session_state.assets)
        total_ifaces = 0
        for a in st.session_state.assets:
            per_asset_if = sum(sum(int(f.get("count",1)) for f in n.get("ifaces",[])) for n in a["nodes"])
            total_ifaces += per_asset_if * int(a.get("replicas",1))
        st.write(f"Assets: **{len(st.session_state.assets)}**  |  Nodes: **{total_nodes}**  |  Interfaces: **{total_ifaces}**")

        mode = st.selectbox("Apply mode", ["Replace", "Append"], index=0)

        cA, cB = st.columns(2)
        if cA.button("✅ Apply selected asset"):
            _apply_assets(mode=mode, only_index=int(st.session_state.asset_sel))
        if cB.button("✅ Apply ALL assets"):
            _apply_assets(mode=mode, only_index=None)

# ---------------- internal apply ----------------

def _apply_assets(mode: str, only_index: int | None):
    # Reset CSVs if requested
    if mode == "Replace":
        st.session_state.nodes_df = pd.DataFrame(columns=NODE_HEADERS)
        st.session_state.ifaces_df = pd.DataFrame(columns=IFACE_HEADERS)
        reset_allocation(st.session_state)

    # Build pools from current networks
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

        # legacy stride removed; names get deterministic suffix
        append_suffix = True
        suffix_tmpl  = "-{asset_label}{replica}"

        for r in range(1, replicas+1):
            for n_idx, node in enumerate(aset["nodes"]):
                # AUTO node ID (unique)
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
                for fam in node.get("ifaces", []):
                    base = fam.get("iface_base","eth")
                    cnt  = int(fam.get("count",1))
                    fam_nid = fam.get("network_id","")

                    if base not in base_ctr:
                        base_ctr[base] = 0

                    for _ in range(cnt):
                        if_name = f"{base}{base_ctr[base]}"; base_ctr[base] += 1

                        # Effective network ID rules:
                        # - If MGMT → reuse as-is across replicas/assets
                        # - If non-MGMT and r==1 → use selected base ID as-is
                        # - If non-MGMT and r>1 → auto-create a fresh non-MGMT by cloning template (unique ID & CIDR)
                        if fam_nid != "" and isinstance(fam_nid, int):
                            if fam_nid in MGMT_IDS:
                                net_id_eff = fam_nid
                            else:
                                if r == 1:
                                    net_id_eff = fam_nid
                                else:
                                    # allocate new non-MGMT ID and clone CIDR from the base (non-overlapping)
                                    net_id_eff = next_free_network_id(st.session_state.nets_df)
                                    net_id_eff = _ensure_network_exists_from_template(
                                        effective_id=net_id_eff,
                                        source_id=fam_nid,
                                        MGMT_IDS=MGMT_IDS,
                                        prefix_lookup=prefix_lookup  # pass table to update
                                    )
                        else:
                            net_id_eff = ""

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

                        iface_rows.append([node_id, node_name if include_node_name else "", if_name, net_id_eff, ip_val, mac_val])

    st.session_state.nodes_df  = _add_rows(st.session_state.nodes_df, node_rows, NODE_HEADERS)
    st.session_state.ifaces_df = _add_rows(st.session_state.ifaces_df, iface_rows, IFACE_HEADERS)
    st.success(f"Generated: {len(node_rows)} node(s), {len(iface_rows)} interface(s).")

def _ensure_network_exists_from_template(effective_id: int, source_id: int | None, MGMT_IDS: set, prefix_lookup: dict[int,int]):
    """
    Create a new non-MGMT network row by cloning the source network's properties,
    picking the first non-overlapping CIDR. Also REBUILD IP POOLS and UPDATE prefix_lookup
    so allocations immediately use the correct prefix (no /32).
    """
    df = st.session_state.nets_df

    # If already present, ensure prefix_lookup is populated and return
    if df is not None and not df.empty:
        try:
            if int(effective_id) in df["id"].astype(int).values:
                # ensure prefix_lookup has this id
                try:
                    cidr = str(df[df["id"].astype(int)==int(effective_id)]["cidr"].iloc[0] or "")
                    if cidr:
                        prefix_lookup[int(effective_id)] = prefix_len(cidr, 24)
                except Exception:
                    pass
                return int(effective_id)
        except Exception:
            pass

    # Existing CIDRs
    existing_cidrs = []
    if df is not None and not df.empty and "cidr" in df.columns:
        existing_cidrs = [str(c) for c in df["cidr"].fillna("").tolist() if str(c)]

    # Source row
    src_row = None
    if source_id is not None and df is not None and not df.empty:
        try:
            src_row = df[df["id"].astype(int) == int(source_id)].iloc[0]
        except Exception:
            src_row = None

    # Template values
    template_cidr = str(src_row.get("cidr", "")) if src_row is not None else "10.100.0.0/24"
    res_first = int(src_row.get("reserve.first", 0)) if src_row is not None else 0
    res_last  = int(src_row.get("reserve.last", 0))  if src_row is not None else 0
    n_type    = src_row.get("type", "unmanaged")      if src_row is not None else "unmanaged"
    base_name = src_row.get("name", "data")           if src_row is not None else "data"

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
        "reserve.last":  res_last,
        "is_mgmt": False
    }

    # Append row
    st.session_state.nets_df = pd.concat([st.session_state.nets_df, pd.DataFrame([new_row])], ignore_index=True)

    # CRITICAL: update pools & prefix lookup NOW so subsequent IP alloc gets correct /prefix
    build_ip_pools(st.session_state.nets_df, st.session_state)
    try:
        prefix_lookup[int(effective_id)] = prefix_len(new_cidr, 24)
    except Exception:
        pass

    return int(effective_id)

import streamlit as st
import pandas as pd
from copy import deepcopy

from app.models.schema import DEFAULT_ASSET, DEFAULT_NODE, NODE_HEADERS, IFACE_HEADERS
from app.utils.ip import sanitize_label, safe_replica_offset, suffix_from_template, prefix_len
from app.utils.mac import inc_mac
from app.state.alloc import reset_allocation, build_ip_pools, alloc_ip_for
from app.utils.netids import next_free_network_id
from app.utils.ip import first_non_overlapping_cidr

def add_rows(df: pd.DataFrame, rows: list, headers: list) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(rows, columns=headers)
    return pd.concat([df, pd.DataFrame(rows, columns=headers)], ignore_index=True)

# ---------- Global non-MGMT allocator helpers ----------
def _init_global_nonmgmt_allocator():
    """
    Initialize the global allocator start pointer from current networks table.
    We choose next_free_network_id among NON-MGMT rows (max+1 fast path).
    """
    if "global_nonmgmt_next_id" not in st.session_state:
        df = st.session_state.nets_df
        if df is None or df.empty:
            st.session_state.global_nonmgmt_next_id = 1
            return
        nonmgmt_ids = []
        try:
            for _, r in df.iterrows():
                if bool(r.get("is_mgmt", False)):
                    continue
                nonmgmt_ids.append(int(r["id"]))
        except Exception:
            pass
        if not nonmgmt_ids:
            st.session_state.global_nonmgmt_next_id = 1
        else:
            st.session_state.global_nonmgmt_next_id = max(nonmgmt_ids) + 1

def _alloc_global_nonmgmt_id():
    """
    Allocate the next free NON-MGMT network ID globally.
    """
    df = st.session_state.nets_df
    desired = int(st.session_state.global_nonmgmt_next_id)
    nid = next_free_network_id(df, prefer_id=desired)
    st.session_state.global_nonmgmt_next_id = max(nid + 1, desired + 1)
    return nid
# ------------------------------------------------------

def render_design_tab():
    st.subheader("Design (Assets → Nodes → Interface families)")

    left, main, right = st.columns([1.2, 3.2, 1.6])

    # Asset selection & actions
    with left:
        labels = [f'{a.get("label","Asset")} (x{int(a.get("replicas",1))})' for a in st.session_state.assets]
        st.session_state.asset_sel = st.selectbox(
            "Select asset",
            options=list(range(len(st.session_state.assets))),
            format_func=lambda i: labels[i],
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
        if st.button("🧹 Clear all"):
            st.session_state.assets = [deepcopy(DEFAULT_ASSET)]
            st.session_state.asset_sel = 0
            st.rerun()

    asset = st.session_state.assets[st.session_state.asset_sel]

    with main:
        st.markdown(f"### Editing: **{asset['label']}**")
        a1, a2, a3 = st.columns([1.4,1,1])
        with a1:
            asset["label"] = st.text_input("Asset label", value=asset["label"], key=f"aset_lbl_{st.session_state.asset_sel}")
        with a2:
            asset["replicas"] = st.number_input("How many of this asset?", min_value=1, value=int(asset["replicas"]), step=1, key=f"aset_reps_{st.session_state.asset_sel}")
        with a3:
            asset["append_asset_index_to_name"] = st.checkbox(
                "Append name suffix",
                value=bool(asset.get("append_asset_index_to_name", True)),
                key=f"aset_name_suf_{st.session_state.asset_sel}"
            )
        st.text_input(
            "Suffix template (use {asset_label}, {replica}, {asset_index})",
            value=asset.get("suffix_template","-{asset_label}{replica}"),
            key=f"aset_suf_tpl_{st.session_state.asset_sel}"
        )
        asset["suffix_template"] = st.session_state[f"aset_suf_tpl_{st.session_state.asset_sel}"]

        st.markdown("**Network ID policy (non-MGMT)**")
        cR1, cR2 = st.columns(2)
        with cR1:
            asset["global_unique_non_mgmt_ids"] = st.checkbox(
                "Force global uniqueness across ALL assets (recommended)",
                value=bool(asset.get("global_unique_non_mgmt_ids", True)),
                help="On first apply of a single asset: use the base non-MGMT IDs. "
                     "When duplicating (replicas>1 or applying more assets), allocate new non-MGMT IDs globally.",
                key=f"global_unique_{st.session_state.asset_sel}"
            )
        with cR2:
            # legacy controls (used only if global_unique is OFF)
            asset["remap_non_mgmt_ids"] = st.checkbox(
                "Legacy: stride per replica",
                value=bool(asset.get("remap_non_mgmt_ids", True)),
                key=f"remap_flag_{st.session_state.asset_sel}"
            )
            asset["network_id_stride"] = st.number_input(
                "Stride (+ per replica)",
                min_value=1,
                value=int(asset.get("network_id_stride",1)),
                step=1,
                key=f"remap_stride_{st.session_state.asset_sel}"
            )
        # legacy cross-asset only when global uniqueness is OFF
        asset["remap_across_assets"] = st.checkbox(
            "Legacy: carry stride across assets",
            value=bool(asset.get("remap_across_assets", True)),
            key=f"remap_across_assets_{st.session_state.asset_sel}"
        )

        st.divider()
        st.markdown("### Nodes in this asset")

        # Build readable network options for dropdown: (id_int, label_str)
        networks_df = st.session_state.nets_df.copy()
        opts = []
        if not networks_df.empty:
            for _, r in networks_df.iterrows():
                try:
                    nid = int(r["id"])
                except Exception:
                    continue
                name = str(r.get("name","")).strip() or "net"
                cidr = str(r.get("cidr","")).strip()
                label = f"{nid} — {name}" + (f" — {cidr}" if cidr else " — (no CIDR)")
                if bool(r.get("is_mgmt", False)):
                    label += " [MGMT]"
                opts.append((nid, label))
        opts.sort(key=lambda x: x[0])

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
                    node["label"] = st.text_input("Name suffix / label", value=node.get("label",""), key=f"node_lbl_{st.session_state.asset_sel}_{ni}")
                with r1:
                    node["id_first_replica"] = st.number_input("Node ID (first replica)", min_value=0, value=int(node.get("id_first_replica",1000)), step=1, key=f"node_id_{st.session_state.asset_sel}_{ni}")
                with r2:
                    node["include_node_name"] = st.checkbox("Include node_name", value=bool(node.get("include_node_name",True)), key=f"node_incname_{st.session_state.asset_sel}_{ni}")
                with r3:
                    if st.button("Remove node", key=f"node_rm_{st.session_state.asset_sel}_{ni}"):
                        asset["nodes"].pop(ni); st.rerun()

                o1, o2, _ = st.columns(3)
                with o1:
                    node["type"] = st.text_input("node.type", value=node.get("type","compute_node"), key=f"node_type_{st.session_state.asset_sel}_{ni}")
                    node["nameBase"] = st.text_input("node.nameBase", value=node.get("nameBase","node"), key=f"node_namebase_{st.session_state.asset_sel}_{ni}")
                    node["tags"] = st.text_input("node.tags (; separated)", value=node.get("tags","designed"), key=f"node_tags_{st.session_state.asset_sel}_{ni}")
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
                        fam["family"] = st.text_input("Name", value=fam.get("family",""),
                                                      key=f"fam_name_{st.session_state.asset_sel}_{ni}_{fi}")
                    with f2:
                        choice = st.selectbox(
                            "Bind network (existing)",
                            options=[("", "—")] + opts,
                            index=0,
                            format_func=lambda t: t[1] if isinstance(t, tuple) else "—",
                            key=f"fam_selnet_{st.session_state.asset_sel}_{ni}_{fi}"
                        )
                        manual = st.text_input(
                            "OR manual network ID (int)",
                            value=str(fam.get("network_id","")),
                            key=f"fam_manualnet_{st.session_state.asset_sel}_{ni}_{fi}"
                        )
                        if manual.strip().isdigit():
                            fam["network_id"] = int(manual)
                        else:
                            fam["network_id"] = choice[0] if isinstance(choice, tuple) and choice[0] != "" else ""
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

    with right:
        st.markdown("### Summary / Apply")
        total_nodes = sum(len(a["nodes"]) * int(a["replicas"]) for a in st.session_state.assets)
        total_ifaces = 0; ref_nets = set()
        for a in st.session_state.assets:
            per_asset_if = sum(sum(int(f["count"]) for f in n["ifaces"]) for n in a["nodes"])
            total_ifaces += per_asset_if * int(a["replicas"])
            for n in a["nodes"]:
                for f in n["ifaces"]:
                    if f.get("network_id") != "":
                        ref_nets.add(int(f["network_id"]))
        st.write(f"Assets: **{len(st.session_state.assets)}**  |  Nodes: **{total_nodes}**  |  Interfaces: **{total_ifaces}**")

        mode = st.selectbox("Apply mode", ["Replace", "Append"], index=0)

        cA, cB = st.columns(2)
        if cA.button("✅ Apply selected asset"):
            _apply_assets(mode=mode, only_index=st.session_state.asset_sel)
        if cB.button("✅ Apply ALL assets"):
            _apply_assets(mode=mode, only_index=None)

# ---------------- internal apply ----------------

def _apply_assets(mode: str, only_index: int | None):
    # Reset or keep allocation
    if mode == "Replace":
        st.session_state.nodes_df = pd.DataFrame(columns=NODE_HEADERS)
        st.session_state.ifaces_df = pd.DataFrame(columns=IFACE_HEADERS)
        reset_allocation(st.session_state)
        # Reset the global non-MGMT allocator pointer for deterministic runs
        if "global_nonmgmt_next_id" in st.session_state:
            del st.session_state["global_nonmgmt_next_id"]

    # Rebuild IP pools (in case networks changed)
    build_ip_pools(st.session_state.nets_df, st.session_state)

    # prefix lookup
    prefix_lookup = {}
    if not st.session_state.nets_df.empty:
        for _, r in st.session_state.nets_df.iterrows():
            try:
                prefix_lookup[int(r["id"])] = prefix_len(str(r.get("cidr","") or ""), 24)
            except Exception:
                pass

    # MGMT IDs
    MGMT_IDS = set()
    if not st.session_state.nets_df.empty:
        for _, r in st.session_state.nets_df.iterrows():
            if bool(r.get("is_mgmt", False)):
                try: MGMT_IDS.add(int(r["id"]))
                except: pass

    # Init global allocator
    _init_global_nonmgmt_allocator()

    # Map for consistency in this apply pass:
    # (asset_index, replica_index, source_net_id) -> effective_new_id
    per_apply_mapping = {}

    # Which assets are being applied in this run?
    if only_index is None:
        asset_indices = list(range(len(st.session_state.assets)))
    else:
        asset_indices = [only_index]
    first_asset_in_apply = min(asset_indices) if asset_indices else 0

    node_rows, iface_rows = [], []
    mac_base = "52:54:00:00:00:01"

    # legacy stride precompute (used ONLY if global uniqueness is OFF)
    replicas_prefix_sum = []
    running = 0
    for i, a in enumerate(st.session_state.assets):
        replicas_prefix_sum.append(running)
        try:
            running += int(a.get("replicas", 1))
        except Exception:
            running += 1

    for a_idx in asset_indices:
        aset = st.session_state.assets[a_idx]
        asset_label = aset.get("label","Asset")
        replicas = int(aset.get("replicas", 1))
        ids_first = [int(n["id_first_replica"]) for n in aset["nodes"]]
        stride = safe_replica_offset(ids_first)

        append_suffix = bool(aset.get("append_asset_index_to_name", True))
        suffix_tmpl  = aset.get("suffix_template", "-{asset_label}{replica}")

        global_unique = bool(aset.get("global_unique_non_mgmt_ids", True))
        remap_flag    = bool(aset.get("remap_non_mgmt_ids", True))
        id_stride     = int(aset.get("network_id_stride", 1))
        remap_across_assets = bool(aset.get("remap_across_assets", True))
        replicas_before = replicas_prefix_sum[a_idx] if (remap_across_assets and not global_unique) else 0

        for r in range(1, replicas+1):
            for n_idx, node in enumerate(aset["nodes"]):
                node_id = int(node["id_first_replica"]) + ((r-1)*stride)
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

                    # Compute effective net id:
                    if fam_nid != "" and isinstance(fam_nid, int):
                        if fam_nid in MGMT_IDS:
                            # MGMT: keep ID fixed
                            net_id_eff = fam_nid
                        else:
                            if global_unique:
                                # RULE:
                                # - If this is the FIRST asset being applied in this run AND replica==1,
                                #   then use the EXISTING base ID (NO auto-create). This covers your case (1).
                                # - Otherwise (replicas>1 OR other assets), allocate a fresh global ID
                                #   and auto-create if needed. This covers your duplication case (2).
                                if (a_idx == first_asset_in_apply) and (r == 1):
                                    # ensure base exists (no-op if already there)
                                    net_id_eff = ensure_network_exists(fam_nid, source_id=fam_nid,
                                                                       MGMT_IDS=MGMT_IDS,
                                                                       prefix_lookup=prefix_lookup)
                                else:
                                    map_key = (a_idx, r, fam_nid)
                                    if map_key not in per_apply_mapping:
                                        new_id = _alloc_global_nonmgmt_id()
                                        net_id_eff = ensure_network_exists(new_id, source_id=fam_nid,
                                                                           MGMT_IDS=MGMT_IDS,
                                                                           prefix_lookup=prefix_lookup)
                                        per_apply_mapping[map_key] = net_id_eff
                                    else:
                                        net_id_eff = per_apply_mapping[map_key]
                            else:
                                # Legacy stride policy
                                k = (r - 1)
                                if remap_across_assets:
                                    k += replicas_before
                                net_id_eff = fam_nid + (k * id_stride) if remap_flag else fam_nid
                                net_id_eff = ensure_network_exists(net_id_eff, source_id=fam_nid,
                                                                   MGMT_IDS=MGMT_IDS,
                                                                   prefix_lookup=prefix_lookup)
                    else:
                        net_id_eff = fam_nid  # "", no network

                    if base not in base_ctr:
                        base_ctr[base] = 0

                    for _ in range(cnt):
                        if_name = f"{base}{base_ctr[base]}"; base_ctr[base] += 1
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
                        mac_val = inc_mac("52:54:00:00:00:01", st.session_state.mac_counter)
                        st.session_state.mac_counter += 1
                        iface_rows.append([node_id, node_name if include_node_name else "", if_name, net_id_eff, ip_val, mac_val])

    st.session_state.nodes_df  = add_rows(st.session_state.nodes_df, node_rows, NODE_HEADERS)
    st.session_state.ifaces_df = add_rows(st.session_state.ifaces_df, iface_rows, IFACE_HEADERS)
    st.success(f"Generated: {len(node_rows)} node(s), {len(iface_rows)} interface(s).")

# Helper inside this module (uses closures above)
def ensure_network_exists(effective_id: int, source_id: int | None, MGMT_IDS: set, prefix_lookup: dict[int,int]):
    """
    If 'effective_id' is absent in nets_df, create it:
      - Unique ID (prefer effective_id if free, else next free).
      - First non-overlapping CIDR based on source's CIDR (or default).
      - Copy reserves/type/name if available.
      - Warn if source is MGMT.
    Returns the final existing/created ID (int).
    """
    df = st.session_state.nets_df

    # Already present?
    if df is not None and not df.empty:
        try:
            if int(effective_id) in df["id"].astype(int).values:
                return int(effective_id)
        except Exception:
            pass

    # Existing CIDRs
    existing_cidrs = []
    if df is not None and not df.empty and "cidr" in df.columns:
        existing_cidrs = [str(c) for c in df["cidr"].fillna("").tolist() if str(c)]

    # Source row (optional)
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
    base_name = src_row.get("name", "net")            if src_row is not None else "net"

    # Warning if MGMT used as template
    if source_id is not None and source_id in MGMT_IDS:
        st.warning(
            f"Replica mapping used MGMT source id={source_id}. "
            f"MGMT IDs stay fixed; auto-created networks use the MGMT CIDR as a template only.",
            icon="⚠️"
        )

    # Next non-overlapping CIDR
    try:
        new_cidr = first_non_overlapping_cidr(template_cidr, existing_cidrs, start_offset=1)
    except Exception:
        new_cidr = first_non_overlapping_cidr("10.100.0.0/24", existing_cidrs, start_offset=0)

    # Decide ID + name
    new_id = next_free_network_id(df, prefer_id=int(effective_id))
    new_name = f"{base_name}_{new_id}"

    # Build new row
    new_row = {
        "id": new_id,
        "name": new_name,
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

    # Append + update pools immediately
    st.session_state.nets_df = pd.concat([st.session_state.nets_df, pd.DataFrame([new_row])], ignore_index=True)
    build_ip_pools(st.session_state.nets_df, st.session_state)

    # update prefix lookup for new id
    try:
        prefix_lookup[int(new_id)] = prefix_len(new_cidr, 24)
    except Exception:
        pass

    st.info(f"Auto-created network id={new_id} cidr={new_cidr} (template id={source_id})")
    return int(new_id)

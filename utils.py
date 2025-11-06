# app/ui/preview.py
import streamlit as st
import graphviz
import pandas as pd
import math

from app.utils.ip import sanitize_label

# ---------------- helpers ----------------

def _asset_labels():
    return sorted({a.get("label", "Asset") for a in st.session_state.assets})

def _parse_asset_from_description(desc: str) -> str:
    if not isinstance(desc, str):
        return ""
    try:
        if "asset=" not in desc:
            return ""
        return desc.split("asset=", 1)[1].split(";", 1)[0]
    except Exception:
        return ""

def _to_bool(v) -> bool:
    if isinstance(v, bool):
        return v
    if v is None:
        return False
    return str(v).strip().lower() in ("1", "true", "t", "yes", "y")

def _to_int_or_none(v):
    if v is None:
        return None
    try:
        if isinstance(v, float) and math.isnan(v):
            return None
    except Exception:
        pass
    s = str(v).strip()
    if s == "":
        return None
    if s.lstrip("-").isdigit():
        try:
            return int(s)
        except Exception:
            return None
    return None

def _nets_lookup():
    nets_df = st.session_state.nets_df
    nets, mgmt_ids = {}, set()
    if not nets_df.empty:
        for _, r in nets_df.iterrows():
            nid = _to_int_or_none(r.get("id"))
            if nid is None:
                continue
            name = (r.get("name") or "net")
            cidr = (r.get("cidr") or "")
            is_mgmt = _to_bool(r.get("is_mgmt", False))
            nets[nid] = {"label": f"{name}\\n{cidr}", "is_mgmt": is_mgmt}
            if is_mgmt:
                mgmt_ids.add(nid)
    return nets, mgmt_ids

def _clean_ifaces(df: pd.DataFrame) -> pd.DataFrame:
    """Keep only rows with numeric networkId; drop exact dup rows."""
    if df.empty:
        return df.copy()
    df2 = df.copy()
    df2["networkId"] = df2["networkId"].apply(_to_int_or_none)
    df2 = df2[df2["networkId"].notnull()].copy()
    df2["name"] = df2["name"].astype(str)
    return df2.drop_duplicates(subset=["node_id", "name", "networkId"])

def _filter_by_asset_strict(nodes_df: pd.DataFrame, ifaces_df: pd.DataFrame, asset_choice: str):
    """
    Strict asset filter:
    - Determine sanitized target from human choice.
    - Filter nodes by parsing 'description' → asset=<sanitized>.
    - INNER JOIN interfaces with nodes on node_id=id, then filter by node's asset.
    This prevents leakage when node_id values are reused across assets.
    """
    if asset_choice == "All Assets":
        # still return ifaces joined with nodes for stable downstream fields
        nodes_with_asset = nodes_df.copy()
        nodes_with_asset["asset_san"] = nodes_with_asset["description"].apply(_parse_asset_from_description)
        ifaces_join = ifaces_df.merge(
            nodes_with_asset[["id", "asset_san"]],
            left_on="node_id", right_on="id", how="inner"
        )
        return nodes_with_asset, ifaces_join

    human = asset_choice
    target = sanitize_label(human)

    nodes_with_asset = nodes_df.copy()
    nodes_with_asset["asset_san"] = nodes_with_asset["description"].apply(_parse_asset_from_description)
    nodes_f = nodes_with_asset[nodes_with_asset["asset_san"] == target].copy()

    # join ifaces → nodes, then filter by asset
    ifaces_join = ifaces_df.merge(
        nodes_with_asset[["id", "asset_san"]],
        left_on="node_id", right_on="id", how="inner"
    )
    ifaces_f = ifaces_join[ifaces_join["asset_san"] == target].copy()

    return nodes_f, ifaces_f

# ---------------- main ----------------

def render_preview_tab():
    st.subheader("Topology Preview")

    nodes_df  = st.session_state.nodes_df
    ifaces_df = st.session_state.ifaces_df
    nets_df   = st.session_state.nets_df

    if nodes_df.empty or ifaces_df.empty or nets_df.empty:
        st.info("Generate nodes + interfaces (Apply) to see the preview.")
        return

    # UI: asset dropdown (human labels)
    asset_choice = st.selectbox(
        "Asset",
        options=["All Assets"] + _asset_labels(),
        index=0,
        help="Show a single asset or all assets."
    )

    # Clean interfaces early (drop blank/NaN networkId, dedupe)
    ifaces_clean = _clean_ifaces(ifaces_df)

    # Strict filter by asset using join with nodes (prevents cross-asset leakage)
    nodes_f, ifaces_f = _filter_by_asset_strict(nodes_df, ifaces_clean, asset_choice)

    nets, mgmt_ids_all = _nets_lookup()

    # Which MGMT rails are actually used in this filtered view?
    used_mgmt_ids = set()
    if not ifaces_f.empty:
        for _, irow in ifaces_f.iterrows():
            nid = _to_int_or_none(irow.get("networkId"))
            if nid is not None and nid in mgmt_ids_all:
                used_mgmt_ids.add(nid)

    # Graph
    dot = graphviz.Digraph(engine="dot")
    dot.attr(rankdir="LR")
    dot.attr("graph", splines="spline", pad="0.1", nodesep="0.28", ranksep="0.4")
    dot.attr("node", fontname="Helvetica", fontsize="10")
    dot.attr("edge", fontsize="9")

    # Group nodes by asset_san (from nodes_f)
    by_asset = {}
    for _, n in nodes_f.iterrows():
        key = n.get("asset_san") or "asset"
        by_asset.setdefault(key, []).append(n)

    # Draw only used MGMT rails
    rail_color = "#E8FFF0"
    for nid in sorted(used_mgmt_ids):
        meta = nets.get(nid, {"label": f"id={nid}", "is_mgmt": True})
        dot.node(f"rail_{nid}",
                 label=f"{meta['label']}\\n(id={nid})",
                 shape="box", style="filled,rounded", fillcolor=rail_color)

    # Map sanitized → human label for cluster title
    human_by_san = {}
    for a in st.session_state.assets:
        human_by_san[sanitize_label(a.get("label", "Asset"))] = a.get("label", "Asset")

    # Render each asset cluster
    for asset_san, node_rows in by_asset.items():
        display_label = human_by_san.get(asset_san, asset_san)

        with dot.subgraph(name=f"cluster_{asset_san}") as c:
            c.attr(label=display_label, style="rounded", color="#C9D4FF")
            c.attr(fontsize="12", labelloc="t")

            node_ids = {int(n["id"]) for n in node_rows}

            # Interfaces (already joined with nodes, filtered by asset)
            if_this = ifaces_f[ifaces_f["node_id"].isin(node_ids)].copy()

            # Local non-mgmt nets actually used by these interfaces (no leakage)
            local_nonmgmt = set()
            for _, irow in if_this.iterrows():
                nid = _to_int_or_none(irow.get("networkId"))
                if nid is not None and (nid in nets) and (nid not in mgmt_ids_all):
                    local_nonmgmt.add(nid)

            for nid in sorted(local_nonmgmt):
                meta = nets[nid]
                c.node(f"asset_{asset_san}_net_{nid}",
                       label=f"{meta['label']}\\n(id={nid})",
                       shape="ellipse", style="filled", fillcolor="#F6F6F6")

            # Nodes + iface diamonds
            for n in node_rows:
                node_id = int(n["id"])
                node_name = n["name"]
                tmpl = n.get("templateName","")
                c.node(f"node_{node_id}", label=f"{node_name}\\n{tmpl}",
                       shape="box", style="filled,rounded", fillcolor="#DDF2FF")

                n_if = if_this[if_this["node_id"] == node_id].copy()
                if not n_if.empty:
                    n_if = n_if.sort_values(by=["name", "networkId"])

                for idx, (_, irow) in enumerate(n_if.iterrows()):
                    iface_name = str(irow.get("name", "") or "")
                    net_id = _to_int_or_none(irow.get("networkId"))
                    is_mgmt = (net_id in mgmt_ids_all)
                    iface_color = "#E4FFE4" if is_mgmt else "#FFEFD6"

                    iface_node_id = f"iface_{node_id}_{idx}"
                    c.node(
                        iface_node_id, label=iface_name,
                        shape="diamond", style="filled",
                        fillcolor=iface_color, fontsize="8",
                        width="0.25", height="0.25"
                    )
                    c.edge(f"node_{node_id}", iface_node_id, arrowhead="none")

                    # Connect strictly by numeric networkId
                    if net_id is not None and net_id in nets:
                        if is_mgmt:
                            if net_id in used_mgmt_ids:
                                dot.edge(iface_node_id, f"rail_{net_id}", arrowhead="none")
                        else:
                            if net_id in local_nonmgmt:
                                c.edge(iface_node_id, f"asset_{asset_san}_net_{net_id}", arrowhead="none")

    st.graphviz_chart(dot, use_container_width=True)

    st.caption(
        "Legend: 🟩 green ◇ = MGMT interface, 🟧 orange ◇ = non-MGMT interface, "
        "rounded box = Asset/Node, ellipse = non-MGMT network, right boxes = MGMT rails."
    )

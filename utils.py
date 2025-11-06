# app/ui/preview.py
import streamlit as st
import graphviz
import pandas as pd
import math

# Use the same sanitizer as generation so labels match exactly
from app.utils.ip import sanitize_label


# ---------- helpers ----------

def _asset_labels():
    """Show human labels from session assets (unsanitized), but filter using sanitized form."""
    return sorted({a.get("label", "Asset") for a in st.session_state.assets})

def _parse_asset_from_description(desc: str) -> str:
    """
    description looks like: 'asset=<sanitized_label>;replica=<n>'
    Return the *sanitized* asset label or '' if not found.
    """
    if not isinstance(desc, str):
        return ""
    try:
        if "asset=" not in desc:
            return ""
        part = desc.split("asset=", 1)[1]
        return part.split(";", 1)[0]
    except Exception:
        return ""

def _to_bool(v) -> bool:
    if isinstance(v, bool):
        return v
    if v is None:
        return False
    s = str(v).strip().lower()
    return s in ("1", "true", "yes", "y", "t")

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
    """Return dict of netId -> {label,is_mgmt} and the mgmt id set."""
    nets_df = st.session_state.nets_df
    nets = {}
    mgmt_ids = set()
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
    """Keep only rows with a valid int networkId; drop duplicates on (node_id, name, networkId)."""
    if df.empty:
        return df.copy()
    df2 = df.copy()
    df2["networkId"] = df2["networkId"].apply(_to_int_or_none)
    df2 = df2[df2["networkId"].notnull()].copy()
    df2["name"] = df2["name"].astype(str)
    df2 = df2.drop_duplicates(subset=["node_id", "name", "networkId"])
    return df2

def _filter_by_asset(nodes_df: pd.DataFrame, ifaces_df: pd.DataFrame, asset_label_or_all: str):
    """
    Filter by asset selection. User picks human label; we filter by its SANITIZED form in description.
    If 'All Assets', return as-is.
    """
    if asset_label_or_all == "All Assets":
        return nodes_df.copy(), ifaces_df.copy()

    human = asset_label_or_all
    sanitized_target = sanitize_label(human)

    # Parse asset (sanitized) out of description for every node
    tmp = nodes_df.copy()
    tmp["asset_sanitized"] = tmp["description"].apply(_parse_asset_from_description)
    mask = tmp["asset_sanitized"] == sanitized_target
    nodes_f = tmp[mask].drop(columns=["asset_sanitized"])
    node_ids = set(nodes_f["id"].tolist())
    ifaces_f = ifaces_df[ifaces_df["node_id"].isin(node_ids)].copy()
    return nodes_f, ifaces_f


# ---------- main ----------

def render_preview_tab():
    st.subheader("Topology Preview")

    nodes_df  = st.session_state.nodes_df
    ifaces_df = st.session_state.ifaces_df
    nets_df   = st.session_state.nets_df

    if nodes_df.empty or ifaces_df.empty or nets_df.empty:
        st.info("Generate nodes + interfaces (Apply) to see the preview.")
        return

    # Minimal control: asset filter (human labels)
    asset_choice = st.selectbox(
        "Asset",
        options=["All Assets"] + _asset_labels(),
        index=0,
        help="Show a single asset or all assets."
    )

    # Clean/normalize interfaces early
    ifaces_df_clean = _clean_ifaces(ifaces_df)

    # Filter by asset using sanitized label from description
    nodes_f, ifaces_f = _filter_by_asset(nodes_df, ifaces_df_clean, asset_choice)

    nets, mgmt_ids_all = _nets_lookup()

    # Determine which MGMT rails are actually used in the filtered view
    used_mgmt_ids = set()
    if not ifaces_f.empty:
        for _, irow in ifaces_f.iterrows():
            nid = _to_int_or_none(irow.get("networkId"))
            if nid is not None and nid in mgmt_ids_all:
                used_mgmt_ids.add(nid)

    # Graph settings
    dot = graphviz.Digraph(engine="dot")
    dot.attr(rankdir="LR")
    dot.attr("graph", splines="spline", pad="0.1", nodesep="0.28", ranksep="0.4")
    dot.attr("node", fontname="Helvetica", fontsize="10")
    dot.attr("edge", fontsize="9")

    # Group nodes by asset (we re-parse to be 100% consistent)
    by_asset = {}
    for _, n in nodes_f.iterrows():
        asset_san = _parse_asset_from_description(n.get("description", ""))
        # Use sanitized label as key; show humanized in title by reverse lookup if desired
        by_asset.setdefault(asset_san or "asset", []).append(n)

    # Draw only the MGMT rails that are USED in this filtered view
    rail_color = "#E8FFF0"
    for nid in sorted(used_mgmt_ids):
        meta = nets.get(nid, {"label": f"id={nid}", "is_mgmt": True})
        dot.node(f"rail_{nid}",
                 label=f"{meta['label']}\\n(id={nid})",
                 shape="box", style="filled,rounded", fillcolor=rail_color)

    # Build a mapping from sanitized label -> display label (first match)
    human_label_by_san = {}
    for a in st.session_state.assets:
        human = a.get("label", "Asset")
        human_label_by_san[sanitize_label(human)] = human

    # Draw each asset cluster
    for asset_san, node_rows in by_asset.items():
        display_label = human_label_by_san.get(asset_san, asset_san)

        with dot.subgraph(name=f"cluster_{asset_san}") as c:
            c.attr(label=display_label, style="rounded", color="#C9D4FF")
            c.attr(fontsize="12", labelloc="t")

            node_ids = {int(n["id"]) for n in node_rows}
            # Interfaces for this asset's nodes (already clean)
            ifaces_this = ifaces_f[ifaces_f["node_id"].isin(node_ids)].copy()

            # local non-mgmt networks actually used by this asset
            local_nonmgmt = set()
            for _, irow in ifaces_this.iterrows():
                nid = _to_int_or_none(irow.get("networkId"))
                if nid is None:
                    continue
                if (nid not in mgmt_ids_all) and (nid in nets):
                    local_nonmgmt.add(nid)

            # render only the non-mgmt nets ACTUALLY referenced by its interfaces
            for nid in sorted(local_nonmgmt):
                meta = nets[nid]
                c.node(f"asset_{asset_san}_net_{nid}",
                       label=f"{meta['label']}\\n(id={nid})",
                       shape="ellipse", style="filled", fillcolor="#F6F6F6")

            # nodes + interfaces
            for n in node_rows:
                node_id = int(n["id"])
                node_name = n["name"]
                tmpl = n.get("templateName","")
                c.node(f"node_{node_id}", label=f"{node_name}\\n{tmpl}",
                       shape="box", style="filled,rounded", fillcolor="#DDF2FF")

                # interfaces for this node (already de-duped)
                n_if = ifaces_this[ifaces_this["node_id"] == node_id].copy()
                if not n_if.empty:
                    n_if = n_if.sort_values(by=["name", "networkId"])

                for idx, (_, irow) in enumerate(n_if.iterrows()):
                    iface_name = str(irow.get("name", "") or "")
                    net_id = _to_int_or_none(irow.get("networkId"))

                    is_mgmt_iface = (net_id in mgmt_ids_all)
                    iface_color = "#E4FFE4" if is_mgmt_iface else "#FFEFD6"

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
                        if is_mgmt_iface:
                            # to shared MGMT rail (drawn only if used in this filtered view)
                            if net_id in used_mgmt_ids:
                                dot.edge(iface_node_id, f"rail_{net_id}", arrowhead="none")
                        else:
                            # to local ellipse (only if this asset actually uses it)
                            if net_id in local_nonmgmt:
                                c.edge(iface_node_id, f"asset_{asset_san}_net_{net_id}", arrowhead="none")

    st.graphviz_chart(dot, use_container_width=True)

    # Minimal legend
    st.caption(
        "Legend: 🟩 green ◇ = MGMT interface, 🟧 orange ◇ = non-MGMT interface, "
        "rounded box = Asset/Node, ellipse = non-MGMT network, right boxes = MGMT rails."
    )

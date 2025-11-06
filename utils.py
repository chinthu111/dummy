# app/ui/preview.py
import streamlit as st
import graphviz
import pandas as pd

# --- helpers --------------------------------------------------------------

def _asset_labels():
    return sorted({a.get("label", "Asset") for a in st.session_state.assets})

def _filter_by_asset(nodes_df: pd.DataFrame, ifaces_df: pd.DataFrame, asset_label: str | None):
    if not asset_label or asset_label == "All Assets":
        return nodes_df, ifaces_df
    # nodes_df.description contains "asset=<label>;replica=<n>"
    mask = nodes_df["description"].str.contains(f"asset={asset_label}", na=False)
    nodes_f = nodes_df[mask].copy()
    node_ids = set(nodes_f["id"].tolist())
    ifaces_f = ifaces_df[ifaces_df["node_id"].isin(node_ids)].copy()
    return nodes_f, ifaces_f

def _to_bool(v) -> bool:
    """
    Robust truthiness for values coming from CSV/DF:
    True/1/'true'/'True'/'1'/'yes'/'y' -> True
    False/0/'false'/'False'/'0'/'no'/'n' or empty -> False
    """
    if isinstance(v, bool):
        return v
    if v is None:
        return False
    s = str(v).strip().lower()
    return s in ("1", "true", "yes", "y", "t")

def _nets_lookup():
    nets_df = st.session_state.nets_df
    nets = {}
    mgmt_ids = set()
    if not nets_df.empty:
        for _, r in nets_df.iterrows():
            try:
                nid = int(r["id"])
            except Exception:
                continue
            label = f'{r.get("name","net")}\\n{r.get("cidr","") or ""}'
            is_mgmt = _to_bool(r.get("is_mgmt", False))
            nets[nid] = {"label": label, "is_mgmt": is_mgmt}
            if is_mgmt:
                mgmt_ids.add(nid)
    return nets, mgmt_ids

# --- main ----------------------------------------------------------------

def render_preview_tab():
    st.subheader("Topology Preview")

    nodes_df  = st.session_state.nodes_df
    ifaces_df = st.session_state.ifaces_df
    nets_df   = st.session_state.nets_df

    if nodes_df.empty or ifaces_df.empty or nets_df.empty:
        st.info("Generate nodes + interfaces (Apply) to see the preview.")
        return

    # Minimal control: asset filter
    asset_choice = st.selectbox(
        "Asset",
        options=["All Assets"] + _asset_labels(),
        index=0,
        help="Filter the view to a single asset or show all."
    )

    nodes_f, ifaces_f = _filter_by_asset(nodes_df, ifaces_df, None if asset_choice == "All Assets" else asset_choice)
    nets, mgmt_ids_all = _nets_lookup()

    # Determine which MGMT rails are actually used in the filtered view
    used_mgmt_ids = set()
    if not ifaces_f.empty:
        for _, irow in ifaces_f.iterrows():
            try:
                nid = int(irow["networkId"])
            except Exception:
                continue
            if nid in mgmt_ids_all:
                used_mgmt_ids.add(nid)

    # Graph settings (simple + readable)
    dot = graphviz.Digraph(engine="dot")
    dot.attr(rankdir="LR")
    dot.attr("graph", splines="spline", pad="0.1", nodesep="0.28", ranksep="0.4")
    dot.attr("node", fontname="Helvetica", fontsize="10")
    dot.attr("edge", fontsize="9")

    # Group nodes by asset label (from description)
    by_asset = {}
    for _, n in nodes_f.iterrows():
        desc = str(n.get("description",""))
        label = "Asset"
        if "asset=" in desc:
            try:
                label = desc.split("asset=")[1].split(";")[0]
            except Exception:
                pass
        by_asset.setdefault(label, []).append(n)

    # Draw only the MGMT rails that are USED in this filtered view
    rail_color = "#E8FFF0"
    for nid in sorted(used_mgmt_ids):
        meta = nets.get(nid, {"label": f"id={nid}", "is_mgmt": True})
        dot.node(f"rail_{nid}",
                 label=f"{meta['label']}\\n(id={nid})",
                 shape="box", style="filled,rounded", fillcolor=rail_color)

    # Draw each asset cluster
    for asset_label, node_rows in by_asset.items():
        with dot.subgraph(name=f"cluster_{asset_label}") as c:
            c.attr(label=asset_label, style="rounded", color="#C9D4FF")
            c.attr(fontsize="12", labelloc="t")

            # local non-mgmt networks used in this asset
            node_ids = {int(n["id"]) for n in node_rows}
            ifaces_this = ifaces_f[ifaces_f["node_id"].isin(node_ids)]

            local_nonmgmt = set()
            for _, irow in ifaces_this.iterrows():
                try:
                    nid = int(irow["networkId"])
                except Exception:
                    continue
                # Non-mgmt if NOT in mgmt set
                if nid not in mgmt_ids_all and nid in nets:
                    local_nonmgmt.add(nid)

            for nid in sorted(local_nonmgmt):
                meta = nets[nid]
                c.node(f"asset_{asset_label}_net_{nid}",
                       label=f"{meta['label']}\\n(id={nid})",
                       shape="ellipse", style="filled", fillcolor="#F6F6F6")

            # nodes + interfaces
            for n in node_rows:
                node_id = int(n["id"])
                node_name = n["name"]
                tmpl = n.get("templateName","")
                c.node(f"node_{node_id}", label=f"{node_name}\\n{tmpl}",
                       shape="box", style="filled,rounded", fillcolor="#DDF2FF")

                # this node's interfaces
                n_if = ifaces_this[ifaces_this["node_id"] == node_id]
                idx = 0
                for _, irow in n_if.iterrows():
                    iface_name = irow.get("name", "")
                    try:
                        net_id = int(irow["networkId"])
                    except Exception:
                        net_id = None

                    # Interface diamond color: MGMT green, non-MGMT orange
                    is_mgmt_iface = (net_id in mgmt_ids_all)
                    iface_color = "#E4FFE4" if is_mgmt_iface else "#FFEFD6"

                    iface_node_id = f"iface_{node_id}_{idx}"
                    idx += 1
                    c.node(
                        iface_node_id, label=str(iface_name),
                        shape="diamond", style="filled",
                        fillcolor=iface_color, fontsize="8",
                        width="0.25", height="0.25"
                    )
                    c.edge(f"node_{node_id}", iface_node_id, arrowhead="none")

                    # connect to rail or local ellipse (only if present)
                    if net_id is not None and net_id in nets:
                        if is_mgmt_iface:
                            if net_id in used_mgmt_ids:
                                dot.edge(iface_node_id, f"rail_{net_id}", arrowhead="none")
                        else:
                            # ensure the local ellipse node exists
                            c.edge(iface_node_id, f"asset_{asset_label}_net_{net_id}", arrowhead="none")

    st.graphviz_chart(dot, use_container_width=True)

    # Minimal legend
    st.caption(
        "Legend: 🟩 green ◇ = MGMT interface, 🟧 orange ◇ = non-MGMT interface, "
        "rounded box = Asset/Node, ellipse = non-MGMT network, right boxes = MGMT rails."
    )

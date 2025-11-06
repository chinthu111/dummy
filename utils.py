import streamlit as st
import graphviz
import pandas as pd

def _collect_asset_labels():
    return sorted({a.get("label", "Asset") for a in st.session_state.assets})

def _filter_by_asset(nodes_df: pd.DataFrame, ifaces_df: pd.DataFrame, asset_label: str | None):
    if not asset_label or asset_label == "All Assets":
        return nodes_df, ifaces_df
    mask = nodes_df["description"].str.contains(f"asset={asset_label}", na=False)
    nodes_f = nodes_df[mask].copy()
    node_ids = set(nodes_f["id"].tolist())
    ifaces_f = ifaces_df[ifaces_df["node_id"].isin(node_ids)].copy()
    return nodes_f, ifaces_f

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
            is_mgmt = bool(r.get("is_mgmt", False))
            nets[nid] = {"label": label, "is_mgmt": is_mgmt}
            if is_mgmt:
                mgmt_ids.add(nid)
    return nets, mgmt_ids

def _asset_index_by_label(label: str):
    for idx, a in enumerate(st.session_state.assets):
        if a.get("label","Asset") == label:
            return idx
    return None

def render_preview_tab():
    st.subheader("Topology Preview")

    nodes_df  = st.session_state.nodes_df
    ifaces_df = st.session_state.ifaces_df
    nets_df   = st.session_state.nets_df
    assets    = st.session_state.assets

    if nodes_df.empty or ifaces_df.empty or nets_df.empty:
        st.info("Generate nodes + interfaces (Apply) to see the preview.")
        return

    # --- Controls
    asset_labels = _collect_asset_labels()
    c1, c2 = st.columns([2, 2])
    with c1:
        selected_asset = st.selectbox(
            "Asset filter",
            options=["All Assets"] + asset_labels,
            index=0,
            help="Choose which asset’s topology to display. ‘All Assets’ shows everything."
        )
    with c2:
        mode = st.selectbox(
            "Preview mode",
            ["Rail preview (MGMT shared)", "Classic graph"],
            help="Rail preview draws MGMT as shared rails and non-MGMT inside each asset."
        )

    # Filter data by asset selection
    nodes_f, ifaces_f = _filter_by_asset(nodes_df, ifaces_df, None if selected_asset == "All Assets" else selected_asset)

    nets_lookup, mgmt_ids = _nets_lookup()

    # --- Build graph
    dot = graphviz.Digraph(engine="dot")
    dot.attr(rankdir="LR")
    dot.attr("graph", splines="spline", pad="0.1", nodesep="0.25", ranksep="0.35")
    dot.attr("node", fontname="Helvetica", fontsize="10")
    dot.attr("edge", fontsize="9")

    # --- Draw assets as clusters
    # Group nodes by asset label from their description 'asset=LABEL;replica=X'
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

    # To render a “rail”, we’ll place MGMT networks outside clusters on the right.
    # Non-MGMT networks are per-asset and will be placed inside the cluster.

    # First: draw global MGMT rails (once)
    rail_color = "#E8FFF0"
    if mode.startswith("Rail"):
        # Create a subgraph to keep rails aligned to the right
        # (We connect with invisible edges later to stabilize layout)
        for nid, meta in nets_lookup.items():
            if nid in mgmt_ids:
                dot.node(f"rail_{nid}", label=f"{meta['label']}\\n(id={nid})",
                         shape="box", style="filled,rounded", fillcolor=rail_color)

    # Now draw each asset cluster and its contents
    for asset_label, node_rows in by_asset.items():
        with dot.subgraph(name=f"cluster_{asset_label}") as c:
            c.attr(label=asset_label, style="rounded", color="#C9D4FF")
            c.attr(fontsize="12", labelloc="t")

            # Discover non-MGMT nets referenced by this asset
            node_ids = {int(n["id"]) for n in node_rows}
            ifaces_this = ifaces_f[ifaces_f["node_id"].isin(node_ids)]
            nonmgmt_in_asset = set()
            for _, irow in ifaces_this.iterrows():
                try:
                    nid = int(irow["networkId"])
                except Exception:
                    continue
                if nid not in mgmt_ids and nid in nets_lookup:
                    nonmgmt_in_asset.add(nid)

            # Draw local non-MGMT networks inside the asset cluster
            for nid in sorted(nonmgmt_in_asset):
                meta = nets_lookup[nid]
                c.node(f"asset_{asset_label}_net_{nid}",
                       label=f"{meta['label']}\\n(id={nid})",
                       shape="ellipse", style="filled", fillcolor="#F6F6F6")

            # Draw nodes & their interface diamonds
            for n in node_rows:
                node_id = int(n["id"])
                node_name = n["name"]
                tmpl = n.get("templateName","")
                c.node(f"node_{node_id}", label=f"{node_name}\\n{tmpl}",
                       shape="box", style="filled,rounded", fillcolor="#DDF2FF")

                # Interfaces for this node
                inodes = ifaces_this[ifaces_this["node_id"] == node_id]
                # Keep iface order stable
                idx = 0
                for _, irow in inodes.iterrows():
                    iface_name = irow.get("name", "")
                    try:
                        net_id = int(irow["networkId"])
                    except Exception:
                        net_id = None

                    # Draw tiny diamond for interface, then connect node -> iface
                    iface_node_id = f"iface_{node_id}_{idx}"
                    idx += 1
                    c.node(iface_node_id, label=str(iface_name), shape="diamond",
                           style="filled", fillcolor="#FFF7E6", fontsize="8", width="0.25", height="0.25")
                    c.edge(f"node_{node_id}", iface_node_id, arrowhead="none")

                    # Connect iface to the right target network
                    if net_id is not None and net_id in nets_lookup:
                        if mode.startswith("Rail") and net_id in mgmt_ids:
                            # connect to global rail (outside cluster)
                            dot.edge(iface_node_id, f"rail_{net_id}", arrowhead="none")
                        else:
                            # connect to local (inside cluster) or classic global node
                            if mode.startswith("Rail"):
                                # local non-MGMT inside asset
                                if net_id in nonmgmt_in_asset:
                                    c.edge(iface_node_id, f"asset_{asset_label}_net_{net_id}", arrowhead="none")
                                else:
                                    # fallback if not discovered
                                    c.edge(iface_node_id, f"asset_{asset_label}_net_{net_id}", arrowhead="none")
                                    c.node(f"asset_{asset_label}_net_{net_id}",
                                           label=f"{nets_lookup[net_id]['label']}\\n(id={net_id})",
                                           shape="ellipse", style="filled", fillcolor="#F6F6F6")
                            else:
                                # classic: draw every network as a global ellipse
                                meta = nets_lookup[net_id]
                                dot.node(f"net_{net_id}", label=f"{meta['label']}\\n(id={net_id})",
                                         shape="ellipse", style="filled",
                                         fillcolor=("#C7F5C1" if meta["is_mgmt"] else "#EFEFEF"))
                                dot.edge(iface_node_id, f"net_{net_id}", arrowhead="none")

    # A little hint
    st.caption("💡 Rail preview: MGMT networks are shared rails on the right; non-MGMT networks live inside each asset cluster.")

    st.graphviz_chart(dot, use_container_width=True)

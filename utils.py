import streamlit as st
import graphviz
import pandas as pd

def render_preview_tab():
    st.subheader("Topology Preview")

    nodes_df  = st.session_state.nodes_df
    ifaces_df = st.session_state.ifaces_df
    nets_df   = st.session_state.nets_df
    assets    = st.session_state.assets

    if nodes_df.empty or ifaces_df.empty or nets_df.empty:
        st.info("Generate nodes + interfaces (Apply) to see the preview.")
        return

    # ---- Collect asset names (unique) ----
    asset_labels = sorted({a.get("label", "Asset") for a in assets})
    selected_asset = st.selectbox(
        "Select asset to preview",
        options=["All Assets"] + asset_labels,
        index=0,
        help="Choose which asset’s topology to display. ‘All Assets’ shows the entire topology."
    )

    # ---- Filter dataframes ----
    if selected_asset != "All Assets":
        # Filter by asset label present in the description or name
        mask = nodes_df["description"].str.contains(f"asset={selected_asset}", na=False)
        nodes_df = nodes_df[mask]
        node_ids = nodes_df["id"].tolist()
        ifaces_df = ifaces_df[ifaces_df["node_id"].isin(node_ids)]
    else:
        node_ids = nodes_df["id"].tolist()

    # ---- Build lookup for networks ----
    nets = {}
    for _, r in nets_df.iterrows():
        try:
            nid = int(r["id"])
        except Exception:
            continue
        label = f'{r.get("name","net")}\\n{r.get("cidr","") or ""}'
        is_mgmt = bool(r.get("is_mgmt", False))
        nets[nid] = {"label": label, "is_mgmt": is_mgmt}

    # ---- Build the graph ----
    dot = graphviz.Digraph(engine="dot")
    dot.attr(rankdir="LR")
    dot.attr("node", fontname="Helvetica")

    # Nodes (boxes)
    for _, n in nodes_df.iterrows():
        nid = f'node_{n["id"]}'
        label = f'{n["name"]}\\n{n.get("templateName","")}'
        dot.node(nid, label=label, shape="box", style="filled", fillcolor="#DDF2FF")

    # Networks (ellipses)
    for nid, meta in nets.items():
        color = "#C7F5C1" if meta["is_mgmt"] else "#EFEFEF"
        dot.node(f"net_{nid}", label=meta["label"], shape="ellipse", style="filled", fillcolor=color)

    # Edges (iface name)
    for _, i in ifaces_df.iterrows():
        try:
            n_id = int(i["node_id"])
            net_id = int(i["networkId"])
        except Exception:
            continue
        iface_label = str(i.get("name", ""))
        if n_id in node_ids:
            dot.edge(f"node_{n_id}", f"net_{net_id}", label=iface_label)

    st.graphviz_chart(dot, use_container_width=True)

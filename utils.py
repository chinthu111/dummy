import streamlit as st
import graphviz
import pandas as pd

def render_preview_tab():
    st.subheader("Topology Preview")

    nodes_df  = st.session_state.nodes_df
    ifaces_df = st.session_state.ifaces_df
    nets_df   = st.session_state.nets_df

    if nodes_df.empty or ifaces_df.empty or nets_df.empty:
        st.info("Generate nodes + interfaces (Apply) to see the preview.")
        return

    # Build lookup for networks
    nets = {}
    for _, r in nets_df.iterrows():
        try:
            nid = int(r["id"])
        except Exception:
            continue
        label = f'{r.get("name","net")}\\n{r.get("cidr","") or ""}'
        is_mgmt = bool(r.get("is_mgmt", False))
        nets[nid] = {"label": label, "is_mgmt": is_mgmt}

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
        iface_label = str(i.get("name",""))
        dot.edge(f"node_{n_id}", f"net_{net_id}", label=iface_label)

    st.graphviz_chart(dot, use_container_width=True)

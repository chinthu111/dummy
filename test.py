# app/main.py
import streamlit as st
from app.models.schema import empty_nodes_df, empty_ifaces_df, empty_networks_df, DEFAULT_ASSET
from app.ui.networks import render_networks_tab
from app.ui.design import render_design_tab
from app.ui.preview import render_preview_tab
from app.ui.json_tab import render_json_tab

def _ensure_session():
    ss = st.session_state
    ss.setdefault("nets_df", empty_networks_df())
    ss.setdefault("nodes_df", empty_nodes_df())
    ss.setdefault("ifaces_df", empty_ifaces_df())
    ss.setdefault("assets", [DEFAULT_ASSET.copy()])
    ss.setdefault("ip_pools", {})
    ss.setdefault("mac_counter", 0)
    ss.setdefault("global_nonmgmt_next_id", 1)

def _sidebar():
    with st.sidebar:
        st.header("Topology CSV Builder")
        st.caption("Define networks, design assets/nodes, preview relationships, and generate JSON.")
        st.markdown("---")
        st.markdown("**Flow**")
        st.markdown("1. Networks → Add CIDRs (IDs auto-gen).")
        st.markdown("2. Design → Assets + Nodes + Families.")
        st.markdown("3. Preview → Sanity check graph.")
        st.markdown("4. Topology JSON → Validate then generate.")
        st.markdown("---")
        st.markdown("MGMT nets are shared rails; non-MGMT remap on replicas.")

def render_csv_preview():
    st.subheader("CSV Data Preview")
    st.markdown("### Networks")
    st.dataframe(st.session_state.nets_df, use_container_width=True, hide_index=True)
    st.markdown("### Nodes")
    st.dataframe(st.session_state.nodes_df, use_container_width=True, hide_index=True)
    st.markdown("### Interfaces")
    st.dataframe(st.session_state.ifaces_df, use_container_width=True, hide_index=True)

def main():
    st.set_page_config(page_title="Topology CSV Builder", layout="wide")
    _ensure_session(); _sidebar()
    st.title("Topology CSV Builder")

    k1, k2, k3 = st.columns(3)
    k1.metric("Networks", len(st.session_state.nets_df))
    k2.metric("Nodes", len(st.session_state.nodes_df))
    k3.metric("Interfaces", len(st.session_state.ifaces_df))

    tabs = st.tabs(["Networks", "Design", "Preview", "CSV Preview", "Topology JSON"])
    with tabs[0]: render_networks_tab()
    with tabs[1]: render_design_tab()
    with tabs[2]: render_preview_tab()
    with tabs[3]: render_csv_preview()
    with tabs[4]: render_json_tab()

if __name__ == "__main__":
    main()

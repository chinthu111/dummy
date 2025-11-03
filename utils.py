# app/main.py
import streamlit as st
import pandas as pd

from app.models.schema import (
    empty_nodes_df,
    empty_ifaces_df,
    empty_networks_df,
    DEFAULT_ASSET,
)
from app.ui.networks import render_networks_tab
from app.ui.design import render_design_tab
from app.ui.preview import render_preview_tab


def _ensure_session_state():
    ss = st.session_state
    ss.setdefault("nets_df", empty_networks_df())
    ss.setdefault("nodes_df", empty_nodes_df())
    ss.setdefault("ifaces_df", empty_ifaces_df())
    ss.setdefault("assets", [DEFAULT_ASSET.copy()])
    # allocation/session helpers
    ss.setdefault("ip_pools", {})          # built by build_ip_pools()
    ss.setdefault("mac_counter", 0)        # increments per interface created
    # optional global allocator pointer (recomputed in Design apply)
    ss.setdefault("global_nonmgmt_next_id", 1)


def _sidebar_about():
    with st.sidebar:
        st.header("Topology CSV Builder")
        st.caption(
            "Design networks, build assets/nodes, and preview relationships. "
            "Use **Networks** first to define IDs and CIDRs, then **Design** to build assets, "
            "and **Preview** to visualize the result."
        )
        st.markdown("---")
        st.markdown("**Tips**")
        st.markdown("- Use tooltips (ⓘ) and inline errors for guidance.")
        st.markdown("- Mark MGMT networks in the Networks tab for stable IDs.")
        st.markdown("- In Design, first apply uses base non-MGMT IDs; duplicates allocate new IDs.")


def main():
    st.set_page_config(page_title="Topology CSV Builder", layout="wide")
    _ensure_session_state()
    _sidebar_about()

    # Top title / quick stats
    st.title("Topology CSV Builder")
    stats_cols = st.columns(3)
    with stats_cols[0]:
        st.metric("Networks", value=len(st.session_state.nets_df.index))
    with stats_cols[1]:
        st.metric("Nodes (generated)", value=len(st.session_state.nodes_df.index))
    with stats_cols[2]:
        st.metric("Interfaces (generated)", value=len(st.session_state.ifaces_df.index))

    # Tabs
    tabs = st.tabs(["Networks", "Design", "Preview"])

    with tabs[0]:
        render_networks_tab()

    with tabs[1]:
        render_design_tab()

    with tabs[2]:
        render_preview_tab()

    # Optional: simple downloads for current DataFrames (CSV)
    st.markdown("---")
    st.subheader("Downloads")
    dl1, dl2, dl3 = st.columns(3)
    with dl1:
        st.download_button(
            "Download networks.csv",
            data=st.session_state.nets_df.to_csv(index=False).encode("utf-8"),
            file_name="networks.csv",
            mime="text/csv",
            disabled=st.session_state.nets_df.empty,
        )
    with dl2:
        st.download_button(
            "Download nodes.csv",
            data=st.session_state.nodes_df.to_csv(index=False).encode("utf-8"),
            file_name="nodes.csv",
            mime="text/csv",
            disabled=st.session_state.nodes_df.empty,
        )
    with dl3:
        st.download_button(
            "Download interfaces.csv",
            data=st.session_state.ifaces_df.to_csv(index=False).encode("utf-8"),
            file_name="interfaces.csv",
            mime="text/csv",
            disabled=st.session_state.ifaces_df.empty,
        )


if __name__ == "__main__":
    main()

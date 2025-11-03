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
    """Initialize all session state variables."""
    ss = st.session_state
    ss.setdefault("nets_df", empty_networks_df())
    ss.setdefault("nodes_df", empty_nodes_df())
    ss.setdefault("ifaces_df", empty_ifaces_df())
    ss.setdefault("assets", [DEFAULT_ASSET.copy()])
    ss.setdefault("ip_pools", {})
    ss.setdefault("mac_counter", 0)
    ss.setdefault("global_nonmgmt_next_id", 1)


def _sidebar_about():
    """Static sidebar with app info and tips."""
    with st.sidebar:
        st.header("Topology CSV Builder")
        st.caption(
            "Use this app to design networks and assets, generate CSVs, "
            "and visualize topology relationships."
        )
        st.markdown("---")
        st.markdown("**Workflow**")
        st.markdown("1️⃣ Define networks and CIDRs in the **Networks** tab.  \n"
                    "2️⃣ Design your assets, nodes, and interfaces in **Design**.  \n"
                    "3️⃣ Use **Preview** for a topology diagram.  \n"
                    "4️⃣ Check and export CSVs in **CSV Preview**.")
        st.markdown("---")
        st.markdown("💡 **Tips**")
        st.markdown("- Tooltips (ⓘ) explain each field.")
        st.markdown("- MGMT networks retain IDs across assets.")
        st.markdown("- Global uniqueness keeps IPs & IDs conflict-free.")


def render_csv_preview():
    """Render the CSV preview tab."""
    st.subheader("CSV Data Preview")

    nets_df = st.session_state.nets_df
    nodes_df = st.session_state.nodes_df
    ifaces_df = st.session_state.ifaces_df

    if nets_df.empty and nodes_df.empty and ifaces_df.empty:
        st.info("No data yet — generate networks and assets first.")
        return

    st.markdown("### 🧩 Networks")
    if nets_df.empty:
        st.caption("_No networks defined._")
    else:
        st.dataframe(nets_df, use_container_width=True, hide_index=True)

    st.markdown("### 🖥️ Nodes")
    if nodes_df.empty:
        st.caption("_No nodes generated yet._")
    else:
        st.dataframe(nodes_df, use_container_width=True, hide_index=True)

    st.markdown("### 🔗 Interfaces")
    if ifaces_df.empty:
        st.caption("_No interfaces generated yet._")
    else:
        st.dataframe(ifaces_df, use_container_width=True, hide_index=True)

    st.markdown("---")
    st.subheader("⬇️ Download CSVs")

    dl1, dl2, dl3 = st.columns(3)
    with dl1:
        st.download_button(
            "Download networks.csv",
            data=nets_df.to_csv(index=False).encode("utf-8"),
            file_name="networks.csv",
            mime="text/csv",
            disabled=nets_df.empty,
        )
    with dl2:
        st.download_button(
            "Download nodes.csv",
            data=nodes_df.to_csv(index=False).encode("utf-8"),
            file_name="nodes.csv",
            mime="text/csv",
            disabled=nodes_df.empty,
        )
    with dl3:
        st.download_button(
            "Download interfaces.csv",
            data=ifaces_df.to_csv(index=False).encode("utf-8"),
            file_name="interfaces.csv",
            mime="text/csv",
            disabled=ifaces_df.empty,
        )


def main():
    st.set_page_config(page_title="Topology CSV Builder", layout="wide")
    _ensure_session_state()
    _sidebar_about()

    st.title("Topology CSV Builder")

    stats_cols = st.columns(3)
    with stats_cols[0]:
        st.metric("Networks", value=len(st.session_state.nets_df))
    with stats_cols[1]:
        st.metric("Nodes (generated)", value=len(st.session_state.nodes_df))
    with stats_cols[2]:
        st.metric("Interfaces (generated)", value=len(st.session_state.ifaces_df))

    # Main tabs
    tabs = st.tabs(["Networks", "Design", "Preview", "CSV Preview"])

    with tabs[0]:
        render_networks_tab()
    with tabs[1]:
        render_design_tab()
    with tabs[2]:
        render_preview_tab()
    with tabs[3]:
        render_csv_preview()


if __name__ == "__main__":
    main()

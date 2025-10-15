import streamlit as st
import pandas as pd
from app.models.schema import empty_nodes_df, empty_ifaces_df, empty_networks_df
from app.ui.networks import render_networks_tab
from app.ui.design import render_design_tab

st.set_page_config(page_title="Topology CSV Builder (modular)", layout="wide")

# Session init
if "nodes_df" not in st.session_state:
    st.session_state.nodes_df = empty_nodes_df()
if "ifaces_df" not in st.session_state:
    st.session_state.ifaces_df = empty_ifaces_df()
if "nets_df" not in st.session_state:
    st.session_state.nets_df = empty_networks_df()
if "assets" not in st.session_state:
    from app.models.schema import DEFAULT_ASSET
    st.session_state.assets = [DEFAULT_ASSET]
if "asset_sel" not in st.session_state:
    st.session_state.asset_sel = 0

st.title("Topology CSV Builder")
tabs = st.tabs(["Networks", "Design (Assets)", "Preview & Download"])

with tabs[0]:
    render_networks_tab()

with tabs[1]:
    render_design_tab()

with tabs[2]:
    st.subheader("Preview & Download")
    c1,c2,c3 = st.columns(3)

    def to_csv_download(df: pd.DataFrame) -> bytes:
        import io
        buf = io.StringIO()
        df.to_csv(buf, index=False)
        return buf.getvalue().encode()

    with c1:
        st.markdown("**nodes.csv**")
        st.dataframe(st.session_state.nodes_df, hide_index=True, use_container_width=True)
        c1a, c1b = st.columns(2)
        with c1a:
            st.download_button("⬇️ Download nodes.csv", data=to_csv_download(st.session_state.nodes_df),
                               file_name="nodes.csv", mime="text/csv", key="dl_nodes")
        with c1b:
            if st.button("🧹 Clear nodes preview", key="clr_nodes"):
                st.session_state.nodes_df = empty_nodes_df(); st.rerun()

    with c2:
        st.markdown("**interfaces.csv**")
        st.dataframe(st.session_state.ifaces_df, hide_index=True, use_container_width=True)
        c2a, c2b = st.columns(2)
        with c2a:
            st.download_button("⬇️ Download interfaces.csv", data=to_csv_download(st.session_state.ifaces_df),
                               file_name="interfaces.csv", mime="text/csv", key="dl_ifaces")
        with c2b:
            if st.button("🧹 Clear interfaces preview", key="clr_ifaces"):
                st.session_state.ifaces_df = empty_ifaces_df(); st.rerun()

    with c3:
        st.markdown("**networks.csv**")
        st.dataframe(st.session_state.nets_df, hide_index=True, use_container_width=True)
        st.download_button("⬇️ Download networks.csv", data=to_csv_download(st.session_state.nets_df),
                           file_name="networks.csv", mime="text/csv", key="dl_nets")

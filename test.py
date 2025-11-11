# app/ui/networks.py
import streamlit as st
import pandas as pd

from app.models.schema import NETWORK_HEADERS
from app.utils.validate import is_valid_cidr, cidr_host_capacity, reserved_ok, has_duplicate_ids
from app.state.alloc import alloc_network_id

def _add_rows(df: pd.DataFrame, rows: list, headers: list) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(rows, columns=headers)
    return pd.concat([df, pd.DataFrame(rows, columns=headers)], ignore_index=True)

def render_networks_tab():
    st.subheader("Networks (IDs auto-generated)")

    c1, c2, c3 = st.columns(3)
    with c1:
        name = st.text_input("Network name", value="net")
        ntype = st.text_input("Type", value="unmanaged", help="Free text")
        is_mgmt = st.checkbox("Is MGMT network?", value=False,
                              help="MGMT is shared across assets; non-MGMT remaps for replicas.")
    with c2:
        cidr = st.text_input("CIDR (e.g., 10.20.0.0/24)", value="10.20.0.0/24")
        reserve_first = st.number_input("Reserve FIRST hosts", min_value=0, value=1, step=1)
        reserve_last = st.number_input("Reserve LAST hosts", min_value=0, value=0, step=1)
    with c3:
        max_bw = st.text_input("maximumBandwidth", value="")
        defaults_bandwidth = st.text_input("defaults.bandwidth", value="")
        defaults_latency = st.text_input("defaults.latency", value="")

    # Inline validation
    if not is_valid_cidr(cidr):
        st.error("❌ Invalid CIDR.")
    else:
        cap = cidr_host_capacity(cidr)
        if not reserved_ok(cap, reserve_first, reserve_last):
            st.error(f"❌ Reserved hosts exceed usable hosts ({cap}).")

    if st.button("➕ Add network"):
        if not is_valid_cidr(cidr):
            st.error("Fix CIDR to add.")
        else:
            nid = alloc_network_id()  # auto-ID
            row = [
                nid, name, ntype,
                max_bw,
                defaults_bandwidth, defaults_latency, "", "", "", "",
                cidr, int(reserve_first), int(reserve_last),
                bool(is_mgmt),
            ]
            st.session_state.nets_df = _add_rows(st.session_state.nets_df, [row], NETWORK_HEADERS)
            st.success(f"Added network id={nid}")

    if not st.session_state.nets_df.empty:
        st.dataframe(st.session_state.nets_df, hide_index=True, use_container_width=True)
        if has_duplicate_ids(st.session_state.nets_df, "id"):
            st.warning("⚠️ Duplicate network IDs — allocator will auto-bump on Apply.")

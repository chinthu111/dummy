# app/ui/networks.py
import streamlit as st
import pandas as pd

from app.models.schema import NETWORK_HEADERS
from app.utils.validate import is_valid_cidr, cidr_host_capacity, reserved_ok, has_duplicate_ids
from app.utils.netids import next_free_network_id
from app.utils.ip import first_non_overlapping_cidr

def _add_rows(df: pd.DataFrame, rows: list, headers: list) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(rows, columns=headers)
    return pd.concat([df, pd.DataFrame(rows, columns=headers)], ignore_index=True)

def _next_non_overlapping_if_duplicate(nets_df: pd.DataFrame, cidr: str) -> str:
    """If cidr exists in table, pick the next non-overlapping block of the same size."""
    if nets_df is None or nets_df.empty:
        return cidr
    existing = [str(c) for c in nets_df["cidr"].fillna("").tolist() if str(c)]
    if cidr in existing:
        return first_non_overlapping_cidr(cidr, existing, start_offset=1)
    return cidr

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

    # Inline validation & hints
    if not is_valid_cidr(cidr):
        st.error("❌ Invalid CIDR.")
    else:
        cap = cidr_host_capacity(cidr)
        if not reserved_ok(cap, reserve_first, reserve_last):
            st.error(f"❌ Reserved hosts exceed usable hosts ({cap}).")

    c_add, c_sp = st.columns([1,3])
    if c_add.button("➕ Add network"):
        if not is_valid_cidr(cidr):
            st.error("Fix CIDR to add.")
        else:
            # prevent exact CIDR duplicates by picking next non-overlapping in same size
            cidr_final = _next_non_overlapping_if_duplicate(st.session_state.nets_df, cidr)
            if cidr_final != cidr:
                st.info(f"CIDR {cidr} already exists. Using next non-overlapping: {cidr_final}")
            nid = next_free_network_id(st.session_state.nets_df)  # auto-ID
            row = [
                nid, name, ntype,
                max_bw,
                defaults_bandwidth, defaults_latency, "", "", "", "",
                cidr_final, int(reserve_first), int(reserve_last),
                bool(is_mgmt),
            ]
            st.session_state.nets_df = _add_rows(st.session_state.nets_df, [row], NETWORK_HEADERS)
            st.success(f"Added network id={nid}")

    st.markdown("---")

    # Table with per-row delete
    df = st.session_state.nets_df
    if df.empty:
        st.info("No networks yet. Add one above.")
        return

    # Show a compact table with delete buttons
    st.markdown("### Existing networks")
    for idx, row in df.reset_index().iterrows():
        nid = row["id"]
        name = row.get("name","")
        cidr_row = row.get("cidr","")
        mg = bool(row.get("is_mgmt", False))
        col1, col2, col3, col4, col5 = st.columns([2,3,3,1,1])
        col1.write(f"**ID {nid}**")
        col2.write(f"{name}")
        col3.write(f"{cidr_row} {'🟢' if mg else ''}")
        if col4.button("🗑️ Delete", key=f"del_net_{nid}"):
            # drop row by id
            try:
                st.session_state.nets_df = st.session_state.nets_df[st.session_state.nets_df["id"] != nid]
            except Exception:
                # robust cast
                try:
                    st.session_state.nets_df = st.session_state.nets_df[st.session_state.nets_df["id"].astype(int) != int(nid)]
                except Exception:
                    pass
            st.rerun()
        col5.write("")

    # Duplicate ID warning
    if has_duplicate_ids(st.session_state.nets_df, "id"):
        st.warning("⚠️ Duplicate network IDs — allocator will auto-bump on Apply.")

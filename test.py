# app/ui/networks.py
import streamlit as st
import pandas as pd

from app.models.schema import NETWORK_HEADERS
from app.utils.validate import (
    is_valid_cidr,
    cidr_host_capacity,
    reserved_ok,
    has_duplicate_ids,
)
from app.utils.ip import first_non_overlapping_cidr
from app.state.alloc import alloc_network_id, register_existing_ids_from_tables


def _add_rows(df: pd.DataFrame, rows: list, headers: list) -> pd.DataFrame:
    """Append list-of-lists rows to a DataFrame (creating columns if empty)."""
    if df is None or df.empty:
        return pd.DataFrame(rows, columns=headers)
    return pd.concat([df, pd.DataFrame(rows, columns=headers)], ignore_index=True)


def _existing_cidrs(df: pd.DataFrame) -> list[str]:
    if df is None or df.empty or "cidr" not in df.columns:
        return []
    return [str(c).strip() for _, c in df["cidr"].items() if str(c).strip()]


def _next_non_overlapping_like(requested_cidr: str, existing: list[str]) -> str:
    """
    Given a requested CIDR (e.g., 10.20.0.0/24) and a list of existing CIDRs,
    return the first non-overlapping CIDR of the same size, incrementing the network
    block by one step if needed (10.20.0.0/24 -> 10.20.1.0/24 -> ...).
    """
    return first_non_overlapping_cidr(requested_cidr, existing_cidrs=existing, start_offset=0)


def render_networks_tab():
    st.subheader("Networks (IDs auto-generated)")

    nets_df = st.session_state.nets_df

    form_cols = st.columns([1.4, 1.4, 1.2])
    with form_cols[0]:
        name = st.text_input("Network name", value="net")
        ntype = st.text_input("Type", value="unmanaged", help="Optional free-form type")
    with form_cols[1]:
        cidr = st.text_input("CIDR (e.g., 10.20.0.0/24)", value="10.20.0.0/24")
        reserve_first = st.number_input("Reserve FIRST hosts", min_value=0, value=1, step=1)
        reserve_last = st.number_input("Reserve LAST hosts", min_value=0, value=0, step=1)
    with form_cols[2]:
        is_mgmt = st.checkbox("Is MGMT network?", value=False,
                              help="MGMT networks are shared across assets.")
        max_bw = st.text_input("maximumBandwidth", value="")
        defaults_bandwidth = st.text_input("defaults.bandwidth", value="")
        defaults_latency = st.text_input("defaults.latency", value="")

    # Inline validation hints
    if cidr.strip():
        if not is_valid_cidr(cidr):
            st.error("❌ Invalid CIDR format.")
        else:
            cap = cidr_host_capacity(cidr)
            if not reserved_ok(cap, reserve_first, reserve_last):
                st.error(f"❌ Reserved hosts exceed usable hosts ({cap}).")

    # Add network
    if st.button("➕ Add network"):
        if not is_valid_cidr(cidr):
            st.error("Please provide a valid CIDR before adding.")
        else:
            # Ensure CIDR uniqueness / non-overlap by bumping to next free block if needed
            existing = _existing_cidrs(nets_df)
            chosen_cidr = _next_non_overlapping_like(cidr, existing)
            if chosen_cidr != cidr:
                st.info(f"CIDR {cidr} already used/overlaps. Using next free block: {chosen_cidr}")

            nid = alloc_network_id()  # auto-generate unique ID

            row = [
                nid,                                  # id
                name.strip() or "net",                # name
                ntype.strip() or "unmanaged",         # type
                max_bw.strip(),                       # maximumBandwidth
                (defaults_bandwidth or "").strip(),   # defaults.bandwidth
                (defaults_latency or "").strip(),     # defaults.latency
                "", "", "", "",                       # defaults.jitter/loss/corruption/mtu placeholders
                chosen_cidr,                          # cidr
                int(reserve_first),                   # reserve.first
                int(reserve_last),                    # reserve.last
                bool(is_mgmt),                        # is_mgmt
            ]

            st.session_state.nets_df = _add_rows(st.session_state.nets_df, [row], NETWORK_HEADERS)
            st.success(f"Added network id={nid} ({chosen_cidr}).")

    st.markdown("---")
    st.subheader("Existing networks")

    if st.session_state.nets_df.empty:
        st.info("No networks yet. Add one above.")
        return

    # Show a simple table plus per-row delete buttons
    df = st.session_state.nets_df.copy()

    # Display a simple grid with delete buttons per row
    for idx, rec in df.reset_index().iterrows():
        ridx = rec["index"]
        col1, col2, col3, col4, col5 = st.columns([0.8, 2.2, 2.2, 1.2, 0.8])
        with col1:
            st.write(f"**{int(rec['id'])}**")
        with col2:
            st.write(f"{rec.get('name','')}")
        with col3:
            st.write(f"{rec.get('cidr','')}")
        with col4:
            mg = rec.get("is_mgmt", False)
            mg_label = "MGMT" if bool(mg) else "data"
            st.write(f"`{mg_label}`")
        with col5:
            if st.button("🗑️ Delete", key=f"del_net_{ridx}"):
                # Drop the row and resync allocator
                st.session_state.nets_df = df.drop(index=ridx).reset_index(drop=True)
                register_existing_ids_from_tables()
                st.success(f"Deleted network id={rec['id']}")
                st.experimental_rerun()

    st.markdown("—")
    st.dataframe(st.session_state.nets_df, hide_index=True, use_container_width=True)

    if has_duplicate_ids(st.session_state.nets_df, "id"):
        st.warning("⚠️ Duplicate network IDs detected; future allocations will auto-bump to remain unique.")

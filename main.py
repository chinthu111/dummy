# app/ui/networks.py
import streamlit as st
import pandas as pd

from app.models.schema import NETWORK_HEADERS
from app.utils.validate import is_valid_cidr, cidr_host_capacity, reserved_ok
from app.state.alloc import alloc_network_id
from app.utils.ip import first_non_overlapping_cidr


def _add_rows(df: pd.DataFrame, rows: list, headers: list) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(rows, columns=headers)
    return pd.concat([df, pd.DataFrame(rows, columns=headers)], ignore_index=True)


def _next_free_cidr(base_cidr: str, existing_cidrs: list[str]) -> str:
    """
    If base_cidr exists/overlaps, pick the first non-overlapping of the same size.
    Uses first_non_overlapping_cidr() for a general solution (works for any prefix).
    """
    return first_non_overlapping_cidr(base_cidr, existing_cidrs, start_offset=0)


def render_networks_tab():
    st.subheader("Networks (IDs & CIDRs safeguarded)")

    c1, c2, c3 = st.columns(3)
    with c1:
        name = st.text_input("Network name", value="net")
        ntype = st.text_input("Type", value="unmanaged", help="Free text")
        is_mgmt = st.checkbox("Is MGMT network?", value=False,
                              help="MGMT is shared across assets; non-MGMT remaps on duplicates.")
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

    # Ensure CIDR uniqueness / non-overlap on add
    if st.button("➕ Add network"):
        if not is_valid_cidr(cidr):
            st.error("Fix CIDR to add.")
        else:
            existing_cidrs = []
            if not st.session_state.nets_df.empty and "cidr" in st.session_state.nets_df.columns:
                existing_cidrs = [str(c) for c in st.session_state.nets_df["cidr"].fillna("").tolist() if str(c)]

            final_cidr = cidr
            # If overlaps (including exact duplicate), compute a next free CIDR
            from ipaddress import ip_network
            try:
                base_net = ip_network(final_cidr, strict=False)
                overlap = any(ip_network(x, strict=False).overlaps(base_net) for x in existing_cidrs)
            except Exception:
                overlap = True

            if overlap:
                new_cidr = _next_free_cidr(cidr, existing_cidrs)
                if new_cidr != cidr:
                    st.info(f"CIDR {cidr} overlaps an existing network. Using next free: {new_cidr}")
                    final_cidr = new_cidr

            nid = alloc_network_id()  # auto-ID
            row = [
                nid, name, ntype,
                max_bw,
                defaults_bandwidth, defaults_latency, "", "", "", "",
                final_cidr, int(reserve_first), int(reserve_last),
                bool(is_mgmt),
            ]
            st.session_state.nets_df = _add_rows(st.session_state.nets_df, [row], NETWORK_HEADERS)
            st.success(f"Added network id={nid}")

    # Existing networks list + delete buttons
    if not st.session_state.nets_df.empty:
        st.markdown("### Existing networks")
        # Show a simple table with per-row delete
        df = st.session_state.nets_df.copy()
        df = df.reset_index(drop=True)

        # Render rows with delete controls
        to_delete_idx = None
        for i, r in df.iterrows():
            with st.container(border=True):
                cols = st.columns([2, 3, 3, 2, 2])
                with cols[0]:
                    st.write(f"**id:** {r['id']}")
                with cols[1]:
                    st.write(f"**name:** {r.get('name','')}")
                with cols[2]:
                    st.write(f"**cidr:** {r.get('cidr','')}")
                with cols[3]:
                    st.write("MGMT ✅" if bool(r.get("is_mgmt", False)) else "Non-MGMT")
                with cols[4]:
                    if st.button("Delete", key=f"del_net_{i}"):
                        to_delete_idx = i
            st.write("")  # spacer

        if to_delete_idx is not None:
            st.session_state.nets_df = df.drop(index=to_delete_idx).reset_index(drop=True)
            st.rerun()

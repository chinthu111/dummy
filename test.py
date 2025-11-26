# app/ui/networks.py
import streamlit as st
import pandas as pd

from app.models.schema import NETWORK_HEADERS
from app.utils.validate import (
    is_valid_cidr,
    cidr_host_capacity,
    reserved_ok,
)
from app.state.alloc import alloc_network_id
from app.utils.ip import first_non_overlapping_cidr


def _add_rows(df: pd.DataFrame, rows: list, headers: list) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(rows, columns=headers)
    return pd.concat([df, pd.DataFrame(rows, columns=headers)], ignore_index=True)


def render_networks_tab():
    st.subheader("Networks (IDs & CIDRs auto-managed)")

    # --- Input form --------------------------------------------------------
    c1, c2, c3 = st.columns(3)

    with c1:
        name = st.text_input("Network name", value="net")
        ntype = st.text_input("Type", value="unmanaged", help="Free text classification")
        is_mgmt = st.checkbox(
            "Is MGMT network?",
            value=False,
            help="MGMT networks are shared rails across all assets."
        )
        count = st.number_input(
            "How many networks?",
            min_value=1,
            value=1,
            step=1,
            help="Create this many networks with unique IDs and CIDRs.",
        )

    with c2:
        cidr = st.text_input("Base CIDR (e.g., 10.20.0.0/24)", value="10.20.0.0/24")
        reserve_first = st.number_input("Reserve FIRST hosts", min_value=0, value=1, step=1)
        reserve_last = st.number_input("Reserve LAST hosts", min_value=0, value=0, step=1)

    with c3:
        max_bw = st.text_input("maximumBandwidth", value="")
        defaults_bandwidth = st.text_input("defaults.bandwidth", value="")
        defaults_latency = st.text_input("defaults.latency", value="")

    # Inline validation
    cidr_ok = is_valid_cidr(cidr)
    if not cidr_ok:
        st.error("❌ Invalid CIDR.")
    else:
        cap = cidr_host_capacity(cidr)
        if not reserved_ok(cap, reserve_first, reserve_last):
            st.error(f"❌ Reserved hosts exceed usable hosts ({cap}).")

    # --- Add networks button ----------------------------------------------
    if st.button("➕ Add network(s)"):
        if not cidr_ok:
            st.error("Fix CIDR before adding networks.")
        else:
            # Build list of existing CIDRs so new ones don't overlap
            existing_cidrs = []
            if not st.session_state.nets_df.empty:
                existing_cidrs = [
                    str(c)
                    for c in st.session_state.nets_df.get("cidr", pd.Series([], dtype=str)).fillna("").tolist()
                    if str(c).strip()
                ]

            new_rows = []
            base_name = name.strip() or "net"

            for i in range(int(count)):
                # compute next non-overlapping CIDR
                new_c = first_non_overlapping_cidr(cidr, existing_cidrs, start_offset=0)
                existing_cidrs.append(new_c)

                # name pattern: name, name2, name3, ...
                if i == 0:
                    this_name = base_name
                else:
                    this_name = f"{base_name}{i+1}"

                nid = alloc_network_id()  # auto network ID

                row = [
                    nid,
                    this_name,
                    ntype,
                    max_bw,
                    defaults_bandwidth,
                    defaults_latency,
                    "",  # jitter
                    "",  # loss
                    "",  # corruption
                    "",  # mtu
                    new_c,
                    int(reserve_first),
                    int(reserve_last),
                    bool(is_mgmt),
                ]
                new_rows.append(row)

            st.session_state.nets_df = _add_rows(st.session_state.nets_df, new_rows, NETWORK_HEADERS)
            if int(count) == 1:
                st.success(f"Added network id={new_rows[0][0]} cidr={new_rows[0][10]}")
            else:
                st.success(f"Added {int(count)} networks starting at id={new_rows[0][0]}")

    st.markdown("---")

    # --- Existing networks table + delete ---------------------------------
    df = st.session_state.nets_df
    if df.empty:
        st.info("No networks yet. Use the form above to add some.")
        return

    st.markdown("### Existing networks")

    # Simple header row
    h_cols = st.columns([1, 2, 2, 2, 1])
    h_cols[0].markdown("**ID**")
    h_cols[1].markdown("**Name**")
    h_cols[2].markdown("**CIDR**")
    h_cols[3].markdown("**MGMT?**")
    h_cols[4].markdown("**Delete**")

    delete_index = None

    for idx, row in df.reset_index(drop=True).iterrows():
        c_id, c_name, c_cidr, c_mgmt, c_del = st.columns([1, 2, 2, 2, 1])
        with c_id:
            st.write(str(row.get("id", "")))
        with c_name:
            st.write(str(row.get("name", "")))
        with c_cidr:
            st.write(str(row.get("cidr", "")))
        with c_mgmt:
            st.write("✅" if bool(row.get("is_mgmt", False)) else "—")
        with c_del:
            if st.button("🗑️", key=f"del_net_{idx}", help="Delete this network"):
                delete_index = idx

    if delete_index is not None:
        # Drop by position in the *current* df
        st.session_state.nets_df = df.drop(df.index[delete_index]).reset_index(drop=True)
        st.success("Network deleted.")
        st.rerun()

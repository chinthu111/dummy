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
from app.utils.netids import next_free_network_id
from app.utils.ip import first_non_overlapping_cidr


def _add_rows(df: pd.DataFrame, rows: list, headers: list) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(rows, columns=headers)
    return pd.concat(
        [df, pd.DataFrame(rows, columns=headers)],
        ignore_index=True,
    )


def render_networks_tab():
    st.subheader("Networks (IDs & CIDRs auto-managed)")

    # --- Input form (base parameters) ---
    c1, c2, c3 = st.columns(3)

    with c1:
        base_name = st.text_input("Base name", value="net")
        ntype = st.text_input("Type", value="unmanaged", help="Free text type label")
        is_mgmt = st.checkbox(
            "Is MGMT network?",
            value=False,
            help="MGMT networks are shared rails across assets.",
        )

    with c2:
        base_cidr = st.text_input("Base CIDR (e.g., 10.20.0.0/24)", value="10.20.0.0/24")
        reserve_first = st.number_input(
            "Reserve FIRST hosts", min_value=0, value=1, step=1
        )
        reserve_last = st.number_input(
            "Reserve LAST hosts", min_value=0, value=0, step=1
        )

    with c3:
        max_bw = st.text_input("maximumBandwidth", value="")
        defaults_bandwidth = st.text_input("defaults.bandwidth", value="")
        defaults_latency = st.text_input("defaults.latency", value="")
        defaults_jitter = st.text_input("defaults.jitter", value="")
        defaults_loss = st.text_input("defaults.loss", value="")
        defaults_corruption = st.text_input("defaults.corruption", value="")
        defaults_mtu = st.text_input("defaults.mtu", value="")
        count = st.number_input(
            "How many networks to create?",
            min_value=1,
            value=1,
            step=1,
            help="Creates N networks with unique IDs and non-overlapping CIDRs.",
        )

    # --- Inline validation for the base CIDR and reserves ---
    if not is_valid_cidr(base_cidr):
        st.error("❌ Invalid CIDR.")
    else:
        total_hosts = cidr_host_capacity(base_cidr)
        if not reserved_ok(total_hosts, reserve_first, reserve_last):
            st.error(
                f"❌ Reserved hosts exceed usable hosts ({total_hosts}). "
                f"Adjust reserve.first / reserve.last."
            )

    # --- Add networks button ---
    if st.button("➕ Add network(s)"):
        if not is_valid_cidr(base_cidr):
            st.error("Fix CIDR to add networks.")
        else:
            # Build new rows, each with unique ID and non-overlapping CIDR
            df = st.session_state.nets_df
            existing_cidrs = []
            if not df.empty and "cidr" in df.columns:
                existing_cidrs = [
                    str(c)
                    for c in df["cidr"].fillna("").tolist()
                    if str(c).strip()
                ]

            new_rows = []
            for i in range(int(count)):
                # Compute unique CIDR: base_cidr shifted if needed
                try:
                    new_c = first_non_overlapping_cidr(
                        base_cidr,
                        existing_cidrs,
                        start_offset=i if not existing_cidrs else 0,
                    )
                except Exception:
                    # fallback: just try base_cidr with increasing offset
                    new_c = first_non_overlapping_cidr(
                        base_cidr,
                        existing_cidrs,
                        start_offset=i,
                    )
                existing_cidrs.append(new_c)

                # Unique ID for this network
                new_id = next_free_network_id(df, prefer_id=None)

                # Unique name: base_name, base_name2, base_name3...
                suffix = "" if i == 0 else str(i + 1)
                net_name = f"{base_name}{suffix}"

                row = [
                    new_id,
                    net_name,
                    ntype,
                    max_bw,
                    defaults_bandwidth,
                    defaults_latency,
                    defaults_jitter,
                    defaults_loss,
                    defaults_corruption,
                    defaults_mtu,
                    new_c,
                    int(reserve_first),
                    int(reserve_last),
                    bool(is_mgmt),
                ]
                new_rows.append(row)
                # Update df progressively so next_free_network_id sees them
                df = _add_rows(df, [row], NETWORK_HEADERS)

            st.session_state.nets_df = df
            st.success(f"Added {len(new_rows)} network(s).")

    # --- Table + validation warnings ---
    df = st.session_state.nets_df
    if not df.empty:
        st.markdown("### Existing networks")
        st.dataframe(df, hide_index=True, use_container_width=True)

        if has_duplicate_ids(df, "id"):
            st.warning("⚠️ Duplicate network IDs detected. Allocation will auto-bump, but you may want to clean them.")

        # --- Delete network section ---
        st.markdown("### Delete a network")
        id_options = []
        try:
            id_options = sorted(df["id"].astype(int).tolist())
        except Exception:
            id_options = sorted(df["id"].tolist())

        if id_options:
            col_del1, col_del2 = st.columns([2, 1])
            with col_del1:
                selected_id = st.selectbox(
                    "Select network ID to delete",
                    options=id_options,
                    format_func=lambda v: f"{v}",
                    key="delete_net_id",
                )
            with col_del2:
                if st.button("🗑️ Delete selected network"):
                    # Remove row(s) with that ID
                    try:
                        mask = df["id"].astype(int) != int(selected_id)
                    except Exception:
                        mask = df["id"] != selected_id
                    st.session_state.nets_df = df[mask].reset_index(drop=True)
                    st.success(f"Deleted network id={selected_id}")
        else:
            st.info("No networks defined yet.")
    else:
        st.info("No networks defined yet. Use the form above to add some.")

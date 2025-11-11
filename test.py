# app/ui/networks.py
import streamlit as st
import pandas as pd

from app.models.schema import NETWORK_HEADERS
from app.utils.validate import is_valid_cidr, cidr_host_capacity, reserved_ok, has_duplicate_ids
from app.state.alloc import alloc_network_id, register_existing_ids_from_tables
from app.utils.ip import first_non_overlapping_cidr

def _add_rows(df: pd.DataFrame, rows: list, headers: list) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(rows, columns=headers)
    return pd.concat([df, pd.DataFrame(rows, columns=headers)], ignore_index=True)

def _existing_cidrs(df: pd.DataFrame) -> list[str]:
    if df is None or df.empty or "cidr" not in df.columns:
        return []
    return [str(c) for c in df["cidr"].fillna("").tolist() if str(c)]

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
    valid = is_valid_cidr(cidr)
    if not valid:
        st.error("❌ Invalid CIDR.")
    else:
        cap = cidr_host_capacity(cidr)
        if not reserved_ok(cap, reserve_first, reserve_last):
            st.error(f"❌ Reserved hosts exceed usable hosts ({cap}).")

    # Create / auto-bump CIDR if duplicate or overlapping
    if st.button("➕ Add network"):
        if not valid:
            st.error("Fix CIDR to add.")
        else:
            existing = _existing_cidrs(st.session_state.nets_df)
            # If the requested CIDR already exists or overlaps, pick the next non-overlapping of same size
            suggested = first_non_overlapping_cidr(cidr, existing, start_offset=0)
            if suggested != cidr:
                st.info(f"CIDR {cidr} overlaps/existed. Using next available: {suggested}")
            nid = alloc_network_id()  # auto-ID
            row = [
                nid, name, ntype,
                max_bw,
                defaults_bandwidth, defaults_latency, "", "", "", "",
                suggested, int(reserve_first), int(reserve_last),
                bool(is_mgmt),
            ]
            st.session_state.nets_df = _add_rows(st.session_state.nets_df, [row], NETWORK_HEADERS)
            register_existing_ids_from_tables()
            st.success(f"Added network id={nid}")

    st.markdown("### Defined networks")
    if not st.session_state.nets_df.empty:
        st.dataframe(st.session_state.nets_df, hide_index=True, use_container_width=True)
        if has_duplicate_ids(st.session_state.nets_df, "id"):
            st.warning("⚠️ Duplicate network IDs — allocator will auto-bump on Apply.")

        # Simple delete control
        st.markdown("#### Remove a network")
        ids = []
        labels = {}
        for _, r in st.session_state.nets_df.iterrows():
            try:
                nid = int(r["id"])
                cid = str(r.get("cidr","") or "")
                nm  = str(r.get("name","") or "net")
                labels[nid] = f"{nid} — {nm} — {cid}"
                ids.append(nid)
            except Exception:
                continue
        ids.sort()
        if ids:
            del_id = st.selectbox("Select network to delete", options=ids,
                                  format_func=lambda i: labels.get(i, str(i)))
            if st.button("🗑️ Delete"):
                st.session_state.nets_df = st.session_state.nets_df[st.session_state.nets_df["id"].astype(int) != int(del_id)]
                register_existing_ids_from_tables()
                st.success(f"Deleted network {del_id}")
    else:
        st.info("No networks yet. Add one above.")

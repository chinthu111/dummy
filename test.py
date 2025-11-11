# app/ui/networks.py
import ipaddress
import streamlit as st
import pandas as pd

from app.models.schema import NETWORK_HEADERS
from app.utils.validate import is_valid, cidr_host_capacity, reserved_ok, has_duplicate_ids
from app.state.alloc import alloc_network_id, register_existing_ids_from_tables
from app.utils.ip import first_non_overlapping_cidr

# Backwards compat: older name was is_valid_cidr; keep a tiny shim
def is_valid_cidr(c: str) -> bool:
    return is_valid(c) if hasattr(st.session_state, "noop") else (
        # fallback using ipaddress
        _is_valid_cidr_local(c)
    )

def _is_valid_cidr_local(c: str) -> bool:
    try:
        ipaddress.ip_network(c, strict=False)
        return True
    except Exception:
        return False

def _normalize_cidr(c: str) -> str:
    """Return canonical CIDR string (network address/prefix)."""
    net = ipaddress.ip_network(c.strip(), strict=False)
    return str(net.with_prefixlen)

def _add_rows(df: pd.DataFrame, rows: list, headers: list) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(rows, columns=headers)
    return pd.concat([df, pd.DataFrame(rows, columns=headers)], ignore_index=True)

def _existing_cidrs_set(df: pd.DataFrame) -> set[str]:
    if df is None or df.empty or "cidr" not in df.columns:
        return set()
    vals = set()
    for c in df["cidr"].fillna(""):
        c = str(c).strip()
        if not c:
            continue
        try:
            vals.add(_normalize_cidr(c))
        except Exception:
            # skip malformed rows silently
            pass
    return vals

def render_networks_tab():
    st.subheader("Networks (IDs auto-generated)")

    # --- Input form ---
    c1, c2, c3 = st.columns(3)
    with c1:
        name = st.text_input("Network name", value="net")
        ntype = st.text_input("Type", value="unmanaged", help="Free text label for the network")
        is_mgmt = st.checkbox(
            "Is MGMT network?",
            value=False,
            help="MGMT networks are shared across assets; non-MGMT are remapped for replicas."
        )
    with c2:
        cidr_in = st.text_input("CIDR (e.g., 10.20.0.0/24)", value="10.20.0.0/24")
        reserve_first = st.number_input("Reserve FIRST hosts", min_value=0, value=1, step=1)
        reserve_last = st.number_input("Reserve LAST hosts", min_value=0, value=0, step=1)
    with c3:
        max_bw = st.text_input("maximumBandwidth", value="")
        defaults_bandwidth = st.text_input("defaults.bandwidth", value="")
        defaults_latency = st.text_input("defaults.latency", value="")

    # Inline validation feedback
    valid = True
    if not is_valid_cidr(cidr_in.strip()):
        st.error("❌ Invalid CIDR.")
        valid = False
        cap = 0
    else:
        norm_in = _normalize_cidr(cidr_in)
        cap = cidr_host_capacity(norm_in) if hasattr(st.session_state, "noop") else len(list(ipaddress.ip_network(norm_in).hosts()))
        if not reserved_ok(cap, reserve_first, reserve_last):
            st.error(f"❌ Reserved hosts exceed usable hosts ({cap}).")
            valid = False

    # --- Add network button ---
    if st.button("➕ Add network"):
        if not valid:
            st.stop()

        nets_df = st.session_state.nets_df
        existing_cidrs = _existing_cidrs_set(nets_df)
        desired = _normalize_cidr(cidr_in)

        cidr_to_use = desired
        if desired in existing_cidrs:
            # Find next non-overlapping CIDR of same prefix
            cidr_to_use = first_non_overlapping_cidr(desired, list(existing_cidrs), start_offset=1)
            st.info(f"CIDR {desired} already exists. Using next available: **{cidr_to_use}**")

        nid = alloc_network_id()  # auto-generate unique network id

        row = [
            nid, str(name).strip(), str(ntype).strip(),
            str(max_bw).strip(),
            str(defaults_bandwidth).strip(), str(defaults_latency).strip(), "", "", "", "",
            cidr_to_use, int(reserve_first), int(reserve_last),
            bool(is_mgmt),
        ]
        st.session_state.nets_df = _add_rows(nets_df, [row], NETWORK_HEADERS)
        # keep allocator in sync with current tables
        register_existing_ids_from_tables()
        st.success(f"Added network id={nid} ({cidr_to_use}).")

    st.markdown("---")

    # --- Existing networks table with per-row delete buttons ---
    nets_df = st.session_state.nets_df
    if nets_df.empty:
        st.info("No networks yet. Use the form above to add one.")
        return

    st.markdown("### Existing networks")
    # Show a compact, readable table
    st.dataframe(nets_df[["id", "name", "type", "cidr", "is_mgmt", "reserve.first", "reserve.last"]],
                 use_container_width=True, hide_header=False)

    st.caption("Click the delete button to remove a network row.")

    # Render per-row delete buttons
    for idx, row in nets_df.reset_index().iterrows():
        col1, col2, col3, col4, col5 = st.columns([3, 4, 4, 4, 1.2])
        with col1:
            st.write(f"**ID:** {int(row['id'])}")
        with col2:
            st.write(f"Name: {row.get('name','')}")
        with col3:
            st.write(f"CIDR: {row.get('cidr','')}")
        with col4:
            mg = "MGMT ✅" if bool(row.get("is_mgmt", False)) else "non-MGMT"
            st.write(mg)
        with col5:
            if st.button("🗑️ Delete", key=f"del_net_{row['index']}"):
                # Drop by original index, then reset
                st.session_state.nets_df = st.session_state.nets_df.drop(index=row["index"]).reset_index(drop=True)
                register_existing_ids_from_tables()
                st.success(f"Deleted network id={int(row['id'])}")
                st.experimental_rerun()

    # Warn if any duplicate IDs (should not happen with allocator, but just in case)
    if has_duplicate_ids(st.session_state.nets_df, "id"):
        st.warning("⚠️ Duplicate network IDs detected; allocator will auto-bump new ones.")

import streamlit as st
import pandas as pd
from app.models.schema import NETWORK_HEADERS
from app.state.ids import get_id_allocator
from app.utils.validate import is_valid_cidr, has_duplicate_ids

def render_networks_tab():
    st.subheader("Networks")

    # Minimal form — ID auto-assigned
    c1,c2,c3 = st.columns(3)
    with c1:
        name = st.text_input("Name", value="net")
        ntype = st.text_input("Type", value="unmanaged")
        is_mgmt = st.checkbox("Is MGMT network?", value=False,
                              help="MGMT stays the same across assets; non-MGMT may be remapped for replicas.")
    with c2:
        cidr = st.text_input("CIDR", value="10.20.0.0/24")
        res_first = st.number_input("Reserve FIRST", min_value=0, value=1, step=1)
        res_last  = st.number_input("Reserve LAST",  min_value=0, value=0, step=1)
    with c3:
        add_btn = st.button("➕ Add network")
        replace_all = st.checkbox("Replace existing", value=False, help="If enabled, the new network replaces the table.")

    if add_btn:
        if not is_valid_cidr(cidr):
            st.error("Invalid CIDR.")
        else:
            alloc = get_id_allocator()
            # seed allocator with current used IDs
            try:
                alloc.reserve_nets(st.session_state.nets_df["id"].astype(int).tolist())
            except Exception:
                pass
            new_id = alloc.alloc_net_id()

            row = {
                "id": new_id,
                "name": name,
                "type": ntype,
                "maximumBandwidth": "",
                "defaults.bandwidth": "",
                "defaults.latency": "",
                "defaults.jitter": "",
                "defaults.loss": "",
                "defaults.corruption": "",
                "defaults.mtu": "",
                "cidr": cidr,
                "reserve.first": int(res_first),
                "reserve.last":  int(res_last),
                "is_mgmt": bool(is_mgmt),
            }
            df = pd.DataFrame([row], columns=NETWORK_HEADERS)
            if replace_all or st.session_state.nets_df.empty:
                st.session_state.nets_df = df
            else:
                st.session_state.nets_df = pd.concat([st.session_state.nets_df, df], ignore_index=True)
            st.success(f"Added network id={new_id}")

    # Table view & warnings
    if not st.session_state.nets_df.empty:
        if has_duplicate_ids(st.session_state.nets_df, "id"):
            st.warning("Duplicate network IDs detected.")
        st.dataframe(st.session_state.nets_df, use_container_width=True, hide_index=True)

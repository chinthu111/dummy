import streamlit as st
import pandas as pd
from app.models.schema import NET_HEADERS
from app.utils.ip import cidr_offset, network_available_hosts
from app.utils.netids import next_free_network_id, used_network_ids

def add_rows(df: pd.DataFrame, rows: list, headers: list) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(rows, columns=headers)
    return pd.concat([df, pd.DataFrame(rows, columns=headers)], ignore_index=True)

def render_networks_tab():
    st.subheader("Networks (Hybrid add/replace, auto-CIDR, unique IDs)")

    # Inputs
    c1, c2, c3 = st.columns(3)
    with c1:
        net_id_base = st.number_input("Base Network ID", min_value=0, value=500, step=1, key="nw_id_base")
        net_count   = st.number_input("How many networks?", min_value=1, value=3, step=1, key="nw_count")
        net_name_base = st.text_input("Network name base", value="net", key="nw_name_base")
        net_name_start= st.number_input("Name counter start", min_value=1, value=1, step=1, key="nw_name_start")
    with c2:
        net_type = st.text_input("type", value="unmanaged", key="nw_type")
        cidr = st.text_input("CIDR (e.g., 10.20.0.0/24)", value="10.20.0.0/24", key="nw_cidr")
        auto_inc_cidr = st.checkbox("Auto-increment CIDR for each network", value=True,
                                    help="If checked, each added network gets the next non-overlapping subnet of the same size.")
    with c3:
        reserve_first = st.number_input("Reserve FIRST hosts", min_value=0, value=1, step=1, key="nw_res_first")
        reserve_last  = st.number_input("Reserve LAST hosts", min_value=0, value=0, step=1, key="nw_res_last")

    # Ensure uniqueness
    ensure_unique_ids = st.checkbox(
        "Ensure unique network IDs (auto-bump if taken)",
        value=True,
        help="If enabled, when a generated ID already exists, the next free ID will be used automatically."
    )

    # Hybrid mode
    mode = st.radio("Add mode", ["Append", "Replace"], horizontal=True, key="nw_add_mode")

    if st.button("➕ Apply networks"):
        rows = []
        collisions = []
        df_base = st.session_state.nets_df.copy()
        if mode == "Replace":
            df_base = pd.DataFrame(columns=NET_HEADERS)

        try:
            used = used_network_ids(df_base)
            for i in range(int(net_count)):
                desired_id = int(net_id_base) + i
                if ensure_unique_ids:
                    nid = next_free_network_id(df_base, prefer_id=desired_id)
                    if nid != desired_id:
                        collisions.append((desired_id, nid))
                else:
                    nid = desired_id
                    if nid in used:
                        st.error(f"Network ID {nid} already exists. Enable unique ID auto-bump or choose a free base.")
                        rows = []
                        break

                cidr_i = cidr_offset(cidr, i) if auto_inc_cidr else cidr

                rows.append([
                    nid,
                    f"{net_name_base}{int(net_name_start)+i}",
                    net_type, "", "", "", "", "", "", "",
                    cidr_i, int(reserve_first), int(reserve_last),
                    False  # is_mgmt default
                ])

                df_base = add_rows(df_base, [rows[-1]], NET_HEADERS)
                used.add(nid)

        except Exception as e:
            st.error(f"Failed building networks: {e}")
            rows = []

        if rows:
            if mode == "Replace":
                st.session_state.nets_df = pd.DataFrame(rows, columns=NET_HEADERS)
                st.success(f"Replaced with {len(rows)} network(s).")
            else:
                st.session_state.nets_df = add_rows(st.session_state.nets_df, rows, NET_HEADERS)
                st.success(f"Appended {len(rows)} network(s).")

            if collisions:
                msg = "\n".join([f"- requested {a} → used {b}" for a, b in collisions])
                st.info(f"Some requested IDs were already in use and were auto-bumped:\n{msg}")

    if not st.session_state.nets_df.empty:
        st.markdown("**Mark MGMT networks (kept same ID across replicas)**")
        df = st.session_state.nets_df.copy()
        for i in range(df.shape[0]):
            df.at[i, "is_mgmt"] = st.checkbox(
                f'Is MGMT? id={df.at[i,"id"]} name={df.at[i,"name"]}',
                value=bool(df.at[i,"is_mgmt"]),
                key=f"mgmt_{i}"
            )
        st.session_state.nets_df["is_mgmt"] = df["is_mgmt"]
        st.dataframe(st.session_state.nets_df, hide_index=True, use_container_width=True)

        # Quick capacity view
        caps = []
        for _, r in st.session_state.nets_df.iterrows():
            hosts = network_available_hosts(str(r.get("cidr","") or ""),
                                            int(r.get("reserve.first",0) or 0),
                                            int(r.get("reserve.last",0) or 0))
            caps.append({
                "id": int(r["id"]),
                "name": r["name"],
                "cidr": r.get("cidr",""),
                "usable_hosts": len(hosts),
                "is_mgmt": bool(r.get("is_mgmt", False))
            })
        st.table(pd.DataFrame(caps))

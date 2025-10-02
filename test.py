if nbtn1.button("➕ Add node", key=f"node_add_{st.session_state.asset_sel}"):
    if asset["nodes"]:  # if there are already nodes in this asset
        last_node = asset["nodes"][-1]
        new_node = deepcopy(DEFAULT_NODE)
        try:
            last_id = int(last_node.get("id_first_replica", 1000))
        except Exception:
            last_id = 1000
        new_node["id_first_replica"] = last_id + 1
    else:
        new_node = deepcopy(DEFAULT_NODE)  # first node starts with default 1000
    asset["nodes"].append(new_node)
    st.rerun()

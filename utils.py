
if r == 1:
  
    net_id_eff = ensure_network_exists(
        fam_nid, source_id=fam_nid,
        MGMT_IDS=MGMT_IDS, prefix_lookup=prefix_lookup
    )
else:
    # For r > 1 always allocate a new global non-MGMT ID
    map_key = (a_idx, r, fam_nid)
    if map_key not in per_apply_mapping:
        new_id = _alloc_global_nonmgmt_id()
        net_id_eff = ensure_network_exists(
            new_id, source_id=fam_nid,
            MGMT_IDS=MGMT_IDS, prefix_lookup=prefix_lookup
        )
        per_apply_mapping[map_key] = net_id_eff
    else:
        net_id_eff = per_apply_mapping[map_key]

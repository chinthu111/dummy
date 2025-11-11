# app/ui/json_tab.py
import json
import os
import streamlit as st

try:
    from scripts.validate_topology_csvs import validate_csv_bundle
except Exception as e:
    validate_csv_bundle = None
    _val_import_err = e

try:
    from scripts.generate_topology import generate_topology
except Exception as e:
    generate_topology = None
    _gen_import_err = e

DATA_PATH = os.environ.get("TOPO_DATA_PATH", "/data/topology.json")

def _dfs():
    return {
        "networks": st.session_state.nets_df.copy(),
        "nodes": st.session_state.nodes_df.copy(),
        "interfaces": st.session_state.ifaces_df.copy(),
    }

def _render_issues(issues):
    if not issues:
        return
    if isinstance(issues, dict):
        for k, v in issues.items():
            st.markdown(f"**{k}**")
            if isinstance(v, (list, tuple)):
                for it in v: st.write(f"• {it}")
            else:
                st.write(f"• {v}")
    elif isinstance(issues, (list, tuple)):
        for it in issues: st.write(f"• {it}")
    else:
        st.write(str(issues))

def render_json_tab():
    st.subheader("Topology JSON")

    if any(df.empty for df in [st.session_state.nets_df, st.session_state.nodes_df, st.session_state.ifaces_df]):
        st.info("Generate CSVs (Networks + Design → Apply) before producing JSON.")
        return

    c1, c2, c3 = st.columns(3)
    c1.metric("Networks", len(st.session_state.nets_df))
    c2.metric("Nodes", len(st.session_state.nodes_df))
    c3.metric("Interfaces", len(st.session_state.ifaces_df))

    st.markdown("---")
    schema_uri = st.text_input(
        "Schema URL (optional)",
        value=os.environ.get("TOPO_SCHEMA_URL", "").strip(),
        help="If set, it will be added as $schema in the JSON."
    )
    run = st.button("✅ Validate & Generate JSON")

    if validate_csv_bundle is None or generate_topology is None:
        st.error("Missing backend scripts. Ensure scripts/validate_topology_csvs.py and scripts/generate_topology.py are importable.")
        if validate_csv_bundle is None: st.exception(_val_import_err)
        if generate_topology is None: st.exception(_gen_import_err)
        return

    if run:
        dfs = _dfs()
        try:
            ok, issues = validate_csv_bundle(dfs)
        except TypeError:
            ok, issues = validate_csv_bundle(networks=dfs["networks"], nodes=dfs["nodes"], interfaces=dfs["interfaces"])
        if not ok:
            st.error("Validation failed. Fix issues below:")
            _render_issues(issues); return
        st.success("Validation passed.")

        # Generate with schema
        try:
            topo = generate_topology(dfs, sort_keys=True, schema_uri=(schema_uri or None))
        except TypeError:
            topo = generate_topology(networks=dfs["networks"], nodes=dfs["nodes"], interfaces=dfs["interfaces"], sort_keys=True, schema_uri=(schema_uri or None))

        st.session_state.topology_json = topo
        st.session_state.topology_json_bytes = json.dumps(topo, indent=2, sort_keys=True).encode("utf-8")
        st.success("Topology JSON generated.")
        # Persist to shared path for API
        try:
            os.makedirs(os.path.dirname(DATA_PATH), exist_ok=True)
            with open(DATA_PATH, "wb") as f:
                f.write(st.session_state.topology_json_bytes)
            st.caption(f"Saved to {DATA_PATH} for API access.")
        except Exception as e:
            st.warning(f"Could not save to {DATA_PATH}: {e}")

    if "topology_json" in st.session_state and st.session_state.topology_json:
        with st.expander("Preview JSON", expanded=False):
            st.json(st.session_state.topology_json)

        st.download_button(
            "⬇️ Download topology.json",
            data=st.session_state.topology_json_bytes,
            file_name="topology.json",
            mime="application/json",
        )
    else:
        st.info("Click **Validate & Generate JSON** to create the topology file.")

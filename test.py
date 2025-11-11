# app/ui/json_tab.py
import json
from pathlib import Path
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

# project-root / data / topology.json
DATA_DIR = Path(__file__).resolve().parents[2] / "data"
DATA_FILE = DATA_DIR / "topology.json"

DEFAULT_SCHEMA = "https://test.com/schema-01/schema#"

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
                for it in v:
                    st.write(f"• {it}")
            else:
                st.write(f"• {v}")
    elif isinstance(issues, (list, tuple)):
        for it in issues:
            st.write(f"• {it}")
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
    schema_url = st.text_input(
        "JSON Schema URL",
        value=DEFAULT_SCHEMA,
        help='This will be injected as the first key: "$schema": "<url>"'
    )
    run = st.button("✅ Validate & Generate JSON")

    if validate_csv_bundle is None or generate_topology is None:
        st.error("Missing backend scripts. Ensure scripts/validate_topology_csvs.py and scripts/generate_topology.py are importable.")
        if validate_csv_bundle is None: st.exception(_val_import_err)
        if generate_topology is None: st.exception(_gen_import_err)
        return

    if run:
        dfs = _dfs()
        # 1) Validate first
        try:
            ok, issues = validate_csv_bundle(dfs)
        except TypeError:
            ok, issues = validate_csv_bundle(networks=dfs["networks"], nodes=dfs["nodes"], interfaces=dfs["interfaces"])
        if not ok:
            st.error("Validation failed. Fix issues below:")
            _render_issues(issues)
            return
        st.success("Validation passed.")

        # 2) Generate topology (dict)
        try:
            topo = generate_topology(dfs, sort_keys=True)
        except TypeError:
            topo = generate_topology(networks=dfs["networks"], nodes=dfs["nodes"], interfaces=dfs["interfaces"], sort_keys=True)

        # 3) Prepend $schema as the first key in a JSON object
        #    We'll construct a new ordered mapping: {"$schema": schema_url, ...topo...}
        ordered_topo = {"$schema": schema_url}
        ordered_topo.update(topo)

        # 4) Persist to session + disk (for API consumers)
        bytes_out = json.dumps(ordered_topo, indent=2, sort_keys=False).encode("utf-8")
        st.session_state.topology_json = ordered_topo
        st.session_state.topology_json_bytes = bytes_out

        try:
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            with open(DATA_FILE, "wb") as f:
                f.write(bytes_out)
            st.success(f"Saved to {DATA_FILE}")
            st.caption("Your FastAPI server will serve this file at `/api/topology.json`.")
        except Exception as e:
            st.warning(f"Could not write {DATA_FILE}: {e}")

    # Preview + download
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
        st.info("Click **Validate & Generate JSON** to create and save topology.json.")

# app/ui/json_tab.py
import json
import streamlit as st
from pathlib import Path
from collections import OrderedDict

# Reuse your backend modules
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

DEFAULT_SCHEMA_URL = "https://test.com/schema-01/schema#"

def _as_dfs():
    return {
        "networks": st.session_state.nets_df.copy(),
        "nodes":    st.session_state.nodes_df.copy(),
        "interfaces": st.session_state.ifaces_df.copy(),
    }

def _render_issues(issues):
    if not issues:
        return
    if isinstance(issues, dict):
        for k, v in issues.items():
            st.markdown(f"**{k}**")
            if isinstance(v, (list, tuple)):
                for item in v:
                    st.write(f"• {item}")
            else:
                st.write(f"• {v}")
    elif isinstance(issues, (list, tuple)):
        for item in issues:
            st.write(f"• {item}")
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
    schema_url = st.text_input("Schema URL (appears as first key `$schema`)", value=DEFAULT_SCHEMA_URL)
    go = st.button("✅ Validate & Generate JSON")

    if validate_csv_bundle is None or generate_topology is None:
        st.error("Backend modules not found. Ensure `scripts/validate_topology_csvs.py` and `scripts/generate_topology.py` are importable.")
        if validate_csv_bundle is None:
            st.exception(_val_import_err)
        if generate_topology is None:
            st.exception(_gen_import_err)
        return

    if go:
        dfs = _as_dfs()
        # 1) Validate first
        try:
            ok, issues = validate_csv_bundle(dfs)
        except TypeError:
            try:
                ok, issues = validate_csv_bundle(networks=dfs["networks"], nodes=dfs["nodes"], interfaces=dfs["interfaces"])
            except Exception as e:
                st.error("Validation call failed."); st.exception(e); return
        except Exception as e:
            st.error("Validation failed unexpectedly."); st.exception(e); return

        if not ok:
            st.error("Validation failed. Please fix the following:"); _render_issues(issues); return
        st.success("Validation passed.")

        # 2) Generate topology (as dict/lists)
        try:
            topo_payload = generate_topology(dfs, sort_keys=False)  # we will control key order via OrderedDict
        except TypeError:
            topo_payload = generate_topology(networks=dfs["networks"], nodes=dfs["nodes"], interfaces=dfs["interfaces"], sort_keys=False)
        except Exception as e:
            st.error("Generation failed."); st.exception(e); return

        # Inject $schema as the FIRST key (=> second line in JSON)
        ordered = OrderedDict()
        ordered["$schema"] = schema_url.strip()
        # ensure stable order for the rest: nodes, networks, interfaces in this order
        ordered["nodes"] = topo_payload.get("nodes", [])
        ordered["networks"] = topo_payload.get("networks", [])
        ordered["interfaces"] = topo_payload.get("interfaces", [])

        st.session_state.topology_json = ordered
        st.session_state.topology_json_bytes = json.dumps(ordered, indent=2, ensure_ascii=False)  # keep order, no sort_keys

        # Also write to ./data/topology.json for external consumers/API
        try:
            root = Path(__file__).resolve().parents[2]  # .../topology-builder/
            data_dir = root / "data"
            data_dir.mkdir(parents=True, exist_ok=True)
            out_path = data_dir / "topology.json"
            out_path.write_text(st.session_state.topology_json_bytes, encoding="utf-8")
            st.success(f"Wrote {out_path}")
        except Exception as e:
            st.warning(f"Could not write to data/topology.json: {e}")

        st.success("Topology JSON generated.")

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
        st.info("Click **Validate & Generate JSON** to create and save `data/topology.json`.")

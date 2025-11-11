import json
import streamlit as st

try:
    from scripts.validate_topology_csvs import validate_csv_bundle
except Exception as e:
    validate_csv_bundle = None
    _val_err = e

try:
    from scripts.generate_topology import generate_topology
except Exception as e:
    generate_topology = None
    _gen_err = e

def _dfs():
    return {
        "networks": st.session_state.nets_df.copy(),
        "nodes": st.session_state.nodes_df.copy(),
        "interfaces": st.session_state.ifaces_df.copy(),
    }

def _issues_out(issues):
    if not issues: return
    if isinstance(issues, dict):
        for k,v in issues.items():
            st.markdown(f"**{k}**")
            if isinstance(v, (list,tuple)):
                for it in v: st.write(f"• {it}")
            else:
                st.write(f"• {v}")
    elif isinstance(issues, (list,tuple)):
        for it in issues: st.write(f"• {it}")
    else:
        st.write(str(issues))

def render_json_tab():
    st.subheader("Topology JSON")
    if any(df.empty for df in [st.session_state.nets_df, st.session_state.nodes_df, st.session_state.ifaces_df]):
        st.info("Generate CSVs first (Networks + Design → Apply).")
        return

    c1,c2,c3 = st.columns(3)
    c1.metric("Networks", len(st.session_state.nets_df))
    c2.metric("Nodes", len(st.session_state.nodes_df))
    c3.metric("Interfaces", len(st.session_state.ifaces_df))
    st.markdown("---")

    if validate_csv_bundle is None or generate_topology is None:
        st.error("Missing backend modules: scripts/validate_topology_csvs.py or scripts/generate_topology.py")
        if validate_csv_bundle is None: st.exception(_val_err)
        if generate_topology is None: st.exception(_gen_err)
        return

    if st.button("✅ Validate & Generate JSON"):
        dfs = _dfs()
        try:
            ok, issues = validate_csv_bundle(dfs)
        except TypeError:
            ok, issues = validate_csv_bundle(networks=dfs["networks"], nodes=dfs["nodes"], interfaces=dfs["interfaces"])
        except Exception as e:
            st.error("Validation failed unexpectedly.")
            st.exception(e)
            return

        if not ok:
            st.error("Validation failed:")
            _issues_out(issues)
            return
        st.success("Validation passed.")

        try:
            topo = generate_topology(dfs, sort_keys=True)
        except TypeError:
            topo = generate_topology(networks=dfs["networks"], nodes=dfs["nodes"], interfaces=dfs["interfaces"], sort_keys=True)
        except Exception as e:
            st.error("Generation failed.")
            st.exception(e)
            return

        st.session_state.topology_json = topo
        st.session_state.topology_json_bytes = json.dumps(topo, indent=2, sort_keys=True).encode("utf-8")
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
        st.info("Click **Validate & Generate JSON** to produce the file.")

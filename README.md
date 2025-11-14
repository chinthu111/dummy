topology-builder/
├─ app/                          # Streamlit UI only (thin)
│  ├─ main.py
│  ├─ ui/
│  │  ├─ tabs/
│  │  │  ├─ networks_tab.py     # networks screen composition
│  │  │  ├─ design_tab.py       # assets/nodes/families screen composition
│  │  │  ├─ preview_tab.py      # diagram-only composition
│  │  │  └─ json_tab.py         # validate+generate+download
│  │  └─ widgets/
│  │     ├─ forms.py            # reusable form fragments (rows, inputs, add/remove)
│  │     └─ tables.py           # table renderers, downloaders
│  ├─ state/
│  │  ├─ session.py             # Streamlit session bootstrap, getters/setters
│  │  └─ adapters.py            # map SessionState <-> domain models
│  └─ theme/                    # (optional) styling constants
│
├─ core/                         # Pure domain logic (framework-agnostic)
│  ├─ models.py                  # dataclasses / pydantic models for Node/Net/Iface/Asset
│  ├─ schema.py                  # CSV/JSON schemas, field names, constants
│  ├─ services/
│  │  ├─ id_allocator.py         # alloc_network_id, alloc_node_id (pure, deterministic)
│  │  ├─ subnet_planner.py       # next non-overlapping CIDR, reserves
│  │  ├─ ip_pool.py              # build pools, allocate IPs; never touches UI
│  │  ├─ mac_gen.py              # deterministic MAC generator
│  │  ├─ csv_ops.py              # to/from DataFrame helpers, normalization
│  │  ├─ generator.py            # generate_topology(dfs)->dict (used by UI & Ansible)
│  │  └─ validator.py            # validate_csv_bundle(dfs)->(ok, issues)
│  └─ preview/
│     └─ graph_builder.py        # builds Graphviz object from models/dfs
│
├─ adapters/                     # Infrastructure glue (reused across entrypoints)
│  ├─ ansible.py                 # thin wrapper to call core.services
│  ├─ fastapi_app.py             # tiny API server; reads /data/topology.json
│  └─ streamlit_bridge.py        # conversions for UI (optional)
│
├─ data/                         # runtime artifacts (topology.json, cache)
├─ scripts/                      # CLI entrypoints (still available)
│  ├─ validate_topology_csvs.py  # import core.services.validator
│  └─ generate_topology.py       # import core.services.generator
├─ tests/                        # unit + golden tests
│  ├─ unit/                      # core/services/ pure tests
│  └─ golden/                    # CSV fixtures + expected JSON/graphs
└─ pyproject.toml                # black/ruff/mypy config

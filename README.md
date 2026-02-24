# Tests

## Run locally

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m pytest -q
```

## Suggested Squash TM mapping

- `TC-API-001` -> `tests/api/test_server.py::test_health`
- `TC-API-002` -> `tests/api/test_server.py::test_create_and_list_networks`
- `TC-API-003` -> `tests/api/test_server.py::test_create_network_invalid_returns_400`
- `TC-API-004` -> `tests/api/test_server.py::test_create_and_list_nodes`
- `TC-API-005` -> `tests/api/test_server.py::test_topology_contains_created_objects`
- `TC-SCR-001` -> `tests/unit/test_validate_topology_csvs.py::test_validate_csv_bundle_success`
- `TC-SCR-002` -> `tests/unit/test_validate_topology_csvs.py::test_validate_csv_bundle_missing_required_column`
- `TC-SCR-003` -> `tests/unit/test_validate_topology_csvs.py::test_validate_csv_bundle_duplicate_ids_and_bad_refs`
- `TC-SCR-004` -> `tests/unit/test_generate_topology.py::test_generate_topology_groups_interfaces_and_sorts`
- `TC-SCR-005` -> `tests/unit/test_generate_topology.py::test_generate_topology_ignores_unparseable_node_id_and_blank_network`
- `TC-SVC-001` -> `tests/unit/test_network_service.py::test_create_network_valid_cidr`
- `TC-SVC-002` -> `tests/unit/test_network_service.py::test_create_network_invalid_cidr_raises`
- `TC-SVC-003` -> `tests/unit/test_node_service.py::test_create_node_defaults`
- `TC-SVC-004` -> `tests/unit/test_node_service.py::test_add_interface_missing_node_raises`

## CI artifact for Squash TM import

Use JUnit output in your pipeline:

```powershell
python -m pytest -q --junitxml=reports/pytest-junit.xml
```

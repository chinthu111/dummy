
# Topology Builder

Topology design project with:
- A Streamlit UI for designing networked lab assets and exporting topology JSON.
- A FastAPI service exposing basic topology/network/node endpoints.
- Shared core models/services and CSV to JSON generation scripts.

## Tech Stack

- Python 3.11
- Streamlit
- FastAPI + Uvicorn
- Pydantic
- Pandas
- Graphviz
- Docker + Docker Compose

## Repository Layout

```text
.
|-- api/                    # FastAPI application
|   `-- server.py
|-- app/                    # Main Streamlit topology builder UI
|   |-- main.py
|   |-- models/
|   |-- state/
|   |-- ui/
|   `-- utils/
|-- core/                   # Core domain models + services
|   |-- models/
|   `-- services/
|-- scripts/                # CSV validation + topology generation
|   |-- validate_topology_csvs.py
|   `-- generate_topology.py
|-- data/                   # Generated artifacts (e.g. topology.json)
|-- deployment/             # Deployment-focused Docker assets
|   |-- Dockerfile
|   `-- docker-compose.yml
|-- Dockerfile              # Root image definition (single image for ui/api)
|-- docker-compose.yml      # Root compose variant
`-- requirements.txt
```

## What the App Does

The Streamlit app (`app/main.py`) provides a full design flow:

1. Define networks (CIDRs, reserved hosts, MGMT flag, auto IDs).
2. Define assets with replicas.
3. Define nodes and interface families per asset.
4. Auto-generate node/interface rows with:
- Unique node IDs
- IP allocation from network pools
- MAC allocation
- Non-overlapping network cloning for non-MGMT replicas
5. Preview topology graph.
6. Validate CSV-like tables and generate `data/topology.json`.

## Local Development Run

### 1) Install dependencies

```bash
python -m venv .venv
# Windows PowerShell
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2) Run Streamlit UI

```bash
streamlit run app/main.py --server.port 8501 --server.address 0.0.0.0
```

UI URL:
- http://localhost:8501

### 3) Run FastAPI service

In another terminal:

```bash
uvicorn api.server:app --host 0.0.0.0 --port 8000
```

API URL:
- http://localhost:8000
- Swagger docs: http://localhost:8000/docs

## Docker Run (Recommended)

Use the deployment compose stack:

```bash
cd deployment
docker compose up --build
```

Services:
- UI: http://localhost:8501
- API: http://localhost:8000

## API Endpoints

Defined in `api/server.py`:

- `GET /health`
- `GET /networks`
- `POST /networks`
- `GET /nodes`
- `POST /nodes`
- `GET /topology`

## Scripts

- `scripts/validate_topology_csvs.py`
  - Validates required columns, duplicate IDs, and referential integrity.
- `scripts/generate_topology.py`
  - Converts networks/nodes/interfaces DataFrames into final topology payload.

These scripts are imported by the Streamlit JSON tab (`app/ui/json_tab.py`).

## Output

The generated topology is written to:
- `data/topology.json`

The JSON tab in Streamlit also supports direct download of the generated payload.

## Notes

- Graph visualization relies on Graphviz being available.
- The repository currently includes two compose setups (`deployment/docker-compose.yml` and root `docker-compose.yml`). The deployment stack is the most internally consistent for current app paths.

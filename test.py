# api/server.py
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="Topology API", version="1.0")

# Allow simple access from other tools (customize as needed)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],   # tighten in prod
    allow_credentials=True,
    allow_methods=["GET"],
    allow_headers=["*"],
)

# Path to ./data/topology.json (project root /data/topology.json)
DATA_DIR = Path(__file__).resolve().parents[1] / "data"
DATA_FILE = DATA_DIR / "topology.json"

@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/api/topology.json")
def get_topology_json():
    if not DATA_FILE.exists():
        raise HTTPException(status_code=404, detail="topology.json not found. Generate it in the UI first.")
    # Return as a file to preserve formatting exactly as written by the UI
    return FileResponse(path=str(DATA_FILE), media_type="application/json", filename="topology.json")

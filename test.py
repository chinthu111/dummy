# api/server.py
import os
import json
from fastapi import FastAPI, Response, HTTPException, Header
from fastapi.responses import JSONResponse, PlainTextResponse

app = FastAPI(title="Topology JSON API", version="1.0.0")

DATA_PATH = os.environ.get("TOPO_DATA_PATH", "/data/topology.json")
API_TOKEN = os.environ.get("TOPO_API_TOKEN", "").strip()  # optional

def _auth_ok(authorization: str | None) -> bool:
    if not API_TOKEN:
        return True  # no auth configured
    if not authorization:
        return False
    # Expect "Bearer <token>"
    parts = authorization.split()
    return len(parts) == 2 and parts[0].lower() == "bearer" and parts[1] == API_TOKEN

@app.get("/health", response_class=PlainTextResponse)
def health():
    return "ok"

@app.get("/api/topology.json")
def get_topology(authorization: str | None = Header(default=None)):
    if not _auth_ok(authorization):
        raise HTTPException(status_code=401, detail="Unauthorized")
    if not os.path.exists(DATA_PATH):
        raise HTTPException(status_code=404, detail="topology.json not found")
    try:
        with open(DATA_PATH, "rb") as f:
            raw = f.read()
        # ensure valid JSON
        obj = json.loads(raw.decode("utf-8"))
        return JSONResponse(content=obj, media_type="application/json")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to read JSON: {e}")

@app.get("/")
def root():
    return {"service": "topology-json-api", "path": DATA_PATH}

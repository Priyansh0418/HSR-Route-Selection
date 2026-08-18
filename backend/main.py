"""
main.py — FastAPI REST API for HSR Route Selection System.

Endpoints:
  GET  /api/criteria          — Raw criteria data + metadata
  GET  /api/ahp               — AHP weights, λ_max, CI, CR
  GET  /api/normalize         — Direction-aware normalized matrix + trace
  GET  /api/results           — Full MCDM results: scores, ranking, trace, anomaly, reconciliation
  GET  /api/topsis            — TOPSIS cross-check results
  GET  /api/geojson           — Route corridor GeoJSON for Leaflet map
  POST /api/recalculate       — Recalculate with custom pairwise matrix or weight overrides
"""

import json
import os
from typing import Optional, List, Dict, Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel

from ahp import compute_ahp, load_and_compute_ahp
from normalize import normalize_all
from mcdm import compute_mcdm
from topsis import compute_topsis

# ── Paths ──────────────────────────────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
FRONTEND_DIR = os.path.join(os.path.dirname(BASE_DIR), "frontend")

CRITERIA_FILE = os.path.join(DATA_DIR, "criteria.json")
MATRIX_FILE = os.path.join(DATA_DIR, "pairwise_matrix.json")
GEOJSON_FILE = os.path.join(DATA_DIR, "routes.geojson")

# ── Load data ──────────────────────────────────────────────────────────────────
with open(CRITERIA_FILE, encoding="utf-8") as f:
    CRITERIA_DATA = json.load(f)

with open(MATRIX_FILE, encoding="utf-8") as f:
    MATRIX_DATA = json.load(f)

with open(GEOJSON_FILE, encoding="utf-8") as f:
    GEOJSON_DATA = json.load(f)

# ── FastAPI app ────────────────────────────────────────────────────────────────
app = FastAPI(
    title="HSR Route Selection API",
    description="AHP + MCDM + TOPSIS Decision Support System for Mumbai–Pune–Hyderabad HSR Corridor",
    version="1.0.0"
)

# NOTE: allow_origins=["*"] with allow_credentials=True is invalid per the CORS spec
# and causes browsers to reject credentialed cross-origin requests.
# Using wildcard origin without credentials for local-dev compatibility.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"]
)


# ── Helper: run full pipeline ──────────────────────────────────────────────────
def run_pipeline(matrix_data: dict, criteria_data: dict, population_is_benefit: bool = True) -> dict:
    """Run the full AHP → Normalize → MCDM → TOPSIS pipeline."""

    # 1. AHP
    ahp_result = load_and_compute_ahp(matrix_data)
    weights = ahp_result["weights"]

    # Map label-keyed weights to criterion-id-keyed weights
    labels = matrix_data.get("labels", list(weights.keys()))
    cids = matrix_data.get("criteria_order", labels)
    weight_by_id = {cid: weights[label] for cid, label in zip(cids, labels)}

    # 2. Normalize
    norm_result = normalize_all(criteria_data["criteria"], population_is_benefit)
    norm_matrix = norm_result["normalized_matrix"]

    # 3. MCDM — pass explicit route order from criteria_data for deterministic ordering
    route_order = criteria_data.get("routes")  # e.g. ["Route 1", "Route 2", "Route 3"]
    mcdm_result = compute_mcdm(weight_by_id, norm_matrix, routes=route_order)

    # 4. TOPSIS — uses raw values
    raw_values = {c["id"]: c["values"] for c in criteria_data["criteria"]}
    criterion_types = {c["id"]: c["type"] for c in criteria_data["criteria"]}
    if not population_is_benefit:
        criterion_types["population"] = "cost"

    topsis_result = compute_topsis(raw_values, weight_by_id, criterion_types)

    return {
        "ahp": ahp_result,
        "weights_by_id": weight_by_id,
        "normalization": norm_result,
        "mcdm": mcdm_result,
        "topsis": topsis_result
    }


# Cache the default pipeline result (pre-warmed at startup)
_default_pipeline: dict | None = None


def get_default_pipeline() -> dict:
    global _default_pipeline
    if _default_pipeline is None:
        _default_pipeline = run_pipeline(MATRIX_DATA, CRITERIA_DATA)
    return _default_pipeline


@app.on_event("startup")
async def startup_event():
    """Pre-warm the AHP → Normalize → MCDM → TOPSIS pipeline at server startup
    so the first real HTTP request has zero computation latency."""
    get_default_pipeline()


# ── Pydantic models ────────────────────────────────────────────────────────────
class RecalculateRequest(BaseModel):
    matrix: Optional[List[List[float]]] = None
    weights_override: Optional[Dict[str, float]] = None
    population_is_benefit: bool = True


# ── Routes ─────────────────────────────────────────────────────────────────────
@app.get("/api/criteria")
def get_criteria():
    """Return raw criteria specifications and seed data."""
    return CRITERIA_DATA


@app.get("/api/ahp")
def get_ahp():
    """Return AHP weights, eigenvalue, CI, and CR."""
    pipeline = get_default_pipeline()
    result = pipeline["ahp"].copy()
    result["weights_by_id"] = pipeline["weights_by_id"]
    return result


@app.get("/api/normalize")
def get_normalization():
    """Return normalized decision matrix and per-criterion trace."""
    pipeline = get_default_pipeline()
    return pipeline["normalization"]


@app.get("/api/results")
def get_results():
    """Return full MCDM results: scores, ranking, trace, anomaly, reconciliation."""
    pipeline = get_default_pipeline()
    return {
        "mcdm": pipeline["mcdm"],
        "weights": pipeline["weights_by_id"],
        "normalization_trace": pipeline["normalization"]["trace"]
    }


@app.get("/api/topsis")
def get_topsis():
    """Return TOPSIS cross-check results."""
    pipeline = get_default_pipeline()
    return pipeline["topsis"]


@app.get("/api/geojson")
def get_geojson():
    """Return route corridor GeoJSON for Leaflet map."""
    return GEOJSON_DATA


@app.post("/api/recalculate")
def recalculate(req: RecalculateRequest):
    """
    Recalculate rankings with a custom pairwise matrix or manual weight overrides.
    Useful for sensitivity analysis and 'what-if' scenarios in the dashboard.
    """
    # Note: _default_pipeline is NOT reassigned here — no global needed.
    try:
        if req.matrix is not None:
            # Build new matrix_data from custom matrix
            custom_matrix_data = dict(MATRIX_DATA)
            custom_matrix_data["matrix"] = req.matrix
            result = run_pipeline(custom_matrix_data, CRITERIA_DATA, req.population_is_benefit)
        elif req.weights_override is not None:
            # Direct weight override — skip AHP
            norm_result = normalize_all(CRITERIA_DATA["criteria"], req.population_is_benefit)
            mcdm_result = compute_mcdm(req.weights_override, norm_result["normalized_matrix"])
            raw_values = {c["id"]: c["values"] for c in CRITERIA_DATA["criteria"]}
            crit_types = {c["id"]: c["type"] for c in CRITERIA_DATA["criteria"]}
            topsis_result = compute_topsis(raw_values, req.weights_override, crit_types)
            result = {
                "ahp": None,
                "weights_by_id": req.weights_override,
                "normalization": norm_result,
                "mcdm": mcdm_result,
                "topsis": topsis_result
            }
        else:
            result = run_pipeline(MATRIX_DATA, CRITERIA_DATA, req.population_is_benefit)

        return result

    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "HSR Route Selection API v1.0"}


# ── Serve frontend (static files) ─────────────────────────────────────────────
if os.path.isdir(FRONTEND_DIR):
    app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)

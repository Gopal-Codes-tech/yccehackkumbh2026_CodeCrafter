from fastapi import FastAPI
from pydantic import BaseModel
from app.analysis.pipeline import analyze_satellite_bands

app = FastAPI(title="Satellite Analysis Engine")


class SatelliteRequest(BaseModel):
    nir: list[list[float]]
    red: list[list[float]]


@app.get("/")
def home():
    return {
        "status": "success",
        "message": "Satellite Engine is running"
    }


@app.post("/api/analyze")
def analyze(request: SatelliteRequest):
    return analyze_satellite_bands(
        request.nir,
        request.red
    )
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.satellite import router as satellite_router

app = FastAPI(
    title="Orbital Planet Health Monitor API",
    description="Satellite-based agricultural health monitoring system",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def home():
    return {
        "message": "Orbital Planet Health Monitor API is running",
        "status": "success"
    }


@app.get("/api/health")
def health():
    return {
        "status": "healthy",
        "service": "backend"
    }


app.include_router(satellite_router)
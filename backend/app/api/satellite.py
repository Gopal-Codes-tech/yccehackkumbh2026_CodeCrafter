from fastapi import APIRouter
from pydantic import BaseModel, Field
from app.services.satellite_service import analyze_satellite

router = APIRouter(prefix="/api/satellite", tags=["Satellite Analysis"])


class SatelliteRequest(BaseModel):
    nir: list[list[float]] = Field(min_length=1)
    red: list[list[float]] = Field(min_length=1)


@router.post("/analyze")
async def analyze(request: SatelliteRequest):
    if len(request.nir) != len(request.red):
        from fastapi import HTTPException
        raise HTTPException(
            status_code=422,
            detail="NIR and Red dimensions must match"
        )

    if any(len(a) != len(b) for a, b in zip(request.nir, request.red)):
        from fastapi import HTTPException
        raise HTTPException(
            status_code=422,
            detail="NIR and Red row dimensions must match"
        )

    return await analyze_satellite(request.nir, request.red)
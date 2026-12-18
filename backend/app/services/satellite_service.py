import os
import httpx
from fastapi import HTTPException

SATELLITE_ENGINE_URL = os.getenv(
    "SATELLITE_ENGINE_URL",
    "http://10.42.13.3:8001"
)


async def analyze_satellite(nir, red):
    payload = {
        "nir": nir,
        "red": red
    }

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{SATELLITE_ENGINE_URL}/api/analyze",
                json=payload
            )

            response.raise_for_status()
            return response.json()

    except httpx.HTTPError as error:
        raise HTTPException(
            status_code=502,
            detail=f"Satellite engine error: {str(error)}"
        )
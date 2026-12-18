from app.indices.vegetation import (
    calculate_ndvi,
    classify_vegetation
)


def analyze_satellite_bands(nir, red):
    ndvi = calculate_ndvi(nir, red)
    health = classify_vegetation(ndvi)

    return {
        "ndvi": ndvi.tolist(),
        "vegetation_health": health.tolist(),
        "average_ndvi": float(ndvi.mean())
    }
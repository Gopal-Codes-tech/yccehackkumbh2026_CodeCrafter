import numpy as np


def calculate_ndvi(nir, red):
    """
    Calculate NDVI using NIR and Red satellite bands.
    NDVI range: -1 to +1
    """

    nir = np.asarray(nir, dtype=np.float32)
    red = np.asarray(red, dtype=np.float32)

    denominator = nir + red

    ndvi = np.divide(
        nir - red,
        denominator,
        out=np.full_like(denominator, np.nan),
        where=denominator != 0
    )

    return np.clip(ndvi, -1, 1)
def classify_vegetation(ndvi):
    ndvi = np.asarray(ndvi)

    result = np.full(ndvi.shape, "No Data", dtype=object)

    result[(ndvi >= -1) & (ndvi < 0)] = "Water or Non-Vegetation"
    result[(ndvi >= 0) & (ndvi < 0.2)] = "Bare Soil or Sparse Vegetation"
    result[(ndvi >= 0.2) & (ndvi < 0.4)] = "Moderate Vegetation"
    result[(ndvi >= 0.4) & (ndvi <= 1)] = "Healthy Vegetation"

    return result
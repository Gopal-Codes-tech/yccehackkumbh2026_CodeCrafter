import rasterio


def read_raster(file_path):
    """
    Read a satellite raster file (GeoTIFF).
    """

    with rasterio.open(file_path) as dataset:
        image = dataset.read()
        metadata = {
            "width": dataset.width,
            "height": dataset.height,
            "bands": dataset.count,
            "crs": str(dataset.crs),
            "transform": str(dataset.transform)
        }

    return image, metadata
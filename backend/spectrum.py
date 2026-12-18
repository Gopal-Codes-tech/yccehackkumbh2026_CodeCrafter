"""Single-pixel spectral microscope reader (windowed COG reads, cached)."""
import json, numpy as np, rasterio
from rasterio.windows import Window
from pyproj import Transformer
import config as C
from pipeline.spectral import indices, vari

class Store:
    def __init__(self, root=C.DATA):
        self.root = root
        self.meta = json.load(open(f"{root}/meta.json"))
        self.dates = self.meta["dates"]
        with rasterio.open(self.path("refl", self.dates[0])) as d:
            self.crs, self.h, self.w, self.tf = d.crs, d.height, d.width, d.transform
        self.tr = Transformer.from_crs(4326, self.crs, always_xy=True)
        self.cache = {}

    def path(self, kind, date):
        return f"{self.root}/{kind}_{date}.tif"

    def pixel(self, lat, lon):
        x, y = self.tr.transform(lon, lat)
        c, r = [int(v) for v in (~self.tf) * (x, y)]
        if not (0 <= r < self.h and 0 <= c < self.w):
            return None
        if (r, c) in self.cache:
            return self.cache[(r, c)]
        win = Window(c, r, 1, 1)
        out = {k: [] for k in ("refl", "stress", "regional", "state", "ndvi", "ndre", "ndmi", "vari")}
        for d in self.dates:
            with rasterio.open(self.path("refl", d)) as s:
                v = s.read(window=win).reshape(-1).astype("float64")
            v = np.where(v == -9999, np.nan, v / 10000)
            with rasterio.open(self.path("stress", d)) as s:
                a = s.read(window=win).reshape(-1)
            with rasterio.open(self.path("state", d)) as s:
                st = int(s.read(1, window=win)[0, 0])
            ix = indices(v)
            out["refl"].append(v); out["stress"].append(float(a[0])); out["regional"].append(float(a[1]))
            out["state"].append(st); out["vari"].append(float(vari(v)))
            for k in ("ndvi", "ndre", "ndmi"):
                out[k].append(float(ix[k]))
        if len(self.cache) > 5000:
            self.cache.clear()
        self.cache[(r, c)] = out
        return out

def clean(v):
    if isinstance(v, (list, tuple, np.ndarray)):
        return [clean(i) for i in v]
    v = float(v)
    return None if np.isnan(v) else round(v, 4)

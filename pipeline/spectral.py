"""Spectral physics + confounder suppression + harvest detection + neighbour comparison."""
import warnings
import numpy as np
from scipy.ndimage import uniform_filter
import config as C

B = {b: i for i, b in enumerate(C.BANDS)}

def nd(a, b):
    return (a - b) / (a + b + 1e-6)

def indices(r):
    """NDVI (vigor), NDRE (chlorophyll, red-edge), NDMI (leaf water, SWIR)."""
    return {"ndvi": nd(r[B["B08"]], r[B["B04"]]),
            "ndre": nd(r[B["B8A"]], r[B["B05"]]),
            "ndmi": nd(r[B["B08"]], r[B["B11"]])}

def vari(r):
    g, rd, b = r[B["B03"]], r[B["B04"]], r[B["B02"]]
    return (g - rd) / (g + rd - b + 1e-6)

def compute_stress(refl, scl, crop):
    """refl (T,12,H,W), scl (T,H,W), crop (H,W) ->
    score (T,H,W) 0-100 NaN=masked/harvested, regional (T,H,W) neighbour mean score,
    state (T,H,W) uint8: 0 masked, 1 normal, 2 stressed (local), 3 declining (area-wide), 4 harvested/fallow."""
    T, _, H, W = refl.shape
    ind = [indices(refl[t]) for t in range(T)]
    bad = np.isin(scl, C.BAD_SCL)                                   # layer 1: SCL cloud/shadow/water
    vis = refl[:, [B["B02"], B["B03"], B["B04"]]].mean(1)
    bright = np.stack([(vis[t] > 0.25) & (ind[t]["ndvi"] < 0.2) for t in range(T)])   # layer 3: roofs/quarry
    valid = ~bad & ~bright & crop[None]                             # layer 2: cropland only
    score = np.full((T, H, W), np.nan, np.float32)
    regional = np.full((T, H, W), np.nan, np.float32)
    state = np.zeros((T, H, W), np.uint8)
    for t in range(1, T):                                           # layer 4: temporal baseline
        base = {}
        for k in C.W:
            st = np.stack([np.where(valid[s], ind[s][k], np.nan) for s in range(t)])
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                base[k] = np.nanmedian(st, axis=0)
        cand = valid[t] & (base["ndvi"] > 0.4)                      # must have been green before
        nd_t = ind[t]["ndvi"]
        rel = (base["ndvi"] - nd_t) / np.maximum(np.abs(base["ndvi"]), 0.05)
        harvested = cand & ((nd_t < C.HARVEST_NDVI) | (rel > C.HARVEST_REL))   # layer 5: harvest / fallow
        live = cand & ~harvested
        s = 0
        for k, w in C.W.items():
            drop = np.clip((base[k] - ind[t][k]) / np.maximum(np.abs(base[k]), 0.05), 0, 1)
            s = s + w * drop / C.FULL_DROP
        s = (100 * np.clip(s, 0, 1)).astype(np.float32)
        num = uniform_filter(np.where(live, s, 0).astype("float32"), C.NEIGHBOR, mode="nearest")
        den = uniform_filter(live.astype("float32"), C.NEIGHBOR, mode="nearest")
        reg = np.where(den > 0.05, num / np.maximum(den, 1e-6), np.nan)   # layer 6: neighbour comparison
        flagged = live & (s >= C.STRESS_FLAG)
        local = flagged & ((s - np.nan_to_num(reg)) >= C.ANOM_MIN)
        stt = np.zeros((H, W), np.uint8)
        stt[live] = 1
        stt[flagged] = 3
        stt[local] = 2
        stt[harvested] = 4
        score[t] = np.where(live, s, np.nan)
        regional[t] = np.where(live, reg, np.nan)
        state[t] = stt
    return score, regional, state

def severity(score):
    if score is None or np.isnan(score):
        return "Masked"
    for hi, name in C.CLASSES:
        if score < hi:
            return name

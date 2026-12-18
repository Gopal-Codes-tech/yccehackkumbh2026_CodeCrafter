"""Rule-based 'why was this pixel flagged' text. Uses only computed numbers; reasons are POSSIBLE, never certain."""
import json, os
import numpy as np
import config as C

def load_weather():
    p = f"{C.DATA}/weather.json"
    return json.load(open(p)) if os.path.exists(p) else None

def wx_summary(w, date):
    if not w or date not in w["time"]:
        return None
    i = w["time"].index(date)
    rain = [x or 0 for x in w["rain"][max(0, i - 13):i + 1]]
    tmax = [x for x in w["tmax"][max(0, i - 6):i + 1] if x is not None]
    dry = 0
    for x in reversed(w["rain"][:i + 1]):
        if (x or 0) >= 2:
            break
        dry += 1
    return {"rain14": round(sum(rain), 1), "tmax7": round(float(np.mean(tmax)), 1) if tmax else None, "dry_days": dry}

def _pct(b, c):
    return 100 * (b - c) / max(abs(b), 0.05)

def explain(p, i, dates, w):
    if i == 0:
        return ["First date = baseline. Stress is measured against it, so nothing is computed here."], 0
    st = p["state"][i]
    base, cur, drop = {}, {}, {}
    for k in ("ndvi", "ndre", "ndmi"):
        v = [p[k][j] for j in range(i) if p["ndvi"][j] == p["ndvi"][j] and p["ndvi"][j] > 0.3 and p[k][j] == p[k][j]]
        base[k] = float(np.median(v)) if v else float("nan")
        cur[k] = p[k][i]
        if v and cur[k] == cur[k]:
            drop[k] = _pct(base[k], cur[k])
    wx = wx_summary(w, dates[i])
    L = []
    if st == 0:
        return ["Masked: cloud, shadow, water, built-up, non-cropland, or not green earlier. No stress is computed for this pixel."], 0
    nm = {"ndvi": "NDVI", "ndre": "NDRE", "ndmi": "NDMI"}
    chg = ", ".join(f"{nm[k]} {base[k]:.2f} to {cur[k]:.2f} ({-drop[k]:+.0f}%)" for k in drop)
    if st == 4:
        L.append(f"Looks harvested or fallow: {chg}.")
        L.append("NDVI is bare-soil-like, so this is NOT counted as crop stress.")
    elif st == 1:
        L.append(f"Normal: {chg}. Drop is below the stress threshold ({C.STRESS_FLAG}).")
    else:
        sc, rg = p["stress"][i], p["regional"][i]
        L.append(f"Stress score {sc:.0f}/100. Compared with earlier dates: {chg}.")
        if st == 3:
            L.append(f"Neighbouring fields average {rg:.0f}, so the decline is area-wide. Likely season-wide causes (crop maturing, harvest in progress, or regional dry spell), not a single-field problem.")
        else:
            L.append(f"Neighbouring fields average only {rg:.0f}, so this pixel is a LOCAL anomaly. Worth a field check.")
            big = max(drop, key=drop.get) if drop else None
            if big == "ndmi" and drop.get("ndmi", 0) > drop.get("ndvi", 0) + 5:
                L.append("Possible reason: water deficit (SWIR moisture index fell the most, before greenness).")
            elif big == "ndre" and drop.get("ndre", 0) > drop.get("ndmi", 0) + 5:
                L.append("Possible reason: chlorophyll or nitrogen shortage (red-edge fell the most).")
            else:
                L.append("Possible reason: general canopy decline (all indices fell together): disease, pests, or severe stress.")
    if wx and st in (2, 3):
        L.append(f"Weather (model data): {wx['rain14']} mm rain in the previous 14 days, {wx['dry_days']} days since a 2 mm+ rain day, max temp averaged {wx['tmax7']} C in the last week.")
        if wx["rain14"] < 5:
            L.append("Very little recent rain supports a water-stress explanation.")
    if st in (2, 3):
        L.append("These are possible reasons from satellite signals only. Confirm with a field visit.")
    return L, st

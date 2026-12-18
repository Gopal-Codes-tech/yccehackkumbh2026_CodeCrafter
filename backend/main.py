"""uvicorn backend.main:app --port 8000   (run from project root)"""
import io, time
from datetime import date as date_cls, timedelta
import numpy as np, rasterio
from fastapi import FastAPI, HTTPException
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from titiler.core.factory import TilerFactory
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Table, TableStyle, Spacer
import config as C
from backend.spectrum import Store, clean
from backend.explain import explain, load_weather, wx_summary

app = FastAPI(title="Orbital Planet Health Monitor - Mission A")
store = Store()
app.include_router(TilerFactory().router, prefix="/cog")

@app.get("/api/meta")
def meta():
    return store.meta

@app.get("/api/spectrum")
def spectrum(lat: float, lon: float):
    t0 = time.perf_counter()
    p = store.pixel(lat, lon)
    if p is None:
        raise HTTPException(404, "Click inside the data area")
    return {"dates": store.dates, "wavelengths": C.WL, "refl": clean(p["refl"]), "stress": clean(p["stress"]),
            "state": p["state"], "ndvi": clean(p["ndvi"]), "ndre": clean(p["ndre"]), "ndmi": clean(p["ndmi"]),
            "vari": clean(p["vari"]), "server_ms": round((time.perf_counter() - t0) * 1000, 1)}

@app.get("/api/explain")
def api_explain(lat: float, lon: float, date: str):
    p = store.pixel(lat, lon)
    if p is None or date not in store.dates:
        raise HTTPException(404, "bad pixel or date")
    lines, st = explain(p, store.dates.index(date), store.dates, load_weather())
    return {"state": st, "state_name": C.STATE_NAMES.get(st, "Masked"), "lines": lines}

@app.get("/api/weather")
def weather():
    w = load_weather()
    if not w:
        raise HTTPException(404, "Run: python -m pipeline.weather")
    lo, hi = store.dates[0], store.dates[-1]
    keep = [i for i, d in enumerate(w["time"]) if lo <= d <= hi]
    f = lambda k: [w[k][i] for i in keep] if w.get(k) else None
    return {"time": f("time"), "rain": f("rain"), "tmax": f("tmax"), "tmin": f("tmin"), "rh": f("rh"), "source": w["source"]}

def hectares(date):
    with rasterio.open(store.path("state", date)) as s:
        a = s.read(1)
    ha = store.meta["pixel_area_ha"]
    return {k: round(float((a == k).sum() * ha), 1) for k in (1, 2, 3, 4)}

@app.get("/api/stats")
def stats(date: str):
    if date not in store.dates:
        raise HTTPException(404, "unknown date")
    h = hectares(date)
    return {"date": date, "hectares": {C.STATE_NAMES[k]: v for k, v in h.items()}}


@app.get("/api/compare")
def compare_pixel(lat: float, lon: float, date_a: str, date_b: str):
    """Compare one map pixel across two available Sentinel-2 acquisitions."""
    p = store.pixel(lat, lon)
    if p is None or date_a not in store.dates or date_b not in store.dates:
        raise HTTPException(404, "Pixel or selected date is outside the available data")
    ia, ib = store.dates.index(date_a), store.dates.index(date_b)
    def value(key, i):
        v = p[key][i]
        return None if v is None or not np.isfinite(v) else round(float(v), 4)
    sa, sb = value("stress", ia), value("stress", ib)
    deltas = {k: (None if value(k, ia) is None or value(k, ib) is None
                  else round(value(k, ib) - value(k, ia), 4))
              for k in ("ndvi", "ndre", "ndmi")}
    return {
        "date_a": date_a, "date_b": date_b,
        "state_a": C.STATE_NAMES.get(int(p["state"][ia]), "Masked"),
        "state_b": C.STATE_NAMES.get(int(p["state"][ib]), "Masked"),
        "stress_a": sa, "stress_b": sb,
        "stress_change": None if sa is None or sb is None else round(sb - sa, 1),
        "index_change": deltas,
        "note": "Stress is an index-based estimate, not a field diagnosis."
    }


@app.get("/api/predict")
def predict_pixel(lat: float, lon: float, horizon_days: int = 30):
    """Transparent linear-trend projection from available historical stress observations."""
    if horizon_days < 7 or horizon_days > 60:
        raise HTTPException(400, "horizon_days must be between 7 and 60")
    p = store.pixel(lat, lon)
    if p is None:
        raise HTTPException(404, "Click inside the data area")
    valid = [(i, float(v)) for i, v in enumerate(p["stress"])
             if v is not None and np.isfinite(v) and int(p["state"][i]) in (1, 2, 3)]
    if len(valid) < 3:
        return {"available": False, "message": "At least 3 valid stress observations are needed.",
                "observations": len(valid), "method": "not enough data"}
    x = np.array([(date_cls.fromisoformat(store.dates[i]) -
                   date_cls.fromisoformat(store.dates[valid[0][0]])).days for i, _ in valid], dtype=float)
    y = np.array([v for _, v in valid], dtype=float)
    slope, intercept = np.polyfit(x, y, 1)
    last_date = date_cls.fromisoformat(store.dates[valid[-1][0]])
    target_date = last_date + timedelta(days=horizon_days)
    future_x = (target_date - date_cls.fromisoformat(store.dates[valid[0][0]])).days
    projected = float(np.clip(slope * future_x + intercept, 0, 100))
    fitted = slope * x + intercept
    ss_tot = float(np.sum((y - y.mean()) ** 2))
    r2 = 1.0 - float(np.sum((y - fitted) ** 2)) / ss_tot if ss_tot > 1e-9 else 0.0
    return {
        "available": True, "method": "linear trend baseline (experimental; not an ML forecast)",
        "observations": len(valid), "last_observation_date": store.dates[valid[-1][0]],
        "target_date": target_date.isoformat(), "projected_stress": round(projected, 1),
        "trend_per_day": round(float(slope), 4), "trend_fit_r2": round(max(0.0, min(1.0, r2)), 3),
        "history": [{"date": store.dates[i], "stress": round(v, 1)} for i, v in valid],
        "warning": "A short, irregular satellite time series cannot establish a reliable forecast. Verify with later imagery and field observations."
    }


@app.get("/api/alerts")
def alerts(date: str):
    if date not in store.dates:
        raise HTTPException(404, "unknown date")
    h = hectares(date)
    stressed = round(h[2] + h[3], 1)
    total = round(sum(h.values()), 1)
    share = round(100 * stressed / total, 1) if total else 0.0
    items = []
    if h[2] > 0:
        items.append({"level": "warning", "title": "Local stress anomalies",
                      "message": f"{h[2]:.1f} ha are flagged as local stress anomalies. Prioritise field checks."})
    if h[3] > 0:
        items.append({"level": "info", "title": "Area-wide decline",
                      "message": f"{h[3]:.1f} ha show area-wide decline. Compare crop stage and recent weather before interpreting."})
    if not items:
        items.append({"level": "success", "title": "No stress alert",
                      "message": "No pixels crossed the current stress classification rules on this date."})
    return {"date": date, "stressed_hectares": stressed, "classified_hectares": total,
            "stressed_share_percent": share, "alerts": items,
            "threshold_note": f"Current model flag threshold: score >= {C.STRESS_FLAG}/100; not yet independently field-validated."}


@app.post("/api/assistant")
def assistant(payload: dict):
    """Small offline Hindi/English assistant using the same explainable pixel analysis."""
    question = str(payload.get("question", "")).strip()
    lat, lon = payload.get("lat"), payload.get("lon")
    date = str(payload.get("date", store.dates[-1]))
    if not question:
        raise HTTPException(400, "question is required")
    if date not in store.dates:
        date = store.dates[-1]
    if lat is None or lon is None:
        return {"answer": "कृपया पहले मैप पर किसी पिक्सेल को चुनें, फिर उसके बारे में सवाल पूछें।",
                "answer_en": "Please click a pixel on the map first."}
    p = store.pixel(float(lat), float(lon))
    if p is None:
        raise HTTPException(404, "Selected point is outside the data area")
    i = store.dates.index(date)
    st = int(p["state"][i])
    score = p["stress"][i]
    if st == 0:
        hi = "यह पिक्सेल masked है। यह बादल, छाया, पानी, गैर-कृषि भूमि या अमान्य डेटा हो सकता है; यहाँ stress score उपलब्ध नहीं है।"
        en = "This pixel is masked; no stress score is available."
    elif st == 4:
        hi = "यह क्षेत्र harvested या fallow दिख रहा है। इसे vegetation stress नहीं माना गया है।"
        en = "This area appears harvested or fallow, not vegetation stress."
    elif st == 1:
        hi = f"इस तारीख पर क्षेत्र सामान्य श्रेणी में है। Stress score {score:.0f}/100 है।"
        en = f"This pixel is classified as normal. Stress score: {score:.0f}/100."
    else:
        rg = p["regional"][i]
        hi = f"इस पिक्सेल का stress score {score:.0f}/100 है और स्थिति {C.STATE_NAMES[st]} है।"
        if st == 2:
            hi += " आसपास के खेतों की तुलना में यह स्थानीय anomaly है। खेत का निरीक्षण करें।"
        else:
            hi += " आसपास के क्षेत्र में भी गिरावट दिख रही है; crop stage और मौसम की जाँच करें।"
        if np.isfinite(rg):
            hi += f" आसपास का औसत stress लगभग {rg:.0f}/100 है।"
        en = f"Stress score {score:.0f}/100; status: {C.STATE_NAMES[st]}. This is a satellite-derived indicator, not a confirmed diagnosis."
    return {"answer": hi, "answer_en": en, "date": date, "state": C.STATE_NAMES.get(st, "Masked"),
            "stress": None if score is None or not np.isfinite(score) else round(float(score), 1),
            "disclaimer": "Satellite estimate only; confirm with field observations."}


ACTION = {1: "No action.", 2: "Field check within 3-5 days; look at irrigation and nutrients.",
          3: "Area-wide: check rainfall/irrigation schedule for the block; confirm crop stage.",
          4: "Not stress. Harvested or fallow; no action."}

@app.get("/api/brief")
def brief(date: str):
    if date not in store.dates:
        raise HTTPException(404, "unknown date")
    h = hectares(date)
    i = store.dates.index(date)
    prev = hectares(store.dates[i - 1]) if i > 1 else None
    st = getSampleStyleSheet()
    rows = [["Class", "Hectares", "Change vs previous date", "Recommended action"]]
    for k in (1, 2, 3, 4):
        ch = "-" if prev is None else f"{h[k] - prev[k]:+.1f} ha"
        rows.append([C.STATE_NAMES[k], h[k], ch, Paragraph(ACTION[k], st["BodyText"])])
    wx = wx_summary(load_weather(), date)
    wtxt = (f"Weather (model data): {wx['rain14']} mm rain in the previous 14 days, "
            f"{wx['dry_days']} days since 2 mm+ rain." if wx else "Weather: not loaded.")
    buf = io.BytesIO()
    t = Table(rows, colWidths=[110, 55, 100, 205])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f4d3a")),
                           ("TEXTCOLOR", (0, 0), (-1, 0), colors.white), ("GRID", (0, 0), (-1, -1), .4, colors.grey),
                           ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    SimpleDocTemplate(buf, pagesize=A4).build([
        Paragraph("District crop-stress brief", st["Title"]),
        Paragraph(f"Date: {date} | AOI bbox: {C.BBOX}", st["Normal"]), Paragraph(wtxt, st["Normal"]),
        Paragraph("Source: Sentinel-2 L2A (Planetary Computer). Cropland only (ESA WorldCover); cloud/shadow/water masked; "
                  "harvested or fallow fields separated from stress; stress compared with earlier dates and neighbouring fields. "
                  "Reasons are possible, not confirmed.", st["Normal"]), Spacer(1, 14), t])
    return Response(buf.getvalue(), media_type="application/pdf",
                    headers={"Content-Disposition": f"attachment; filename=brief_{date}.pdf"})

app.mount("/", StaticFiles(directory="frontend", html=True), name="ui")

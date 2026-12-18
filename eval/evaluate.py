"""python -m eval.evaluate  -> EVAL_REPORT.md
Needs eval/labels.csv with columns: lat,lon,category,stressed,date
  category: stressed_crop | healthy_crop | bare_soil | rooftop | quarry | water | cloud_shadow
  stressed: 1 only for truly stressed crop pixels, else 0.  date: one of data/meta.json dates (label by looking at that date).
"""
import time, numpy as np, pandas as pd
from sklearn.metrics import precision_recall_fscore_support
import config as C
from backend.spectrum import Store

def main():
    S = Store(); L = pd.read_csv("eval/labels.csv")
    rows = []
    for _, r in L.iterrows():
        p = S.pixel(r.lat, r.lon)
        if p is None or str(r.date) not in S.dates:
            continue
        i = S.dates.index(str(r.date))
        naive = int(p["ndvi"][i] < 0.3)                                   # baseline: single-band NDVI threshold
        s = p["stress"][i]; method = int(not np.isnan(s) and s >= C.STRESS_FLAG)
        rows.append((r.category, int(r.stressed), naive, method))
    D = pd.DataFrame(rows, columns=["cat", "y", "naive", "method"])
    out = ["# EVAL_REPORT", f"\nAOI {C.BBOX}, dates {S.dates[0]} .. {S.dates[-1]}, {len(D)} manually labelled pixels.\n",
           "## 1. Confounder false-positive rejection\n"]
    neg = D[D.y == 0]
    fpn, fpm = int(neg.naive.sum()), int(neg.method.sum())
    out.append(f"Non-stressed pixels: {len(neg)}. False positives: naive NDVI<0.3 = **{fpn}**, this method = **{fpm}** "
               f"({'-' if fpn == 0 else f'{100*(fpn-fpm)/fpn:.0f}%'} reduction).\n")
    out.append("| Category | n | Naive FP | Method FP |\n|---|---|---|---|")
    for c, g in neg.groupby("cat"):
        out.append(f"| {c} | {len(g)} | {g.naive.sum()} | {g.method.sum()} |")
    out.append("\n## 2. Precision / recall / F1 (stressed crop = positive)\n\n| Detector | Precision | Recall | F1 |\n|---|---|---|---|")
    for n in ("naive", "method"):
        p, r_, f, _ = precision_recall_fscore_support(D.y, D[n], average="binary", zero_division=0)
        out.append(f"| {n} | {p:.2f} | {r_:.2f} | {f:.2f} |")
    out.append("\n## 3. Lead time over RGB (stressed_crop pixels)\n\nRGB detector = visible greenness (VARI) falls >=25% vs first date; ours = stress score >= "
               f"{C.STRESS_FLAG}.\n\n| lat,lon | Our first flag | RGB first flag | Lead (days) |\n|---|---|---|---|")
    leads = []
    for _, r in L[L.category == "stressed_crop"].iterrows():
        p = S.pixel(r.lat, r.lon)
        if p is None:
            continue
        ours = next((d for d, s in zip(S.dates, p["stress"]) if not np.isnan(s) and s >= C.STRESS_FLAG), None)
        v0 = p["vari"][0]
        rgb = next((d for d, v in zip(S.dates, p["vari"]) if v0 > 0 and v < 0.75 * v0), None)
        lead = (np.datetime64(rgb) - np.datetime64(ours)).astype(int) if ours and rgb else None
        if lead is not None: leads.append(lead)
        out.append(f"| {r.lat:.4f},{r.lon:.4f} | {ours} | {rgb or 'not visible'} | {lead if lead is not None else 'n/a'} |")
    if leads: out.append(f"\nMean lead time: **{np.mean(leads):.1f} days**.")
    rng = np.random.default_rng(0); w, s, e, n = C.BBOX; ms = []
    for _ in range(50):
        S.cache.clear(); t0 = time.perf_counter()
        S.pixel(rng.uniform(s + .01, n - .01), rng.uniform(w + .01, e - .01)); ms.append((time.perf_counter() - t0) * 1000)
    out.append(f"\n## 4. Pixel query latency (50 random cold clicks, all dates x 12 bands)\n\np50 = **{np.percentile(ms,50):.0f} ms**, "
               f"p95 = **{np.percentile(ms,95):.0f} ms** (target < 500 ms).\n\n## Limitations\n\nManual labels, small sample, no field agronomic ground truth; "
               "Sentinel-2 is multispectral (12 bands), not hyperspectral.\n")
    open("EVAL_REPORT.md", "w").write("\n".join(out)); print("\n".join(out))

if __name__ == "__main__":
    main()

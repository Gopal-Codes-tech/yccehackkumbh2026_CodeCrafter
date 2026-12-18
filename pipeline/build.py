"""python -m pipeline.build  -> real Sentinel-2 L2A from Planetary Computer STAC -> COGs in data/.
- Items are searched UNSIGNED and signed fresh before every date (SAS tokens expire in ~45 min).
- Each date is cached in data/cache/, so re-running resumes instead of re-downloading."""
import json, os, time
from collections import defaultdict
import numpy as np, xarray as xr, rasterio
from pystac_client import Client
import planetary_computer as pc
from odc.stac import load, configure_rio
from rio_cogeo.cogeo import cog_translate
from rio_cogeo.profiles import cog_profiles
import config as C
from pipeline.spectral import compute_stress

CACHE = f"{C.DATA}/cache"
CH = {"x": 512, "y": 512}

def write_cog(path, arr, dtype, nodata, crs, tf):
    tmp = path + ".tmp.tif"
    with rasterio.open(tmp, "w", driver="GTiff", height=arr.shape[1], width=arr.shape[2],
                       count=arr.shape[0], dtype=dtype, crs=crs, transform=tf, nodata=nodata) as d:
        d.write(arr.astype(dtype))
    cog_translate(tmp, path, cog_profiles.get("deflate"), nodata=nodata, quiet=True)
    os.remove(tmp)

def pick_days(items):
    by = defaultdict(list)
    for i in items:
        by[i.datetime.date().isoformat()].append(i)
    days = sorted(d for d, v in by.items() if min(x.properties["eo:cloud_cover"] for x in v) < C.PICK_CLOUD)
    if len(days) > C.MAX_DATES:
        idx = sorted(set(np.linspace(0, len(days) - 1, C.MAX_DATES).round().astype(int)))
        days = [days[i] for i in idx]
    return {d: by[d] for d in days}

def retry(fn, what):
    for k in range(4):
        try:
            return fn()
        except Exception as e:
            print(f"   {what}: attempt {k+1} failed ({type(e).__name__}), retrying with fresh token...")
            time.sleep(4 * (k + 1))
    return None

def signed(items):
    return [pc.sign(i) for i in items]          # fresh SAS token each call

def main():
    os.makedirs(CACHE, exist_ok=True)
    configure_rio(cloud_defaults=True, GDAL_HTTP_MAX_RETRY=10, GDAL_HTTP_RETRY_DELAY=2)
    cat = Client.open(C.STAC)                    # NOT signing here on purpose
    items = list(cat.search(collections=["sentinel-2-l2a"], bbox=C.BBOX, datetime=C.DATES,
                            query={"eo:cloud_cover": {"lt": C.MAX_CLOUD}}).items())
    print(f"{len(items)} real STAC items found in AOI/date range")
    days = pick_days(items)
    used = [i for v in days.values() for i in v]
    print(f"using {len(days)} dates, {len(used)} items:")
    for i in used:
        print("  ", i.id, f"cloud={i.properties['eo:cloud_cover']:.1f}%")
    if len(days) < 3:
        raise SystemExit("Need >=3 dates: raise PICK_CLOUD or widen DATES in config.py")

    first = list(days.values())[0]
    gbox = load(signed(first), bands=["B04"], bbox=C.BBOX, resolution=C.RES, chunks={}).odc.geobox
    crs, tf = str(gbox.crs), gbox.affine

    cp = f"{CACHE}/crop.npy"
    if os.path.exists(cp):
        crop = np.load(cp)
    else:
        wc_items = list(cat.search(collections=["esa-worldcover"], bbox=C.BBOX).items())
        wc = retry(lambda: load(signed(wc_items), bands=["map"], geobox=gbox, resampling="nearest",
                                chunks=CH).compute(scheduler="threads", num_workers=8), "worldcover")
        if wc is None:
            raise SystemExit("WorldCover failed to load - re-run (progress is cached)")
        crop = (wc["map"].isel(time=0).values == 40)
        np.save(cp, crop)
    print(f"cropland pixels: {crop.mean()*100:.1f}% of AOI")
    if crop.sum() == 0:
        raise SystemExit("WorldCover found no cropland in AOI - move BBOX over farmland")

    ok = []
    for d, its in days.items():
        f = f"{CACHE}/{d}.npz"
        if os.path.exists(f):
            print(f"cached   {d}"); ok.append(d); continue
        t0 = time.time(); print(f"loading  {d} ...", flush=True)
        ds = retry(lambda: load(signed(its), bands=C.BANDS + ["SCL"], geobox=gbox, groupby="solar_day",
                                resampling="nearest", chunks=CH).compute(scheduler="threads", num_workers=8), d)
        if ds is None:
            print(f"   SKIPPED {d}"); continue
        r = []
        for b in C.BANDS:
            dn = ds[b].values[0].astype("float32"); dn[dn == 0] = np.nan
            r.append(np.clip((dn - 1000) / 10000, 0, 1.5))
        r = np.stack(r)
        dn16 = np.where(np.isnan(r), -9999, np.round(r * 10000)).astype("int16")
        np.savez_compressed(f, refl=dn16, scl=np.nan_to_num(ds["SCL"].values[0]).astype("uint8"))
        print(f"   done {d} in {time.time()-t0:.0f}s", flush=True); ok.append(d)
    if len(ok) < 3:
        raise SystemExit("Fewer than 3 dates loaded - just re-run: finished dates are cached")

    refl, scl = [], []
    for d in ok:
        z = np.load(f"{CACHE}/{d}.npz")
        r = z["refl"].astype("float32"); r[z["refl"] == -9999] = np.nan
        refl.append(r / 10000); scl.append(z["scl"])
    refl, scl = np.stack(refl), np.stack(scl)
    dates = ok
    keep = np.isin(scl, C.BAD_SCL).mean((1, 2)) < 0.6        # drop scenes that are mostly cloud
    refl, scl = refl[keep], scl[keep]
    dates = [d for d, k in zip(dates, keep) if k]
    print("dates used:", dates)

    score, regional, state = compute_stress(refl, scl, crop)
    for t, d in enumerate(dates):
        dn = np.where(np.isnan(refl[t]), -9999, np.round(refl[t] * 10000)).astype("int16")
        write_cog(f"{C.DATA}/refl_{d}.tif", dn, "int16", -9999, crs, tf)
        write_cog(f"{C.DATA}/stress_{d}.tif", np.stack([score[t], regional[t]]), "float32", float("nan"), crs, tf)
        write_cog(f"{C.DATA}/state_{d}.tif", state[t][None], "uint8", 0, crs, tf)
        print(f"   {d}: " + ", ".join(f"{C.STATE_NAMES[k]}={int((state[t]==k).sum())}" for k in (1, 2, 3, 4)))
    json.dump({"dates": dates, "bbox": C.BBOX, "wavelengths": C.WL, "bands": C.BANDS,
               "pixel_area_ha": C.RES * C.RES / 1e4, "stac_items": [i.id for i in used]},
              open(f"{C.DATA}/meta.json", "w"), indent=1)
    print("done ->", C.DATA)

if __name__ == "__main__":
    main()

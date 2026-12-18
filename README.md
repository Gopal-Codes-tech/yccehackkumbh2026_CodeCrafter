# Orbital Planet Health Monitor - Mission A (crop stress, Vidarbha)
Real Sentinel-2 L2A (Planetary Computer STAC) -> SCL + WorldCover + brightness + temporal-baseline masks ->
NDRE/NDMI/NDVI stress score 0-100 -> COGs -> FastAPI + TiTiler -> MapLibre + Plotly spectral microscope.

## Run (from project root, Python 3.10+)
    pip install -r requirements.txt
    python -m pipeline.build                 # needs internet; logs real STAC item IDs; writes data/*.tif
    uvicorn backend.main:app --port 8000     # open http://localhost:8000
    # label 40-50 pixels in eval/labels.csv (use the lat/lon shown after clicking the map), then:
    python -m eval.evaluate                  # writes EVAL_REPORT.md

Tune AOI/dates/weights in `config.py` (AOI ~15x15 km, include farmland + roofs + bare soil + water).
Stress needs >=1 earlier date as baseline, so the first date shows no stress layer (it is the baseline).


## Added features (upgrade)

The existing MapLibre + FastAPI interface has been extended without replacing the
original spectral microscope:

- **AI-style stress explanation:** `/api/explain` uses transparent rules and index
  changes to describe possible causes. It is not a generative-AI diagnosis.
- **Before/after pixel comparison:** `/api/compare` compares stress class, score,
  NDVI, NDRE and NDMI for two selected dates. The existing two-map view is retained.
- **Weather integration:** the existing `/api/weather` endpoint and Open-Meteo chart
  remain available. Weather is model data for the AOI centre, not a field station.
- **Future stress trend:** `/api/predict` provides a simple linear trend projection
  from at least three valid historical observations. It is experimental, not a
  validated ML forecast.
- **Automatic alerts:** `/api/alerts` summarises stressed hectares by date. The
  browser can show notifications while the dashboard tab is open, after permission
  is granted.
- **Hindi voice assistant:** `/api/assistant` answers questions about a selected
  map pixel. Browser speech recognition and speech synthesis are used where supported.

## Run the upgraded app

From the `orbital-health` project root in PowerShell:

```powershell
# Activate your existing virtual environment if it exists
.\venv\Scripts\Activate.ps1

# Install project dependencies
pip install -r requirements.txt

# Start the API and dashboard
uvicorn backend.main:app --reload --port 8000
```

Open `http://127.0.0.1:8000`.

### Notes about the supplied data

The supplied archive was missing `state_*.tif` files, and its `stress_*.tif`
files contained only one band although the pixel reader expects two (stress and
neighbourhood mean). The upgraded archive includes regenerated state rasters and
two-band stress rasters derived from the included Sentinel-2 cached arrays using
the existing `pipeline.spectral.compute_stress` algorithm.

If you rebuild the satellite data from source, run:

```powershell
python -m pipeline.build
```

This downloads data from Microsoft Planetary Computer and requires internet access.

### Interpretation and limitations

- Stress scores are relative index-drop indicators based on NDRE, NDMI and NDVI;
  they are not direct measurements of plant disease or soil moisture.
- The prediction endpoint is a simple trend baseline and should not be presented
  as a validated forecast.
- Weather values are model estimates at the AOI centre.
- Browser notifications require permission and work only while the dashboard is open.
- Hindi voice input depends on browser speech-recognition support and microphone
  permission. Chrome/Edge generally provide the best support.
- Independently collected field observations are still required to validate the
  stress classes and thresholds.

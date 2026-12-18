# Feature integration guide

## What changed
- `backend/main.py`: added `/api/compare`, `/api/predict`, `/api/alerts`, and `/api/assistant`.
- `frontend/index.html`: added comparison details, experimental prediction chart, alert centre with browser notifications, and Hindi text/voice assistant.
- `data/state_*.tif`: regenerated missing land-state rasters.
- `data/stress_*.tif`: repaired to contain band 1 = stress score and band 2 = neighbourhood mean, as required by `backend/spectrum.py`.

## Start
```powershell
cd "path\to\orbital-health"
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn backend.main:app --reload --port 8000
```
Visit http://127.0.0.1:8000.

## How to use
1. Select a date and click a valid pixel on the map.
2. Read the existing explanation panel.
3. Enable **Compare two dates**, choose Date A and Date B, and click the map to see per-pixel changes.
4. See the 30-day trend estimate for the selected pixel. It requires at least three valid observations.
5. Review area-level alerts. Click **Enable browser notifications** and allow permission if you want desktop notifications while the dashboard remains open.
6. For Hindi voice, click **Speak Hindi**, allow microphone permission, ask a question, then click **सुनें** to hear the answer. If speech recognition is unsupported, type into the question box and click Ask.

## Important scientific caveats
- "AI Stress Explanation" is explainable rule-based interpretation, not a generative AI model.
- The forecast is a linear trend baseline, not a validated machine-learning forecast.
- Weather is model data for the AOI centre, not a local weather-station observation.
- Stress classes and thresholds need independent field validation.
- The supplied raster data ends on 2026-12-03; the trend's target date is relative to that last satellite observation, not today's date.

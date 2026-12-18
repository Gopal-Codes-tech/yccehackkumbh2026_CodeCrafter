# Central settings. Change BBOX / DATES for your own AOI (keep it ~15x15 km).
STAC = "https://planetarycomputer.microsoft.com/api/stac/v1"
BBOX = [79.00, 21.05, 79.15, 21.20]          # Nagpur / Hingna side, Vidarbha
DATES = "2026-10-01/2026-12-18"
MAX_CLOUD = 30
RES = 20                                      # metres
DATA = "data"
# Sentinel-2 L2A: 12 spectral bands (B10 is not in L2A) and centre wavelengths (nm)
BANDS = ["B01","B02","B03","B04","B05","B06","B07","B08","B8A","B09","B11","B12"]
WL    = [443, 490, 560, 665, 705, 740, 783, 842, 865, 945, 1610, 2190]
# Stress model
W = {"ndre": 0.4, "ndmi": 0.3, "ndvi": 0.3}   # weights of relative index drop
FULL_DROP = 0.30                              # 30% relative drop = score 100
CLASSES = [(20, "Healthy"), (40, "Mild"), (65, "Moderate"), (101, "Severe")]
STRESS_FLAG = 40                              # score >= 40 counts as "stressed"
BAD_SCL = [0, 1, 3, 6, 8, 9, 10, 11]          # nodata, defect, shadow, water, cloud, cirrus, snow
# Download limits (51 scenes at once overloads the server)
MAX_DATES = 10
PICK_CLOUD = 15       # only dates whose best scene has < this % cloud
# --- Round 1 additions ---
HARVEST_NDVI = 0.25     # NDVI below this on a previously green crop pixel = harvested / fallow
HARVEST_REL = 0.55      # or NDVI fell by more than 55% vs baseline
NEIGHBOR = 15           # pixels (15 x 20 m = 300 m) window for neighbour comparison
ANOM_MIN = 15           # score must exceed neighbourhood mean by this to be a LOCAL anomaly
STATE_NAMES = {1: "Normal", 2: "Stressed (local anomaly)", 3: "Declining (area-wide)", 4: "Harvested / fallow"}

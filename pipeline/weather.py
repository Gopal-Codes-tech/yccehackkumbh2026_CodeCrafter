"""python -m pipeline.weather -> data/weather.json (Open-Meteo daily model data for the AOI centre; no API key)."""
import json, urllib.request
import config as C

def main():
    lat = (C.BBOX[1] + C.BBOX[3]) / 2; lon = (C.BBOX[0] + C.BBOX[2]) / 2
    base = "https://api.open-meteo.com/v1/forecast"
    d0 = "temperature_2m_max,temperature_2m_min,precipitation_sum"
    j = None
    for daily in (d0 + ",relative_humidity_2m_mean", d0):
        url = f"{base}?latitude={lat:.3f}&longitude={lon:.3f}&daily={daily}&past_days=92&forecast_days=1&timezone=Asia%2FKolkata"
        try:
            j = json.load(urllib.request.urlopen(url, timeout=40)); break
        except Exception as e:
            print("retry without humidity:", type(e).__name__, e)
    if j is None:
        raise SystemExit("Weather download failed (check internet)")
    d = j["daily"]
    json.dump({"time": d["time"], "tmax": d["temperature_2m_max"], "tmin": d["temperature_2m_min"],
               "rain": d["precipitation_sum"], "rh": d.get("relative_humidity_2m_mean"),
               "source": "Open-Meteo model data at AOI centre (not a ground station)"},
              open(f"{C.DATA}/weather.json", "w"))
    print("saved", len(d["time"]), "days:", d["time"][0], "->", d["time"][-1])

if __name__ == "__main__":
    main()

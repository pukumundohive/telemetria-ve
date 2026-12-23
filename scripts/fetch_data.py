import json
import os
from datetime import datetime, timezone
import urllib.request

def fetch_json(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": "telemetria-ve-v1/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))

def get_open_meteo():
    places = [
        {"name": "Caracas", "lat": 10.4806, "lon": -66.9036},
        {"name": "Maracaibo", "lat": 10.6427, "lon": -71.6125},
        {"name": "Ciudad Guayana", "lat": 8.3536, "lon": -62.6410},
    ]
    out = {"status": "ok", "places": []}
    for p in places:
        url = (
            f"https://api.open-meteo.com/v1/forecast?"
            f"latitude={p['lat']}&longitude={p['lon']}"
            f"&daily=temperature_2m_max&current=temperature_2m"
            f"&timezone=America%2FCaracas&past_days=6&forecast_days=1"
        )
        d = fetch_json(url)
        out["places"].append({
            "name": p["name"],
            "current_temp": d.get("current", {}).get("temperature_2m"),
            "current_time": d.get("current", {}).get("time"),
            "dates": d.get("daily", {}).get("time", []),
            "temp_max": d.get("daily", {}).get("temperature_2m_max", []),
        })
    return out

def get_world_bank():
    url = "https://api.worldbank.org/v2/country/VEN/indicator/SP.POP.TOTL?format=json&per_page=8"
    data = fetch_json(url)
    rows = [x for x in (data[1] if len(data) > 1 else []) if x.get("value") is not None]
    rows.reverse()
    return {
        "status": "ok" if rows else "error",
        "rows": [{"year": r["date"], "value": r["value"]} for r in rows],
    }

def get_gdelt():
    url = "https://api.gdeltproject.org/api/v2/doc/doc?query=Venezuela&mode=artlist&maxrecords=25&format=json"
    data = fetch_json(url)
    arts = data.get("articles", [])
    return {
        "status": "ok",
        "count": len(arts),
        "sample_titles": [a.get("title", "") for a in arts[:5] if a.get("title")],
    }

def main():
    os.makedirs("data", exist_ok=True)
    result = {
        "updated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "author": "nahupadilla",
        "sources": {},
    }
    for key, fn in [("open_meteo", get_open_meteo), ("world_bank", get_world_bank), ("gdelt", get_gdelt)]:
        try:
            result["sources"][key] = fn()
        except Exception as e:
            result["sources"][key] = {"status": "error", "error": str(e)}

    with open("data/latest.json", "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    main()

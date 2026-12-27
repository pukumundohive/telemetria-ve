import json
import os
import time
from datetime import datetime, timezone
import urllib.error
import urllib.request

def fetch_json(url, timeout=25, retries=3, backoff=8):
    req = urllib.request.Request(url, headers={"User-Agent": "telemetria-ve-v1/1.0"})
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < retries - 1:
                time.sleep(backoff * (attempt + 1))
                continue
            raise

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
    url = (
        "https://api.gdeltproject.org/api/v2/doc/doc"
        "?query=Venezuela&mode=artlist&maxrecords=15&timespan=7d&format=json"
    )
    data = fetch_json(url, timeout=30, retries=3, backoff=15)
    arts = data.get("articles", [])
    return {
        "status": "ok",
        "count": len(arts),
        "sample_titles": [a.get("title", "") for a in arts[:5] if a.get("title")],
    }

def get_opensky_vzla():
    # Cuadrante aproximado del espacio aéreo de Venezuela
    url = "https://opensky-network.org/api/states/all?lamin=0.6&lomin=-73.4&lamax=12.3&lomax=-59.8"
    data = fetch_json(url, timeout=25, retries=2, backoff=6)
    states = data.get("states") or []
    on_ground = sum(1 for s in states if len(s) > 8 and s[8] is True)
    airborne = max(0, len(states) - on_ground)
    return {
        "status": "ok",
        "provider": "OpenSky Network (referencia tráfico aéreo; visual en Flightradar24)",
        "total_states": len(states),
        "airborne": airborne,
        "on_ground": on_ground,
    }

def get_airbnb_venemetrics():
    path = "data/airbnb_venemetrics.json"
    if not os.path.exists(path):
        return {"status": "error", "error": "Falta data/airbnb_venemetrics.json"}
    with open(path, "r", encoding="utf-8") as f:
        snap = json.load(f)
    snap["status"] = "ok"
    return snap

def main():
    os.makedirs("data", exist_ok=True)
    prev_path = "data/latest.json"
    prev_data = {}
    if os.path.exists(prev_path):
        try:
            with open(prev_path, "r", encoding="utf-8") as f:
                prev_data = json.load(f)
        except Exception:
            prev_data = {}

    now_utc = datetime.now(timezone.utc)
    result = {
        "updated_utc": now_utc.strftime("%Y-%m-%d %H:%M UTC"),
        "author": "nahupadilla",
        "sources": {},
    }

    sources = [
        ("open_meteo", get_open_meteo),
        ("world_bank", get_world_bank),
        ("gdelt", get_gdelt),
        ("opensky_vzla", get_opensky_vzla),
        ("airbnb_venemetrics", get_airbnb_venemetrics),
    ]

    for key, fn in sources:
        try:
            result["sources"][key] = fn()
        except Exception as e:
            fallback = prev_data.get("sources", {}).get(key)
            if fallback and fallback.get("status") == "ok":
                copy_fb = dict(fallback)
                copy_fb["stale_fallback"] = True
                copy_fb["last_error"] = str(e)
                result["sources"][key] = copy_fb
            else:
                result["sources"][key] = {"status": "error", "error": str(e)}

    with open(prev_path, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    day_path = f"data/history_{now_utc.strftime('%Y-%m-%d')}.json"
    with open(day_path, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    main()

"""Risc incendiu de vegetație: Open-Meteo + Sateliți Copernicus + Model SeasFire ONNX."""
import os
import time
import asyncio
from pathlib import Path
from datetime import datetime, timedelta, timezone
import numpy as np
from shapely.geometry import Point, mapping
from .common import clip
from romania_grid import DEFAULT_SCAN_COORDS

try:
    import onnxruntime as ort
except ImportError:
    ort = None

CDSE_TOKEN_URL = "https://identity.dataspace.copernicus.eu/auth/realms/CDSE/protocol/openid-connect/token"
CDSE_STATS_URL = "https://sh.dataspace.copernicus.eu/api/v1/statistics"
MODEL_PATH = Path(__file__).parent / "models" / "fire_seasfire.onnx"

_token_cache = {"access_token": None, "expires_at": 0.0}
_ort_session = (
    ort.InferenceSession(str(MODEL_PATH), providers=["CPUExecutionProvider"])
    if (ort is not None and MODEL_PATH.exists())
    else None
)

# Sentinel-2 L2A: NDVI cu mască automată de nori (SCL)
EVALSCRIPT_S2_NDVI = """
//VERSION=3
function setup() {
  return {
    input: [{ bands: ["B04", "B08", "SCL", "dataMask"] }],
    output: [
      { id: "ndvi", bands: 1, sampleType: "FLOAT32" },
      { id: "dataMask", bands: 1 }
    ]
  };
}
function evaluatePixel(s) {
  let invalid = [0, 1, 3, 8, 9, 10].includes(s.SCL);
  let valid = (s.dataMask === 1 && !invalid) ? 1 : 0;
  let ndvi = (s.B08 - s.B04) / (s.B08 + s.B04 + 1e-6);
  return { ndvi: [ndvi], dataMask: [valid] };
}
"""

# Sentinel-3 SLSTR: temperatură la suprafața solului (S8) + canal focare active (F1)
EVALSCRIPT_S3_LST = """
//VERSION=3
function setup() {
  return {
    input: [{ bands: ["S8", "F1", "dataMask"] }],
    output: [
      { id: "thermal", bands: 2, sampleType: "FLOAT32" },
      { id: "dataMask", bands: 1 }
    ]
  };
}
function evaluatePixel(s) {
  let valid = (s.dataMask === 1 && s.S8 > 0) ? 1 : 0;
  return { thermal: [s.S8, s.F1], dataMask: [valid] };
}
"""


async def _get_cdse_token(c) -> str | None:
    """Obține și păstrează în cache token-ul OAuth2 pentru Copernicus Data Space Ecosystem."""
    now = time.time()
    if _token_cache["access_token"] and now < _token_cache["expires_at"] - 30:
        return _token_cache["access_token"]

    cid = os.getenv("CDSE_CLIENT_ID")
    csec = os.getenv("CDSE_CLIENT_SECRET")
    if not cid or not csec:
        return None

    r = await c.post(
        CDSE_TOKEN_URL,
        data={
            "grant_type": "client_credentials",
            "client_id": cid,
            "client_secret": csec,
        },
    )
    if r.status_code != 200:
        return None

    data = r.json()
    _token_cache["access_token"] = data["access_token"]
    _token_cache["expires_at"] = now + data.get("expires_in", 600)
    return _token_cache["access_token"]


async def _fetch_copernicus_buckets(c, lat: float, lon: float) -> dict:
    """Extrage din Copernicus 4 ferestre a câte 8 zile (32 zile) pentru NDVI și LST."""
    token = await _get_cdse_token(c)
    if not token:
        return {}

    delta = 0.005  # ~1 km x 1 km în jurul punctului (lat, lon)
    bbox = [lon - delta, lat - delta, lon + delta, lat + delta]
    end_dt = datetime.now(timezone.utc)
    start_dt = end_dt - timedelta(days=32)
    time_range = {
        "from": start_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "to": end_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    def payload(collection: str, evalscript: str, max_cc: int | None = None) -> dict:
        flt = {"timeRange": time_range}
        if max_cc is not None:
            flt["maxCloudCoverage"] = max_cc
        return {
            "input": {
                "bounds": {
                    "bbox": bbox,
                    "properties": {"crs": "http://www.opengis.net/def/crs/OGC/1.3/CRS84"},
                },
                "data": [{"type": collection, "dataFilter": flt}],
            },
            "aggregation": {
                "timeRange": time_range,
                "aggregationInterval": {"of": "P8D"},
                "evalscript": evalscript,
            },
        }

    s2_res, s3_res = await asyncio.gather(
        c.post(CDSE_STATS_URL, headers=headers, json=payload("sentinel-2-l2a", EVALSCRIPT_S2_NDVI, max_cc=70)),
        c.post(CDSE_STATS_URL, headers=headers, json=payload("sentinel-3-slstr", EVALSCRIPT_S3_LST)),
        return_exceptions=True,
    )

    ndvi_series = [None] * 4
    lst_series = [None] * 4
    max_f1_k = 0.0

    # Extragem cele 4 ferestre de 8 zile (ordonate de la cea mai recentă la cea mai veche)
    if not isinstance(s2_res, Exception) and s2_res.status_code == 200:
        for idx, b in enumerate(reversed(s2_res.json().get("data", [])[:4])):
            st = b.get("outputs", {}).get("ndvi", {}).get("bands", {}).get("B0", {}).get("stats", {})
            if st.get("sampleCount", 0) > 0:
                ndvi_series[idx] = float(st["mean"])

    if not isinstance(s3_res, Exception) and s3_res.status_code == 200:
        for idx, b in enumerate(reversed(s3_res.json().get("data", [])[:4])):
            bands = b.get("outputs", {}).get("thermal", {}).get("bands", {})
            st_lst = bands.get("B0", {}).get("stats", {})
            st_f1 = bands.get("B1", {}).get("stats", {})
            if st_lst.get("sampleCount", 0) > 0:
                lst_series[idx] = float(st_lst["mean"])
            if idx == 0 and st_f1.get("sampleCount", 0) > 0:
                max_f1_k = float(st_f1["max"])

    return {"ndvi_lags": ndvi_series, "lst_lags": lst_series, "max_f1_k": max_f1_k}


def _fill_missing(series: list, default_val: float) -> list[float]:
    """Completează ferestrele blocate de nori cu cea mai apropiată valoare validă."""
    valid = [v for v in series if v is not None]
    last = valid[0] if valid else default_val
    filled = []
    for v in series:
        if v is not None:
            last = v
        filled.append(last)
    return filled


def _clean_vals(values: list) -> list[float]:
    return [float(v) for v in values if v is not None]


async def fire_risk(c, lat: float, lon: float) -> dict:
    # 29 zile trecute + 3 zile prognoză = 32 zile (768 ore = 4 ferestre x 192 ore)
    weather_task = c.get(
        "https://api.open-meteo.com/v1/forecast",
        params={
            "latitude": lat,
            "longitude": lon,
            "past_days": 29,
            "forecast_days": 3,
            "hourly": "temperature_2m,relative_humidity_2m,wind_speed_10m,precipitation,shortwave_radiation,soil_moisture_0_to_7cm",
        },
    )
    sat_task = _fetch_copernicus_buckets(c, lat, lon)

    w_res, sat = await asyncio.gather(weather_task, sat_task)
    w = w_res.json()["hourly"]

    # Statistici pe următoarele 72h (ultimele 72 valori orare) pentru label și fallback
    t_next = max(_clean_vals(w["temperature_2m"][-72:]))
    rh_next = min(_clean_vals(w["relative_humidity_2m"][-72:]))
    ws_next = max(_clean_vals(w["wind_speed_10m"][-72:]))
    pr_next = sum(_clean_vals(w["precipitation"][-72:]))

    # Pregătim seriile satelitare (cu fallback dacă au fost nori)
    has_sat_ndvi = any(v is not None for v in sat.get("ndvi_lags", []))
    ndvi_lags = _fill_missing(sat.get("ndvi_lags", [None] * 4), default_val=0.55)
    lst_lags = _fill_missing(sat.get("lst_lags", [None] * 4), default_val=t_next + 273.15)
    active_hotspot = sat.get("max_f1_k", 0.0) > 325.0

    if _ort_session is not None:
        # Construim vectorul cu 32 de features (4 lags x 8 variabile) în ordinea exactă din train_seasfire.py
        features = []
        total_hours = len(w["temperature_2m"])
        for lag in range(4):
            end_h = total_hours - lag * 192
            start_h = max(0, end_h - 192)

            t_slice = _clean_vals(w["temperature_2m"][start_h:end_h])
            rh_slice = _clean_vals(w["relative_humidity_2m"][start_h:end_h])
            ws_slice = _clean_vals(w["wind_speed_10m"][start_h:end_h])
            pr_slice = _clean_vals(w["precipitation"][start_h:end_h])
            rad_slice = _clean_vals(w["shortwave_radiation"][start_h:end_h])
            soil_slice = _clean_vals(w["soil_moisture_0_to_7cm"][start_h:end_h])

            features.extend([
                float(np.max(t_slice)) if t_slice else t_next,
                float(np.mean(rh_slice)) if rh_slice else rh_next,
                float(np.mean(ws_slice)) if ws_slice else ws_next,
                float(np.sum(pr_slice)) if pr_slice else pr_next,
                float(np.mean(rad_slice)) if rad_slice else 150.0,
                float(np.mean(soil_slice)) if soil_slice else 0.2,
                ndvi_lags[lag],
                lst_lags[lag],
            ])

        input_tensor = np.array([features], dtype=np.float32)
        probs = _ort_session.run(None, {"float_input": input_tensor})[1]
        risk = float(probs[0][1])

        # Suprascriem la 1.0 dacă Sentinel-3 detectează deja anomalie termică activă
        if active_hotspot:
            risk = 1.0
    else:
        # Fallback la formula ta inițială dacă modelul ONNX nu a fost încă generat
        risk = clip(
            0.4 * clip((t_next - 20) / 20)
            + 0.35 * clip((50 - rh_next) / 40)
            + 0.15 * clip(ws_next / 40)
            + (0.1 if pr_next < 1 else 0)
        )

    sat_parts = []
    if has_sat_ndvi:
        sat_parts.append(f"NDVI {ndvi_lags[0]:.2f}")
    if active_hotspot:
        sat_parts.append("FOCAR ACTIV")
    sat_suffix = (" | " + ", ".join(sat_parts)) if sat_parts else ""

    return {
        "type": "wildfire",
        "risk": round(risk, 2),
        "lat": lat,
        "lon": lon,
        "label": f"Incendiu: max {t_next:.0f}°C, umiditate min {rh_next:.0f}%, vânt {ws_next:.0f} km/h{sat_suffix}",
    }


async def get_fire_unsafe_zones(c, threshold: float = 0.03, radius_deg: float = 0.08) -> dict:
    sem = asyncio.Semaphore(10)

    async def _eval(lat: float, lon: float):
        async with sem:
            try:
                return await fire_risk(c, lat, lon)
            except Exception:
                return None

    results = await asyncio.gather(*(_eval(lat, lon) for lat, lon in DEFAULT_SCAN_COORDS))
    features = [
        {
            "type": "Feature",
            "geometry": mapping(Point(r["lon"], r["lat"]).buffer(radius_deg)),
            "properties": {
                "type": "wildfire",
                "lat": r["lat"],
                "lon": r["lon"],
                "risk": r["risk"],
                "label": r["label"],
            },
        }
        for r in results
        if isinstance(r, dict) and r["risk"] >= threshold
    ]
    return {"type": "FeatureCollection", "features": features}
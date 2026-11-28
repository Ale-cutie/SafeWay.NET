"""Risc inundații: Radar Sentinel-1 SAR (Copernicus) + Model hidrologic GloFAS + Precipitații Open-Meteo."""
import os
import time
import asyncio
from datetime import datetime, timedelta, timezone
import numpy as np
from .common import clip

CDSE_TOKEN_URL = "https://identity.dataspace.copernicus.eu/auth/realms/CDSE/protocol/openid-connect/token"
CDSE_STATS_URL = "https://sh.dataspace.copernicus.eu/api/v1/statistics"
GLOFAS_FLOOD_URL = "https://flood-api.open-meteo.com/v1/flood"
WEATHER_FORECAST_URL = "https://api.open-meteo.com/v1/forecast"

_token_cache = {"access_token": None, "expires_at": 0.0}

# Sentinel-1 GRD (Radar SAR): vede prin nori și detectează acumulările de apă în decibeli (VV / VH)
EVALSCRIPT_S1_SAR = """
//VERSION=3
function setup() {
  return {
    input: [{ bands: ["VV", "VH", "dataMask"] }],
    output: [
      { id: "sar", bands: 2, sampleType: "FLOAT32" },
      { id: "dataMask", bands: 1 }
    ]
  };
}
function evaluatePixel(s) {
  let valid = (s.dataMask === 1 && s.VV > 0 && s.VH > 0) ? 1 : 0;
  let vv_db = valid ? (10.0 * Math.log(s.VV) / Math.LN10) : -30.0;
  let vh_db = valid ? (10.0 * Math.log(s.VH) / Math.LN10) : -35.0;
  return { sar: [vv_db, vh_db], dataMask: [valid] };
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


async def _fetch_sentinel1_sar(c, lat: float, lon: float) -> dict:
    """Compară semnalul radar Sentinel-1 (VV dB) din ultimele 10 zile față de media ultimelor 30 zile."""
    token = await _get_cdse_token(c)
    if not token:
        return {}

    delta = 0.008  # ~1.5 km x 1.5 km în jurul punctului
    bbox = [lon - delta, lat - delta, lon + delta, lat + delta]
    end_dt = datetime.now(timezone.utc)
    start_dt = end_dt - timedelta(days=30)
    time_range = {
        "from": start_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "to": end_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
    }

    payload = {
        "input": {
            "bounds": {
                "bbox": bbox,
                "properties": {"crs": "http://www.opengis.net/def/crs/OGC/1.3/CRS84"},
            },
            "data": [
                {
                    "type": "sentinel-1-grd",
                    "dataFilter": {
                        "timeRange": time_range,
                        "acquisitionMode": "IW",
                        "polarization": "DV",
                    },
                }
            ],
        },
        "aggregation": {
            "timeRange": time_range,
            "aggregationInterval": {"of": "P10D"},
            "evalscript": EVALSCRIPT_S1_SAR,
        },
    }

    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    try:
        res = await c.post(CDSE_STATS_URL, headers=headers, json=payload)
        if res.status_code != 200:
            return {}

        buckets = res.json().get("data", [])
        vv_series = []
        for b in reversed(buckets[:3]):  # de la cea mai recentă fereastră la cea mai veche
            st_vv = b.get("outputs", {}).get("sar", {}).get("bands", {}).get("B0", {}).get("stats", {})
            if st_vv.get("sampleCount", 0) > 0:
                vv_series.append(float(st_vv["mean"]))

        if not vv_series:
            return {}

        recent_vv_db = vv_series[0]
        baseline_vv_db = float(np.mean(vv_series[1:])) if len(vv_series) > 1 else recent_vv_db
        return {
            "recent_vv_db": recent_vv_db,
            "baseline_vv_db": baseline_vv_db,
            "vv_drop_db": baseline_vv_db - recent_vv_db,
        }
    except Exception:
        return {}


def _clean_vals(values: list) -> list[float]:
    return [float(v) for v in values if v is not None]


async def _fetch_glofas_discharge(c, lat: float, lon: float) -> dict:
    """Interoghează modelul operațional Copernicus GloFAS (debitul râurilor în m³/s)."""
    try:
        res = await c.get(
            GLOFAS_FLOOD_URL,
            params={
                "latitude": lat,
                "longitude": lon,
                "daily": "river_discharge,river_discharge_mean,river_discharge_max",
                "past_days": 14,
                "forecast_days": 4,
            },
        )
        if res.status_code != 200:
            return {}

        daily = res.json().get("daily", {})
        discharge = daily.get("river_discharge", [])
        discharge_mean = _clean_vals(daily.get("river_discharge_mean", []))

        past_q = _clean_vals(discharge[:14])
        forecast_q = _clean_vals(discharge[14:])

        peak_q = max(forecast_q) if forecast_q else (past_q[-1] if past_q else 0.0)
        baseline_q = (
            float(np.mean(discharge_mean))
            if discharge_mean
            else (float(np.mean(past_q)) if past_q else 0.0)
        )

        return {
            "peak_q": peak_q,
            "baseline_q": baseline_q,
            "ratio": peak_q / max(baseline_q, 1.0),
        }
    except Exception:
        return {}


async def flood_risk(c, lat: float, lon: float) -> dict:
    weather_task = c.get(
        WEATHER_FORECAST_URL,
        params={
            "latitude": lat,
            "longitude": lon,
            "past_days": 3,
            "forecast_days": 3,
            "hourly": "precipitation,soil_moisture_0_to_7cm",
        },
    )
    glofas_task = _fetch_glofas_discharge(c, lat, lon)
    sar_task = _fetch_sentinel1_sar(c, lat, lon)

    w_res, glofas, sar = await asyncio.gather(weather_task, glofas_task, sar_task)
    w = w_res.json().get("hourly", {})

    precip_vals = _clean_vals(w.get("precipitation", []))
    soil_vals = _clean_vals(w.get("soil_moisture_0_to_7cm", []))

    rain_past_72h = sum(precip_vals[:72]) if precip_vals else 0.0
    rain_next_72h = sum(precip_vals[-72:]) if precip_vals else 0.0
    rain_total_6d = rain_past_72h + rain_next_72h

    # Maximul precipitațiilor pe o fereastră de 24h (indicator de viitură rapidă / flash flood)
    max_rain_24h = 0.0
    if len(precip_vals) >= 24:
        max_rain_24h = max(sum(precip_vals[i : i + 24]) for i in range(len(precip_vals) - 23))
    else:
        max_rain_24h = sum(precip_vals)

    soil_moisture = max(soil_vals[-72:]) if soil_vals else 0.25

    # 1. Scor pluvial (ploi torențiale + sol deja saturat cu apă)
    rain_24h_score = clip((max_rain_24h - 15.0) / 45.0)      # >60 mm/24h => 1.0
    rain_6d_score = clip((rain_total_6d - 30.0) / 90.0)      # >120 mm/6 zile => 1.0
    soil_score = clip((soil_moisture - 0.30) / 0.16)         # >0.46 m³/m³ => 1.0
    pluvial_score = clip(0.45 * rain_24h_score + 0.30 * rain_6d_score + 0.25 * soil_score)

    # 2. Scor fluvial din Copernicus GloFAS (creșterea debitului față de media istorică)
    peak_q = glofas.get("peak_q", 0.0)
    q_ratio = glofas.get("ratio", 1.0)
    if peak_q > 5.0:  # ignorăm pâraiele foarte mici / zonele fără curs de apă major
        fluvial_score = clip((q_ratio - 1.2) / 1.8)          # debit > 3x media => 1.0
    else:
        fluvial_score = 0.0

    # 3. Scor satelit Sentinel-1 SAR (apa stătătoare scade brusc reflexia radar VV în dB)
    sar_score = 0.0
    vv_drop = sar.get("vv_drop_db", 0.0)
    recent_vv = sar.get("recent_vv_db")
    if recent_vv is not None and recent_vv < -13.5 and vv_drop > 1.5:
        sar_score = clip((vv_drop - 1.5) / 4.0)              # scădere > 5.5 dB => 1.0

    # Combinare: păstrăm sensibilitate ridicată dacă oricare dintre surse indică pericol major
    weighted = 0.45 * fluvial_score + 0.35 * pluvial_score + 0.20 * sar_score
    peak_signal = max(fluvial_score, pluvial_score, sar_score)
    risk = clip(0.55 * weighted + 0.45 * peak_signal)

    # Construire etichetă descriptivă pentru UI și API
    details = [f"ploaie 72h: {rain_next_72h:.0f} mm", f"sol {soil_moisture * 100:.0f}%"]
    if peak_q > 5.0:
        details.append(f"debit râu {peak_q:.0f} m³/s ({q_ratio:.1f}x)")
    if recent_vv is not None:
        details.append(f"SAR {recent_vv:.1f} dB")

    return {
        "type": "flood",
        "risk": round(risk, 2),
        "lat": lat,
        "lon": lon,
        "label": f"Inundație: {', '.join(details)}",
    }
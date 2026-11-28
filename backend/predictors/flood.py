"""Risc inundație = precipitații prognozate 48h + creșterea debitului râurilor (Open-Meteo Flood API, bazat pe GloFAS/Copernicus).
Euristică de pornire: calibrează ponderile pe evenimente reale (ex. Copernicus EMS)."""
from .common import clip

async def flood_risk(c, lat, lon):
    w = (await c.get("https://api.open-meteo.com/v1/forecast", params={
        "latitude": lat, "longitude": lon, "hourly": "precipitation", "forecast_days": 2})).json()
    rain = sum(w["hourly"]["precipitation"])
    f = (await c.get("https://flood-api.open-meteo.com/v1/flood", params={
        "latitude": lat, "longitude": lon, "daily": "river_discharge", "forecast_days": 7})).json()
    q = [x for x in f["daily"]["river_discharge"] if x is not None]
    growth = (max(q) / max(q[0], 0.1)) if q else 1.0
    risk = clip(0.6 * clip(rain / 80) + 0.4 * clip(growth - 1))
    return {"type": "flood", "risk": round(risk, 2), "lat": lat, "lon": lon,
            "label": f"Inundații: {rain:.0f} mm/48h, debit râu x{growth:.1f} în 7 zile"}

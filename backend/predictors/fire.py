"""Risc incendiu de vegetație din vreme (temperatură, umiditate, vânt, lipsa ploii) – Open-Meteo.
Pas următor: NASA FIRMS (focare active din satelit) și indicele NDVI din Sentinel-2."""
from .common import clip

async def fire_risk(c, lat, lon):
    w = (await c.get("https://api.open-meteo.com/v1/forecast", params={
        "latitude": lat, "longitude": lon, "forecast_days": 3,
        "hourly": "temperature_2m,relative_humidity_2m,wind_speed_10m,precipitation"})).json()["hourly"]
    t, rh, ws, pr = max(w["temperature_2m"]), min(w["relative_humidity_2m"]), max(w["wind_speed_10m"]), sum(w["precipitation"])
    risk = clip(0.4 * clip((t - 20) / 20) + 0.35 * clip((50 - rh) / 40) + 0.15 * clip(ws / 40) + (0.1 if pr < 1 else 0))
    return {"type": "wildfire", "risk": round(risk, 2), "lat": lat, "lon": lon,
            "label": f"Incendiu: max {t:.0f}°C, umiditate min {rh:.0f}%, vânt {ws:.0f} km/h"}

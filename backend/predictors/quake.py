"""Activitate seismică recentă (USGS). Cutremurele NU pot fi prezise științific; aplicația arată
activitate recentă + magnitudine maximă, nu o 'predicție'."""
from datetime import datetime, timedelta, timezone
from .common import clip

async def quake_activity(c, lat, lon, radius_km=300):
    start = (datetime.now(timezone.utc) - timedelta(days=7)).strftime("%Y-%m-%d")
    r = (await c.get("https://earthquake.usgs.gov/fdsnws/event/1/query", params={
        "format": "geojson", "latitude": lat, "longitude": lon, "maxradiuskm": radius_km,
        "starttime": start, "minmagnitude": 2.5})).json()
    ev = r.get("features", [])
    if not ev:
        return None
    top = max(ev, key=lambda e: e["properties"]["mag"] or 0)
    m = top["properties"]["mag"] or 0
    lon2, lat2 = top["geometry"]["coordinates"][:2]
    return {"type": "earthquake", "risk": round(clip((m - 2.5) / 4.5), 2), "lat": lat2, "lon": lon2,
            "label": f"Seism M{m:.1f} ({top['properties']['place']}); {len(ev)} evenimente în 7 zile"}

"""Uneltele pe care SafeWay AI le poate apela: datele reale ale aplicației."""
import math
from typing import Any, Callable

import httpx

_P: dict[str, Callable] = {}


def configure_chat(**providers: Callable) -> None:
    """main.py înregistrează: hazards=get_hazard_data, predictions=get_route_predictions."""
    _P.update(providers)


def _km(lat1, lon1, lat2, lon2) -> float:
    p = math.pi / 180
    a = (math.sin((lat2 - lat1) * p / 2) ** 2
         + math.cos(lat1 * p) * math.cos(lat2 * p) * math.sin((lon2 - lon1) * p / 2) ** 2)
    return 12742 * math.asin(math.sqrt(a))


LOC = {"lat": {"type": "number"}, "lon": {"type": "number"}}
TOOLS = [
    {
        "name": "get_risk_predictions",
        "description": "Predicții experimentale de risc (inundații, incendii, activitate seismică) în jurul unei "
                       "locații: scor 0-1 și detaliile din date (precipitații, temperatură, umiditate etc.).",
        "input_schema": {"type": "object", "properties": LOC, "required": ["lat", "lon"]},
    },
    {
        "name": "get_hazards_nearby",
        "description": "Zonele de hazard active din aplicație în raza dată, plus statusul datelor (demo sau verificate).",
        "input_schema": {"type": "object", "properties": {**LOC, "radius_km": {"type": "number"}},
                         "required": ["lat", "lon"]},
    },
    {
        "name": "geocode_place",
        "description": "Găsește coordonatele unui loc după nume.",
        "input_schema": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]},
    },
]


async def run_tool(name: str, args: dict[str, Any]) -> Any:
    if name == "get_risk_predictions":
        items = await _P["predictions"](float(args["lat"]), float(args["lon"]))
        return [{"type": i["type"], "risk": i["risk"], "details": i["label"], "lat": i["lat"], "lon": i["lon"]}
                for i in items[:8]]

    if name == "get_hazards_nearby":
        lat, lon = float(args["lat"]), float(args["lon"])
        radius = float(args.get("radius_km", 25))
        data = _P["hazards"]()
        near = []
        for h in data["hazards"]:
            if h.get("lat") is None:  # poligon: nu avem distanța exactă
                near.append({"type": h.get("type"), "label": h.get("label"), "shape": "polygon"})
                continue
            d = _km(lat, lon, h["lat"], h["lon"])
            if d <= radius:
                near.append({"type": h.get("type"), "label": h.get("label"),
                             "distance_km": round(d, 1), "radius_m": h.get("radius_m")})
        return {"data_status": data["status"], "radius_km": radius, "hazards": near[:15]}

    if name == "geocode_place":
        async with httpx.AsyncClient(timeout=10, headers={"User-Agent": "SafeWay.NET-hackathon"}) as c:
            r = await c.get("https://nominatim.openstreetmap.org/search",
                            params={"format": "json", "limit": 3, "q": args["query"]})
            r.raise_for_status()
        return [{"name": x["display_name"], "lat": float(x["lat"]), "lon": float(x["lon"])} for x in r.json()]

    raise ValueError(f"Unealtă necunoscută: {name}")

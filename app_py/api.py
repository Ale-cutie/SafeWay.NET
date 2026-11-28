"""Python API client, GPS geometry math, and local hazard-routing adapter."""
import copy
import math
import os
import re
import sys
import time
from pathlib import Path
from typing import Any

import httpx


BACKEND_DIR = str(Path(__file__).resolve().parent.parent / "backend")
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from demo_hazards import (  # noqa: E402
    DEMO_EDGES,
    DEMO_NODES,
    compute_demo_routes,
    get_scenario,
    list_scenarios,
    search_demo_places,
)
from routing import NATURAL_HAZARDS  # noqa: E402


BASE_URL = os.getenv("SAFEWAY_API_URL", "http://localhost:8000").rstrip("/")

CENTER = {"lat": 45.7520, "lon": 21.2300}

PLANS = [
    {
        "id": "basic",
        "name": "Basic",
        "price": 0,
        "who": "ONG-uri mici și voluntari",
        "feats": ["Hartă + rută sigură", "Alerte de risc", "1 echipă"],
    },
    {
        "id": "pro",
        "name": "Pro",
        "price": 99,
        "who": "Firme de logistică, utilități",
        "feats": ["Predicții de dezastre", "Până la 10 echipe", "Descărcare date"],
    },
    {
        "id": "org",
        "name": "Organizație",
        "price": 299,
        "who": "Organizații mari, asigurători",
        "feats": ["Echipe nelimitate", "Acces API", "Suport prioritar"],
    },
]

_DEMO_PREDICTIONS = [
    {
        "id": 1,
        "type": "flood",
        "risk": 0.82,
        "lat": 45.7550,
        "lon": 21.2300,
        "label": "Inundații (DEMO): 68 mm/48h, debit Bega x1.9 în 7 zile",
    },
    {
        "id": 2,
        "type": "wildfire",
        "risk": 0.64,
        "lat": 45.7495,
        "lon": 21.2260,
        "label": "Incendiu vegetație (DEMO): temperatură ridicată, umiditate 22%",
    },
    {
        "id": 3,
        "type": "earthquake",
        "risk": 0.28,
        "lat": 45.7525,
        "lon": 21.2255,
        "label": "Activitate seismică (DEMO): seism M3.7 Banat; 2 evenimente în 7 zile",
    },
]


def dist_m(a: dict[str, float], b: dict[str, float]) -> float:
    r = 6371000.0
    d_lat = math.radians(b["lat"] - a["lat"])
    d_lon = math.radians(b["lon"] - a["lon"])
    x = (
        math.sin(d_lat / 2) ** 2
        + math.cos(math.radians(a["lat"]))
        * math.cos(math.radians(b["lat"]))
        * math.sin(d_lon / 2) ** 2
    )
    return 2 * r * math.asin(min(1.0, math.sqrt(min(1.0, x))))


def format_distance(meters: float | None) -> str:
    if meters is None or not math.isfinite(meters) or meters < 0:
        return "0 m"
    if meters < 50:
        return f"{round(meters)} m"
    if meters < 1000:
        return f"{round(meters / 10) * 10} m"
    return f"{meters / 1000:.1f} km"


def format_duration(minutes: float | None) -> str:
    total = max(0, round(minutes or 0))
    if total < 1:
        return "< 1 min"
    if total < 60:
        return f"{total} min"
    hours, rem = divmod(total, 60)
    return f"{hours} h" if rem == 0 else f"{hours} h {rem} min"


def parse_coordinates(text: str) -> dict[str, Any] | None:
    if not text:
        return None
    m = re.match(
        r"^\s*(-?\d+(?:\.\d+)?)\s*[,;\s]\s*(-?\d+(?:\.\d+)?)\s*$",
        text,
    )
    if not m:
        return None
    lat = float(m.group(1))
    lon = float(m.group(2))
    if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
        return None
    return {
        "name": f"{lat:.5f}, {lon:.5f}",
        "short_name": f"{lat:.4f}, {lon:.4f}",
        "lat": lat,
        "lon": lon,
        "type": "coordinates",
    }


def point_to_segment_distance_m(
    point: dict[str, float],
    seg_start: dict[str, float],
    seg_end: dict[str, float],
) -> float:
    meters_per_lat = 111320.0
    meters_per_lon = 111320.0 * math.cos(math.radians(point["lat"]))

    ax = (seg_start["lon"] - point["lon"]) * meters_per_lon
    ay = (seg_start["lat"] - point["lat"]) * meters_per_lat
    bx = (seg_end["lon"] - point["lon"]) * meters_per_lon
    by = (seg_end["lat"] - point["lat"]) * meters_per_lat

    dx = bx - ax
    dy = by - ay
    len_sq = dx * dx + dy * dy
    if len_sq == 0:
        return math.hypot(ax, ay)

    t = max(0.0, min(1.0, -(ax * dx + ay * dy) / len_sq))
    return math.hypot(ax + t * dx, ay + t * dy)


def distance_to_polyline_m(
    point: dict[str, float],
    pts: list[dict[str, float]],
) -> tuple[float, int]:
    if not pts:
        return float("inf"), 0
    if len(pts) == 1:
        return dist_m(point, pts[0]), 0

    best_d = float("inf")
    best_idx = 0
    for i in range(len(pts) - 1):
        d = point_to_segment_distance_m(point, pts[i], pts[i + 1])
        if d < best_d:
            best_d = d
            best_idx = i
    return best_d, best_idx


def remaining_route_metrics(
    point: dict[str, float],
    route: dict[str, Any] | None,
) -> dict[str, float]:
    pts = (route or {}).get("pts") or []
    if len(pts) < 2:
        return {
            "remaining_m": float((route or {}).get("distance_m") or 0),
            "remaining_min": float((route or {}).get("minutes") or 0),
            "off_route_m": 0.0,
            "closest_index": 0,
        }

    off_route_m, closest_idx = distance_to_polyline_m(point, pts)
    nxt = min(closest_idx + 1, len(pts) - 1)
    remaining_m = dist_m(point, pts[nxt])
    for i in range(closest_idx + 1, len(pts) - 1):
        remaining_m += dist_m(pts[i], pts[i + 1])

    total_m = float(route.get("distance_m") or (route.get("km", 0) * 1000))
    total_min = float(route.get("minutes") or 0)
    ratio = max(0.0, min(1.0, remaining_m / total_m)) if total_m > 0 else 0.0

    return {
        "remaining_m": remaining_m,
        "remaining_min": total_min * ratio,
        "off_route_m": off_route_m,
        "closest_index": closest_idx,
    }


def is_valid_position(position: dict[str, Any] | None) -> bool:
    if not position:
        return False
    try:
        lat = float(position["lat"])
        lon = float(position["lon"])
        acc = float(position["accuracy"])
        ts = float(position["timestamp"])
    except (KeyError, TypeError, ValueError):
        return False

    if not all(math.isfinite(v) for v in (lat, lon, acc, ts)):
        return False

    age_ms = time.time() * 1000.0 - ts
    return 0.0 <= acc <= 150.0 and -5000.0 <= age_ms <= 120000.0


def _predictions_to_hazards(preds: list[dict[str, Any]]) -> list[dict[str, Any]]:
    extra = []
    for idx, p in enumerate(preds, 1):
        if p.get("risk", 0) < 0.6:
            continue
        p_type = "wildfire" if p.get("type") == "wildfire" else p.get("type")
        if p_type not in NATURAL_HAZARDS:
            continue
        extra.append({
            "id": f"pred-{p.get('id', idx)}",
            "type": p_type,
            "lat": float(p["lat"]),
            "lon": float(p["lon"]),
            "radius_m": 600.0,
            "label": p.get("label") or f"Risc prognozat {p_type}",
            "source": "prediction",
        })
    return extra


class SafeWayClient:
    """Unified Python API facade with local offline hazard-demo fallback."""

    def __init__(self, base_url: str = BASE_URL):
        self.base_url = base_url.rstrip("/")

    def get_scenarios(self) -> list[dict[str, Any]]:
        return list_scenarios()

    def activate_scenario(self, state, scenario_id: str) -> dict[str, Any]:
        scenario = get_scenario(scenario_id)
        state.active_scenario_id = scenario["id"]
        state.hazards = copy.deepcopy(scenario["hazards"])
        state.data_status = "demo"
        origin = scenario["origin"]
        state.pos = {
            "lat": origin["lat"],
            "lon": origin["lon"],
            "accuracy": 10.0,
            "speed": 0.0,
            "heading": 0.0,
            "timestamp": time.time() * 1000.0,
        }
        return scenario

    def add_hazard(
        self,
        state,
        *,
        h_type: str,
        lat: float,
        lon: float,
        radius_m: float = 550.0,
        label: str | None = None,
    ) -> dict[str, Any]:
        next_id = max(
            (int(h["id"]) for h in state.hazards if str(h.get("id", "")).isdigit()),
            default=0,
        ) + 1
        hazard = {
            "id": next_id,
            "type": h_type,
            "lat": float(lat),
            "lon": float(lon),
            "radius_m": float(radius_m),
            "label": label or f"Hazard {h_type} (DEMO)",
            "source": "demo_custom",
        }
        state.hazards.append(hazard)
        return hazard

    def remove_hazard(self, state, hazard_id: Any) -> None:
        state.hazards = [h for h in state.hazards if str(h.get("id")) != str(hazard_id)]

    def geocode(self, query: str, state=None) -> list[dict[str, Any]]:
        q = query.strip()
        if len(q) < 2:
            return []

        coords = parse_coordinates(q)
        if coords:
            return [coords]

        local_matches = search_demo_places(q)

        if state is not None and state.use_remote_backend:
            try:
                with httpx.Client(timeout=8) as client:
                    resp = client.get(f"{self.base_url}/geocode", params={"q": q})
                    resp.raise_for_status()
                    data = resp.json()
                    if isinstance(data, list) and data:
                        return local_matches + data
            except httpx.HTTPError:
                pass

        return local_matches

    def safe_route(
        self,
        origin: dict[str, Any],
        destination: dict[str, Any],
        state,
        *,
        include_predictions: bool = False,
    ) -> dict[str, Any]:
        if not is_valid_position(origin):
            origin = {
                **origin,
                "accuracy": origin.get("accuracy", 15.0),
                "timestamp": time.time() * 1000.0,
            }
            if not is_valid_position(origin):
                raise ValueError("Poziția GPS este indisponibilă sau imprecisă.")

        if state.use_remote_backend:
            try:
                with httpx.Client(timeout=18) as client:
                    resp = client.post(
                        f"{self.base_url}/route",
                        json={
                            "origin": {"lat": origin["lat"], "lon": origin["lon"]},
                            "destination": {"lat": destination["lat"], "lon": destination["lon"]},
                            "include_predictions": include_predictions,
                            "include_steps": True,
                        },
                    )
                    resp.raise_for_status()
                    return resp.json()
            except httpx.HTTPError:
                pass

        hazards = list(state.hazards)
        if include_predictions:
            hazards.extend(_predictions_to_hazards(self.get_predictions(state)))

        return compute_demo_routes(
            origin={"lat": float(origin["lat"]), "lon": float(origin["lon"])},
            destination={"lat": float(destination["lat"]), "lon": float(destination["lon"])},
            hazards=hazards,
            data_status=state.data_status,
        )

    def get_predictions(self, state=None) -> list[dict[str, Any]]:
        if state is not None and state.use_remote_backend:
            try:
                pos = state.pos
                with httpx.Client(timeout=12) as client:
                    resp = client.get(
                        f"{self.base_url}/predictions",
                        params={"lat": pos["lat"], "lon": pos["lon"]},
                    )
                    resp.raise_for_status()
                    data = resp.json()
                    if isinstance(data, list) and data:
                        return data
            except httpx.HTTPError:
                pass
        return copy.deepcopy(_DEMO_PREDICTIONS)


__all__ = [
    "BASE_URL",
    "CENTER",
    "DEMO_EDGES",
    "DEMO_NODES",
    "PLANS",
    "SafeWayClient",
    "dist_m",
    "distance_to_polyline_m",
    "format_distance",
    "format_duration",
    "is_valid_position",
    "parse_coordinates",
    "point_to_segment_distance_m",
    "remaining_route_metrics",
]

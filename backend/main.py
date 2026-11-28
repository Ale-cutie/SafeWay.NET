from dotenv import load_dotenv, find_dotenv
load_dotenv(find_dotenv())
import asyncio
import time
from typing import Any
import httpx
from chat.router import router as chat_router
from chat.tools import configure_chat

from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from shapely.geometry import LineString

from chat.router import router as chat_router
from chat.tools import configure_chat
from demo_hazards import (
    compute_demo_routes,
    get_scenario,
    list_scenarios,
    search_demo_places,
)
from predictors.fire import fire_risk, get_fire_unsafe_zones
from predictors.flood import flood_risk
from predictors.quake import quake_activity
from routing import (
    Position,
    RouteRequest,
    configure_routing,
    get_osrm_routes,
    router as routing_router,
)
from web_demo import router as web_demo_router


app = FastAPI(
    title="SafeWay.NET API",
    version="1.1.0",
)
app.include_router(chat_router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


_active_scenario = get_scenario("bega_flood")
HAZARDS: list[dict[str, Any]] = _active_scenario["hazards"]
HAZARD_STATUS = "demo"
_cache: dict[tuple, tuple[float, list]] = {}


class HazardCreateRequest(BaseModel):
    type: str = Field(default="flood")
    lat: float | None = Field(default=None, ge=-90, le=90)
    lon: float | None = Field(default=None, ge=-180, le=180)
    radius_m: float | None = Field(default=550.0, gt=0, le=50000)
    label: str = Field(default="Zonă de hazard (DEMO)")
    geometry: dict[str, Any] | None = None


class GpsDemoRequest(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    destination: Position


@app.get("/")
def home():
    return {
        "name": "SafeWay.NET API",
        "status": "running",
        "demo_ui": "/app",
        "active_scenario": _active_scenario["id"],
        "hazard_count": len(HAZARDS),
    }


@app.get("/hazards")
def hazards():
    return HAZARDS


@app.post("/demo/gps-hazards")
async def create_gps_demo_hazards(payload: GpsDemoRequest):
    origin = Position(lat=payload.lat, lon=payload.lon)
    routes = await get_osrm_routes(
        origin,
        payload.destination,
        include_steps=False,
    )
    coordinates = routes[0].get("geometry", {}).get("coordinates", [])
    if len(coordinates) < 2:
        raise HTTPException(
            status_code=503,
            detail="Routing service returned an invalid route for demo hazards.",
        )

    route_line = LineString(coordinates)
    if route_line.is_empty or route_line.length == 0:
        raise HTTPException(
            status_code=503,
            detail="Routing service returned an invalid route for demo hazards.",
        )

    demo_specs = [
        ("flood", "Inundație simulată", 0.16, 70),
        ("fire", "Incendiu simulat", 0.25, 120),
        ("landslide", "Alunecare simulată", 0.34, 220),
        ("storm", "Furtună simulată", 0.43, 150),
        ("flood", "Inundație simulată", 0.57, 280),
        ("fire", "Incendiu simulat", 0.66, 100),
        ("landslide", "Alunecare simulată", 0.75, 200),
        ("storm", "Furtună simulată", 0.84, 130),
    ]
    demo_hazards = []
    for index, (hazard_type, label, fraction, radius_m) in enumerate(
        demo_specs,
        start=1,
    ):
        point = route_line.interpolate(fraction, normalized=True)
        demo_hazards.append({
            "id": f"gps-demo-{index}",
            "type": hazard_type,
            "lat": point.y,
            "lon": point.x,
            "radius_m": radius_m,
            "label": f"{label} (DEMO GPS)",
            "source": "gps_demo",
        })
    HAZARDS[:] = [h for h in HAZARDS if h.get("source") != "gps_demo"]
    HAZARDS.extend(demo_hazards)
    return {
        "status": HAZARD_STATUS,
        "center": {"lat": payload.lat, "lon": payload.lon},
        "destination": {
            "lat": payload.destination.lat,
            "lon": payload.destination.lon,
        },
        "hazards": demo_hazards,
    }


@app.post("/hazards")
def add_hazard(payload: HazardCreateRequest):
    if payload.geometry is None and (payload.lat is None or payload.lon is None):
        raise HTTPException(
            status_code=400,
            detail="Provide either geometry or lat/lon coordinates.",
        )

    next_id = max(
        (int(h["id"]) for h in HAZARDS if str(h.get("id", "")).isdigit()),
        default=0,
    ) + 1

    new_hazard: dict[str, Any] = {
        "id": next_id,
        "type": payload.type,
        "label": payload.label,
        "source": "demo_custom",
    }
    if payload.geometry is not None:
        new_hazard["geometry"] = payload.geometry
    else:
        new_hazard["lat"] = payload.lat
        new_hazard["lon"] = payload.lon
        new_hazard["radius_m"] = payload.radius_m or 550.0

    HAZARDS.append(new_hazard)
    return new_hazard


@app.delete("/hazards/{hazard_id}")
def remove_hazard(hazard_id: str):
    before = len(HAZARDS)
    HAZARDS[:] = [h for h in HAZARDS if str(h.get("id")) != str(hazard_id)]
    if len(HAZARDS) == before:
        raise HTTPException(status_code=404, detail="Hazard not found")
    return {"removed": hazard_id, "remaining": len(HAZARDS)}


@app.post("/hazards/reset")
def reset_hazards():
    scenario = get_scenario(_active_scenario["id"])
    HAZARDS[:] = scenario["hazards"]
    return {"scenario": scenario["id"], "hazards": HAZARDS}


@app.get("/demo/scenarios")
def demo_scenarios():
    return list_scenarios()


@app.post("/demo/scenario/{scenario_id}")
def activate_demo_scenario(scenario_id: str):
    global _active_scenario
    _active_scenario = get_scenario(scenario_id)
    HAZARDS[:] = _active_scenario["hazards"]
    return {
        "scenario": {
            "id": _active_scenario["id"],
            "title": _active_scenario["title"],
            "description": _active_scenario["description"],
            "origin": _active_scenario["origin"],
            "destination": _active_scenario["destination"],
        },
        "hazards": HAZARDS,
    }


@app.post("/demo/route")
def demo_route(request: RouteRequest):
    active_hazards = list(HAZARDS)
    return compute_demo_routes(
        origin={"lat": request.origin.lat, "lon": request.origin.lon},
        destination={"lat": request.destination.lat, "lon": request.destination.lon},
        hazards=active_hazards,
        data_status=HAZARD_STATUS,
    )


@app.get("/demo/geocode")
def demo_geocode(q: str):
    return search_demo_places(q)


def get_hazard_data():
    return {
        "hazards": HAZARDS,
        "status": HAZARD_STATUS,
    }


@app.get("/hazard-status")
def hazard_status():
    return {
        "status": HAZARD_STATUS,
        "active_scenario": _active_scenario["id"],
        "hazard_count": len(HAZARDS),
    }



@app.get("/fire-zones")
async def fire_zones(threshold: float = 0.03):
    async with httpx.AsyncClient(timeout=30.0) as client:
        return await get_fire_unsafe_zones(client, threshold=threshold)


@app.get("/predictions")
async def predictions(
    lat: float = 45.75,
    lon: float = 21.23,
    step: float = 0.5,
):
    key = (
        round(lat, 1),
        round(lon, 1),
        step,
    )

    if (
        key in _cache
        and time.time() - _cache[key][0] < 900
    ):
        return _cache[key][1]

    points = [
        (lat, lon),
        (lat + step, lon),
        (lat - step, lon),
        (lat, lon + step),
        (lat, lon - step),
    ]

    async with httpx.AsyncClient(timeout=15) as client:
        jobs = [
            function(client, latitude, longitude)
            for latitude, longitude in points
            for function in (flood_risk, fire_risk)
        ]
        jobs.append(quake_activity(client, lat, lon))
        results = await asyncio.gather(*jobs, return_exceptions=True)

    output = [
        result
        for result in results
        if isinstance(result, dict)
    ]

    for index, result in enumerate(output, 1):
        result["id"] = index

    output.sort(key=lambda result: -result["risk"])
    _cache[key] = (time.time(), output)
    return output


async def get_route_predictions(lat: float, lon: float):
    return await predictions(lat=lat, lon=lon)


configure_routing(
    get_hazard_data,
    get_predictions=get_route_predictions,
)
configure_chat(
    hazards=get_hazard_data,
    predictions=get_route_predictions,
)

app.include_router(routing_router)
app.include_router(web_demo_router)
app.include_router(chat_router)


@app.post("/predict/flood-image")
async def flood_image(file: UploadFile):
    from flood_cnn import infer

    if not infer.available():
        raise HTTPException(
            status_code=503,
            detail="Model is not trained yet.",
        )

    return {
        "flood_probability": infer.predict(await file.read()),
    }
from dotenv import load_dotenv, find_dotenv

load_dotenv(find_dotenv())

import asyncio
import time
import csv
import httpx

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from chat.router import router as chat_router
from chat.tools import configure_chat

from demo_hazards import (
    compute_demo_routes,
    get_scenario,
    list_scenarios,
    search_demo_places,
)

from predictors.flood import flood_risk
from predictors.fire import fire_risk, get_fire_unsafe_zones
from predictors.quake import quake_activity

from routing import (
    RouteRequest,
    configure_routing,
    router as routing_router,
)

from web_demo import router as web_demo_router


# FastAPI initialization

app = FastAPI(
    title="SafeWay.NET API",
    version="1.1.0",
)


# CORS configuration

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# Global application state

_active_scenario = get_scenario("csv_unsafe_zones")

HAZARDS: list[dict[str, Any]] = _active_scenario["hazards"]

HAZARD_STATUS = "csv"

_cache: dict[tuple, tuple[float, list]] = {}


# Request models

class HazardCreateRequest(BaseModel):

    type: str = Field(default="flood")

    lat: float | None = Field(
        default=None,
        ge=-90,
        le=90,
    )

    lon: float | None = Field(
        default=None,
        ge=-180,
        le=180,
    )

    radius_m: float | None = Field(
        default=550.0,
        gt=0,
        le=50000,
    )

    label: str = Field(
        default="Zonă de hazard (DEMO)"
    )

    geometry: dict[str, Any] | None = None


# Main endpoint

@app.get("/")
def home():

    return {
        "name": "SafeWay.NET API",
        "status": "running",
        "demo_ui": "/app",
        "active_scenario": _active_scenario["id"],
        "hazard_count": len(HAZARDS),
    }


# Hazard endpoints

@app.get("/hazards")
def hazards():

    return HAZARDS


@app.post("/hazards")
def add_hazard(payload: HazardCreateRequest):

    if payload.geometry is None and (
        payload.lat is None or payload.lon is None
    ):

        raise HTTPException(
            status_code=400,
            detail="Provide either geometry or lat/lon coordinates.",
        )

    next_id = max(
        (
            int(h["id"])
            for h in HAZARDS
            if str(h.get("id", "")).isdigit()
        ),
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

        new_hazard["radius_m"] = (
            payload.radius_m or 550.0
        )

    HAZARDS.append(new_hazard)

    return new_hazard


@app.delete("/hazards/{hazard_id}")
def remove_hazard(hazard_id: str):

    before = len(HAZARDS)

    HAZARDS[:] = [
        h
        for h in HAZARDS
        if str(h.get("id")) != str(hazard_id)
    ]

    if len(HAZARDS) == before:

        raise HTTPException(
            status_code=404,
            detail="Hazard not found",
        )

    return {
        "removed": hazard_id,
        "remaining": len(HAZARDS),
    }


@app.post("/hazards/reset")
def reset_hazards():

    scenario = get_scenario(
        _active_scenario["id"]
    )

    HAZARDS[:] = scenario["hazards"]

    return {
        "scenario": scenario["id"],
        "hazards": HAZARDS,
    }


# Demo scenarios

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

        origin={
            "lat": request.origin.lat,
            "lon": request.origin.lon,
        },

        destination={
            "lat": request.destination.lat,
            "lon": request.destination.lon,
        },

        hazards=active_hazards,

        data_status=HAZARD_STATUS,
    )


@app.get("/demo/geocode")
def demo_geocode(q: str):

    return search_demo_places(q)


# Shared hazard data for routing and AI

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


# Fire risk zones

@app.get("/fire-zones")
async def fire_zones(threshold: float = 0.03):

    async with httpx.AsyncClient(
        timeout=30.0
    ) as client:

        return await get_fire_unsafe_zones(
            client,
            threshold=threshold,
        )


# Fire and flood predictions

@app.get("/predictions")
async def predictions(
    lat: float = 45.75,
    lon: float = 21.23,
    step: float = 0.5,
):

    base_dir = Path(__file__).resolve().parent

    csv_files = [
        base_dir / "unsafe_fire_zones.csv",
        base_dir / "unsafe_flood_zones.csv",
    ]

    existing_files = [
        path
        for path in csv_files
        if path.exists()
    ]

    if not existing_files:

        raise HTTPException(
            status_code=404,
            detail="Prediction CSV files not found",
        )

    output = []

    for csv_path in existing_files:

        file_predictions = []

        with open(
            csv_path,
            mode="r",
            encoding="utf-8-sig",
            newline="",
        ) as file:

            reader = csv.DictReader(file)

            for row in reader:

                if (
                    row.get("unsafe", "")
                    .strip()
                    .lower()
                    != "true"
                ):
                    continue

                clean_label = row["label"].replace(
                    "Incendiu:",
                    "Temp:",
                )

                file_predictions.append({

                    "type": row["hazard_type"],

                    "risk": float(row["risk"]),

                    "lat": float(row["lat"]),

                    "lon": float(row["lon"]),

                    "label": (
                        f"{row['region']} | {clean_label}"
                    ),

                    "radius_m": (
                        float(row["radius_km"]) * 1000
                    ),

                    "source": csv_path.name,

                })

        # Sort predictions separately for each CSV

        file_predictions.sort(
            key=lambda result: result["risk"],
            reverse=True,
        )

        # Always include the top 3 predictions

        top_3 = file_predictions[:3]

        # Include remaining predictions above 50%

        high_risk = [
            result
            for result in file_predictions[3:]
            if result["risk"] > 0.50
        ]

        output.extend(
            top_3 + high_risk
        )

    # Sort all selected predictions

    output.sort(
        key=lambda result: result["risk"],
        reverse=True,
    )

    # Assign unique IDs

    for index, result in enumerate(
        output,
        start=1,
    ):

        result["id"] = index

    return output


# Shared prediction provider

async def get_route_predictions(
    lat: float,
    lon: float,
):

    return await predictions(
        lat=lat,
        lon=lon,
    )


# Configure routing

configure_routing(
    get_hazard_data,
    get_predictions=get_route_predictions,
)


# Configure SafeWay AI tools

configure_chat(
    hazards=get_hazard_data,
    predictions=get_route_predictions,
)


# Register application routers

app.include_router(routing_router)

app.include_router(web_demo_router)

app.include_router(chat_router)


# Flood image classification

@app.post("/predict/flood-image")
async def flood_image(file: UploadFile):

    from flood_cnn import infer

    if not infer.available():

        raise HTTPException(
            status_code=503,
            detail="Model is not trained yet.",
        )

    return {
        "flood_probability": infer.predict(
            await file.read()
        ),
    }
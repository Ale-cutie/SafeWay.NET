from dotenv import load_dotenv, find_dotenv
load_dotenv(find_dotenv())
import asyncio
import time
import httpx

from fastapi import FastAPI, UploadFile, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from predictors.flood import flood_risk
from predictors.fire import fire_risk, get_fire_unsafe_zones
from predictors.quake import quake_activity

from routing import router, configure_routing


app = FastAPI(
    title="SafeWay.NET API",
    version="1.0.0"
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"]
)


# Artificial data for testing only.
HAZARDS = [
    {
        "id": 1,
        "type": "flood",
        "lat": 45.755,
        "lon": 21.230,
        "radius_m": 800,
        "label": "Flood area (DEMO)",
        "source": "simulation"
    }
]

HAZARD_STATUS = "demo"

_cache = {}


@app.get("/")
def home():

    return {
        "name": "SafeWay.NET API",
        "status": "running"
    }


@app.get("/hazards")
def hazards():

    return HAZARDS


def get_hazard_data():

    return {
        "hazards": HAZARDS,
        "status": HAZARD_STATUS
    }


@app.get("/hazard-status")
def hazard_status():

    return {
        "status": HAZARD_STATUS
    }


@app.get("/fire-zones")
async def fire_zones(threshold: float = 0.03):
    async with httpx.AsyncClient(timeout=30.0) as client:
        return await get_fire_unsafe_zones(client, threshold=threshold)


configure_routing(get_hazard_data)

app.include_router(router)


@app.get("/predictions")
async def predictions(
    lat: float = 45.75,
    lon: float = 21.23,
    step: float = 0.5
):

    key = (
        round(lat, 1),
        round(lon, 1),
        step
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
        (lat, lon - step)
    ]

    async with httpx.AsyncClient(
        timeout=15
    ) as client:

        jobs = [
            function(client, latitude, longitude)

            for latitude, longitude in points

            for function in (
                flood_risk,
                fire_risk
            )
        ]

        jobs.append(
            quake_activity(client, lat, lon)
        )

        results = await asyncio.gather(
            *jobs,
            return_exceptions=True
        )

    output = [
        result
        for result in results
        if isinstance(result, dict)
    ]

    for index, result in enumerate(output, 1):
        result["id"] = index

    output.sort(
        key=lambda result: -result["risk"]
    )

    _cache[key] = (
        time.time(),
        output
    )

    return output


@app.post("/predict/flood-image")
async def flood_image(file: UploadFile):

    from flood_cnn import infer

    if not infer.available():

        raise HTTPException(
            status_code=503,
            detail="Model is not trained yet."
        )

    return {
        "flood_probability": infer.predict(
            await file.read()
        )
    }
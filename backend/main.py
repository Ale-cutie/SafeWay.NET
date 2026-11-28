"""SafeWay.NET backend."""

import asyncio
import time
import httpx

from fastapi import FastAPI, UploadFile, HTTPException

from predictors.flood import flood_risk
from predictors.fire import fire_risk
from predictors.quake import quake_activity

# Copernicus
from satellite.routes import router as satellite_router

# Kineis
from satellite.kineis_routes import router as kineis_router
from satellite.kineis_mqtt import start_mqtt


app = FastAPI()

# Satellite routers
app.include_router(satellite_router)
app.include_router(kineis_router)


# Kineis MQTT connection
mqtt_client = None


@app.on_event("startup")
def startup_kineis():
    global mqtt_client
    mqtt_client = start_mqtt()


@app.on_event("shutdown")
def shutdown_kineis():
    if mqtt_client is not None:
        mqtt_client.disconnect()
        mqtt_client.loop_stop()


# Demo hazard zones
HAZARDS = [
    {
        "id": 1,
        "type": "conflict",
        "lat": 50.45,
        "lon": 30.52,
        "radius_m": 3000,
        "label": "Zonă de conflict (demo)"
    }
]

_cache = {}


@app.get("/hazards")
def hazards():
    return HAZARDS


@app.get("/predictions")
async def predictions(
    lat: float = 45.75,
    lon: float = 21.23,
    step: float = 0.5
):

    key = (round(lat, 1), round(lon, 1))

    if key in _cache and time.time() - _cache[key][0] < 900:
        return _cache[key][1]

    pts = [
        (lat, lon),
        (lat + step, lon),
        (lat - step, lon),
        (lat, lon + step),
        (lat, lon - step)
    ]

    async with httpx.AsyncClient(timeout=15) as c:

        jobs = [
            f(c, la, lo)
            for la, lo in pts
            for f in (flood_risk, fire_risk)
        ] + [
            quake_activity(c, lat, lon)
        ]

        res = await asyncio.gather(
            *jobs,
            return_exceptions=True
        )

    out = [
        r for r in res
        if isinstance(r, dict)
    ]

    for i, r in enumerate(out, 1):
        r["id"] = i

    out.sort(key=lambda r: -r["risk"])

    _cache[key] = (time.time(), out)

    return out


@app.post("/predict/flood-image")
async def flood_image(file: UploadFile):

    from flood_cnn import infer

    if not infer.available():
        raise HTTPException(
            503,
            "Modelul nu e antrenat încă: "
            "rulează flood_cnn/train.py"
        )

    return {
        "flood_probability": infer.predict(
            await file.read()
        )
    }
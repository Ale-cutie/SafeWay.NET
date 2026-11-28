from contextlib import asynccontextmanager

from main import app
from satellite.routes import router as satellite_router
from satellite.kineis_routes import router as kineis_router
from satellite.kineis_mqtt import start_mqtt

app.include_router(satellite_router)
app.include_router(kineis_router)

original_lifespan = app.router.lifespan_context

@asynccontextmanager
async def satellite_lifespan(application):
    async with original_lifespan(application) as state:
        client = start_mqtt()
        try:
            yield state
        finally:
            if client is not None:
                client.disconnect()
                client.loop_stop()

app.router.lifespan_context = satellite_lifespan
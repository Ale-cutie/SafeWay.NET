"""Alternative ASGI entry point; leaves main.py untouched."""
from contextlib import asynccontextmanager

from main import app
from satellite.routes import router as satellite_router
from satellite.kineis_routes import router as kineis_router
from satellite.kineis_mqtt import start_mqtt


def include_once(router):
    existing = {(r.path, frozenset(getattr(r, 'methods', ()) or ()))
                for r in app.routes}
    wanted = {(r.path, frozenset(getattr(r, 'methods', ()) or ()))
              for r in router.routes}
    if wanted <= existing:
        return
    if wanted & existing:
        raise RuntimeError('Partial router registration in main.py; resolve duplicate routes.')
    app.include_router(router)


include_once(satellite_router)
include_once(kineis_router)

# Preserve the original application lifecycle, including existing startup hooks.
# The shared main.py should not already start the Kinéis MQTT client.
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

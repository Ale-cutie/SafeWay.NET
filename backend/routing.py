import httpx

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from shapely.geometry import Point, LineString, shape
from shapely.ops import transform
from pyproj import CRS, Transformer


router = APIRouter()

OSRM_URL = "https://router.project-osrm.org"

NATURAL_HAZARDS = {
    "flood",
    "fire",
    "wildfire",
    "landslide",
    "earthquake",
    "storm"
}


class Position(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


class RouteRequest(BaseModel):
    origin: Position
    destination: Position


def create_transformer(lat, lon):

    local_crs = CRS.from_proj4(
        f"+proj=aeqd +lat_0={lat} "
        f"+lon_0={lon} +datum=WGS84 +units=m"
    )

    return Transformer.from_crs(
        "EPSG:4326",
        local_crs,
        always_xy=True
    )


def hazard_geometry(hazard, transformer):

    if hazard.get("geometry"):

        geometry = shape(hazard["geometry"])

        if geometry.geom_type not in (
            "Polygon", "MultiPolygon"
        ):
            raise ValueError("Invalid hazard geometry")

        if geometry.is_empty or not geometry.is_valid:
            raise ValueError("Invalid hazard polygon")

        return transform(
            transformer.transform,
            geometry
        )

    point = Point(
        float(hazard["lon"]),
        float(hazard["lat"])
    )

    radius = float(hazard["radius_m"])

    if radius <= 0:
        raise ValueError("Invalid hazard radius")

    projected_point = transform(
        transformer.transform,
        point
    )

    return projected_point.buffer(radius)


def evaluate_route(route, hazards):

    coordinates = route["geometry"]["coordinates"]

    if len(coordinates) < 2:
        raise ValueError("Invalid route")

    lon, lat = coordinates[0]

    transformer = create_transformer(lat, lon)

    line = LineString(coordinates)

    projected_line = transform(
        transformer.transform,
        line
    )

    intersections = []
    blocked = False

    for hazard in hazards:

        if hazard.get("type") not in NATURAL_HAZARDS:
            continue

        geometry = hazard_geometry(
            hazard,
            transformer
        )

        if projected_line.intersects(geometry):

            intersections.append({
                "id": hazard.get("id"),
                "type": hazard.get("type"),
                "label": hazard.get("label")
            })

            blocked = True

    return {
        "pts": [
            {"lat": lat, "lon": lon}
            for lon, lat in coordinates
        ],
        "km": round(route["distance"] / 1000, 1),
        "minutes": round(route["duration"] / 60),
        "risk": len(intersections),
        "intersections": intersections,
        "blocked": blocked
    }


async def get_osrm_routes(origin, destination):

    url = (
        f"{OSRM_URL}/route/v1/driving/"
        f"{origin.lon},{origin.lat};"
        f"{destination.lon},{destination.lat}"
    )

    params = {
        "alternatives": "3",
        "overview": "full",
        "geometries": "geojson",
        "steps": "false"
    }

    try:

        async with httpx.AsyncClient(
            timeout=20
        ) as client:

            response = await client.get(
                url,
                params=params
            )

            response.raise_for_status()

            data = response.json()

    except httpx.HTTPError:

        raise HTTPException(
            status_code=503,
            detail="Routing service unavailable"
        )

    if data.get("code") != "Ok":

        raise HTTPException(
            status_code=404,
            detail="No route found"
        )

    routes = data.get("routes", [])

    if not routes:

        raise HTTPException(
            status_code=404,
            detail="No route found"
        )

    return routes


def configure_routing(get_hazards):

    @router.post("/route")
    async def calculate_route(request: RouteRequest):

        hazard_data = get_hazards()

        hazards = hazard_data.get("hazards", [])
        data_status = hazard_data.get("status", "unknown")

        routes = await get_osrm_routes(
            request.origin,
            request.destination
        )

        try:

            evaluated_routes = [
                evaluate_route(route, hazards)
                for route in routes
            ]

        except (ValueError, KeyError, TypeError):

            raise HTTPException(
                status_code=503,
                detail="Invalid hazard data"
            )

        evaluated_routes.sort(
            key=lambda route: route["minutes"]
        )

        acceptable = [
            route
            for route in evaluated_routes
            if not route["blocked"]
        ]

        if not acceptable:

            return {
                "status": "no_acceptable_route",
                "recommended": None,
                "alternatives": evaluated_routes,
                "data_status": data_status,
                "message": (
                    "All available routes intersect "
                    "known natural hazard areas."
                )
            }

        if data_status != "verified":

            return {
                "status": "unverified",
                "recommended": None,
                "alternatives": evaluated_routes,
                "data_status": data_status,
                "message": (
                    "Hazard data is incomplete or "
                    "demonstrative. Routes are unverified."
                )
            }

        return {
            "status": "review_required",
            "recommended": acceptable[0],
            "alternatives": evaluated_routes,
            "data_status": data_status,
            "message": (
                "No intersection with known natural "
                "hazard areas. Operator review required."
            )
        }
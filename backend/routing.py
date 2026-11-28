import asyncio
import math
import httpx
import numpy as np

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from pyproj import CRS, Transformer
from shapely import transform as shapely_transform
from shapely.geometry import LineString, Point, shape
from shapely.ops import unary_union


router = APIRouter()

OSRM_URL = "https://router.project-osrm.org"
NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
USER_AGENT = "SafeWay.NET/1.0 (humanitarian-routing-prototype)"

NATURAL_HAZARDS = {
    "flood",
    "fire",
    "wildfire",
    "landslide",
    "earthquake",
    "storm",
    "unsafe_zone",
    "high_risk",
}

DETOUR_CLEARANCES_M = (1500.0, 4000.0, 10000.0, 25000.0)
DETOUR_HAZARD_SEARCH_DISTANCE_M = 10000.0
WAYPOINT_SAFETY_MARGIN_M = 300.0
MAX_DETOUR_ROUNDS = 2
MAX_OSRM_CALLS_PER_REQUEST = 5
OSRM_BATCH_SIZE = 2

_MANEUVER_TEXT = {
    "depart": "Pornește",
    "arrive": "Ai ajuns la destinație",
    "roundabout": "Intră în sensul giratoriu",
    "rotary": "Intră în sensul giratoriu",
    "exit roundabout": "Ieși din sensul giratoriu",
    "exit rotary": "Ieși din sensul giratoriu",
    "merge": "Încadrează-te",
    "fork": "La bifurcație",
    "end of road": "La capătul drumului",
    "on ramp": "Urcă pe bretea",
    "off ramp": "Coboară pe bretea",
    "new name": "Continuă",
    "continue": "Continuă",
    "notification": "Continuă",
    "turn": "Virează",
    "roundabout turn": "La sensul giratoriu",
}

_MODIFIER_TEXT = {
    "left": "la stânga",
    "right": "la dreapta",
    "slight left": "ușor la stânga",
    "slight right": "ușor la dreapta",
    "sharp left": "strâns la stânga",
    "sharp right": "strâns la dreapta",
    "uturn": "întoarce (U-turn)",
    "straight": "înainte",
}


class Position(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


class RouteRequest(BaseModel):
    origin: Position
    destination: Position
    include_predictions: bool = False
    include_steps: bool = True
    allow_destination_hazard: bool = False


def create_transformer(lat, lon, reverse=False):
    local_crs = CRS.from_proj4(
        f"+proj=aeqd +lat_0={lat} "
        f"+lon_0={lon} +datum=WGS84 +units=m"
    )
    if reverse:
        return Transformer.from_crs(local_crs, "EPSG:4326", always_xy=True)
    return Transformer.from_crs("EPSG:4326", local_crs, always_xy=True)


def project_geometry(geometry, transformer):
    def _transform_coords(coords):
        if len(coords) == 0:
            return coords
        x, y = transformer.transform(coords[:, 0], coords[:, 1])
        return np.column_stack((x, y))

    return shapely_transform(geometry, _transform_coords)


def hazard_geometry(hazard, transformer):
    if hazard.get("geometry"):
        geometry = shape(hazard["geometry"])
        if geometry.geom_type not in ("Polygon", "MultiPolygon"):
            raise ValueError("Invalid hazard geometry")
        if geometry.is_empty or not geometry.is_valid:
            raise ValueError("Invalid hazard polygon")
        return project_geometry(geometry, transformer)

    point = Point(float(hazard["lon"]), float(hazard["lat"]))
    radius = float(hazard["radius_m"])
    if radius <= 0:
        raise ValueError("Invalid hazard radius")

    projected_point = project_geometry(point, transformer)
    return projected_point.buffer(radius)


def _format_step_instruction(step):
    maneuver = step.get("maneuver") or {}
    m_type = (maneuver.get("type") or "continue").lower()
    modifier = (maneuver.get("modifier") or "").lower()
    exit_num = maneuver.get("exit")
    street = (step.get("name") or step.get("ref") or "").strip()

    if m_type == "arrive":
        return "Ai ajuns la destinație"

    base = _MANEUVER_TEXT.get(m_type, "Continuă")
    mod_text = _MODIFIER_TEXT.get(modifier, "")

    if m_type in ("roundabout", "rotary", "roundabout turn") and exit_num:
        action = f"{base}, ia ieșirea {exit_num}"
    elif m_type == "depart":
        action = f"{base} spre {mod_text}" if mod_text else base
    elif mod_text == "întoarce (U-turn)":
        action = "Întoarce"
    elif mod_text:
        action = f"{base} {mod_text}"
    else:
        action = base

    if street:
        return f"{action} pe {street}"
    return action


def parse_osrm_steps(route):
    parsed = []
    for leg in route.get("legs") or []:
        for step in leg.get("steps") or []:
            maneuver = step.get("maneuver") or {}
            loc = maneuver.get("location") or []
            location = (
                {"lat": float(loc[1]), "lon": float(loc[0])}
                if len(loc) >= 2
                else None
            )
            m_type = maneuver.get("type") or "continue"
            distance_m = round(float(step.get("distance", 0.0)), 1)
            if distance_m == 0 and m_type not in ("depart", "arrive"):
                continue
            parsed.append({
                "instruction": _format_step_instruction(step),
                "type": m_type,
                "modifier": maneuver.get("modifier"),
                "exit": maneuver.get("exit"),
                "street": (step.get("name") or step.get("ref") or "").strip(),
                "distance_m": distance_m,
                "duration_s": round(float(step.get("duration", 0.0)), 1),
                "location": location,
            })
    return parsed


def _build_hazard_geometries(hazards, transformer):
    geometries = []
    for hazard in hazards:
        if hazard.get("type") not in NATURAL_HAZARDS:
            continue
        geometries.append((hazard, hazard_geometry(hazard, transformer)))
    return geometries


def _hazards_for_route(hazards, destination, allow_destination_hazard):
    if not allow_destination_hazard:
        return hazards

    transformer = create_transformer(destination.lat, destination.lon)
    destination_point = project_geometry(
        Point(destination.lon, destination.lat),
        transformer,
    )
    destination_hazard_indexes = {
        index
        for index, hazard in enumerate(hazards)
        if hazard.get("type") == "high_risk"
        and hazard_geometry(hazard, transformer).covers(destination_point)
    }

    return [
        hazard
        for index, hazard in enumerate(hazards)
        if index not in destination_hazard_indexes
    ]


def evaluate_route(route, hazards, *, is_detour=False):
    coordinates = route["geometry"]["coordinates"]
    if len(coordinates) < 2:
        raise ValueError("Invalid route")

    lon, lat = coordinates[0]
    transformer = create_transformer(lat, lon)
    projected_line = project_geometry(LineString(coordinates), transformer)

    intersections = []
    blocked = False
    hazard_distance_m = 0.0
    min_hazard_distance_m = None

    for hazard, geometry in _build_hazard_geometries(hazards, transformer):
        dist_m = float(projected_line.distance(geometry))
        if min_hazard_distance_m is None or dist_m < min_hazard_distance_m:
            min_hazard_distance_m = dist_m

        if projected_line.intersects(geometry):
            overlap = projected_line.intersection(geometry)
            overlap_len = float(getattr(overlap, "length", 0.0))
            hazard_distance_m += overlap_len
            intersections.append({
                "id": hazard.get("id"),
                "type": hazard.get("type"),
                "label": hazard.get("label"),
                "source": hazard.get("source"),
            })
            blocked = True

    distance_m = float(route.get("distance", 0.0))
    duration_s = float(route.get("duration", 0.0))

    return {
        "pts": [{"lat": p_lat, "lon": p_lon} for p_lon, p_lat in coordinates],
        "km": round(distance_m / 1000, 1),
        "distance_m": round(distance_m),
        "minutes": round(duration_s / 60),
        "duration_s": round(duration_s),
        "risk": len(intersections),
        "intersections": intersections,
        "blocked": blocked,
        "hazard_distance_m": round(hazard_distance_m, 1),
        "min_hazard_distance_m": (
            round(min_hazard_distance_m, 1)
            if min_hazard_distance_m is not None
            else None
        ),
        "is_detour": is_detour,
        "steps": parse_osrm_steps(route),
    }


async def _fetch_osrm(
    client,
    waypoints,
    *,
    alternatives=True,
    include_steps=True,
    raise_on_primary_error=False,
):
    coords = ";".join(f"{pt.lon:.6f},{pt.lat:.6f}" for pt in waypoints)
    url = f"{OSRM_URL}/route/v1/driving/{coords}"
    params = {
        "alternatives": "3" if alternatives else "false",
        "overview": "full",
        "geometries": "geojson",
        "steps": "true" if include_steps else "false",
    }
    headers = {"User-Agent": USER_AGENT}

    try:
        response = await client.get(url, params=params, headers=headers)
        response.raise_for_status()
        data = response.json()
    except (httpx.HTTPError, asyncio.CancelledError) as error:
        if raise_on_primary_error:
            raise HTTPException(
                status_code=503,
                detail=f"Routing service error: {error}",
            ) from error
        return []

    if data.get("code") != "Ok":
        if raise_on_primary_error:
            raise HTTPException(status_code=404, detail="No route found")
        return []

    routes = data.get("routes", [])
    if not routes and raise_on_primary_error:
        raise HTTPException(status_code=404, detail="No route found")
    return routes


async def get_osrm_routes(origin, destination, *, include_steps=True):
    timeout = httpx.Timeout(8.0, connect=4.0)
    async with httpx.AsyncClient(timeout=timeout) as client:
        return await _fetch_osrm(
            client,
            [origin, destination],
            alternatives=True,
            include_steps=include_steps,
            raise_on_primary_error=True,
        )


def _extract_vertices(geometry):
    if geometry.geom_type == "Polygon":
        return list(geometry.exterior.coords)
    if geometry.geom_type == "MultiPolygon":
        pts = []
        for poly in geometry.geoms:
            pts.extend(poly.exterior.coords)
        return pts
    return []


def _push_point_outside_hazards(
    x,
    y,
    dir_x,
    dir_y,
    hazard_union,
    safety_margin_m=WAYPOINT_SAFETY_MARGIN_M,
):
    """Împinge un punct (x, y) în afara zonei de hazard înainte de a-l trimite la OSRM."""
    if hazard_union is None or hazard_union.is_empty:
        return (x, y)

    safe_zone = hazard_union.buffer(safety_margin_m)
    pt = Point(x, y)
    if not safe_zone.contains(pt):
        return (x, y)

    norm = math.hypot(dir_x, dir_y)
    ux, uy = (dir_x / norm, dir_y / norm) if norm > 0 else (1.0, 0.0)

    for step_m in (500.0, 1500.0, 3500.0, 7000.0, 15000.0, 30000.0):
        for sign in (1.0, -1.0):
            cand_x = x + sign * ux * step_m
            cand_y = y + sign * uy * step_m
            if not safe_zone.contains(Point(cand_x, cand_y)):
                return (cand_x, cand_y)

    return None


def _generate_detour_waypoints_for_route(
    origin,
    destination,
    route_line_m,
    blocking_geoms,
    all_hazard_union,
    clearances=DETOUR_CLEARANCES_M,
):
    """
    Calculează puncte de ocolire ținând cont de zonele de hazard ÎNAINTE de a cere rute de la OSRM:
    - elimină sau împinge în afara zonei de risc orice punct care cade în interiorul hazardelor;
    - evită segmentele care taie direct zona de hazard.
    """
    if not blocking_geoms:
        return []

    mid_lat = (origin.lat + destination.lat) / 2
    mid_lon = (origin.lon + destination.lon) / 2
    to_wgs84 = create_transformer(mid_lat, mid_lon, reverse=True)

    candidates_metric = []

    for geom in blocking_geoms:
        if not route_line_m.intersects(geom):
            continue

        inter = route_line_m.intersection(geom)
        pivot = inter.centroid

        coords = list(route_line_m.coords)
        best_dist = math.inf
        vx, vy = 1.0, 0.0
        for i in range(len(coords) - 1):
            seg = LineString([coords[i], coords[i + 1]])
            d = seg.distance(pivot)
            if d < best_dist:
                best_dist = d
                vx = coords[i + 1][0] - coords[i][0]
                vy = coords[i + 1][1] - coords[i][1]

        seg_len = math.hypot(vx, vy)
        if seg_len < 1.0:
            continue

        ux, uy = vx / seg_len, vy / seg_len
        nx_left, ny_left = -uy, ux

        vertices = _extract_vertices(geom)
        if not vertices:
            continue

        along_vals = [(px - pivot.x) * ux + (py - pivot.y) * uy for px, py in vertices]
        lat_vals = [(px - pivot.x) * nx_left + (py - pivot.y) * ny_left for px, py in vertices]

        min_along, max_along = min(along_vals), max(along_vals)
        min_lat, max_lat = min(lat_vals), max(lat_vals)

        for clearance in clearances:
            left_offset = max_lat + clearance
            right_offset = min_lat - clearance
            before_offset = min_along - clearance
            after_offset = max_along + clearance

            for lat_off in (left_offset, right_offset):
                raw_pts = [
                    (
                        pivot.x + lat_off * nx_left,
                        pivot.y + lat_off * ny_left,
                    ),
                    (
                        pivot.x + before_offset * ux + lat_off * nx_left,
                        pivot.y + before_offset * uy + lat_off * ny_left,
                    ),
                    (
                        pivot.x + after_offset * ux + lat_off * nx_left,
                        pivot.y + after_offset * uy + lat_off * ny_left,
                    ),
                ]

                adjusted_pts = []
                for px, py in raw_pts:
                    fixed = _push_point_outside_hazards(
                        px,
                        py,
                        nx_left,
                        ny_left,
                        all_hazard_union,
                    )
                    if fixed is not None:
                        adjusted_pts.append(fixed)

                if len(adjusted_pts) >= 1:
                    candidates_metric.append((adjusted_pts[0],))
                if len(adjusted_pts) >= 2:
                    candidates_metric.append((adjusted_pts[1], adjusted_pts[-1]))

    waypoints = []
    seen_wp = set()
    for candidate in candidates_metric:
        # Verificare finală pre-OSRM: niciun punct și niciun segment dintre puncte să nu intre în hazard
        if all_hazard_union is not None and not all_hazard_union.is_empty:
            if any(all_hazard_union.contains(Point(x, y)) for x, y in candidate):
                continue
            if len(candidate) >= 2 and LineString(candidate).intersects(all_hazard_union):
                continue

        sig = tuple((round(x, -2), round(y, -2)) for x, y in candidate)
        if sig in seen_wp:
            continue
        seen_wp.add(sig)

        route_waypoints = []
        for wx, wy in candidate:
            lon, lat = to_wgs84.transform(wx, wy)
            if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
                break
            route_waypoints.append(Position(lat=lat, lon=lon))
        if len(route_waypoints) == len(candidate):
            waypoints.append(route_waypoints)

    return waypoints


def _route_signature(evaluated):
    pts = evaluated["pts"]
    mid = pts[len(pts) // 2]
    return (
        evaluated["distance_m"],
        evaluated["duration_s"],
        round(mid["lat"], 3),
        round(mid["lon"], 3),
    )


def _route_sort_key(evaluated):
    return (
        evaluated["blocked"],
        evaluated["hazard_distance_m"],
        evaluated["risk"],
        evaluated["minutes"],
        evaluated["km"],
    )


async def _find_detour_routes(
    client,
    origin,
    destination,
    hazards,
    blocked_raw_routes,
    *,
    include_steps=True,
    remaining_calls=MAX_OSRM_CALLS_PER_REQUEST,
):
    if remaining_calls <= 0:
        return []

    mid_lat = (origin.lat + destination.lat) / 2
    mid_lon = (origin.lon + destination.lon) / 2
    transformer = create_transformer(mid_lat, mid_lon)

    hazard_pairs = _build_hazard_geometries(hazards, transformer)
    if not hazard_pairs:
        return []

    all_hazard_union = unary_union([geom for _, geom in hazard_pairs])
    all_detours = []
    seen_wp_sets = set()
    batch = []

    for raw_route in blocked_raw_routes[:2]:
        route_line_m = project_geometry(
            LineString(raw_route["geometry"]["coordinates"]),
            transformer,
        )
        intersected_geoms = [
            geom for _, geom in hazard_pairs if route_line_m.intersects(geom)
        ]
        if not intersected_geoms:
            intersected_geoms = [
                geom
                for _, geom in hazard_pairs
                if route_line_m.distance(geom) <= DETOUR_HAZARD_SEARCH_DISTANCE_M
            ]

        waypoint_sets = _generate_detour_waypoints_for_route(
            origin,
            destination,
            route_line_m,
            intersected_geoms,
            all_hazard_union,
        )

        for via_points in waypoint_sets:
            wp_key = tuple((round(p.lat, 4), round(p.lon, 4)) for p in via_points)
            if wp_key in seen_wp_sets:
                continue
            seen_wp_sets.add(wp_key)
            batch.append(via_points)
            if len(batch) >= remaining_calls:
                break
        if len(batch) >= remaining_calls:
            break

    for i in range(0, len(batch), OSRM_BATCH_SIZE):
        chunk = batch[i : i + OSRM_BATCH_SIZE]
        results = await asyncio.gather(*(
            _fetch_osrm(
                client,
                [origin, *via_points, destination],
                alternatives=False,
                include_steps=include_steps,
                raise_on_primary_error=False,
            )
            for via_points in chunk
        ))
        for routes in results:
            if routes:
                all_detours.extend(routes)

    return all_detours


def _prediction_to_hazards(predictions):
    converted = []
    for index, item in enumerate(predictions or [], 1):
        if item.get("risk", 0) < 0.6:
            continue
        h_type = item.get("type")
        if h_type not in NATURAL_HAZARDS:
            continue
        lat = item.get("lat")
        lon = item.get("lon")
        if lat is None or lon is None:
            continue
        converted.append({
            "id": f"pred-{item.get('id', index)}",
            "type": h_type,
            "lat": float(lat),
            "lon": float(lon),
            "radius_m": 5000.0,
            "label": item.get("label") or f"Predicted {h_type} risk",
            "source": "prediction",
        })
    return converted


def configure_routing(get_hazards, get_predictions=None):

    @router.get("/geocode")
    async def geocode_address(q: str = Query(..., min_length=2, max_length=200)):
        query = q.strip()
        if len(query) < 2:
            raise HTTPException(status_code=400, detail="Query too short")

        params = {
            "q": query,
            "format": "jsonv2",
            "limit": 6,
            "addressdetails": 1,
        }
        headers = {"User-Agent": USER_AGENT}
        timeout = httpx.Timeout(8.0, connect=4.0)

        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                response = await client.get(NOMINATIM_URL, params=params, headers=headers)
                response.raise_for_status()
                items = response.json()
        except httpx.HTTPError as error:
            raise HTTPException(
                status_code=503,
                detail="Geocoding service unavailable",
            ) from error

        results = []
        for item in items:
            try:
                lat = float(item["lat"])
                lon = float(item["lon"])
            except (KeyError, TypeError, ValueError):
                continue
            display_name = item.get("display_name") or query
            short_name = item.get("name") or display_name.split(",")[0].strip()
            results.append({
                "name": display_name,
                "short_name": short_name,
                "lat": lat,
                "lon": lon,
                "type": item.get("type", ""),
            })
        return results

    @router.post("/route")
    async def calculate_route(request: RouteRequest):
        hazard_data = get_hazards()
        hazards = list(hazard_data.get("hazards", []))
        data_status = hazard_data.get("status", "unknown")

        if request.include_predictions and get_predictions is not None:
            try:
                mid_lat = (request.origin.lat + request.destination.lat) / 2
                mid_lon = (request.origin.lon + request.destination.lon) / 2
                preds = await asyncio.wait_for(
                    get_predictions(mid_lat, mid_lon),
                    timeout=3.0,
                )
                hazards.extend(_prediction_to_hazards(preds))
            except Exception:
                pass

        try:
            route_hazards = _hazards_for_route(
                hazards,
                request.destination,
                request.allow_destination_hazard,
            )
        except (ValueError, KeyError, TypeError) as error:
            raise HTTPException(
                status_code=503,
                detail="Invalid hazard data",
            ) from error

        remaining_calls = MAX_OSRM_CALLS_PER_REQUEST
        timeout = httpx.Timeout(8.0, connect=4.0)

        async with httpx.AsyncClient(timeout=timeout) as client:
            osrm_routes = await _fetch_osrm(
                client,
                [request.origin, request.destination],
                alternatives=True,
                include_steps=request.include_steps,
                raise_on_primary_error=True,
            )
            remaining_calls -= 1

            try:
                evaluated_routes = [
                    evaluate_route(route, route_hazards, is_detour=False)
                    for route in osrm_routes
                ]
            except (ValueError, KeyError, TypeError) as error:
                raise HTTPException(
                    status_code=503,
                    detail="Invalid hazard data",
                ) from error

            routes_to_search = [
                raw
                for raw, evaluated in zip(osrm_routes, evaluated_routes)
                if evaluated["blocked"]
            ]
            seen_signatures = {
                _route_signature(route) for route in evaluated_routes
            }

            for _ in range(MAX_DETOUR_ROUNDS):
                if not routes_to_search or remaining_calls <= 0:
                    break

                detour_osrm_routes = await _find_detour_routes(
                    client,
                    request.origin,
                    request.destination,
                    route_hazards,
                    routes_to_search,
                    include_steps=request.include_steps,
                    remaining_calls=remaining_calls,
                )
                remaining_calls = max(0, remaining_calls - len(detour_osrm_routes))

                next_routes_to_search = []
                found_safe_detour = False

                for detour_raw in detour_osrm_routes:
                    try:
                        evaluated = evaluate_route(
                            detour_raw,
                            route_hazards,
                            is_detour=True,
                        )
                    except (ValueError, KeyError, TypeError):
                        continue

                    signature = _route_signature(evaluated)
                    if signature in seen_signatures:
                        continue

                    seen_signatures.add(signature)
                    evaluated_routes.append(evaluated)

                    if evaluated["blocked"]:
                        next_routes_to_search.append(detour_raw)
                    else:
                        found_safe_detour = True

                if found_safe_detour or not next_routes_to_search:
                    break
                routes_to_search = next_routes_to_search[:2]

        deduped = []
        seen = set()
        for route in sorted(evaluated_routes, key=_route_sort_key):
            sig = _route_signature(route)
            if sig in seen:
                continue
            seen.add(sig)
            deduped.append(route)

        acceptable = [route for route in deduped if not route["blocked"]]
        detour_found = any(route["is_detour"] and not route["blocked"] for route in deduped)

        if not acceptable:
            return {
                "status": "best_effort_route",
                "recommended": deduped[0],
                "alternatives": deduped[1:4],
                "data_status": data_status,
                "detour_found": False,
                "unavoidable_hazard": True,
                "message": (
                    "All explored OSRM paths touch hazard areas; returning the "
                    "lowest-exposure route toward destination."
                ),
            }

        if data_status != "verified":
            return {
                "status": "unverified",
                "recommended": acceptable[0],
                "alternatives": acceptable[1:4],
                "data_status": data_status,
                "detour_found": detour_found,
                "unavoidable_hazard": False,
                "message": (
                    "Hazard data is incomplete or "
                    "demonstrative. Routes are unverified."
                ),
            }

        return {
            "status": "review_required",
            "recommended": acceptable[0],
            "alternatives": acceptable[1:4],
            "data_status": data_status,
            "detour_found": detour_found,
            "unavoidable_hazard": False,
            "message": (
                "No intersection with known natural "
                "hazard areas. Operator review required."
            ),
        }
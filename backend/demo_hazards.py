"""Demo hazard scenarios, local road network, and offline-capable hazard-avoidance routing."""
import copy
import heapq
import math
from typing import Any

from shapely.geometry import LineString, Point
from shapely.ops import unary_union

from routing import (
    NATURAL_HAZARDS,
    create_transformer,
    evaluate_route,
    hazard_geometry,
    project_geometry,
)


DEMO_NODES: dict[str, dict[str, Any]] = {
    "aradului": {"name": "Calea Aradului", "lat": 45.7740, "lon": 21.2190},
    "lipovei": {"name": "Calea Lipovei", "lat": 45.7720, "lon": 21.2420},
    "padurea_verde": {"name": "Pădurea Verde / Gara Est", "lat": 45.7690, "lon": 21.2630},
    "consiliul_europei": {"name": "Piața Consiliul Europei", "lat": 45.7660, "lon": 21.2280},
    "unirii": {"name": "Piața Unirii", "lat": 45.7580, "lon": 21.2290},
    "fabric": {"name": "Piața Traian (Fabric)", "lat": 45.7570, "lon": 21.2490},
    "decebal": {"name": "Pod Decebal", "lat": 45.7540, "lon": 21.2410},
    "victoriei": {"name": "Piața Victoriei", "lat": 45.7530, "lon": 21.2250},
    "gara_nord": {"name": "Gara de Nord", "lat": 45.7510, "lon": 21.2080},
    "mihai_viteazul": {"name": "Pod Mihai Viteazul", "lat": 45.7495, "lon": 21.2260},
    "michelangelo": {"name": "Pasaj Michelangelo", "lat": 45.7490, "lon": 21.2350},
    "pod_traian": {"name": "Pod Traian (Maria)", "lat": 45.7470, "lon": 21.2190},
    "balcescu": {"name": "Piața Bălcescu", "lat": 45.7430, "lon": 21.2260},
    "dambovita": {"name": "Bd. Dâmbovița", "lat": 45.7410, "lon": 21.2020},
    "soarelui": {"name": "Cartier Soarelui", "lat": 45.7390, "lon": 21.2440},
    "elisabetin": {"name": "Calea Șagului", "lat": 45.7380, "lon": 21.2150},
    "spital": {"name": "Spitalul Județean", "lat": 45.7360, "lon": 21.2380},
    "giroc": {"name": "Calea Girocului", "lat": 45.7310, "lon": 21.2310},
}

DEMO_EDGES: list[tuple[str, str, str]] = [
    ("aradului", "consiliul_europei", "Calea Aradului"),
    ("aradului", "lipovei", "Strada Divizia 9 Cavalerie"),
    ("aradului", "gara_nord", "Strada Circumvalațiunii"),
    ("consiliul_europei", "lipovei", "Calea Sever Bocu"),
    ("consiliul_europei", "unirii", "Strada Gheorghe Lazăr"),
    ("consiliul_europei", "gara_nord", "Calea Bogdăneștilor"),
    ("lipovei", "padurea_verde", "Calea Dorobanților"),
    ("lipovei", "fabric", "Strada Andrei Șaguna"),
    ("padurea_verde", "fabric", "Calea Lugojului"),
    ("unirii", "victoriei", "Strada Alba Iulia"),
    ("unirii", "decebal", "Bd. Take Ionescu"),
    ("unirii", "fabric", "Strada Simion Bărnuțiu"),
    ("gara_nord", "victoriei", "Bd. Republicii"),
    ("gara_nord", "pod_traian", "Bd. 16 Decembrie 1989"),
    ("gara_nord", "dambovita", "Strada Gării"),
    ("victoriei", "mihai_viteazul", "Bd. Regele Ferdinand I"),
    ("victoriei", "decebal", "Bd. Revoluției din 1989"),
    ("decebal", "fabric", "Bd. 3 August 1919"),
    ("decebal", "michelangelo", "Bd. Corneliu Coposu"),
    ("fabric", "soarelui", "Calea Buziașului"),
    ("mihai_viteazul", "michelangelo", "Bd. Vasile Pârvan"),
    ("mihai_viteazul", "pod_traian", "Splaiul Tudor Vladimirescu"),
    ("mihai_viteazul", "balcescu", "Bd. Mihai Viteazul"),
    ("michelangelo", "balcescu", "Strada Cluj"),
    ("michelangelo", "soarelui", "Strada Arieș"),
    ("pod_traian", "elisabetin", "Bd. 16 Decembrie 1989"),
    ("pod_traian", "dambovita", "Bd. Dâmbovița"),
    ("dambovita", "elisabetin", "Bd. Liviu Rebreanu"),
    ("elisabetin", "balcescu", "Strada Ciprian Porumbescu"),
    ("elisabetin", "giroc", "Bd. Liviu Rebreanu"),
    ("balcescu", "spital", "Calea Martirilor 1989"),
    ("balcescu", "giroc", "Calea Girocului"),
    ("soarelui", "spital", "Strada Sirius"),
    ("spital", "giroc", "Bd. Sudului"),
]

DEMO_SCENARIOS: dict[str, dict[str, Any]] = {
    "bega_flood": {
        "id": "bega_flood",
        "title": "Inundație Bega + Incendiu Centru",
        "description": (
            "Coridorul central peste râul Bega este blocat de o zonă de inundație și un "
            "poligon de incendiu. Rutarea ocolește automat pe nord sau sud."
        ),
        "origin": {"name": "Gara de Nord", "lat": 45.7510, "lon": 21.2080},
        "destination": {"name": "Pădurea Verde / Gara Est", "lat": 45.7690, "lon": 21.2630},
        "hazards": [
            {
                "id": 1,
                "type": "flood",
                "lat": 45.7550,
                "lon": 21.2300,
                "radius_m": 650,
                "label": "Inundație Bega – Centru (DEMO)",
                "source": "demo_scenario",
            },
            {
                "id": 2,
                "type": "fire",
                "label": "Incendiu / blocaj Pod Mihai Viteazul (DEMO)",
                "source": "demo_scenario",
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [[
                        [21.2210, 45.7465],
                        [21.2315, 45.7465],
                        [21.2315, 45.7525],
                        [21.2210, 45.7525],
                        [21.2210, 45.7465],
                    ]],
                },
            },
        ],
    },
    "multi_hazard": {
        "id": "multi_hazard",
        "title": "Hazarde Multiple — Coridor Logistic",
        "description": (
            "Patru zone de risc simultane (viitură, alunecare de teren, incendiu și furtună) "
            "forțează redirecționarea echipajelor prin coridorul sudic."
        ),
        "origin": {"name": "Calea Aradului", "lat": 45.7740, "lon": 21.2190},
        "destination": {"name": "Cartier Soarelui", "lat": 45.7390, "lon": 21.2440},
        "hazards": [
            {
                "id": 101,
                "type": "flood",
                "lat": 45.7540,
                "lon": 21.2410,
                "radius_m": 550,
                "label": "Viitură Pod Decebal (DEMO)",
                "source": "demo_scenario",
            },
            {
                "id": 102,
                "type": "landslide",
                "label": "Alunecare terasament Fabric (DEMO)",
                "source": "demo_scenario",
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [[
                        [21.2450, 45.7540],
                        [21.2540, 45.7540],
                        [21.2540, 45.7610],
                        [21.2450, 45.7610],
                        [21.2450, 45.7540],
                    ]],
                },
            },
            {
                "id": 103,
                "type": "fire",
                "lat": 45.7485,
                "lon": 21.2255,
                "radius_m": 500,
                "label": "Incendiu urban zona Bega (DEMO)",
                "source": "demo_scenario",
            },
            {
                "id": 104,
                "type": "storm",
                "lat": 45.7675,
                "lon": 21.2360,
                "radius_m": 450,
                "label": "Furtună / arbori căzuți Calea Lipovei (DEMO)",
                "source": "demo_scenario",
            },
        ],
    },
    "evacuation_south": {
        "id": "evacuation_south",
        "title": "Evacuare Spitalul Județean → Nord",
        "description": (
            "Zonă seismică în centru și inundație pe Bega Vest; ambulanțele sunt deviate "
            "pe ruta sigură de est (Soarelui – Fabric – Lipovei)."
        ),
        "origin": {"name": "Spitalul Județean", "lat": 45.7360, "lon": 21.2380},
        "destination": {"name": "Calea Aradului", "lat": 45.7740, "lon": 21.2190},
        "hazards": [
            {
                "id": 201,
                "type": "earthquake",
                "lat": 45.7525,
                "lon": 21.2255,
                "radius_m": 750,
                "label": "Clădiri avariate – Centru (DEMO)",
                "source": "demo_scenario",
            },
            {
                "id": 202,
                "type": "flood",
                "label": "Inundație Bega Vest (DEMO)",
                "source": "demo_scenario",
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [[
                        [21.2040, 45.7435],
                        [21.2205, 45.7435],
                        [21.2205, 45.7515],
                        [21.2040, 45.7515],
                        [21.2040, 45.7435],
                    ]],
                },
            },
        ],
    },
}


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371000.0
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(min(1.0, math.sqrt(a)))


def get_scenario(scenario_id: str) -> dict[str, Any]:
    key = scenario_id if scenario_id in DEMO_SCENARIOS else "bega_flood"
    return copy.deepcopy(DEMO_SCENARIOS[key])


def list_scenarios() -> list[dict[str, Any]]:
    return [
        {
            "id": sc["id"],
            "title": sc["title"],
            "description": sc["description"],
            "hazard_count": len(sc["hazards"]),
            "origin": sc["origin"],
            "destination": sc["destination"],
        }
        for sc in DEMO_SCENARIOS.values()
    ]


def search_demo_places(query: str) -> list[dict[str, Any]]:
    q = query.strip().lower()
    if not q:
        return []
    matches = []
    for node_id, node in DEMO_NODES.items():
        if q in node["name"].lower() or q in node_id:
            matches.append({
                "name": f"{node['name']}, Timișoara",
                "short_name": node["name"],
                "lat": node["lat"],
                "lon": node["lon"],
                "type": "demo_landmark",
            })
    return matches[:6]


def _nearest_node(lat: float, lon: float) -> tuple[str, float]:
    best_id = ""
    best_dist = float("inf")
    for node_id, node in DEMO_NODES.items():
        d = haversine_m(lat, lon, node["lat"], node["lon"])
        if d < best_dist:
            best_dist = d
            best_id = node_id
    return best_id, best_dist


def _bearing_deg(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    y = math.sin(math.radians(lon2 - lon1)) * math.cos(math.radians(lat2))
    x = (
        math.cos(math.radians(lat1)) * math.sin(math.radians(lat2))
        - math.sin(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.cos(math.radians(lon2 - lon1))
    )
    return (math.degrees(math.atan2(y, x)) + 360.0) % 360.0


def _turn_modifier(b1: float, b2: float) -> tuple[str, str]:
    diff = (b2 - b1 + 540.0) % 360.0 - 180.0
    if abs(diff) < 22:
        return "continue", "straight"
    if 22 <= diff < 60:
        return "turn", "slight right"
    if 60 <= diff < 135:
        return "turn", "right"
    if diff >= 135:
        return "turn", "sharp right"
    if -60 < diff <= -22:
        return "turn", "slight left"
    if -135 < diff <= -60:
        return "turn", "left"
    return "turn", "sharp left"


def _build_raw_osrm_route(coords_lon_lat: list[list[float]], street_names: list[str]) -> dict[str, Any]:
    total_dist = 0.0
    steps = []
    prev_bearing = None

    for i in range(len(coords_lon_lat) - 1):
        lon1, lat1 = coords_lon_lat[i]
        lon2, lat2 = coords_lon_lat[i + 1]
        seg_dist = haversine_m(lat1, lon1, lat2, lon2)
        total_dist += seg_dist
        bearing = _bearing_deg(lat1, lon1, lat2, lon2)
        street = street_names[i] if i < len(street_names) else ""

        if i == 0:
            m_type, modifier = "depart", "straight"
        else:
            m_type, modifier = _turn_modifier(prev_bearing, bearing)

        steps.append({
            "maneuver": {
                "type": m_type,
                "modifier": modifier,
                "location": [lon1, lat1],
            },
            "name": street,
            "distance": seg_dist,
            "duration": seg_dist / 9.5,  # ~34 km/h urban speed
        })
        prev_bearing = bearing

    end_lon, end_lat = coords_lon_lat[-1]
    steps.append({
        "maneuver": {
            "type": "arrive",
            "location": [end_lon, end_lat],
        },
        "name": "",
        "distance": 0.0,
        "duration": 0.0,
    })

    return {
        "geometry": {
            "type": "LineString",
            "coordinates": coords_lon_lat,
        },
        "distance": total_dist,
        "duration": total_dist / 9.5,
        "legs": [{"steps": steps}],
    }


def _dijkstra(
    adj: dict[str, list[tuple[str, str, float]]],
    start_node: str,
    end_node: str,
) -> list[tuple[str, str]] | None:
    dist_map = {start_node: 0.0}
    prev: dict[str, tuple[str, str]] = {}
    heap = [(0.0, start_node)]

    while heap:
        cost, u = heapq.heappop(heap)
        if cost > dist_map.get(u, float("inf")):
            continue
        if u == end_node:
            break
        for v, street, w in adj.get(u, []):
            nc = cost + w
            if nc < dist_map.get(v, float("inf")):
                dist_map[v] = nc
                prev[v] = (u, street)
                heapq.heappush(heap, (nc, v))

    if end_node not in prev and start_node != end_node:
        return None

    chain: list[tuple[str, str]] = []
    cur = end_node
    while cur != start_node:
        parent, street = prev[cur]
        chain.append((cur, street))
        cur = parent
    chain.reverse()
    return chain


def _chain_to_raw_route(
    origin: dict[str, float],
    destination: dict[str, float],
    start_node: str,
    chain: list[tuple[str, str]],
) -> dict[str, Any]:
    coords: list[list[float]] = [[origin["lon"], origin["lat"]]]
    streets: list[str] = []

    first_n = DEMO_NODES[start_node]
    if haversine_m(origin["lat"], origin["lon"], first_n["lat"], first_n["lon"]) > 20.0:
        coords.append([first_n["lon"], first_n["lat"]])
        streets.append(f"Acces {first_n['name']}")

    for node_id, street in chain:
        node = DEMO_NODES[node_id]
        coords.append([node["lon"], node["lat"]])
        streets.append(street)

    last_lon, last_lat = coords[-1]
    if haversine_m(last_lat, last_lon, destination["lat"], destination["lon"]) > 20.0:
        coords.append([destination["lon"], destination["lat"]])
        streets.append("Acces destinație")

    if len(coords) < 2:
        coords.append([destination["lon"], destination["lat"]])
        streets.append("Traseu direct")

    return _build_raw_osrm_route(coords, streets)


def _compute_far_region_routes(
    origin: dict[str, float],
    destination: dict[str, float],
    hazards: list[dict[str, Any]],
) -> list[tuple[dict[str, Any], bool]]:
    direct_raw = _build_raw_osrm_route(
        [[origin["lon"], origin["lat"]], [destination["lon"], destination["lat"]]],
        ["Coridor principal"],
    )
    candidates = [(direct_raw, False)]

    mid_lat = (origin["lat"] + destination["lat"]) / 2
    mid_lon = (origin["lon"] + destination["lon"]) / 2
    to_metric = create_transformer(mid_lat, mid_lon)
    to_wgs84 = create_transformer(mid_lat, mid_lon, reverse=True)

    hazard_geoms = [
        hazard_geometry(h, to_metric)
        for h in hazards
        if h.get("type") in NATURAL_HAZARDS
    ]
    if not hazard_geoms:
        return candidates

    ox, oy = to_metric.transform(origin["lon"], origin["lat"])
    dx, dy = to_metric.transform(destination["lon"], destination["lat"])
    seg_len = math.hypot(dx - ox, dy - oy)
    if seg_len < 1.0:
        return candidates

    ux, uy = (dx - ox) / seg_len, (dy - oy) / seg_len
    nx, ny = -uy, ux

    union_geom = unary_union(hazard_geoms)
    cx, cy = union_geom.centroid.x, union_geom.centroid.y
    span = max(
        union_geom.bounds[2] - union_geom.bounds[0],
        union_geom.bounds[3] - union_geom.bounds[1],
    )
    offset = span * 0.7 + 500.0
    for side_label, sign in (("Ocolire Nord/Stânga", 1.0), ("Ocolire Sud/Dreapta", -1.0)):
        wx = cx + sign * offset * nx
        wy = cy + sign * offset * ny
        w_lon, w_lat = to_wgs84.transform(wx, wy)
        detour_raw = _build_raw_osrm_route(
            [[origin["lon"], origin["lat"]], [w_lon, w_lat], [destination["lon"], destination["lat"]]],
            [f"{side_label} (tur)", f"{side_label} (retur)"],
        )
        candidates.append((detour_raw, True))

    return candidates


def compute_demo_routes(
    origin: dict[str, float],
    destination: dict[str, float],
    hazards: list[dict[str, Any]],
    data_status: str = "demo",
) -> dict[str, Any]:
    start_node, start_dist = _nearest_node(origin["lat"], origin["lon"])
    end_node, end_dist = _nearest_node(destination["lat"], destination["lon"])

    if start_dist > 15000.0 or end_dist > 15000.0:
        raw_candidates = _compute_far_region_routes(origin, destination, hazards)
    else:
        mid_lat = (origin["lat"] + destination["lat"]) / 2
        mid_lon = (origin["lon"] + destination["lon"]) / 2
        transformer = create_transformer(mid_lat, mid_lon)

        active_geoms = [
            hazard_geometry(h, transformer)
            for h in hazards
            if h.get("type") in NATURAL_HAZARDS
        ]
        hazard_union = unary_union(active_geoms) if active_geoms else None

        base_adj: dict[str, list[tuple[str, str, float]]] = {k: [] for k in DEMO_NODES}
        safe_adj: dict[str, list[tuple[str, str, float]]] = {k: [] for k in DEMO_NODES}

        for u, v, street in DEMO_EDGES:
            nu, nv = DEMO_NODES[u], DEMO_NODES[v]
            length = haversine_m(nu["lat"], nu["lon"], nv["lat"], nv["lon"])
            base_adj[u].append((v, street, length))
            base_adj[v].append((u, street, length))

            seg_proj = project_geometry(
                LineString([(nu["lon"], nu["lat"]), (nv["lon"], nv["lat"])]),
                transformer,
            )
            if hazard_union is not None and seg_proj.intersects(hazard_union):
                continue

            clearance_penalty = 1.0
            if hazard_union is not None:
                dist_to_haz = seg_proj.distance(hazard_union)
                if dist_to_haz < 250.0:
                    clearance_penalty = 1.35
            safe_adj[u].append((v, street, length * clearance_penalty))
            safe_adj[v].append((u, street, length * clearance_penalty))

        raw_candidates: list[tuple[dict[str, Any], bool]] = []
        direct_chain = _dijkstra(base_adj, start_node, end_node)
        if direct_chain is not None:
            raw_candidates.append((_chain_to_raw_route(origin, destination, start_node, direct_chain), False))

        safe_chain = _dijkstra(safe_adj, start_node, end_node)
        if safe_chain is not None:
            is_detour = safe_chain != direct_chain
            raw_candidates.append((_chain_to_raw_route(origin, destination, start_node, safe_chain), is_detour))

            # Try a second safe alternative by penalizing edges from safe_chain
            used_pairs = set()
            prev_n = start_node
            for nxt, _ in safe_chain:
                used_pairs.add((prev_n, nxt))
                used_pairs.add((nxt, prev_n))
                prev_n = nxt

            alt_adj: dict[str, list[tuple[str, str, float]]] = {k: [] for k in DEMO_NODES}
            for u, edges in safe_adj.items():
                for v, street, w in edges:
                    factor = 2.6 if (u, v) in used_pairs else 1.0
                    alt_adj[u].append((v, street, w * factor))

            alt_chain = _dijkstra(alt_adj, start_node, end_node)
            if alt_chain is not None and alt_chain != safe_chain:
                raw_candidates.append((
                    _chain_to_raw_route(origin, destination, start_node, alt_chain),
                    alt_chain != direct_chain,
                ))

    evaluated = []
    seen = set()
    for raw, is_detour in raw_candidates:
        ev = evaluate_route(raw, hazards, is_detour=is_detour)
        sig = (ev["distance_m"], len(ev["pts"]), ev["blocked"])
        if sig in seen:
            continue
        seen.add(sig)
        evaluated.append(ev)

    evaluated.sort(
        key=lambda r: (
            r["blocked"],
            r["risk"],
            r["hazard_distance_m"],
            r["minutes"],
            r["km"],
        )
    )

    acceptable = [r for r in evaluated if not r["blocked"]]
    detour_found = any(r["is_detour"] and not r["blocked"] for r in evaluated)

    if not acceptable:
        return {
            "status": "no_acceptable_route",
            "recommended": None,
            "alternatives": evaluated,
            "data_status": data_status,
            "detour_found": False,
            "message": "Toate rutele disponibile intersectează zonele de hazard.",
        }

    if data_status != "verified":
        return {
            "status": "unverified",
            "recommended": None,
            "alternatives": evaluated,
            "data_status": data_status,
            "detour_found": detour_found,
            "message": (
                "Ocolire calculată automat (date DEMO)."
                if detour_found
                else "Rută DEMO calculată fără intersecții cu zonele de risc."
            ),
        }

    return {
        "status": "review_required",
        "recommended": acceptable[0],
        "alternatives": evaluated,
        "data_status": data_status,
        "detour_found": detour_found,
        "message": "Fără intersecții cu zonele de risc. Necesită confirmare operator.",
    }

from fastapi import FastAPI
from fastapi.testclient import TestClient

import routing
from routing import Position, configure_routing, evaluate_route, router
from demo_hazards import (
    get_scenario,
    list_scenarios,
    load_emergency_zones,
    load_unsafe_zones,
)


HAZARDS = [
    {
        "id": 1,
        "type": "flood",
        "lat": 45.75,
        "lon": 21.23,
        "radius_m": 500,
        "label": "Test flood",
    }
]


def make_route(coordinates, steps=None):
    route = {
        "geometry": {
            "type": "LineString",
            "coordinates": coordinates,
        },
        "distance": 3000,
        "duration": 300,
    }
    if steps is not None:
        route["legs"] = [{"steps": steps}]
    return route


def test_intersecting_route():
    route = make_route([
        [21.21, 45.75],
        [21.25, 45.75],
    ])

    result = evaluate_route(route, HAZARDS)

    assert result["blocked"] is True
    assert result["risk"] == 1
    assert result["hazard_distance_m"] > 900
    assert result["min_hazard_distance_m"] == 0.0


def test_non_intersecting_route():
    route = make_route([
        [21.21, 45.78],
        [21.25, 45.78],
    ])

    result = evaluate_route(route, HAZARDS)

    assert result["blocked"] is False
    assert result["risk"] == 0
    assert result["hazard_distance_m"] == 0.0
    assert result["min_hazard_distance_m"] > 2000


def test_polygon():
    polygon_hazards = [
        {
            "id": 2,
            "type": "flood",
            "geometry": {
                "type": "Polygon",
                "coordinates": [[
                    [21.225, 45.745],
                    [21.235, 45.745],
                    [21.235, 45.755],
                    [21.225, 45.755],
                    [21.225, 45.745],
                ]],
            },
        }
    ]

    route = make_route([
        [21.21, 45.75],
        [21.25, 45.75],
    ])

    result = evaluate_route(route, polygon_hazards)

    assert result["blocked"] is True


def test_no_hazards():
    route = make_route([
        [21.21, 45.75],
        [21.25, 45.75],
    ])

    result = evaluate_route(route, [])

    assert result["risk"] == 0
    assert result["blocked"] is False
    assert result["min_hazard_distance_m"] is None


def test_csv_unsafe_zones_are_loaded_as_circles():
    hazards = load_unsafe_zones()

    assert len(hazards) == 30
    assert hazards[0]["lat"] == 44.69
    assert hazards[0]["lon"] == 28.99
    assert hazards[0]["radius_m"] == 5440.0
    assert hazards[0]["type"] == "possible_risk"


def test_csv_possible_risk_does_not_block_routes():
    hazard = load_unsafe_zones()[0]
    route = make_route([
        [28.90, 44.69],
        [29.08, 44.69],
    ])

    result = evaluate_route(route, [hazard])

    assert result["blocked"] is False
    assert result["risk"] == 0


def test_emergency_zones_are_high_risk_and_block_routes():
    hazard = load_emergency_zones()[0]
    route = make_route([
        [21.33, 45.768],
        [21.44, 45.768],
    ])

    result = evaluate_route(route, [hazard])

    assert len(load_emergency_zones()) == 7
    assert hazard["type"] == "high_risk"
    assert hazard["radius_m"] == 2800.0
    assert result["blocked"] is True


def test_scenarios_only_contain_csv_hazards():
    scenarios = list_scenarios()
    scenario = get_scenario("bega_flood")

    assert [item["id"] for item in scenarios] == ["csv_unsafe_zones"]
    assert scenario["id"] == "csv_unsafe_zones"
    assert len(scenario["hazards"]) == 37
    assert {
        hazard["source"] for hazard in scenario["hazards"]
    } == {"unsafe_zones_centers.csv", "emergency.csv"}


def test_evaluate_route_parses_steps():
    steps = [
        {
            "maneuver": {"type": "depart", "modifier": "straight", "location": [21.21, 45.75]},
            "name": "Bulevardul Eroilor",
            "distance": 420.0,
            "duration": 45.0,
        },
        {
            "maneuver": {"type": "turn", "modifier": "right", "location": [21.22, 45.75]},
            "name": "Strada Ripensia",
            "distance": 600.0,
            "duration": 60.0,
        },
        {
            "maneuver": {"type": "roundabout", "exit": 2, "location": [21.23, 45.76]},
            "name": "Calea Șagului",
            "distance": 300.0,
            "duration": 30.0,
        },
        {
            "maneuver": {"type": "arrive", "location": [21.25, 45.76]},
            "name": "",
            "distance": 0.0,
            "duration": 0.0,
        },
    ]
    route = make_route([[21.21, 45.75], [21.25, 45.76]], steps=steps)

    result = evaluate_route(route, [])

    assert len(result["steps"]) == 4
    assert "Bulevardul Eroilor" in result["steps"][0]["instruction"]
    assert "dreapta" in result["steps"][1]["instruction"]
    assert "ieșirea 2" in result["steps"][2]["instruction"]
    assert result["steps"][3]["instruction"] == "Ai ajuns la destinație"
    assert result["steps"][1]["location"] == {"lat": 45.75, "lon": 21.22}


def _build_test_app(hazards_fn, predictions_fn=None):
    routing.router.routes.clear()
    configure_routing(hazards_fn, get_predictions=predictions_fn)
    test_app = FastAPI()
    test_app.include_router(router)
    return TestClient(test_app)


def test_post_route_finds_safe_detour_and_sorts_safest_first(monkeypatch):
    async def fake_fetch_osrm(
        client,
        waypoints,
        *,
        alternatives=True,
        include_steps=True,
        raise_on_primary_error=False,
    ):
        if len(waypoints) == 2:
            return [
                {
                    "geometry": {
                        "type": "LineString",
                        "coordinates": [[21.21, 45.75], [21.25, 45.75]],
                    },
                    "distance": 3100,
                    "duration": 240,
                    "legs": [{"steps": []}],
                }
            ]
        via_points = waypoints[1:-1]
        via = via_points[0]
        if via.lat > 45.755:
            return [
                {
                    "geometry": {
                        "type": "LineString",
                        "coordinates": [
                            [21.21, 45.75],
                            *[[point.lon, point.lat] for point in via_points],
                            [21.25, 45.75],
                        ],
                    },
                    "distance": 4500,
                    "duration": 420,
                    "legs": [{"steps": []}],
                }
            ]
        return [
            {
                "geometry": {
                    "type": "LineString",
                    "coordinates": [
                        [21.21, 45.75],
                        *[[point.lon, point.lat] for point in via_points],
                        [21.25, 45.75],
                    ],
                },
                "distance": 3200,
                "duration": 260,
                "legs": [{"steps": []}],
            }
        ]

    monkeypatch.setattr(routing, "_fetch_osrm", fake_fetch_osrm)

    # Verified mode: detour becomes recommended
    client_verified = _build_test_app(lambda: {"hazards": HAZARDS, "status": "verified"})
    resp = client_verified.post(
        "/route",
        json={"origin": {"lat": 45.75, "lon": 21.21}, "destination": {"lat": 45.75, "lon": 21.25}},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "review_required"
    assert body["detour_found"] is True
    assert body["recommended"]["blocked"] is False
    assert body["recommended"]["is_detour"] is True
    assert len(body["alternatives"]) >= 2
    assert all(route["blocked"] is False for route in body["alternatives"])
    assert any(route["is_detour"] for route in body["alternatives"])

    # Demo/unverified mode: safest route must still be alternatives[0] even if slower
    client_demo = _build_test_app(lambda: {"hazards": HAZARDS, "status": "demo"})
    resp_demo = client_demo.post(
        "/route",
        json={"origin": {"lat": 45.75, "lon": 21.21}, "destination": {"lat": 45.75, "lon": 21.25}},
    )
    assert resp_demo.status_code == 200
    body_demo = resp_demo.json()
    assert body_demo["status"] == "unverified"
    assert body_demo["recommended"]["blocked"] is False
    assert body_demo["detour_found"] is True
    assert len(body_demo["alternatives"]) >= 2
    assert all(route["blocked"] is False for route in body_demo["alternatives"])
    assert any(route["is_detour"] for route in body_demo["alternatives"])


def test_post_route_skips_detours_when_osrm_routes_avoid_hazards(monkeypatch):
    async def fake_fetch_osrm(
        client,
        waypoints,
        *,
        alternatives=True,
        include_steps=True,
        raise_on_primary_error=False,
    ):
        return [make_route([
            [21.21, 45.75],
            [21.23, 45.80],
            [21.25, 45.75],
        ])]

    detour_calls = []

    async def fake_find_detour_routes(*args, **kwargs):
        detour_calls.append(True)
        return []

    monkeypatch.setattr(routing, "_fetch_osrm", fake_fetch_osrm)
    monkeypatch.setattr(routing, "_find_detour_routes", fake_find_detour_routes)
    client = _build_test_app(
        lambda: {
            "hazards": [{
                "id": 1,
                "type": "flood",
                "lat": 45.75,
                "lon": 21.23,
                "radius_m": 500,
            }],
            "status": "verified",
        }
    )

    response = client.post(
        "/route",
        json={
            "origin": {"lat": 45.75, "lon": 21.21},
            "destination": {"lat": 45.75, "lon": 21.25},
        },
    )

    assert response.status_code == 200
    assert response.json()["recommended"]["blocked"] is False
    assert detour_calls == []


def test_post_route_retries_blocked_detours_until_safe_route_found(monkeypatch):
    async def fake_fetch_osrm(
        client,
        waypoints,
        *,
        alternatives=True,
        include_steps=True,
        raise_on_primary_error=False,
    ):
        return [
            {
                "geometry": {
                    "type": "LineString",
                    "coordinates": [[21.21, 45.75], [21.25, 45.75]],
                },
                "distance": 3100,
                "duration": 240,
                "legs": [{"steps": []}],
            }
        ]

    calls = []

    async def fake_find_detour_routes(
        client,
        origin,
        destination,
        hazards,
        initial_osrm_routes,
        *,
        include_steps=True,
        remaining_calls=None,
    ):
        calls.append(initial_osrm_routes)
        if len(calls) == 1:
            return [{
                "geometry": {
                    "type": "LineString",
                    "coordinates": [[21.21, 45.75], [21.25, 45.75]],
                },
                "distance": 3300,
                "duration": 260,
            }]
        return [{
            "geometry": {
                "type": "LineString",
                "coordinates": [
                    [21.21, 45.75],
                    [21.21, 45.76],
                    [21.25, 45.76],
                    [21.25, 45.75],
                ],
            },
            "distance": 4500,
            "duration": 400,
        }]

    monkeypatch.setattr(routing, "_fetch_osrm", fake_fetch_osrm)
    monkeypatch.setattr(routing, "_find_detour_routes", fake_find_detour_routes)
    client = _build_test_app(lambda: {"hazards": HAZARDS, "status": "verified"})

    response = client.post(
        "/route",
        json={
            "origin": {"lat": 45.75, "lon": 21.21},
            "destination": {"lat": 45.75, "lon": 21.25},
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert len(calls) == 2
    assert body["recommended"]["blocked"] is False
    assert body["recommended"]["is_detour"] is True
    assert body["alternatives"] == []


def test_confirmed_destination_hazard_is_allowed_but_other_hazards_are_not(monkeypatch):
    async def fake_fetch_osrm(
        client,
        waypoints,
        *,
        alternatives=True,
        include_steps=True,
        raise_on_primary_error=False,
    ):
        return [
            {
                "geometry": {
                    "type": "LineString",
                    "coordinates": [[21.21, 45.75], [21.25, 45.75]],
                },
                "distance": 3000,
                "duration": 240,
                "legs": [{"steps": []}],
            }
        ]

    async def no_detour_routes(*args, **kwargs):
        return []

    destination_hazard = {
        "id": "emergency-destination",
        "type": "high_risk",
        "lat": 45.75,
        "lon": 21.25,
        "radius_m": 500,
    }
    other_hazard = {
        "id": "emergency-other",
        "type": "high_risk",
        "lat": 45.75,
        "lon": 21.23,
        "radius_m": 300,
    }

    monkeypatch.setattr(routing, "_fetch_osrm", fake_fetch_osrm)
    monkeypatch.setattr(routing, "_find_detour_routes", no_detour_routes)

    destination_only_client = _build_test_app(
        lambda: {"hazards": [destination_hazard], "status": "verified"}
    )
    unconfirmed = destination_only_client.post(
        "/route",
        json={
            "origin": {"lat": 45.75, "lon": 21.21},
            "destination": {"lat": 45.75, "lon": 21.25},
        },
    )
    assert unconfirmed.json()["status"] == "best_effort_route"
    assert unconfirmed.json()["recommended"]["blocked"] is True

    confirmed = destination_only_client.post(
        "/route",
        json={
            "origin": {"lat": 45.75, "lon": 21.21},
            "destination": {"lat": 45.75, "lon": 21.25},
            "allow_destination_hazard": True,
        },
    )
    assert confirmed.json()["recommended"]["blocked"] is False

    all_hazards_client = _build_test_app(
        lambda: {
            "hazards": [destination_hazard, other_hazard],
            "status": "verified",
        }
    )
    confirmed_with_other_hazard = all_hazards_client.post(
        "/route",
        json={
            "origin": {"lat": 45.75, "lon": 21.21},
            "destination": {"lat": 45.75, "lon": 21.25},
            "allow_destination_hazard": True,
        },
    )
    blocked_body = confirmed_with_other_hazard.json()
    assert blocked_body["status"] == "best_effort_route"
    assert blocked_body["recommended"]["blocked"] is True


def test_post_route_with_predictions(monkeypatch):
    async def fake_fetch_osrm(
        client,
        waypoints,
        *,
        alternatives=True,
        include_steps=True,
        raise_on_primary_error=False,
    ):
        if len(waypoints) == 2:
            return [
                {
                    "geometry": {
                        "type": "LineString",
                        "coordinates": [[21.15, 45.75], [21.31, 45.75]],
                    },
                    "distance": 12500,
                    "duration": 240,
                    "legs": [{"steps": []}],
                }
            ]
        via_points = waypoints[1:-1]
        return [
            {
                "geometry": {
                    "type": "LineString",
                    "coordinates": [
                        [21.15, 45.75],
                        *[[point.lon, point.lat] for point in via_points],
                        [21.31, 45.75],
                    ],
                },
                "distance": 18000,
                "duration": 900,
                "legs": [{"steps": []}],
            }
        ]

    async def fake_predictions(lat, lon):
        return [
            {"id": 1, "type": "flood", "risk": 0.85, "lat": 45.75, "lon": 21.23, "label": "High flood risk"},
            {"id": 2, "type": "fire", "risk": 0.25, "lat": 45.75, "lon": 21.24, "label": "Low fire risk"},
        ]

    monkeypatch.setattr(routing, "_fetch_osrm", fake_fetch_osrm)
    client = _build_test_app(
        lambda: {"hazards": [], "status": "verified"},
        predictions_fn=fake_predictions,
    )

    resp_off = client.post(
        "/route",
        json={
            "origin": {"lat": 45.75, "lon": 21.15},
            "destination": {"lat": 45.75, "lon": 21.31},
            "include_predictions": False,
        },
    )
    assert resp_off.status_code == 200
    assert resp_off.json()["recommended"]["is_detour"] is False

    resp_on = client.post(
        "/route",
        json={
            "origin": {"lat": 45.75, "lon": 21.15},
            "destination": {"lat": 45.75, "lon": 21.31},
            "include_predictions": True,
        },
    )
    assert resp_on.status_code == 200
    data_on = resp_on.json()
    assert data_on["detour_found"] is True
    assert data_on["recommended"]["is_detour"] is True


def test_geocode_endpoint(monkeypatch):
    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return [
                {
                    "display_name": "Giurgiu, România",
                    "name": "Giurgiu",
                    "lat": "43.9037",
                    "lon": "25.9699",
                    "type": "city",
                }
            ]

    class FakeAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def get(self, *args, **kwargs):
            return FakeResponse()

    monkeypatch.setattr(routing.httpx, "AsyncClient", FakeAsyncClient)
    client = _build_test_app(lambda: {"hazards": [], "status": "demo"})

    resp = client.get("/geocode", params={"q": "Giurgiu"})
    assert resp.status_code == 200
    items = resp.json()
    assert len(items) == 1
    assert items[0]["name"] == "Giurgiu, România"
    assert items[0]["short_name"] == "Giurgiu"
    assert items[0]["lat"] == 43.9037

    bad = client.get("/geocode", params={"q": "a"})
    assert bad.status_code == 422

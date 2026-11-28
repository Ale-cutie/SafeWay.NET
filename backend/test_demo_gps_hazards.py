import asyncio

import main


def test_gps_demo_hazards_are_placed_along_selected_route(monkeypatch):
    async def fake_get_osrm_routes(origin, destination, *, include_steps=True):
        assert origin.lat == 45.75
        assert destination.lon == 21.25
        assert include_steps is False
        return [{
            "geometry": {
                "type": "LineString",
                "coordinates": [[21.21, 45.75], [21.25, 45.75]],
            }
        }]

    monkeypatch.setattr(main, "get_osrm_routes", fake_get_osrm_routes)
    original_hazards = list(main.HAZARDS)
    payload = main.GpsDemoRequest(
        lat=45.75,
        lon=21.21,
        destination={"lat": 45.75, "lon": 21.25},
    )

    try:
        result = asyncio.run(main.create_gps_demo_hazards(payload))
    finally:
        main.HAZARDS[:] = original_hazards

    hazards = result["hazards"]
    assert len(hazards) == 8
    assert [hazard["type"] for hazard in hazards] == [
        "flood",
        "fire",
        "landslide",
        "storm",
        "flood",
        "fire",
        "landslide",
        "storm",
    ]
    assert [hazard["radius_m"] for hazard in hazards] == [
        70,
        120,
        220,
        150,
        280,
        100,
        200,
        130,
    ]
    assert len({hazard["radius_m"] for hazard in hazards}) > 1
    assert all(
        (hazard["lat"], hazard["lon"]) != (payload.lat, payload.lon)
        for hazard in hazards
    )
    assert [round(hazard["lon"], 6) for hazard in hazards] == [
        21.2164,
        21.22,
        21.2236,
        21.2272,
        21.2328,
        21.2364,
        21.24,
        21.2436,
    ]

from routing import evaluate_route


HAZARDS = [
    {
        "id": 1,
        "type": "flood",
        "lat": 45.75,
        "lon": 21.23,
        "radius_m": 500,
        "label": "Test flood"
    }
]


def make_route(coordinates):

    return {
        "geometry": {
            "type": "LineString",
            "coordinates": coordinates
        },
        "distance": 3000,
        "duration": 300
    }


def test_intersecting_route():

    route = make_route([
        [21.21, 45.75],
        [21.25, 45.75]
    ])

    result = evaluate_route(
        route,
        HAZARDS
    )

    assert result["blocked"] is True
    assert result["risk"] == 1


def test_non_intersecting_route():

    route = make_route([
        [21.21, 45.78],
        [21.25, 45.78]
    ])

    result = evaluate_route(
        route,
        HAZARDS
    )

    assert result["blocked"] is False
    assert result["risk"] == 0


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
                    [21.225, 45.745]
                ]]
            }
        }
    ]

    route = make_route([
        [21.21, 45.75],
        [21.25, 45.75]
    ])

    result = evaluate_route(
        route,
        polygon_hazards
    )

    assert result["blocked"] is True


def test_no_hazards():

    route = make_route([
        [21.21, 45.75],
        [21.25, 45.75]
    ])

    result = evaluate_route(route, [])

    assert result["risk"] == 0
    assert result["blocked"] is False
import asyncio
import pytest
import httpx
from fastapi import HTTPException
from fastapi.testclient import TestClient

import main
from main import app, estimate_routes, rank_routes, _nominatim_cache, _nominatim_search

client = TestClient(app)


def test_health_endpoint():
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"
    assert response.json()["version"] == "3.0.0"


def test_metadata_labels_live_and_estimated_sources():
    data = client.get("/api/meta").json()
    assert data["routing"]["live"] is True
    assert data["transit"]["live"] is False
    assert data["emissions"]["measured"] is False


@pytest.mark.parametrize("preference", ["fastest", "cheapest", "greenest", "balanced"])
def test_estimate_routes_returns_one_recommendation(preference):
    routes = estimate_routes(12.5, 24, preference)
    assert len(routes) == 3
    assert sum(route["recommended"] for route in routes) == 1
    assert all(route["time"] > 0 and route["cost"] >= 0 for route in routes)
    assert all(0 <= route["ranking_score"] <= 100 for route in routes)


def test_greenest_preference_ranks_lowest_emissions_first():
    routes = estimate_routes(20, 30, "greenest")
    assert routes[0]["name"] == "Green Multimodal"


def test_fastest_preference_ranks_shortest_time_first():
    routes = estimate_routes(20, 30, "fastest")
    assert routes[0]["name"] == "Direct Road"


def test_cheapest_preference_ranks_lowest_cost_first():
    routes = estimate_routes(20, 30, "cheapest")
    assert routes[0]["name"] == "Green Multimodal"


def test_equal_metrics_are_stable_and_finite():
    routes = [
        {"id": "a", "time": 10, "cost": 10, "co2": 10, "reliability": 80},
        {"id": "b", "time": 10, "cost": 10, "co2": 10, "reliability": 80},
    ]
    ranked = rank_routes(routes, "balanced")
    assert all(route["ranking_score"] == 97 for route in ranked)
    assert ranked[0]["id"] == "a"
    assert sum(route["recommended"] for route in ranked) == 1


def test_empty_route_ranking_is_safe():
    assert rank_routes([], "balanced") == []


def test_route_request_rejects_partial_coordinates():
    response = client.post("/api/routes", json={
        "origin": "Colombo", "destination": "Galle", "origin_latitude": 6.9,
    })
    assert response.status_code == 422


def test_route_request_rejects_out_of_range_coordinates():
    response = client.post("/api/routes", json={
        "origin": "Colombo", "destination": "Galle",
        "origin_latitude": 120, "origin_longitude": 79,
        "destination_latitude": 6, "destination_longitude": 80,
    })
    assert response.status_code == 422


def test_geocode_rejects_short_query():
    response = client.get("/api/geocode?q=a")
    assert response.status_code == 422


@pytest.mark.parametrize(
    "body",
    [
        "not-json",
        '{"code":"Ok","routes":[{}]}',
        '{"code":"Ok","routes":[{"geometry":{"coordinates":[[0,0]]},"distance":10,"duration":10}]}',
        '{"code":"Ok","routes":[{"geometry":{"coordinates":[[0,0],[999,0]]},"distance":10,"duration":10}]}',
    ],
)
def test_road_data_rejects_malformed_osrm_responses(monkeypatch, body):
    monkeypatch.setattr(main, "OSRM_URL", "https://osrm.test")

    async def exercise_response():
        transport = httpx.MockTransport(lambda request: httpx.Response(200, text=body))
        async with httpx.AsyncClient(transport=transport) as client:
            with pytest.raises(HTTPException) as error:
                await main.road_data(6.9, 79.8, 7.0, 80.0, client)
        assert error.value.status_code == 502

    asyncio.run(exercise_response())


def test_nominatim_search_caches_identical_queries():
    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return [{"lat": "6.9271", "lon": "79.8612"}]

    class FakeClient:
        def __init__(self):
            self.calls = 0

        async def get(self, *args, **kwargs):
            self.calls += 1
            return FakeResponse()

    async def exercise_cache():
        _nominatim_cache.clear()
        client = FakeClient()
        first = await _nominatim_search("Kandy, Sri Lanka", 5, client)
        second = await _nominatim_search("  KANDY, Sri Lanka ", 5, client)
        assert first == second
        assert client.calls == 1

    asyncio.run(exercise_cache())


def test_saved_journey_delete_preflight_is_allowed_by_cors():
    response = client.options(
        "/api/journeys/00000000-0000-0000-0000-000000000000",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "DELETE",
            "Access-Control-Request-Headers": "authorization",
        },
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert "DELETE" in response.headers["access-control-allow-methods"]


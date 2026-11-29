"""Integration tests for Swarm API routes."""

import pytest
from fastapi.testclient import TestClient

from clean_app.presentation.api.app import create_app


@pytest.fixture
def client():
    return TestClient(create_app())


def test_swarm_plan_endpoint(client):
    response = client.post(
        "/api/swarm/plan",
        json={
            "destination": "Goa",
            "duration_days": 3,
            "budget_level": "moderate",
            "travel_style": "relax",
            "travelers_count": 2,
            "transport_preference": "flight",
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["destination"] == "Goa"
    assert data["duration_days"] == 3
    assert "budget" in data
    assert "logistics" in data
    assert "safety" in data
    assert "eco" in data
    assert len(data["waypoints"]) > 0
    assert len(data["days_timeline"]) == 3


def test_swarm_export_calendar_endpoint(client):
    response = client.post(
        "/api/swarm/export-calendar",
        json={
            "destination": "Manali",
            "duration_days": 3,
        },
    )
    assert response.status_code == 200
    assert "text/calendar" in response.headers.get("content-type", "")
    assert "BEGIN:VCALENDAR" in response.text
    assert "manali_itinerary.ics" in response.headers.get("content-disposition", "")


def test_swarm_export_passport_endpoint(client):
    response = client.post(
        "/api/swarm/export-passport",
        json={
            "destination": "Manali",
            "duration_days": 3,
        },
    )
    assert response.status_code == 200
    assert "text/html" in response.headers.get("content-type", "")
    assert "Manali Travel Passport" in response.text

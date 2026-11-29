"""Unit tests for Multi-Agent Swarm and Export Engine."""

import pytest
from unittest.mock import MagicMock

from clean_app.application.use_cases.multi_agent_swarm import (
    MultiAgentSwarmUseCase,
    SwarmPlanRequest,
)
from clean_app.application.use_cases.export_itinerary import ExportItineraryUseCase
from clean_app.domain.entities.agent_insight import SwarmItineraryPlan


@pytest.fixture
def mock_trip_repo():
    return MagicMock()


@pytest.fixture
def mock_vector_store():
    return MagicMock()


@pytest.mark.asyncio
async def test_multi_agent_swarm_execution_manali(mock_trip_repo, mock_vector_store):
    use_case = MultiAgentSwarmUseCase(mock_trip_repo, mock_vector_store)
    request = SwarmPlanRequest(
        destination="Manali",
        duration_days=3,
        budget_level="moderate",
        travel_style="adventure",
        travelers_count=2,
    )

    plan = await use_case.execute(request)

    assert plan.destination == "Manali"
    assert plan.duration_days == 3
    assert plan.travel_style == "adventure"
    assert len(plan.waypoints) >= 3
    assert len(plan.days_timeline) == 3

    # Check 1: Budget Agent
    assert plan.budget.estimated_total_inr > 0
    assert plan.budget.price_volatility_score > 0
    assert "Buy Now" in plan.budget.recommendation

    # Check 2: Logistics Agent
    assert plan.logistics.total_transit_km > 0
    assert plan.logistics.route_efficiency_score > 70.0
    assert len(plan.logistics.transit_modes) > 0

    # Check 3: Safety Agent
    assert plan.safety.altitude_meters == 2050
    assert "Moderate" in plan.safety.altitude_risk
    assert "112" in plan.safety.emergency_contacts.values()

    # Check 4: Eco Agent
    assert plan.eco.flight_co2_kg > 0
    assert plan.eco.train_co2_kg < plan.eco.flight_co2_kg
    assert plan.eco.eco_score in ("A+", "A", "B+", "B", "C")


@pytest.mark.asyncio
async def test_multi_agent_swarm_execution_ladakh_altitude(mock_trip_repo, mock_vector_store):
    use_case = MultiAgentSwarmUseCase(mock_trip_repo, mock_vector_store)
    request = SwarmPlanRequest(
        destination="Ladakh",
        duration_days=4,
        budget_level="luxury",
        travel_style="culture",
        travelers_count=1,
    )

    plan = await use_case.execute(request)

    assert plan.destination == "Ladakh"
    assert plan.safety.altitude_meters >= 3500
    assert "Acclimatization" in plan.safety.altitude_risk


def test_export_engine_calendar_and_passport():
    export_use_case = ExportItineraryUseCase()
    
    # Run a quick plan
    use_case = MultiAgentSwarmUseCase(MagicMock(), MagicMock())
    import asyncio
    plan = asyncio.run(use_case.execute(SwarmPlanRequest(destination="Goa", duration_days=3)))

    # 1. iCalendar RFC 5545 validation
    ics = export_use_case.generate_ics_calendar(plan, start_date="2026-12-01")
    assert "BEGIN:VCALENDAR" in ics
    assert "VERSION:2.0" in ics
    assert "BEGIN:VEVENT" in ics
    assert "SUMMARY:Day 1:" in ics
    assert "END:VCALENDAR" in ics

    # 2. Passport HTML validation
    html = export_use_case.generate_offline_passport_html(plan)
    assert "<!DOCTYPE html>" in html
    assert "Goa Travel Passport" in html
    assert "Emergency Contacts" in html
    assert plan.eco.eco_score in html

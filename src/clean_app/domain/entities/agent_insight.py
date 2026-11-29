"""Domain entities for Multi-Agent Swarm and Itinerary Analytics."""

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True, slots=True)
class MapWaypoint:
    """Geospatial waypoint for interactive map visualization."""

    name: str
    lat: float
    lng: float
    day: int
    activity_type: str  # sight, hotel, transit, food, nature
    description: str = ""


@dataclass(frozen=True, slots=True)
class BudgetInsight:
    """Agent insight for budget optimization, flight arbitrage, and price volatility."""

    tier: str
    estimated_total_inr: float
    flight_estimate_inr: float
    stay_per_night_inr: float
    daily_food_inr: float
    price_volatility_score: float  # 0.0 - 1.0 (higher means volatile)
    recommendation: str  # "Buy Now - Fares Expected to Rise", "Wait - Off-Peak Discounts Likely"
    savings_tips: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class LogisticsInsight:
    """Agent insight for geospatial TSP route optimization and travel ergonomics."""

    total_transit_km: float
    estimated_travel_hours: float
    route_efficiency_score: float  # 0.0 - 100.0%
    transit_modes: tuple[str, ...]
    day_clusters: tuple[str, ...]
    optimization_notes: str


@dataclass(frozen=True, slots=True)
class SafetyWeatherInsight:
    """Agent insight for altitude, monsoon, climate safety, and local emergency guidelines."""

    altitude_meters: int
    altitude_risk: str  # Low, Moderate, High (Acclimatization Required)
    seasonal_weather: str
    monsoon_risk: str  # Low, Medium, High
    health_guidelines: tuple[str, ...]
    emergency_contacts: dict[str, str]


@dataclass(frozen=True, slots=True)
class EcoCarbonInsight:
    """Agent insight for sustainable eco-tourism, emissions calculation, and green alternatives."""

    flight_co2_kg: float
    train_co2_kg: float
    road_co2_kg: float
    eco_score: str  # A+, A, B, C, D
    carbon_offset_cost_inr: float
    green_tips: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class SwarmItineraryPlan:
    """Consolidated Multi-Agent Swarm response with verified travel insights."""

    destination: str
    duration_days: int
    travel_style: str
    summary: str
    budget: BudgetInsight
    logistics: LogisticsInsight
    safety: SafetyWeatherInsight
    eco: EcoCarbonInsight
    waypoints: tuple[MapWaypoint, ...]
    days_timeline: tuple[dict[str, Any], ...]

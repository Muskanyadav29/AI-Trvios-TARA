"""Multi-Agent Swarm and Itinerary Analytics API Router."""

from typing import Any
from fastapi import APIRouter, HTTPException, Request, Response, status
from fastapi.responses import HTMLResponse, PlainTextResponse
from pydantic import BaseModel, Field

from clean_app.application.use_cases.multi_agent_swarm import SwarmPlanRequest

router = APIRouter(prefix="/swarm", tags=["swarm"])


class SwarmPlanSchema(BaseModel):
    destination: str = Field(..., description="Target destination city, region, or attraction.")
    duration_days: int = Field(3, ge=1, le=14, description="Trip duration in days (1-14).")
    budget_level: str = Field("moderate", description="Budget tier: budget, moderate, luxury.")
    travel_style: str = Field("balanced", description="Travel vibe: adventure, culture, relax, nature, luxury.")
    travelers_count: int = Field(2, ge=1, le=20, description="Total number of travelers.")
    transport_preference: str = Field("flight", description="Mode: flight, train, road.")


class WaypointSchema(BaseModel):
    name: str
    lat: float
    lng: float
    day: int
    activity_type: str
    description: str


class BudgetInsightSchema(BaseModel):
    tier: str
    estimated_total_inr: float
    flight_estimate_inr: float
    stay_per_night_inr: float
    daily_food_inr: float
    price_volatility_score: float
    recommendation: str
    savings_tips: list[str]


class LogisticsInsightSchema(BaseModel):
    total_transit_km: float
    estimated_travel_hours: float
    route_efficiency_score: float
    transit_modes: list[str]
    day_clusters: list[str]
    optimization_notes: str


class SafetyWeatherSchema(BaseModel):
    altitude_meters: int
    altitude_risk: str
    seasonal_weather: str
    monsoon_risk: str
    health_guidelines: list[str]
    emergency_contacts: dict[str, str]


class EcoCarbonSchema(BaseModel):
    flight_co2_kg: float
    train_co2_kg: float
    road_co2_kg: float
    eco_score: str
    carbon_offset_cost_inr: float
    green_tips: list[str]


class SwarmResponseSchema(BaseModel):
    destination: str
    duration_days: int
    travel_style: str
    summary: str
    budget: BudgetInsightSchema
    logistics: LogisticsInsightSchema
    safety: SafetyWeatherSchema
    eco: EcoCarbonSchema
    waypoints: list[WaypointSchema]
    days_timeline: list[dict[str, Any]]


@router.post("/plan", response_model=SwarmResponseSchema, status_code=status.HTTP_200_OK)
async def run_swarm_planner(request: Request, body: SwarmPlanSchema) -> SwarmResponseSchema:
    """Run collaborative Multi-Agent Swarm (Budget, Logistics, Safety, Eco) for a trip."""
    container = request.app.state.container
    try:
        req = SwarmPlanRequest(
            destination=body.destination,
            duration_days=body.duration_days,
            budget_level=body.budget_level,
            travel_style=body.travel_style,
            travelers_count=body.travelers_count,
            transport_preference=body.transport_preference,
        )
        plan = await container.multi_agent_swarm.execute(req)

        return SwarmResponseSchema(
            destination=plan.destination,
            duration_days=plan.duration_days,
            travel_style=plan.travel_style,
            summary=plan.summary,
            budget=BudgetInsightSchema(
                tier=plan.budget.tier,
                estimated_total_inr=plan.budget.estimated_total_inr,
                flight_estimate_inr=plan.budget.flight_estimate_inr,
                stay_per_night_inr=plan.budget.stay_per_night_inr,
                daily_food_inr=plan.budget.daily_food_inr,
                price_volatility_score=plan.budget.price_volatility_score,
                recommendation=plan.budget.recommendation,
                savings_tips=list(plan.budget.savings_tips),
            ),
            logistics=LogisticsInsightSchema(
                total_transit_km=plan.logistics.total_transit_km,
                estimated_travel_hours=plan.logistics.estimated_travel_hours,
                route_efficiency_score=plan.logistics.route_efficiency_score,
                transit_modes=list(plan.logistics.transit_modes),
                day_clusters=list(plan.logistics.day_clusters),
                optimization_notes=plan.logistics.optimization_notes,
            ),
            safety=SafetyWeatherSchema(
                altitude_meters=plan.safety.altitude_meters,
                altitude_risk=plan.safety.altitude_risk,
                seasonal_weather=plan.safety.seasonal_weather,
                monsoon_risk=plan.safety.monsoon_risk,
                health_guidelines=list(plan.safety.health_guidelines),
                emergency_contacts=plan.safety.emergency_contacts,
            ),
            eco=EcoCarbonSchema(
                flight_co2_kg=plan.eco.flight_co2_kg,
                train_co2_kg=plan.eco.train_co2_kg,
                road_co2_kg=plan.eco.road_co2_kg,
                eco_score=plan.eco.eco_score,
                carbon_offset_cost_inr=plan.eco.carbon_offset_cost_inr,
                green_tips=list(plan.eco.green_tips),
            ),
            waypoints=[
                WaypointSchema(
                    name=wp.name,
                    lat=wp.lat,
                    lng=wp.lng,
                    day=wp.day,
                    activity_type=wp.activity_type,
                    description=wp.description,
                )
                for wp in plan.waypoints
            ],
            days_timeline=list(plan.days_timeline),
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Multi-Agent Swarm execution failed: {e}",
        )


@router.post("/export-calendar")
async def export_calendar(request: Request, body: SwarmPlanSchema) -> Response:
    """Export the swarm plan as an RFC 5545 standard .ics calendar file."""
    container = request.app.state.container
    try:
        req = SwarmPlanRequest(
            destination=body.destination,
            duration_days=body.duration_days,
            budget_level=body.budget_level,
            travel_style=body.travel_style,
            travelers_count=body.travelers_count,
            transport_preference=body.transport_preference,
        )
        plan = await container.multi_agent_swarm.execute(req)
        ics_content = container.export_itinerary.generate_ics_calendar(plan)

        filename = f"{body.destination.lower()}_itinerary.ics"
        return Response(
            content=ics_content,
            media_type="text/calendar",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Calendar export failed: {e}",
        )


@router.post("/export-passport")
async def export_passport(request: Request, body: SwarmPlanSchema) -> HTMLResponse:
    """Generate a printable, offline travel passport document."""
    container = request.app.state.container
    try:
        req = SwarmPlanRequest(
            destination=body.destination,
            duration_days=body.duration_days,
            budget_level=body.budget_level,
            travel_style=body.travel_style,
            travelers_count=body.travelers_count,
            transport_preference=body.transport_preference,
        )
        plan = await container.multi_agent_swarm.execute(req)
        html_content = container.export_itinerary.generate_offline_passport_html(plan)

        return HTMLResponse(content=html_content, status_code=status.HTTP_200_OK)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Passport export failed: {e}",
        )

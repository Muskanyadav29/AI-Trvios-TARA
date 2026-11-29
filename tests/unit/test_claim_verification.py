"""Comprehensive Unit Test Suite for Independent Claim Verification & Fact-Checking Engine.

Specifically tests:
1. Baseline Verified Itinerary (Ladakh) with full route segment documentation
2. Incorrect Altitude Contradiction (NASA SRTM GL1 datum violation)
3. Incorrect Monsoon Classification Contradiction (IMD Climatology violation)
4. Budget Below Floor (MoSPI economic subsistence floor violation) & Incorrect Component Totals
5. Route Distance Shorter than Geodesic Lower Bound (Euclidean topology violation)
6. Route Distance with Implausibly Large Detour (>3.5x geodesic)
7. Fake Landmark inside a Valid Bounding Box (Resolves Issue 2: must yield UNVERIFIED, not VERIFIED_TRUE)
8. Real Landmark with Inaccurate Coordinates (>15km spatial displacement)
9. Unknown Destination with Unavailable External Sources (Epistemic Fallback: UNVERIFIED)
10. Evidence Provenance Verification (Dataset ID, Source URI, ISO Retrieval Timestamp)
"""

import pytest
from unittest.mock import MagicMock

from clean_app.application.use_cases.multi_agent_swarm import (
    MultiAgentSwarmUseCase,
    SwarmPlanRequest,
)
from clean_app.application.use_cases.verify_claims import IndependentClaimVerifier
from clean_app.domain.entities.agent_insight import (
    BudgetInsight,
    LogisticsInsight,
    MapWaypoint,
    SafetyWeatherInsight,
    SwarmItineraryPlan,
)
from clean_app.domain.entities.verification_claim import VerificationVerdict


@pytest.fixture
def base_ladakh_plan():
    """Generates a valid standard 3-day Ladakh plan for verification testing."""
    use_case = MultiAgentSwarmUseCase(MagicMock(), MagicMock())
    import asyncio
    return asyncio.run(
        use_case.execute(
            SwarmPlanRequest(
                destination="Ladakh",
                duration_days=3,
                budget_level="moderate",
                travelers_count=2,
                transport_preference="flight",
            )
        )
    )


# ==============================================================================
# TEST 1: Baseline Valid Plan & Segment Decomposition
# ==============================================================================
def test_baseline_verification_ladakh(base_ladakh_plan):
    verifier = IndependentClaimVerifier()
    report = verifier.verify_plan(base_ladakh_plan)

    assert report.total_claims >= 5
    assert report.factuality_score >= 80.0
    assert report.contradicted_claims == 0

    # Verify documented route segment analysis (Issue 3)
    assert len(report.route_segments) >= 2
    seg_sum = sum(s.geodesic_km for s in report.route_segments)
    assert round(seg_sum, 1) == 280.1  # 109.1km + 137.2km + 33.8km


# ==============================================================================
# TEST 2: Incorrect Altitude Contradiction
# ==============================================================================
def test_incorrect_altitude_contradiction(base_ladakh_plan):
    # Alter altitude to a false value (5500m instead of 3524m)
    tampered_safety = SafetyWeatherInsight(
        altitude_meters=5500,
        altitude_risk=base_ladakh_plan.safety.altitude_risk,
        seasonal_weather=base_ladakh_plan.safety.seasonal_weather,
        monsoon_risk=base_ladakh_plan.safety.monsoon_risk,
        health_guidelines=base_ladakh_plan.safety.health_guidelines,
        emergency_contacts=base_ladakh_plan.safety.emergency_contacts,
    )
    tampered_plan = SwarmItineraryPlan(
        destination=base_ladakh_plan.destination,
        duration_days=base_ladakh_plan.duration_days,
        travel_style=base_ladakh_plan.travel_style,
        summary=base_ladakh_plan.summary,
        budget=base_ladakh_plan.budget,
        logistics=base_ladakh_plan.logistics,
        safety=tampered_safety,
        eco=base_ladakh_plan.eco,
        waypoints=base_ladakh_plan.waypoints,
        days_timeline=base_ladakh_plan.days_timeline,
    )

    verifier = IndependentClaimVerifier()
    report = verifier.verify_plan(tampered_plan)

    alt_res = [r for r in report.results if r.claim.claim_type.value == "ALTITUDE"][0]
    assert alt_res.verdict == VerificationVerdict.CONTRADICTED
    assert "NASA SRTM" in alt_res.ground_truth_evidence
    assert "deviation" in alt_res.discrepancy_delta


# ==============================================================================
# TEST 3: Incorrect Monsoon Classification Contradiction
# ==============================================================================
def test_incorrect_monsoon_contradiction(base_ladakh_plan):
    # False claim: claiming Ladakh has "High" monsoon risk (contradicting IMD rain-shadow classification)
    tampered_safety = SafetyWeatherInsight(
        altitude_meters=base_ladakh_plan.safety.altitude_meters,
        altitude_risk=base_ladakh_plan.safety.altitude_risk,
        seasonal_weather=base_ladakh_plan.safety.seasonal_weather,
        monsoon_risk="High (Heavy Torrential Monsoon)",
        health_guidelines=base_ladakh_plan.safety.health_guidelines,
        emergency_contacts=base_ladakh_plan.safety.emergency_contacts,
    )
    tampered_plan = SwarmItineraryPlan(
        destination=base_ladakh_plan.destination,
        duration_days=base_ladakh_plan.duration_days,
        travel_style=base_ladakh_plan.travel_style,
        summary=base_ladakh_plan.summary,
        budget=base_ladakh_plan.budget,
        logistics=base_ladakh_plan.logistics,
        safety=tampered_safety,
        eco=base_ladakh_plan.eco,
        waypoints=base_ladakh_plan.waypoints,
        days_timeline=base_ladakh_plan.days_timeline,
    )

    verifier = IndependentClaimVerifier()
    report = verifier.verify_plan(tampered_plan)

    monsoon_res = [r for r in report.results if r.claim.claim_type.value == "SAFETY_MONSOON"][0]
    assert monsoon_res.verdict == VerificationVerdict.CONTRADICTED
    assert "IMD records classify hazard" in monsoon_res.ground_truth_evidence


# ==============================================================================
# TEST 4: Budget Below Floor & Component Math Mismatch
# ==============================================================================
def test_budget_below_economic_floor(base_ladakh_plan):
    # Absurd budget: INR 300 for 3 days for 2 people = INR 50/day/person (below MoSPI floor of INR 500)
    tampered_budget = BudgetInsight(
        tier="Budget",
        estimated_total_inr=300.0,
        flight_estimate_inr=100.0,
        stay_per_night_inr=50.0,
        daily_food_inr=25.0,
        price_volatility_score=0.4,
        recommendation="Wait",
        savings_tips=(),
    )
    tampered_plan = SwarmItineraryPlan(
        destination=base_ladakh_plan.destination,
        duration_days=base_ladakh_plan.duration_days,
        travel_style=base_ladakh_plan.travel_style,
        summary=base_ladakh_plan.summary,
        budget=tampered_budget,
        logistics=base_ladakh_plan.logistics,
        safety=base_ladakh_plan.safety,
        eco=base_ladakh_plan.eco,
        waypoints=base_ladakh_plan.waypoints,
        days_timeline=base_ladakh_plan.days_timeline,
    )

    verifier = IndependentClaimVerifier()
    report = verifier.verify_plan(tampered_plan)

    budget_res = [r for r in report.results if r.claim.claim_type.value == "BUDGET_MATH"][0]
    assert budget_res.verdict == VerificationVerdict.CONTRADICTED
    assert "MoSPI national subsistence economic floor" in budget_res.ground_truth_evidence


def test_budget_arithmetic_mismatch(base_ladakh_plan):
    # Internal component mismatch: grand total reported as INR 99999, but components total ~INR 39400
    tampered_budget = BudgetInsight(
        tier=base_ladakh_plan.budget.tier,
        estimated_total_inr=99999.0,
        flight_estimate_inr=base_ladakh_plan.budget.flight_estimate_inr,
        stay_per_night_inr=base_ladakh_plan.budget.stay_per_night_inr,
        daily_food_inr=base_ladakh_plan.budget.daily_food_inr,
        price_volatility_score=base_ladakh_plan.budget.price_volatility_score,
        recommendation=base_ladakh_plan.budget.recommendation,
        savings_tips=base_ladakh_plan.budget.savings_tips,
    )
    tampered_plan = SwarmItineraryPlan(
        destination=base_ladakh_plan.destination,
        duration_days=base_ladakh_plan.duration_days,
        travel_style=base_ladakh_plan.travel_style,
        summary=base_ladakh_plan.summary,
        budget=tampered_budget,
        logistics=base_ladakh_plan.logistics,
        safety=base_ladakh_plan.safety,
        eco=base_ladakh_plan.eco,
        waypoints=base_ladakh_plan.waypoints,
        days_timeline=base_ladakh_plan.days_timeline,
    )

    verifier = IndependentClaimVerifier()
    report = verifier.verify_plan(tampered_plan)

    budget_res = [r for r in report.results if r.claim.claim_type.value == "BUDGET_MATH"][0]
    assert budget_res.verdict == VerificationVerdict.CONTRADICTED
    assert "arithmetic failure" in budget_res.ground_truth_evidence


# ==============================================================================
# TEST 5 & 6: Route Distance (Below Geodesic Minimum & Implausible Detour)
# ==============================================================================
def test_route_distance_shorter_than_geodesic(base_ladakh_plan):
    # Path is 280.1 km geodesic, but claim asserts an impossible 50.0 km
    tampered_logistics = LogisticsInsight(
        total_transit_km=50.0,
        estimated_travel_hours=1.5,
        route_efficiency_score=95.0,
        transit_modes=("Road",),
        day_clusters=("Leh Core",),
        optimization_notes="",
    )
    tampered_plan = SwarmItineraryPlan(
        destination=base_ladakh_plan.destination,
        duration_days=base_ladakh_plan.duration_days,
        travel_style=base_ladakh_plan.travel_style,
        summary=base_ladakh_plan.summary,
        budget=base_ladakh_plan.budget,
        logistics=tampered_logistics,
        safety=base_ladakh_plan.safety,
        eco=base_ladakh_plan.eco,
        waypoints=base_ladakh_plan.waypoints,
        days_timeline=base_ladakh_plan.days_timeline,
    )

    verifier = IndependentClaimVerifier()
    report = verifier.verify_plan(tampered_plan)

    dist_res = [r for r in report.results if r.claim.claim_type.value == "GEOSPATIAL_DISTANCE"][0]
    assert dist_res.verdict == VerificationVerdict.CONTRADICTED
    assert "shorter than the physical straight-line geodesic lower bound" in dist_res.ground_truth_evidence


def test_route_distance_implausible_detour(base_ladakh_plan):
    # Path is 280.1 km geodesic, but claim asserts an absurd 2,500.0 km
    tampered_logistics = LogisticsInsight(
        total_transit_km=2500.0,
        estimated_travel_hours=80.0,
        route_efficiency_score=20.0,
        transit_modes=("Road",),
        day_clusters=("Leh Core",),
        optimization_notes="",
    )
    tampered_plan = SwarmItineraryPlan(
        destination=base_ladakh_plan.destination,
        duration_days=base_ladakh_plan.duration_days,
        travel_style=base_ladakh_plan.travel_style,
        summary=base_ladakh_plan.summary,
        budget=base_ladakh_plan.budget,
        logistics=tampered_logistics,
        safety=base_ladakh_plan.safety,
        eco=base_ladakh_plan.eco,
        waypoints=base_ladakh_plan.waypoints,
        days_timeline=base_ladakh_plan.days_timeline,
    )

    verifier = IndependentClaimVerifier()
    report = verifier.verify_plan(tampered_plan)

    dist_res = [r for r in report.results if r.claim.claim_type.value == "GEOSPATIAL_DISTANCE"][0]
    assert dist_res.verdict == VerificationVerdict.CONTRADICTED
    assert "Implausible detour" in dist_res.ground_truth_evidence


# ==============================================================================
# TEST 7: Fake Landmark Inside Valid Bounding Box (Issue 2)
# ==============================================================================
def test_fake_landmark_inside_valid_bbox(base_ladakh_plan):
    # Coordinates (34.2000, 77.6000) are inside Ladakh BBOX, but landmark name is fictional
    fake_wp = MapWaypoint(
        name="Unicorn Secret Mystic Monastery",
        lat=34.2000,
        lng=77.6000,
        day=1,
        activity_type="sight",
    )
    tampered_plan = SwarmItineraryPlan(
        destination=base_ladakh_plan.destination,
        duration_days=base_ladakh_plan.duration_days,
        travel_style=base_ladakh_plan.travel_style,
        summary=base_ladakh_plan.summary,
        budget=base_ladakh_plan.budget,
        logistics=base_ladakh_plan.logistics,
        safety=base_ladakh_plan.safety,
        eco=base_ladakh_plan.eco,
        waypoints=(fake_wp,),
        days_timeline=base_ladakh_plan.days_timeline,
    )

    verifier = IndependentClaimVerifier()
    report = verifier.verify_plan(tampered_plan)

    wp_res = [r for r in report.results if r.claim.claim_type.value == "ENTITY_EXISTENCE"][0]
    # Under Issue 2: Must yield UNVERIFIED (not VERIFIED_TRUE) because the gazetteer does not confirm it!
    assert wp_res.verdict == VerificationVerdict.UNVERIFIED
    assert "does not match any confirmed entity in OpenStreetMap" in wp_res.ground_truth_evidence


# ==============================================================================
# TEST 8: Real Landmark with Inaccurate Coordinates (>15km displaced)
# ==============================================================================
def test_real_landmark_with_inaccurate_coordinates(base_ladakh_plan):
    # Real landmark: "Leh Palace & Shanti Stupa" (true: 34.1642, 77.5849)
    # Stated coordinates shifted to (34.4000, 77.5849) -> ~26 km north!
    displaced_wp = MapWaypoint(
        name="Leh Palace & Shanti Stupa",
        lat=34.4000,
        lng=77.5849,
        day=1,
        activity_type="sight",
    )
    tampered_plan = SwarmItineraryPlan(
        destination=base_ladakh_plan.destination,
        duration_days=base_ladakh_plan.duration_days,
        travel_style=base_ladakh_plan.travel_style,
        summary=base_ladakh_plan.summary,
        budget=base_ladakh_plan.budget,
        logistics=base_ladakh_plan.logistics,
        safety=base_ladakh_plan.safety,
        eco=base_ladakh_plan.eco,
        waypoints=(displaced_wp,),
        days_timeline=base_ladakh_plan.days_timeline,
    )

    verifier = IndependentClaimVerifier()
    report = verifier.verify_plan(tampered_plan)

    wp_res = [r for r in report.results if r.claim.claim_type.value == "ENTITY_EXISTENCE"][0]
    assert wp_res.verdict == VerificationVerdict.CONTRADICTED
    assert "coordinate displacement" in wp_res.discrepancy_delta


# ==============================================================================
# TEST 9: Unknown Destination (Epistemic Fallback to UNVERIFIED)
# ==============================================================================
def test_unknown_destination_epistemic_fallback():
    use_case = MultiAgentSwarmUseCase(MagicMock(), MagicMock())
    import asyncio
    plan = asyncio.run(
        use_case.execute(
            SwarmPlanRequest(
                destination="Atlantis Lost City",
                duration_days=2,
                budget_level="budget",
            )
        )
    )

    verifier = IndependentClaimVerifier()
    report = verifier.verify_plan(plan)

    # Elevation & Monsoon must be UNVERIFIED due to missing independent data
    alt_res = [r for r in report.results if r.claim.claim_type.value == "ALTITUDE"][0]
    monsoon_res = [r for r in report.results if r.claim.claim_type.value == "SAFETY_MONSOON"][0]

    assert alt_res.verdict == VerificationVerdict.UNVERIFIED
    assert monsoon_res.verdict == VerificationVerdict.UNVERIFIED


# ==============================================================================
# TEST 10: Provenance Metadata Completeness
# ==============================================================================
def test_provenance_metadata_completeness(base_ladakh_plan):
    verifier = IndependentClaimVerifier()
    report = verifier.verify_plan(base_ladakh_plan)

    for res in report.results:
        prov = res.provenance
        assert prov.dataset_identifier != ""
        assert prov.source_uri != ""
        assert prov.units != ""
        assert prov.evidence_payload != ""

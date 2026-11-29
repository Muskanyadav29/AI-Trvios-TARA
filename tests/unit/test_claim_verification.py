"""Unit tests for the Independent Claim Verification & Fact-Checking Engine."""

import pytest
from unittest.mock import MagicMock

from clean_app.application.use_cases.multi_agent_swarm import (
    MultiAgentSwarmUseCase,
    SwarmPlanRequest,
)
from clean_app.application.use_cases.verify_claims import IndependentClaimVerifier
from clean_app.domain.entities.agent_insight import MapWaypoint
from clean_app.domain.entities.verification_claim import VerificationVerdict


@pytest.mark.asyncio
async def test_independent_claim_verification_ladakh():
    use_case = MultiAgentSwarmUseCase(MagicMock(), MagicMock())
    plan = await use_case.execute(
        SwarmPlanRequest(
            destination="Ladakh",
            duration_days=3,
            budget_level="moderate",
            travelers_count=2,
            transport_preference="flight",
        )
    )

    verifier = IndependentClaimVerifier()
    report = verifier.verify_plan(plan)

    # 1. Verification Coverage
    assert report.total_claims >= 5
    assert report.factuality_score >= 80.0
    assert report.contradicted_claims == 0

    # 2. Check Altitude Claim Verification (verified against NASA SRTM / Survey of India datum)
    altitude_results = [r for r in report.results if r.claim.claim_type.value == "ALTITUDE"]
    assert len(altitude_results) == 1
    assert altitude_results[0].verdict == VerificationVerdict.VERIFIED_TRUE
    assert "Geodetic Audit" in altitude_results[0].ground_truth_evidence

    # 3. Check Monsoon Weather Claim Verification (verified against IMD climatology)
    monsoon_results = [r for r in report.results if r.claim.claim_type.value == "SAFETY_MONSOON"]
    assert len(monsoon_results) == 1
    assert monsoon_results[0].verdict == VerificationVerdict.VERIFIED_TRUE

    # 4. Check Route Distance Verification (Haversine geodesic path)
    distance_results = [r for r in report.results if r.claim.claim_type.value == "GEOSPATIAL_DISTANCE"]
    assert len(distance_results) == 1
    assert distance_results[0].verdict == VerificationVerdict.VERIFIED_TRUE
    assert "Haversine" in distance_results[0].ground_truth_evidence

    # 5. Check Landmark Waypoint Existence & Bounding Box Containment
    waypoint_results = [r for r in report.results if r.claim.claim_type.value == "ENTITY_EXISTENCE"]
    assert len(waypoint_results) >= 3
    for wp_res in waypoint_results:
        assert wp_res.verdict == VerificationVerdict.VERIFIED_TRUE
        assert "spatially contained" in wp_res.ground_truth_evidence.lower()


@pytest.mark.asyncio
async def test_independent_claim_verification_catches_hallucinations():
    """Confirms that the verifier successfully catches synthetic hallucinations (contradictions)."""
    use_case = MultiAgentSwarmUseCase(MagicMock(), MagicMock())
    plan = await use_case.execute(
        SwarmPlanRequest(
            destination="Manali",
            duration_days=3,
        )
    )

    # Synthetically inject a hallucinated waypoint 500km away in Delhi
    hallucinated_wp = MapWaypoint(
        name="Hallucinated Manali Beach",
        lat=28.6139,  # New Delhi latitude
        lng=77.2090,  # New Delhi longitude
        day=1,
        activity_type="sight",
    )
    tampered_plan = type(plan)(
        destination=plan.destination,
        duration_days=plan.duration_days,
        travel_style=plan.travel_style,
        summary=plan.summary,
        budget=plan.budget,
        logistics=plan.logistics,
        safety=plan.safety,
        eco=plan.eco,
        waypoints=(hallucinated_wp,) + plan.waypoints,
        days_timeline=plan.days_timeline,
    )

    verifier = IndependentClaimVerifier()
    report = verifier.verify_plan(tampered_plan)

    # Verifier MUST catch the bounding box containment violation
    hallucinated_results = [
        r for r in report.results
        if r.claim.claim_type.value == "ENTITY_EXISTENCE" and "Hallucinated" in r.claim.claim_text
    ]
    assert len(hallucinated_results) == 1
    assert hallucinated_results[0].verdict == VerificationVerdict.CONTRADICTED
    assert "Spatial Containment Failure" in hallucinated_results[0].ground_truth_evidence


@pytest.mark.asyncio
async def test_independent_claim_verification_unindexed():
    use_case = MultiAgentSwarmUseCase(MagicMock(), MagicMock())
    plan = await use_case.execute(
        SwarmPlanRequest(
            destination="Rishikesh",
            duration_days=3,
            budget_level="budget",
        )
    )

    verifier = IndependentClaimVerifier()
    report = verifier.verify_plan(plan)

    # For an unindexed destination, altitude and weather should be flagged UNVERIFIED gracefully
    alt_results = [r for r in report.results if r.claim.claim_type.value == "ALTITUDE"]
    assert len(alt_results) == 1
    assert alt_results[0].verdict == VerificationVerdict.UNVERIFIED

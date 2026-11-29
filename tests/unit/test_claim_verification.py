"""Unit tests for the Independent Claim Verification & Fact-Checking Engine."""

import pytest
from unittest.mock import MagicMock

from clean_app.application.use_cases.multi_agent_swarm import (
    MultiAgentSwarmUseCase,
    SwarmPlanRequest,
)
from clean_app.application.use_cases.verify_claims import IndependentClaimVerifier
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

    # 2. Check Altitude Claim Verification
    altitude_results = [r for r in report.results if r.claim.claim_type.value == "ALTITUDE"]
    assert len(altitude_results) == 1
    assert altitude_results[0].verdict == VerificationVerdict.VERIFIED_TRUE
    assert "3500m" in altitude_results[0].ground_truth_evidence

    # 3. Check Budget Math Claim Verification
    budget_results = [r for r in report.results if r.claim.claim_type.value == "BUDGET_MATH"]
    assert len(budget_results) == 1
    assert budget_results[0].verdict == VerificationVerdict.VERIFIED_TRUE

    # 4. Check Landmark Waypoint Existence
    waypoint_results = [r for r in report.results if r.claim.claim_type.value == "ENTITY_EXISTENCE"]
    assert len(waypoint_results) >= 3
    for wp_res in waypoint_results:
        assert wp_res.verdict == VerificationVerdict.VERIFIED_TRUE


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

    # For an unindexed destination, altitude should be flagged UNVERIFIED gracefully
    alt_results = [r for r in report.results if r.claim.claim_type.value == "ALTITUDE"]
    assert len(alt_results) == 1
    assert alt_results[0].verdict == VerificationVerdict.UNVERIFIED

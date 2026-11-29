"""Comprehensive Unit Test Suite for Independent Claim Verification & Fact-Checking Engine.

Specifically tests:
1. Baseline Verified Itinerary (Ladakh) with full route segment documentation & OSRM metrics
2. NASA Elevation Record Retention (Station datum, tolerance, raw payload)
3. IMD Station-Specific Climate Verification (Station ID WMO 42027, observation period, rainfall mm)
4. OSM Element ID & Tag Retention (OpenStreetMap way/node IDs)
5. Strict 2.5 km Rule Enforcement (Exact match within 2.5 km -> VERIFIED_TRUE)
6. Explicit 2.5–15 km Uncertainty Range Handling (UNVERIFIED with SPATIAL_UNCERTAINTY_2.5_TO_15KM flag)
7. Displaced Landmark (>15 km -> CONTRADICTED)
8. Fake Landmark in Valid BBOX (UNVERIFIED due to missing OSM gazetteer entry)
9. MoSPI NSSO Subsistence Floor Enforcement (< INR 500/day -> CONTRADICTED) & Arithmetic Check
10. Route Distance Topology (Geodesic lower-bound and >3.5x detour contradiction)
11. Epistemic Fallback on Unknown Destination
12. Comprehensive Provenance Validation (ISO timestamps, dataset IDs, units, freshness)
"""

import pytest
from unittest.mock import MagicMock

from clean_app.application.use_cases.multi_agent_swarm import (
    MultiAgentSwarmUseCase,
    SwarmPlanRequest,
)
from clean_app.application.use_cases.verify_claims import (
    CONFIGURABLE_SUBSISTENCE_FLOOR_INR,
    IndependentClaimVerifier,
)
from clean_app.domain.entities.agent_insight import (
    BudgetInsight,
    LogisticsInsight,
    MapWaypoint,
    SafetyWeatherInsight,
    SwarmItineraryPlan,
)
from clean_app.domain.entities.verification_claim import (
    EvidenceProvenance,
    VerificationVerdict,
)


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
# TEST 1: Baseline Valid Plan, OSRM Segments, & Retained Metadata
# ==============================================================================
def test_baseline_verification_ladakh(base_ladakh_plan):
    verifier = IndependentClaimVerifier()
    report = verifier.verify_plan(base_ladakh_plan)

    assert report.total_claims >= 5
    assert report.factuality_score >= 80.0
    assert report.contradicted_claims == 0

    # 1. Documented route segment breakdown (Issue 3 resolution)
    assert len(report.route_segments) >= 2
    seg_sum = sum(s.geodesic_km for s in report.route_segments)
    assert round(seg_sum, 1) == 280.1  # 109.1km + 137.2km + 33.8km

    # 2. OSRM routing fields retained on each segment
    for seg in report.route_segments:
        assert seg.osrm_distance_meters > 0
        assert seg.osrm_duration_seconds > 0
        assert "LineString" in seg.route_geometry
        assert seg.routing_engine_status in ("OSRM_LIVE_QUERY", "OSRM_OFFLINE_TOPOLOGY")


# ==============================================================================
# TEST 2: NASA Elevation Record Retention
# ==============================================================================
def test_nasa_elevation_record_retention(base_ladakh_plan):
    verifier = IndependentClaimVerifier()
    report = verifier.verify_plan(base_ladakh_plan)

    alt_res = [r for r in report.results if r.claim.claim_type.value == "ALTITUDE"][0]
    assert alt_res.verdict == VerificationVerdict.VERIFIED_TRUE
    prov = alt_res.provenance

    assert "SRTM" in prov.dataset_identifier
    assert prov.units == "meters"
    assert prov.raw_record != {}  # Raw elevation payload retained
    assert "NASA" in prov.evidence_payload


# ==============================================================================
# TEST 3: IMD Station-Specific Climate Verification
# ==============================================================================
def test_imd_station_specific_climate(base_ladakh_plan):
    verifier = IndependentClaimVerifier()
    report = verifier.verify_plan(base_ladakh_plan)

    monsoon_res = [r for r in report.results if r.claim.claim_type.value == "SAFETY_MONSOON"][0]
    assert monsoon_res.verdict == VerificationVerdict.VERIFIED_TRUE
    prov = monsoon_res.provenance

    # Verified station ID and observation period
    assert prov.station_id == "WMO_42027"
    assert "1981-2010" in prov.observation_period
    assert prov.units == "mm/year"
    assert prov.raw_record.get("annual_rainfall_mm") == 102.3


# ==============================================================================
# TEST 4: OSM Element ID Retention & Strict 2.5km Rule
# ==============================================================================
def test_osm_element_id_and_2_5km_rule(base_ladakh_plan):
    verifier = IndependentClaimVerifier()
    report = verifier.verify_plan(base_ladakh_plan)

    wp_results = [r for r in report.results if r.claim.claim_type.value == "ENTITY_EXISTENCE"]
    assert len(wp_results) >= 3

    for res in wp_results:
        assert res.verdict == VerificationVerdict.VERIFIED_TRUE
        assert res.provenance.osm_element_id is not None
        assert any(prefix in res.provenance.osm_element_id for prefix in ("way/", "node/", "relation/"))
        assert "<= 2.5km" in res.ground_truth_evidence


# ==============================================================================
# TEST 5: Explicit 2.5–15 km Uncertainty Range Handling (PhD Recommendation)
# ==============================================================================
def test_landmark_uncertainty_range_2_5_to_15km(base_ladakh_plan):
    # Stated coordinates shifted by ~6 km east (between 2.5 km and 15 km threshold)
    # True Leh Palace: (34.1642, 77.5849) -> Shifted: (34.1642, 77.6500) = ~6.0 km
    shifted_wp = MapWaypoint(
        name="Leh Palace & Shanti Stupa",
        lat=34.1642,
        lng=77.6500,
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
        waypoints=(shifted_wp,),
        days_timeline=base_ladakh_plan.days_timeline,
    )

    verifier = IndependentClaimVerifier()
    report = verifier.verify_plan(tampered_plan)

    wp_res = [r for r in report.results if r.claim.claim_type.value == "ENTITY_EXISTENCE"][0]
    # Under the strict rule: Must yield UNVERIFIED with uncertainty flag!
    assert wp_res.verdict == VerificationVerdict.UNVERIFIED
    assert wp_res.uncertainty_flag == "SPATIAL_UNCERTAINTY_2.5_TO_15KM"
    assert "2.5km–15km spatial uncertainty buffer" in wp_res.ground_truth_evidence


# ==============================================================================
# TEST 6: Displaced Landmark (>15 km -> CONTRADICTED)
# ==============================================================================
def test_real_landmark_with_gross_inaccuracy(base_ladakh_plan):
    # Shifted by ~26 km north (> 15 km)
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
# TEST 7: Fake Landmark in Valid BBOX (UNVERIFIED)
# ==============================================================================
def test_fake_landmark_inside_valid_bbox(base_ladakh_plan):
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
    assert wp_res.verdict == VerificationVerdict.UNVERIFIED
    assert "does not match any confirmed entity in OpenStreetMap" in wp_res.ground_truth_evidence


# ==============================================================================
# TEST 8: MoSPI NSSO Subsistence Floor Violation (< INR 500/day)
# ==============================================================================
def test_budget_below_mospi_floor(base_ladakh_plan):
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
    assert "MoSPI NSSO Report 580" in budget_res.ground_truth_evidence
    assert str(CONFIGURABLE_SUBSISTENCE_FLOOR_INR) in budget_res.ground_truth_evidence


# ==============================================================================
# TEST 9: Route Distance Geodesic Bounds & Detour Violations
# ==============================================================================
def test_route_distance_bounds_checks(base_ladakh_plan):
    verifier = IndependentClaimVerifier()

    # 1. Shorter than geodesic lower bound
    too_short_plan = SwarmItineraryPlan(
        destination=base_ladakh_plan.destination,
        duration_days=base_ladakh_plan.duration_days,
        travel_style=base_ladakh_plan.travel_style,
        summary=base_ladakh_plan.summary,
        budget=base_ladakh_plan.budget,
        logistics=LogisticsInsight(50.0, 1.5, 95.0, ("Road",), ("Core",), ""),
        safety=base_ladakh_plan.safety,
        eco=base_ladakh_plan.eco,
        waypoints=base_ladakh_plan.waypoints,
        days_timeline=base_ladakh_plan.days_timeline,
    )
    rep1 = verifier.verify_plan(too_short_plan)
    res1 = [r for r in rep1.results if r.claim.claim_type.value == "GEOSPATIAL_DISTANCE"][0]
    assert res1.verdict == VerificationVerdict.CONTRADICTED
    assert "shorter than the physical straight-line geodesic" in res1.ground_truth_evidence

    # 2. Implausible Detour (>3.5x geodesic)
    too_long_plan = SwarmItineraryPlan(
        destination=base_ladakh_plan.destination,
        duration_days=base_ladakh_plan.duration_days,
        travel_style=base_ladakh_plan.travel_style,
        summary=base_ladakh_plan.summary,
        budget=base_ladakh_plan.budget,
        logistics=LogisticsInsight(2500.0, 80.0, 20.0, ("Road",), ("Core",), ""),
        safety=base_ladakh_plan.safety,
        eco=base_ladakh_plan.eco,
        waypoints=base_ladakh_plan.waypoints,
        days_timeline=base_ladakh_plan.days_timeline,
    )
    rep2 = verifier.verify_plan(too_long_plan)
    res2 = [r for r in rep2.results if r.claim.claim_type.value == "GEOSPATIAL_DISTANCE"][0]
    assert res2.verdict == VerificationVerdict.CONTRADICTED
    assert "Implausible detour" in res2.ground_truth_evidence


# ==============================================================================
# TEST 10: Unknown Destination Epistemic Fallback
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

    alt_res = [r for r in report.results if r.claim.claim_type.value == "ALTITUDE"][0]
    monsoon_res = [r for r in report.results if r.claim.claim_type.value == "SAFETY_MONSOON"][0]

    assert alt_res.verdict == VerificationVerdict.UNVERIFIED
    assert monsoon_res.verdict == VerificationVerdict.UNVERIFIED


# ==============================================================================
# TEST 11: Comprehensive Provenance Validation Method
# ==============================================================================
def test_provenance_validation_method(base_ladakh_plan):
    verifier = IndependentClaimVerifier()
    report = verifier.verify_plan(base_ladakh_plan)

    for res in report.results:
        prov = res.provenance
        # Rigorous provenance validation
        assert verifier.validate_provenance(prov) is True
        assert prov.retrieval_timestamp.endswith("Z") or "+00:00" in prov.retrieval_timestamp
        assert prov.dataset_identifier != ""
        assert prov.source_uri != ""
        assert prov.units != ""
        assert prov.freshness_status in ("FRESH", "ARCHIVED_BENCHMARK")

    # Tampered broken provenance test
    broken_prov = EvidenceProvenance(
        dataset_identifier="",
        source_uri="",
        retrieval_timestamp="not-a-timestamp",
        coordinates_searched="",
        units="",
        evidence_payload="",
    )
    assert verifier.validate_provenance(broken_prov) is False

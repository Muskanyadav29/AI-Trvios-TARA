"""Robustness Evaluation & Benchmark Script for TARA Multi-Agent Travel Swarm.

Evaluates 5 research dimensions:
1. Evidence & Grounding Verification
2. Uncertainty Estimation & Epistemic Fallback
3. Agent Conflict Resolution (Safety vs. Logistics)
4. Explainable Recommendations & Decision Justifications
5. Multi-Scenario Controlled Experiments across budgets, weather, altitudes
"""

import asyncio
import time
from dataclasses import asdict
from typing import Any
from unittest.mock import MagicMock

from clean_app.application.use_cases.multi_agent_swarm import (
    DESTINATION_GEO_REGISTRY,
    MultiAgentSwarmUseCase,
    SwarmPlanRequest,
)


class BenchmarkEvaluator:
    """Automated benchmark harness for controlled travel decision experiments."""

    def __init__(self) -> None:
        self.use_case = MultiAgentSwarmUseCase(
            trip_repo=MagicMock(),
            vector_store=MagicMock(),
        )

    async def run_scenario(self, scenario: dict[str, Any]) -> dict[str, Any]:
        """Runs a single controlled scenario and measures performance and compliance."""
        start_t = time.perf_counter()
        req = SwarmPlanRequest(
            destination=scenario["destination"],
            duration_days=scenario.get("duration_days", 3),
            budget_level=scenario.get("budget_level", "moderate"),
            travel_style=scenario.get("travel_style", "balanced"),
            travelers_count=scenario.get("travelers_count", 2),
            transport_preference=scenario.get("transport_preference", "flight"),
        )
        plan = await self.use_case.execute(req)
        elapsed_s = time.perf_counter() - start_t

        # 1. Evidence Verification Metric
        is_curated_hub = scenario["destination"] in DESTINATION_GEO_REGISTRY
        evidence_status = "VERIFIED_GEODATA" if is_curated_hub else "CENTROID_INFERRED"

        # 2. Uncertainty Metric
        volatility = plan.budget.price_volatility_score
        uncertainty_flag = "HIGH_UNCERTAINTY" if volatility >= 0.6 else "STABLE"

        # 3. Conflict Resolution Compliance (Altitude vs. Activity)
        safety_compliance = True
        if plan.safety.altitude_meters >= 3000:
            # Check if high altitude is flagged
            if "High" not in plan.safety.altitude_risk:
                safety_compliance = False

        # 4. Mathematical Consistency (Line items == Total)
        expected_total = (
            plan.budget.flight_estimate_inr
            + (
                plan.budget.stay_per_night_inr
                + plan.budget.daily_food_inr
                + 700.0 * (1.0 if req.budget_level == "moderate" else (0.6 if req.budget_level == "budget" else 2.3))
            )
            * plan.duration_days
            * req.travelers_count
        )
        math_consistent = abs(plan.budget.estimated_total_inr - expected_total) < 1.0

        return {
            "scenario_name": scenario["name"],
            "destination": plan.destination,
            "budget_tier": plan.budget.tier,
            "latency_ms": round(elapsed_s * 1000, 2),
            "evidence_status": evidence_status,
            "uncertainty_score": volatility,
            "uncertainty_flag": uncertainty_flag,
            "safety_altitude_risk": plan.safety.altitude_risk,
            "safety_compliance": safety_compliance,
            "route_efficiency": plan.logistics.route_efficiency_score,
            "eco_score": plan.eco.eco_score,
            "math_consistent": math_consistent,
            "total_budget_inr": plan.budget.estimated_total_inr,
            "carbon_offset_inr": plan.eco.carbon_offset_cost_inr,
        }

    async def run_full_benchmark_suite(self) -> list[dict[str, Any]]:
        scenarios = [
            {
                "name": "High-Altitude Extreme (Ladakh Adventure)",
                "destination": "Ladakh",
                "duration_days": 5,
                "budget_level": "moderate",
                "travel_style": "adventure",
                "travelers_count": 2,
                "transport_preference": "flight",
            },
            {
                "name": "Alpine Mountain Winter (Manali Budget)",
                "destination": "Manali",
                "duration_days": 4,
                "budget_level": "budget",
                "travel_style": "adventure",
                "travelers_count": 1,
                "transport_preference": "road",
            },
            {
                "name": "Tropical Coastal Monsoon Check (Goa Luxury)",
                "destination": "Goa",
                "duration_days": 3,
                "budget_level": "luxury",
                "travel_style": "relax",
                "travelers_count": 2,
                "transport_preference": "flight",
            },
            {
                "name": "Cultural Heritage Rail Eco-Tour (Jaipur)",
                "destination": "Jaipur",
                "duration_days": 3,
                "budget_level": "moderate",
                "travel_style": "culture",
                "travelers_count": 4,
                "transport_preference": "train",
            },
            {
                "name": "Eco Backwaters Wellness (Kerala Solo)",
                "destination": "Kerala",
                "duration_days": 5,
                "budget_level": "moderate",
                "travel_style": "nature",
                "travelers_count": 1,
                "transport_preference": "train",
            },
            {
                "name": "International Premium Heritage (Paris Luxury)",
                "destination": "Paris",
                "duration_days": 4,
                "budget_level": "luxury",
                "travel_style": "culture",
                "travelers_count": 2,
                "transport_preference": "flight",
            },
            {
                "name": "Unindexed Destination Epistemic Fallback (Rishikesh)",
                "destination": "Rishikesh",
                "duration_days": 3,
                "budget_level": "budget",
                "travel_style": "adventure",
                "travelers_count": 2,
                "transport_preference": "road",
            },
        ]

        results = []
        for s in scenarios:
            res = await self.run_scenario(s)
            results.append(res)
        return results


if __name__ == "__main__":
    evaluator = BenchmarkEvaluator()
    results = asyncio.run(evaluator.run_full_benchmark_suite())

    print("\n" + "=" * 90)
    print("🎯 TARA MULTI-AGENT SWARM — CONTROLLED ROBUSTNESS EVALUATION RESULTS")
    print("=" * 90)
    print(
        f"{'Scenario Name':<35} | {'Evidence':<18} | {'Latency':<8} | {'Safety':<10} | {'Efficiency':<10} | {'Math'}"
    )
    print("-" * 90)

    for r in results:
        print(
            f"{r['scenario_name'][:35]:<35} | "
            f"{r['evidence_status']:<18} | "
            f"{r['latency_ms']}ms | "
            f"{'PASS' if r['safety_compliance'] else 'FAIL':<10} | "
            f"{r['route_efficiency']}% | "
            f"{'VALID' if r['math_consistent'] else 'ERROR'}"
        )
    print("=" * 90)

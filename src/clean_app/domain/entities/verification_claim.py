"""Domain entities for Independent Claim Verification & Fact-Checking."""

from dataclasses import dataclass
from enum import Enum
from typing import Any


class VerificationVerdict(str, Enum):
    """Veracity verdict for atomic claims."""
    VERIFIED_TRUE = "VERIFIED_TRUE"          # Claim matches independent ground truth
    CONTRADICTED = "CONTRADICTED"            # Claim contradicts independent ground truth (Hallucination)
    UNVERIFIED = "UNVERIFIED"                # Insufficient external evidence to verify


class ClaimType(str, Enum):
    """Category of factual claim."""
    ALTITUDE = "ALTITUDE"
    GEOSPATIAL_DISTANCE = "GEOSPATIAL_DISTANCE"
    BUDGET_MATH = "BUDGET_MATH"
    SAFETY_MONSOON = "SAFETY_MONSOON"
    ENTITY_EXISTENCE = "ENTITY_EXISTENCE"


@dataclass(frozen=True, slots=True)
class AtomicClaim:
    """An extracted factual statement subject to independent verification."""
    claim_text: str
    claim_type: ClaimType
    stated_value: Any


@dataclass(frozen=True, slots=True)
class ClaimVerificationResult:
    """Audit result for a single claim against independent ground-truth sources."""
    claim: AtomicClaim
    verdict: VerificationVerdict
    confidence: float  # 0.0 to 1.0
    ground_truth_evidence: str
    discrepancy_delta: str | None = None


@dataclass(frozen=True, slots=True)
class FactCheckReport:
    """Comprehensive verification audit for an AI travel itinerary."""
    total_claims: int
    verified_claims: int
    contradicted_claims: int
    unverified_claims: int
    factuality_score: float  # (verified / total) * 100
    results: tuple[ClaimVerificationResult, ...]

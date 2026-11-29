"""Domain entities for Independent Claim Verification, Evidence Provenance, and Fact-Checking."""

from dataclasses import dataclass
from enum import Enum
from typing import Any


class VerificationVerdict(str, Enum):
    """Veracity verdict for atomic claims."""
    VERIFIED_TRUE = "VERIFIED_TRUE"          # Claim matches independent ground truth
    CONTRADICTED = "CONTRADICTED"            # Claim contradicts independent ground truth (Hallucination/Gross Error)
    UNVERIFIED = "UNVERIFIED"                # Insufficient external evidence to confirm or deny existence


class ClaimType(str, Enum):
    """Category of factual claim."""
    ALTITUDE = "ALTITUDE"
    GEOSPATIAL_DISTANCE = "GEOSPATIAL_DISTANCE"
    ROAD_DISTANCE = "ROAD_DISTANCE"
    TRAVEL_TIME = "TRAVEL_TIME"
    BUDGET_MATH = "BUDGET_MATH"
    SAFETY_MONSOON = "SAFETY_MONSOON"
    ENTITY_EXISTENCE = "ENTITY_EXISTENCE"


@dataclass(frozen=True, slots=True)
class EvidenceProvenance:
    """Rigorous audit trail for an independent evidence record."""
    dataset_identifier: str       # e.g., "NASA_SRTM_GL1", "IMD_CLIMATOLOGY_NORMAL_1981_2010"
    source_uri: str               # Authoritative URL or dataset DOI
    retrieval_timestamp: str      # ISO 8601 timestamp (e.g. "2024-11-29T00:00:00Z")
    coordinates_searched: str     # "(lat, lng)" or bounding box
    units: str                    # "meters", "kilometers", "hours", "INR", "categorical_tier"
    evidence_payload: str         # Human-readable summary of the extracted independent record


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
    confidence: float             # 0.0 to 1.0
    provenance: EvidenceProvenance
    ground_truth_evidence: str
    discrepancy_delta: str | None = None


@dataclass(frozen=True, slots=True)
class RouteSegmentAnalysis:
    """Documented breakdown of individual waypoint-to-waypoint route legs."""
    from_waypoint: str
    to_waypoint: str
    geodesic_km: float
    road_km: float
    travel_time_hours: float


@dataclass(frozen=True, slots=True)
class FactCheckReport:
    """Comprehensive verification audit for an AI travel itinerary."""
    total_claims: int
    verified_claims: int
    contradicted_claims: int
    unverified_claims: int
    factuality_score: float       # (verified / total) * 100
    route_segments: tuple[RouteSegmentAnalysis, ...]
    results: tuple[ClaimVerificationResult, ...]

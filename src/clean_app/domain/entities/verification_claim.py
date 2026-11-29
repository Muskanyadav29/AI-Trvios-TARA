"""Domain entities for Independent Claim Verification, Evidence Provenance, and Fact-Checking."""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class VerificationVerdict(str, Enum):
    """Veracity verdict for atomic claims."""
    VERIFIED_TRUE = "VERIFIED_TRUE"          # Claim matches independent ground truth
    CONTRADICTED = "CONTRADICTED"            # Claim contradicts independent ground truth (Hallucination/Gross Error)
    UNVERIFIED = "UNVERIFIED"                # Insufficient external evidence or high spatial uncertainty (2.5km - 15km)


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
    """Rigorous academic audit trail for an independent evidence record."""
    dataset_identifier: str       # e.g., "NASA_SRTM_GL1_V003", "IMD_CLIM_NORMAL_WMO_42027"
    source_uri: str               # Authoritative API URL or dataset DOI
    retrieval_timestamp: str      # ISO 8601 timestamp (e.g. "2024-11-29T10:00:00Z")
    coordinates_searched: str     # "(lat, lng)" or bounding box
    units: str                    # "meters", "kilometers", "hours", "INR/day", "mm/season"
    evidence_payload: str         # Human-readable summary of the extracted independent record
    station_id: str | None = None          # For IMD / WMO weather stations (e.g., "WMO_42027")
    observation_period: str | None = None  # Observation epoch (e.g., "1981-2010 Normal Period")
    osm_element_id: str | None = None      # For OSM landmarks (e.g., "way/3829104")
    freshness_status: str = "FRESH"        # "FRESH", "ARCHIVED_BENCHMARK", "STALE"
    raw_record: dict[str, Any] = field(default_factory=dict)  # Raw payload returned from API/dataset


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
    uncertainty_flag: str | None = None  # e.g., "SPATIAL_UNCERTAINTY_2.5_TO_15KM"


@dataclass(frozen=True, slots=True)
class RouteSegmentAnalysis:
    """Documented breakdown of individual waypoint-to-waypoint route legs with OSRM routing."""
    from_waypoint: str
    to_waypoint: str
    geodesic_km: float
    road_km: float
    travel_time_hours: float
    osrm_distance_meters: float
    osrm_duration_seconds: float
    route_geometry: str          # GeoJSON line coordinates summary
    routing_engine_status: str   # "OSRM_LIVE_QUERY" or "OSRM_OFFLINE_TOPOLOGY"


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

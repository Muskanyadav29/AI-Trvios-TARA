"""Load trips from a static JSON file."""

import json
from pathlib import Path

from clean_app.domain.entities.trip import Trip
from clean_app.domain.repositories.trip_repository import TripRepository
from clean_app.infrastructure.persistence.trvios_trip_repository import _map_trvios_trip

DEFAULT_TRIPS_FILE = Path(__file__).resolve().parent.parent / "data" / "trips.json"


class StaticTripRepository(TripRepository):
    """Trip repository backed by a local JSON file containing sitemap sitemapped trips."""

    def __init__(self, trips_file: Path | None = None) -> None:
        self._trips_file = trips_file or DEFAULT_TRIPS_FILE
        self._trips = self._load_trips()

    def _load_trips(self) -> list[Trip]:
        if not self._trips_file.exists():
            return []
        raw = json.loads(self._trips_file.read_text(encoding="utf-8"))
        # Support both a wrapped payload with "data" key or a direct array
        items = raw.get("data", raw) if isinstance(raw, dict) else raw
        return [_map_trvios_trip(item) for item in items]

    def get_all(self) -> list[Trip]:
        return list(self._trips)

    def get_by_id(self, trip_id: str) -> Trip | None:
        for trip in self._trips:
            if trip.id == trip_id:
                return trip
        return None

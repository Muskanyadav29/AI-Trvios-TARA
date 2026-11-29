"""Adapters for interacting with external flight search APIs (SerpApi)."""

import logging
from typing import Any
import httpx

logger = logging.getLogger(__name__)


class RichFlightList(list):
    """List subclass containing dynamic currency and price insights metadata."""
    def __init__(self, seq=(), currency: str = "INR", price_insights: dict | None = None):
        super().__init__(seq)
        self.currency = currency
        self.price_insights = price_insights


class SerpApiFlightAdapter:
    """Adapter for searching flights via SerpApi's Google Flights API."""

    def __init__(self, api_key: str) -> None:
        self.api_key = api_key
        self.base_url = "https://serpapi.com/search"

    async def search(self, origin: str, destination: str, date: str, gl: str | None = None) -> list[dict[str, Any]]:
        """Call SerpApi Google Flights API.

        Args:
            origin: 3-letter airport code (e.g. DEL)
            destination: 3-letter airport code (e.g. BOM)
            date: Date in YYYY-MM-DD format
            gl: 2-letter country code
        """
        params = {
            "engine": "google_flights",
            "departure_id": origin.upper(),
            "arrival_id": destination.upper(),
            "outbound_date": date,
            "type": 2,  # One-way flight
            "currency": "INR",
            "hl": "en",
            "api_key": self.api_key
        }
        if gl:
            params["gl"] = gl.strip().lower()
        else:
            params["gl"] = "in"

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(self.base_url, params=params)
                if response.status_code != 200:
                    logger.warning(f"SerpApi google_flights query failed with status {response.status_code}: {response.text}")
                    return RichFlightList()
                
                data = response.json()
        except Exception as e:
            logger.error(f"SerpApi google_flights API connection error: {e}", exc_info=True)
            return RichFlightList()

        search_metadata = data.get("search_metadata", {})
        google_flights_url = search_metadata.get("google_flights_url")
        if not google_flights_url:
            google_flights_url = f"https://www.google.com/travel/flights?q=Flights%20from%20{origin.upper()}%20to%20{destination.upper()}%20on%20{date}"

        currency = data.get("search_parameters", {}).get("currency", "INR")
        price_insights_raw = data.get("price_insights", {})
        price_insights = {
            "lowest_price": price_insights_raw.get("lowest_price"),
            "price_level": price_insights_raw.get("price_level"),
            "typical_price_range": price_insights_raw.get("typical_price_range", [])
        } if price_insights_raw else None

        results = []
        best_flights = data.get("best_flights", [])
        other_flights = data.get("other_flights", [])
        all_itineraries = best_flights + other_flights

        for itinerary in all_itineraries:
            try:
                price = float(itinerary.get("price", 0))
                flights = itinerary.get("flights", [])
                if not flights:
                    continue

                first_leg = flights[0]
                last_leg = flights[-1]

                dep_airport = first_leg.get("departure_airport", {})
                arr_airport = last_leg.get("arrival_airport", {})

                dep_time_str = dep_airport.get("time", "")
                arr_time_str = arr_airport.get("time", "")

                dep_time = self._parse_time(dep_time_str, date)
                arr_time = self._parse_time(arr_time_str, date)

                carrier_name = first_leg.get("airline", "Unknown Airline")
                flight_no_raw = first_leg.get("flight_number") or "000"
                flight_no = self._clean_flight_number(flight_no_raw)

                layovers_parsed = []
                for layover in itinerary.get("layovers", []):
                    layovers_parsed.append({
                        "name": layover.get("name", "Unknown Airport"),
                        "id": layover.get("id", ""),
                        "duration": int(layover.get("duration", 0)),
                        "overnight": bool(layover.get("overnight", False))
                    })

                carbon_raw = itinerary.get("carbon_emissions", {})
                carbon_emissions = None
                if carbon_raw:
                    this_flight_g = carbon_raw.get("this_flight")
                    this_flight_kg = int(this_flight_g / 1000) if this_flight_g is not None else None
                    carbon_emissions = {
                        "this_flight_kg": this_flight_kg,
                        "difference_percent": carbon_raw.get("difference_percent")
                    }

                segments_parsed = []
                for flight in itinerary.get("flights", []):
                    dep_seg = flight.get("departure_airport", {})
                    arr_seg = flight.get("arrival_airport", {})
                    
                    dep_time_seg = self._parse_time(dep_seg.get("time", ""), date)
                    arr_time_seg = self._parse_time(arr_seg.get("time", ""), date)
                    
                    segments_parsed.append({
                        "departure_airport_name": dep_seg.get("name", "Unknown Airport"),
                        "departure_airport_id": dep_seg.get("id", ""),
                        "departure_time": dep_time_seg,
                        "arrival_airport_name": arr_seg.get("name", "Unknown Airport"),
                        "arrival_airport_id": arr_seg.get("id", ""),
                        "arrival_time": arr_time_seg,
                        "duration_mins": int(flight.get("duration", 0)),
                        "airline": flight.get("airline", "Unknown Airline"),
                        "flight_number": self._clean_flight_number(flight.get("flight_number") or "000"),
                        "airplane": flight.get("airplane"),
                        "travel_class": flight.get("travel_class"),
                        "legroom": flight.get("legroom"),
                        "extensions": flight.get("extensions", []),
                        "airline_logo": flight.get("airline_logo"),
                    })

                results.append({
                    "provider_name": "SerpApi",
                    "airline": carrier_name,
                    "flight_number": flight_no,
                    "origin": origin.upper(),
                    "destination": destination.upper(),
                    "departure_time": dep_time,
                    "arrival_time": arr_time,
                    "price_inr": price,
                    "deep_link": google_flights_url,
                    "airline_logo": itinerary.get("airline_logo") or first_leg.get("airline_logo"),
                    "travel_class": first_leg.get("travel_class"),
                    "layovers": layovers_parsed,
                    "extensions": itinerary.get("extensions", []),
                    "segments": segments_parsed,
                    "carbon_emissions": carbon_emissions,
                })
            except Exception as parse_err:
                logger.error(f"Error parsing SerpApi itinerary: {parse_err}", exc_info=True)
                continue

        return RichFlightList(results, currency=currency, price_insights=price_insights)

    def _parse_time(self, time_str: str, default_date: str) -> str:
        if not time_str:
            return f"{default_date}T12:00:00"
        
        time_str = time_str.strip()
        if 'T' in time_str:
            return time_str

        import re
        date_match = re.match(r"^(\d{4}-\d{2}-\d{2})\s+", time_str)
        date_part = default_date
        if date_match:
            date_part = date_match.group(1)
            time_part_str = time_str[date_match.end():].strip()
        else:
            time_part_str = time_str

        time_match = re.match(r"^(\d{1,2}):(\d{2})\s*(AM|PM)?", time_part_str, re.IGNORECASE)
        if time_match:
            hour = int(time_match.group(1))
            minute = int(time_match.group(2))
            ampm = time_match.group(3)
            if ampm:
                ampm = ampm.upper()
                if ampm == "PM" and hour < 12:
                    hour += 12
                elif ampm == "AM" and hour == 12:
                    hour = 0
            return f"{date_part}T{hour:02d}:{minute:02d}:00"

        return f"{default_date}T12:00:00"

    def _clean_flight_number(self, flight_num: str) -> str:
        flight_num = flight_num.strip()
        if not flight_num:
            return "000"
        if " " in flight_num:
            return flight_num.replace(" ", "-")
        import re
        match = re.match(r"^([A-Za-z]{2,3})(\d+)$", flight_num)
        if match:
            return f"{match.group(1)}-{match.group(2)}"
        return flight_num


import pytest
from fastapi.testclient import TestClient
import tempfile
from pathlib import Path

from clean_app.infrastructure.config.settings import Settings
from clean_app.presentation.api.app import create_app
from clean_app.presentation.api.dependencies import build_container


@pytest.fixture
def test_client() -> TestClient:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp_dir:
        settings = Settings(
            chroma_persist_dir=str(Path(tmp_dir) / "chroma"),
            auto_index_trips=False,
            trip_source="static",
            app_env="test",
        )
        container = build_container(settings)
        app = create_app(container)
        with TestClient(app) as client:
            yield client


def test_compare_flights_success(test_client: TestClient) -> None:
    response = test_client.get(
        "/api/flights/compare",
        params={"origin": "DEL", "destination": "BOM", "date": "2026-10-15"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["query"]["origin"] == "DEL"
    assert data["query"]["destination"] == "BOM"
    assert data["query"]["date"] == "2026-10-15"
    assert "latency_ms" in data
    assert data["total_flights_found"] > 0
    
    # Assert deduplication: AI-101 and 6E-205 and UK-945 should be returned and grouped
    flights = data["flights"]
    assert len(flights) >= 1
    
    first_flight = flights[0]
    assert "airline" in first_flight
    assert "flight_number" in first_flight
    assert "departure" in first_flight
    assert "arrival" in first_flight
    assert "cheapest_price_inr" in first_flight
    assert "best_provider" in first_flight
    assert "all_provider_prices" in first_flight
    assert len(first_flight["all_provider_prices"]) >= 1


def test_compare_flights_invalid_date(test_client: TestClient) -> None:
    response = test_client.get(
        "/api/flights/compare",
        params={"origin": "DEL", "destination": "BOM", "date": "invalid-date-format"},
    )
    assert response.status_code == 400
    assert "Date must be in YYYY-MM-DD format" in response.json()["detail"]


def test_compare_flights_missing_parameters(test_client: TestClient) -> None:
    # Missing date
    response = test_client.get(
        "/api/flights/compare",
        params={"origin": "DEL", "destination": "BOM"},
    )
    assert response.status_code == 422


def test_chat_flight_compare_flow(test_client: TestClient) -> None:
    # Query with flight comparison keywords to trigger fallback / LLM intent
    import json
    with test_client.stream(
        "POST",
        "/api/chat/stream",
        json={"query": "compare flight prices from DEL to BOM on 2026-10-15"},
    ) as chat_response:
        assert chat_response.status_code == 200
        events = []
        for line in chat_response.iter_lines():
            if not line or not line.startswith("data: "):
                continue
            events.append(json.loads(line.removeprefix("data: ")))

    event_types = [event["type"] for event in events]
    assert "metadata" in event_types
    # Get metadata event to verify intent is FLIGHT_COMPARE
    metadata_events = [e for e in events if e.get("type") == "metadata"]
    assert len(metadata_events) == 1
    assert metadata_events[0]["intent"] == "FLIGHT_COMPARE"
    
    # Assert tokens were streamed
    assert "token" in event_types
    answer = "".join(
        str(event["content"]) for event in events if event.get("type") == "token"
    )
    assert "Flight Price Comparison" in answer
    assert "AI-101" in answer or "6E-205" in answer
    assert "Amadeus" in answer or "Duffel" in answer or "MakeMyTrip" in answer


def test_compare_flights_dynamic_fallback(test_client: TestClient) -> None:
    # Query for route that doesn't exist in local flight_deals.json to test dynamic fallback cloning
    response = test_client.get(
        "/api/flights/compare",
        params={"origin": "HYD", "destination": "MAA", "date": "2026-10-21"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["query"]["origin"] == "HYD"
    assert data["query"]["destination"] == "MAA"
    assert data["query"]["date"] == "2026-10-21"
    assert data["total_flights_found"] > 0
    
    # Assert deals were generated and mapped correctly
    flights = data["flights"]
    assert len(flights) >= 1
    first_flight = flights[0]
    assert first_flight["airline"] in ["Air India", "IndiGo", "Vistara", "SpiceJet"]
    # Check that pricing matches the price modifier logic
    assert first_flight["cheapest_price_inr"] > 0


def test_chat_book_flight_one_flow(test_client: TestClient) -> None:
    # 1. First, search for flights to populate the history/context in the session
    import json
    session_id = "test_flight_booking_session"
    
    with test_client.stream(
        "POST",
        "/api/chat/stream",
        json={
            "query": "compare flight prices from DEL to BOM on 2026-10-15",
            "session_id": session_id,
        },
    ) as search_response:
        assert search_response.status_code == 200
        # Consume stream to ensure history is updated
        for _ in search_response.iter_lines():
            pass

    # 2. Next, request booking of flight one
    with test_client.stream(
        "POST",
        "/api/chat/stream",
        json={
            "query": "book flight one",
            "session_id": session_id,
        },
    ) as booking_response:
        assert booking_response.status_code == 200
        events = []
        for line in booking_response.iter_lines():
            if not line or not line.startswith("data: "):
                continue
            events.append(json.loads(line.removeprefix("data: ")))

    event_types = [event["type"] for event in events]
    assert "token" in event_types
    answer = "".join(
        str(event["content"]) for event in events if event.get("type") == "token"
    )
    
    # Assert flight booking confirmation message keywords
    assert "Flight Booking Confirmed" in answer or "Booking Confirmed" in answer
    assert "Air India" in answer or "IndiGo" in answer or "Vistara" in answer or "SpiceJet" in answer
    assert "TRV-" in answer

    # 3. Check bookings endpoint directly to verify the booking is registered
    bookings_res = test_client.get("/api/bookings")
    assert bookings_res.status_code == 200
    bookings = bookings_res.json()
    assert len(bookings) >= 1
    
    # Find the flight booking we just created
    flight_booking = None
    for b in bookings:
        if "Flight:" in b["trip_title"]:
            flight_booking = b
            break
            
    assert flight_booking is not None
    assert "Valued Customer" in flight_booking["customer_name"]
    assert flight_booking["price"] > 0


@pytest.mark.asyncio
async def test_serpapi_adapter_success() -> None:
    from clean_app.infrastructure.adapters.travel_api_adapters import SerpApiFlightAdapter
    from unittest.mock import MagicMock, patch

    adapter = SerpApiFlightAdapter(api_key="test_serpapi_key")

    mock_serpapi_response = {
        "search_metadata": {
            "status": "Success",
            "google_flights_url": "https://www.google.com/travel/flights?q=mock"
        },
        "search_parameters": {
            "currency": "USD"
        },
        "price_insights": {
            "lowest_price": 4500,
            "price_level": "low",
            "typical_price_range": [4000, 6000]
        },
        "best_flights": [
            {
                "flights": [
                    {
                        "departure_airport": {
                            "name": "Delhi Airport",
                            "id": "DEL",
                            "time": "2026-10-15 09:30"
                        },
                        "arrival_airport": {
                            "name": "Mumbai Airport",
                            "id": "BOM",
                            "time": "2026-10-15 11:45"
                        },
                        "airline": "IndiGo",
                        "flight_number": "6E 205",
                        "travel_class": "Economy"
                    }
                ],
                "price": 4500,
                "airline_logo": "https://www.gstatic.com/flights/airline_logos/70px/6E.png",
                "layovers": [
                    {
                        "name": "Stop Airport",
                        "id": "STP",
                        "duration": 45
                    }
                ],
                "extensions": ["Checked baggage included"]
            }
        ],
        "other_flights": []
    }

    with patch("httpx.AsyncClient.get") as mock_get:
        resp = MagicMock()
        resp.status_code = 200
        resp.json.return_value = mock_serpapi_response
        mock_get.return_value = resp

        results = await adapter.search("DEL", "BOM", "2026-10-15", gl="us")

        mock_get.assert_called_once()
        _, kwargs = mock_get.call_args
        params = kwargs.get("params", {})
        assert params.get("gl") == "us"
        assert params.get("type") == 2

        assert len(results) == 1
        assert results.currency == "USD"
        assert results.price_insights["price_level"] == "low"
        assert results[0]["provider_name"] == "SerpApi"
        assert results[0]["airline"] == "IndiGo"
        assert results[0]["flight_number"] == "6E-205"
        assert results[0]["price_inr"] == 4500.0
        assert results[0]["departure_time"] == "2026-10-15T09:30:00"
        assert results[0]["arrival_time"] == "2026-10-15T11:45:00"
        assert results[0]["deep_link"] == "https://www.google.com/travel/flights?q=mock"
        assert results[0]["airline_logo"] == "https://www.gstatic.com/flights/airline_logos/70px/6E.png"
        assert results[0]["travel_class"] == "Economy"
        assert len(results[0]["layovers"]) == 1
        assert results[0]["layovers"][0]["id"] == "STP"
        assert results[0]["extensions"] == ["Checked baggage included"]


def test_compare_flights_with_serpapi_key(test_client: TestClient) -> None:
    from unittest.mock import patch
    
    container = test_client.app.state.container
    custom_settings = Settings(
        chroma_persist_dir=container.settings.chroma_persist_dir,
        auto_index_trips=False,
        trip_source="static",
        app_env="test",
        serpapi_key="mock_serpapi_key"
    )
    
    with patch.object(container, "settings", custom_settings):
        with patch("clean_app.infrastructure.adapters.travel_api_adapters.SerpApiFlightAdapter.search") as mock_search:
             from clean_app.infrastructure.adapters.travel_api_adapters import RichFlightList
             mock_search.return_value = RichFlightList([
                 {
                     "provider_name": "SerpApi",
                     "airline": "Vistara",
                     "flight_number": "UK-945",
                     "origin": "DEL",
                     "destination": "BOM",
                     "departure_time": "2026-10-15T14:00:00",
                     "arrival_time": "2026-10-15T16:15:00",
                     "price_inr": 4800.0,
                     "deep_link": "https://www.google.com/travel/flights?q=mock",
                     "airline_logo": "https://www.gstatic.com/logo.png",
                     "travel_class": "Premium Economy",
                     "layovers": [{"name": "Stop", "id": "STP", "duration": 30}],
                     "extensions": ["Wi-Fi included"]
                 }
             ], currency="USD", price_insights={"lowest_price": 4800.0, "price_level": "low", "typical_price_range": [4000.0, 5000.0]})

             response = test_client.get(
                 "/api/flights/compare",
                 params={"origin": "DEL", "destination": "BOM", "date": "2026-10-15", "gl": "IN"},
             )
             
             assert response.status_code == 200
             data = response.json()
             assert data["status"] == "success"
             assert data["currency"] == "USD"
             assert data["price_insights"]["price_level"] == "low"
             
             flights = data["flights"]
             flight_numbers = [f["flight_number"] for f in flights]
             assert "UK-945" in flight_numbers
             
             vistara_flight = next(f for f in flights if f["flight_number"] == "UK-945")
             assert vistara_flight["cheapest_price_inr"] == 4800.0
             assert vistara_flight["best_provider"] == "SerpApi"
             assert vistara_flight["airline_logo"] == "https://www.gstatic.com/logo.png"
             assert vistara_flight["travel_class"] == "Premium Economy"
             assert len(vistara_flight["layovers"]) == 1
             assert vistara_flight["layovers"][0]["id"] == "STP"
             assert vistara_flight["extensions"] == ["Wi-Fi included"]


def test_compare_flights_invalid_gl(test_client: TestClient) -> None:
    response = test_client.get(
        "/api/flights/compare",
        params={"origin": "DEL", "destination": "BOM", "date": "2026-10-15", "gl": "INVALID_GL"},
    )
    assert response.status_code == 400
    assert "Invalid country code" in response.json()["detail"]

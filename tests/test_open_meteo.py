"""
D1: Unit tests for Open-Meteo API client.
Validates marine & weather fetching, resilient retry behavior, caching, and attribution.
"""

from unittest.mock import patch, MagicMock
from api.open_meteo import fetch_marine_data, fetch_weather_data, fetch_ocean_state
from api.api_client import resilient_get


def test_fetch_marine_data_success(mock_open_meteo_marine_response):
    """Test successful retrieval and field extraction of marine data."""
    with patch("api.open_meteo.resilient_get") as mock_get:
        mock_get.return_value = {
            "success": True,
            "data": mock_open_meteo_marine_response,
            "fetched_at": "2026-11-04T10:00:00+00:00",
            "latency_ms": 150.0
        }
        res = fetch_marine_data(13.08, 80.27, use_cache=False)
        assert res is not None
        assert res["wave_height"] == 1.4
        assert res["sea_surface_temperature"] == 28.2
        assert res["source"] == "Open-Meteo"
        assert "CC-BY 4.0" in res["attribution"]


def test_fetch_weather_data_success(mock_open_meteo_weather_response):
    """Test successful atmospheric weather parameters retrieval."""
    with patch("api.open_meteo.resilient_get") as mock_get:
        mock_get.return_value = {
            "success": True,
            "data": mock_open_meteo_weather_response,
            "fetched_at": "2026-11-04T10:00:00+00:00",
            "latency_ms": 120.0
        }
        res = fetch_weather_data(13.08, 80.27, use_cache=False)
        assert res is not None
        assert res["wind_speed_10m"] == 16.5
        assert res["temperature_2m"] == 29.1


def test_fetch_ocean_state_combined():
    """Test combined marine and weather ocean state generator."""
    with patch("api.open_meteo.fetch_marine_data") as mock_marine, \
         patch("api.open_meteo.fetch_weather_data") as mock_weather:
        mock_marine.return_value = {
            "sea_surface_temperature": 27.5,
            "wave_height": 1.2,
            "swell_wave_height": 0.9,
            "fetched_at": "2026-11-04T10:00:00+00:00"
        }
        mock_weather.return_value = {
            "wind_speed_10m": 14.0,
            "wind_direction_10m": 180,
            "fetched_at": "2026-11-04T10:00:00+00:00"
        }
        state = fetch_ocean_state(13.0, 80.0, use_cache=False)
        assert state["success"] is True
        assert state["temperature"] == 27.5
        assert state["wave_height"] == 1.2
        assert state["wind_speed"] == 14.0


def test_resilient_get_retry_behavior():
    """Test that resilient_get retries up to 3 times on HTTP failures."""
    with patch("requests.get") as mock_req, patch("time.sleep"):
        mock_req.side_effect = Exception("Connection timeout")
        res = resilient_get("https://example.com/api", source_name="Test")
        assert res["success"] is False
        assert mock_req.call_count == 3
        assert "Connection timeout" in res["error"]


def test_marine_cache_hit():
    """Verify that cached marine data does not trigger network calls."""
    with patch("api.open_meteo.get_cached") as mock_cache, \
         patch("api.open_meteo.resilient_get") as mock_get:
        mock_cache.return_value = {"wave_height": 1.5, "cached": True}
        res = fetch_marine_data(12.0, 75.0, use_cache=True)
        assert res["cached"] is True
        assert mock_get.call_count == 0

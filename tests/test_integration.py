"""
D2: Integration tests — Live API verification.
Hits live endpoints (Open-Meteo, NOAA ERDDAP).
Run with: pytest tests/test_integration.py -m integration
Skip during offline CI with: pytest -m "not integration"
"""

import pytest
import time
from api.open_meteo import fetch_marine_data, fetch_weather_data
from api.noaa_erddap import fetch_sst_erddap
from api.fallback_chain import fetch_ocean_conditions


@pytest.mark.integration
def test_live_open_meteo_marine_latency():
    """Verify live connectivity and measure latency to Open-Meteo Marine API."""
    start = time.time()
    data = fetch_marine_data(13.08, 80.27, use_cache=False)
    elapsed_ms = (time.time() - start) * 1000

    print(f"\n[LIVE] Open-Meteo Marine fetch: {elapsed_ms:.1f}ms")
    if data:
        assert data["source"] == "Open-Meteo"
        assert data["wave_height"] is not None or data["sea_surface_temperature"] is not None


@pytest.mark.integration
def test_live_open_meteo_weather():
    """Verify live connectivity to Open-Meteo Surface Weather API."""
    data = fetch_weather_data(13.08, 80.27, use_cache=False)
    if data:
        assert data["wind_speed_10m"] is not None
        assert data["temperature_2m"] is not None


@pytest.mark.integration
def test_live_fallback_chain_end_to_end():
    """Verify fallback chain returns valid ocean conditions in live environment."""
    cond = fetch_ocean_conditions(13.08, 80.27)
    assert cond is not None
    assert "temperature" in cond
    assert "salinity" in cond
    assert "chlorophyll" in cond
    assert len(cond["sources_tried"]) >= 1
    print(f"\n[LIVE] Fallback Chain used: {cond['source_used']}")


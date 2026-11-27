"""
D1: Unit tests for Fallback Chain orchestration.
Validates sequential degradation:
  Tier 1 Open-Meteo -> Tier 2 Copernicus -> Tier 3 NOAA -> Tier 4 Climatology.
"""

from unittest.mock import patch
from api.fallback_chain import (
    fetch_ocean_conditions,
    fetch_advisories,
    get_data_sources_summary
)


def test_fallback_tier1_primary_success():
    """Verify primary source (Open-Meteo) success completes without cascading."""
    with patch("api.fallback_chain.fetch_ocean_state") as mock_om:
        mock_om.return_value = {
            "temperature": 28.1,
            "wave_height": 1.2,
            "wind_speed": 12.0,
            "fetched_at": "2026-11-04T12:00:00+00:00",
            "attribution": "Data: Open-Meteo"
        }
        res = fetch_ocean_conditions(13.0, 80.0)
        assert res["source_used"] == "Open-Meteo Marine"
        assert res["temperature"] == 28.1
        assert res["sources_tried"] == ["Open-Meteo"]


def test_fallback_tier2_copernicus():
    """Verify cascade to Tier 2 (Copernicus) when Open-Meteo returns no data."""
    with patch("api.fallback_chain.fetch_ocean_state", return_value={"temperature": None}), \
         patch("api.fallback_chain.fetch_all_ocean_params") as mock_cop:
        mock_cop.return_value = {
            "temperature": 27.6,
            "salinity": 34.8,
            "chlorophyll": 2.1,
            "fetched_at": "2026-11-04T12:00:00+00:00",
            "attribution": "Data: Copernicus Marine"
        }
        res = fetch_ocean_conditions(13.0, 80.0)
        assert res["source_used"] == "Copernicus Marine Service"
        assert res["temperature"] == 27.6
        assert "Open-Meteo" in res["sources_tried"]
        assert "Copernicus Marine" in res["sources_tried"]


def test_fallback_tier3_noaa():
    """Verify cascade to Tier 3 (NOAA ERDDAP) when Tiers 1 and 2 fail."""
    with patch("api.fallback_chain.fetch_ocean_state", return_value=None), \
         patch("api.fallback_chain.fetch_all_ocean_params", return_value=None), \
         patch("api.fallback_chain.fetch_all_erddap") as mock_noaa:
        mock_noaa.return_value = {
            "temperature": 26.9,
            "salinity": 34.2,
            "chlorophyll": 1.8,
            "fetched_at": "2026-11-04T12:00:00+00:00",
            "attribution": "Data: NOAA ERDDAP"
        }
        res = fetch_ocean_conditions(13.0, 80.0)
        assert res["source_used"] == "NOAA CoastWatch ERDDAP"
        assert res["temperature"] == 26.9
        assert len(res["sources_tried"]) == 3


def test_fallback_tier4_baseline():
    """Verify ultimate fallback to climatological baseline if all external APIs fail."""
    with patch("api.fallback_chain.fetch_ocean_state", return_value=None), \
         patch("api.fallback_chain.fetch_all_ocean_params", return_value=None), \
         patch("api.fallback_chain.fetch_all_erddap", return_value=None):
        res = fetch_ocean_conditions(13.0, 80.0)
        assert "Baseline" in res["source_used"]
        assert res["temperature"] == 26.5
        assert res["salinity"] == 34.5


def test_data_sources_summary():
    """Verify summary table reflects all 7 integrated sources."""
    summary = get_data_sources_summary()
    assert "Open-Meteo Marine" in summary
    assert "Copernicus Marine" in summary
    assert "INCOIS PFZ" in summary
    assert "INCOIS OSF" in summary
    assert "IMD Marine Warnings" in summary
    assert "NOAA CoastWatch ERDDAP" in summary
    assert "Carto / OSM Basemaps" in summary


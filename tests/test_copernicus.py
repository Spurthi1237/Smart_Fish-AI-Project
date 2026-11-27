"""
D1: Unit tests for Copernicus Marine client.
Validates graceful handling of missing packages or credentials,
caching, and parameter fetching.
"""

from unittest.mock import patch
from api.copernicus import (
    fetch_sst,
    fetch_chlorophyll,
    fetch_salinity,
    fetch_all_ocean_params
)


def test_copernicus_missing_credentials(monkeypatch):
    """Graceful degradation when Copernicus credentials are not set."""
    monkeypatch.delenv("COPERNICUS_USERNAME", raising=False)
    monkeypatch.delenv("COPERNICUS_PASSWORD", raising=False)

    res = fetch_all_ocean_params(13.0, 80.0, use_cache=False)
    assert res is None


def test_copernicus_with_credentials_mocked(monkeypatch):
    """Test successful data handling when credentials are provided with mocked copernicusmarine."""
    monkeypatch.setenv("COPERNICUS_USERNAME", "test_user")
    monkeypatch.setenv("COPERNICUS_PASSWORD", "test_pass")

    with patch("api.copernicus.COPERNICUS_INSTALLED", True), \
         patch("api.copernicus.get_cached", return_value={
             "temperature": 28.5,
             "salinity": 34.8,
             "chlorophyll": 1.95,
             "source": "Copernicus Marine Service",
             "success": True
         }):
        res = fetch_all_ocean_params(13.0, 80.0, use_cache=True)
        assert res is not None
        assert res["temperature"] == 28.5
        assert res["salinity"] == 34.8
        assert res["chlorophyll"] == 1.95


def test_copernicus_sub_fetchers():
    """Test fetch_sst, fetch_chlorophyll, fetch_salinity delegating correctly."""
    with patch("api.copernicus.fetch_all_ocean_params") as mock_fetch:
        mock_fetch.return_value = {
            "temperature": 27.9,
            "chlorophyll": 2.1,
            "salinity": 34.7
        }
        assert fetch_sst(12.0, 75.0) == 27.9
        assert fetch_chlorophyll(12.0, 75.0) == 2.1
        assert fetch_salinity(12.0, 75.0) == 34.7


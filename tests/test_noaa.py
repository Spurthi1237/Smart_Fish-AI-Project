"""
D1: Unit tests for NOAA CoastWatch ERDDAP client.
Validates REST URL construction, Kelvin-to-Celsius conversion, and fallback handling.
"""

from unittest.mock import patch
from api.noaa_erddap import (
    build_sst_url,
    build_chla_url,
    fetch_sst_erddap,
    fetch_chlorophyll_erddap,
    fetch_all_erddap
)


def test_build_erddap_urls():
    """Verify REST constraint query URLs."""
    sst_url = build_sst_url(13.08, 80.27)
    chla_url = build_chla_url(13.08, 80.27)

    assert "jplMURSST41.json" in sst_url
    assert "analysed_sst" in sst_url
    assert "erdMH1chla8day.json" in chla_url
    assert "chlorophyll" in chla_url


def test_fetch_sst_erddap_kelvin_conversion():
    """Verify Kelvin to Celsius temperature conversion."""
    mock_resp = {
        "success": True,
        "data": {
            "table": {
                "rows": [
                    ["2026-11-04T00:00:00Z", 13.08, 80.27, 301.15]  # 301.15 K = 28.0 C
                ]
            }
        }
    }
    with patch("api.noaa_erddap.resilient_get", return_value=mock_resp):
        sst_c = fetch_sst_erddap(13.08, 80.27, use_cache=False)
        assert sst_c == 28.0


def test_fetch_all_erddap_fallback_aggregation():
    """Verify combined ocean parameters from NOAA ERDDAP."""
    with patch("api.noaa_erddap.fetch_sst_erddap", return_value=27.5), \
         patch("api.noaa_erddap.fetch_chlorophyll_erddap", return_value=1.9):
        res = fetch_all_erddap(12.0, 75.0, use_cache=False)
        assert res is not None
        assert res["temperature"] == 27.5
        assert res["chlorophyll"] == 1.9
        assert res["source"] == "NOAA CoastWatch ERDDAP"


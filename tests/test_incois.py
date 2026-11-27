"""
D1: Unit tests for INCOIS PFZ and OSF clients.
Validates zone parsing, staleness detection, demo fallback, and OSF format.
"""

from datetime import datetime, timezone, timedelta
from api.incois_pfz import get_pfz_zones, is_pfz_stale, SAMPLE_PFZ_DATA
from api.incois_osf import fetch_osf_forecast, format_osf_validity, SAMPLE_OSF_DATA


def test_pfz_zone_parsing(sample_pfz_zones):
    """Verify essential coordinate and species fields in PFZ zones."""
    assert len(sample_pfz_zones) == 5
    for z in sample_pfz_zones:
        assert "zone_id" in z
        assert z["lat_min"] < z["lat_max"]
        assert z["lon_min"] < z["lon_max"]
        assert "species_hint" in z


def test_pfz_staleness_detection():
    """Verify that advisories older than 12h are marked stale."""
    now = datetime.now(timezone.utc)
    fresh_advisory = {"source_timestamp": (now - timedelta(hours=3)).isoformat()}
    stale_advisory = {"source_timestamp": (now - timedelta(hours=14)).isoformat()}
    missing_ts = {}

    assert is_pfz_stale(fresh_advisory) is False
    assert is_pfz_stale(stale_advisory) is True
    assert is_pfz_stale(missing_ts) is True


def test_get_pfz_zones_fallback():
    """Verify fallback to sample PFZ data when live sources are unreachable."""
    zones = get_pfz_zones(use_cache=False)
    assert isinstance(zones, list)
    assert len(zones) >= 5
    assert zones[0]["zone_id"].startswith("PFZ-")


def test_osf_forecast_fetch():
    """Verify OSF parameter extraction."""
    osf = fetch_osf_forecast(13.08, 80.27, use_cache=False)
    assert osf is not None
    assert "wave_height" in osf
    assert "wind_speed" in osf
    assert "valid_until" in osf


def test_format_osf_validity():
    """Verify OSF banner text generation."""
    label = format_osf_validity("18:00 IST")
    assert label == "OSF Forecast · valid until 18:00 IST"


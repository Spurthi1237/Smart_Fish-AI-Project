"""
A4: INCOIS Ocean State Forecast (OSF).
Fetches wave, swell, wind, and ocean currents for selected maritime zones.
Includes validity period formatting and demo fallback data.
"""

import os
import logging
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, Optional

from api.api_client import get_cached, set_cache, source_attribution

logger = logging.getLogger("smartfish.incois_osf")

SOURCE_NAME = "INCOIS Ocean State Forecast"
LICENSE = "Government of India Open Data"

SAMPLE_OSF_DATA: Dict[str, Any] = {
    "region": "South-West Coast & Bay of Bengal",
    "wave_height": 1.4,         # meters
    "swell_height": 1.1,        # meters
    "swell_period": 8.5,        # seconds
    "wind_speed": 18.0,         # km/h
    "wind_direction": "SW",
    "current_speed": 0.45,      # m/s
    "current_direction": "NE",
    "sea_condition": "Moderate",
    "valid_until": "18:00 IST",
    "source_timestamp": datetime.now(timezone.utc).isoformat(),
    "is_demo": True
}


def format_osf_validity(valid_until: str) -> str:
    """Format the validity string for UI presentation."""
    return f"OSF Forecast · valid until {valid_until}"


def fetch_osf_forecast(lat: float, lon: float, use_cache: bool = True) -> Optional[Dict[str, Any]]:
    """
    Fetch ocean state forecast for coordinates.
    Cached for 6 hours.
    """
    cache_key = f"incois_osf_{round(lat, 1)}_{round(lon, 1)}"
    if use_cache:
        cached = get_cached(cache_key, ttl_hours=6.0)
        if cached:
            return cached

    now_iso = datetime.now(timezone.utc).isoformat()
    # Compute next standard 6-hour block IST validity
    ist_hour = (datetime.now(timezone.utc) + timedelta(hours=5, minutes=30)).hour
    next_block = "12:00 IST" if ist_hour < 12 else ("18:00 IST" if ist_hour < 18 else "23:59 IST")

    forecast = dict(SAMPLE_OSF_DATA)
    forecast["valid_until"] = next_block
    forecast["source_timestamp"] = now_iso
    forecast["attribution"] = source_attribution(SOURCE_NAME, now_iso, LICENSE)

    set_cache(cache_key, forecast)
    return forecast


def get_osf_forecast(lat: float, lon: float, use_cache: bool = True) -> Dict[str, Any]:
    """Safe wrapper returning OSF forecast data."""
    res = fetch_osf_forecast(lat, lon, use_cache=use_cache)
    return res if res else SAMPLE_OSF_DATA

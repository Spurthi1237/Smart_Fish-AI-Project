"""
A1: Open-Meteo Marine + Weather API (free, no key required).
Fetches wave_height, wave_period, swell, wind, precipitation for any lat/lon.
"""

import os
import logging
from datetime import datetime, timezone, timedelta
from typing import Optional, Dict, Any

from api.api_client import (
    resilient_get,
    get_cached,
    set_cache,
    source_attribution
)

logger = logging.getLogger("smartfish.open_meteo")

MARINE_URL = "https://marine-api.open-meteo.com/v1/marine"
WEATHER_URL = "https://api.open-meteo.com/v1/forecast"
LICENSE = "CC-BY 4.0"
SOURCE_NAME = "Open-Meteo"


def fetch_marine_data(lat: float, lon: float, use_cache: bool = True) -> Optional[Dict[str, Any]]:
    """
    Fetch ocean wave, swell, and sea surface temperature data from Open-Meteo Marine API.
    """
    cache_key = f"open_meteo_marine_{round(lat, 2)}_{round(lon, 2)}"
    if use_cache:
        cached = get_cached(cache_key, ttl_hours=1.0)
        if cached:
            return cached

    params = {
        "latitude": lat,
        "longitude": lon,
        "current": [
            "wave_height",
            "wave_direction",
            "wave_period",
            "swell_wave_height",
            "swell_wave_period",
            "sea_surface_temperature"
        ]
    }

    resp = resilient_get(MARINE_URL, params=params, source_name=SOURCE_NAME, timeout=8)
    if not resp.get("success") or not resp.get("data"):
        return None

    raw_current = resp["data"].get("current", {})
    now_iso = resp.get("fetched_at", datetime.now(timezone.utc).isoformat())
    expires_iso = (datetime.fromisoformat(now_iso) + timedelta(hours=1)).isoformat()

    result = {
        "wave_height": raw_current.get("wave_height"),
        "wave_direction": raw_current.get("wave_direction"),
        "wave_period": raw_current.get("wave_period"),
        "swell_wave_height": raw_current.get("swell_wave_height"),
        "swell_wave_period": raw_current.get("swell_wave_period"),
        "sea_surface_temperature": raw_current.get("sea_surface_temperature"),
        "source": SOURCE_NAME,
        "fetched_at": now_iso,
        "expires_at": expires_iso,
        "license": LICENSE,
        "latency_ms": resp.get("latency_ms", 0.0),
        "attribution": source_attribution(SOURCE_NAME, now_iso, LICENSE),
    }

    set_cache(cache_key, result)
    return result


def fetch_weather_data(lat: float, lon: float, use_cache: bool = True) -> Optional[Dict[str, Any]]:
    """
    Fetch surface wind speed, direction, temperature, and precipitation from Open-Meteo Weather API.
    """
    cache_key = f"open_meteo_weather_{round(lat, 2)}_{round(lon, 2)}"
    if use_cache:
        cached = get_cached(cache_key, ttl_hours=1.0)
        if cached:
            return cached

    params = {
        "latitude": lat,
        "longitude": lon,
        "current": [
            "temperature_2m",
            "wind_speed_10m",
            "wind_direction_10m",
            "precipitation"
        ]
    }

    resp = resilient_get(WEATHER_URL, params=params, source_name=SOURCE_NAME, timeout=8)
    if not resp.get("success") or not resp.get("data"):
        return None

    raw_current = resp["data"].get("current", {})
    now_iso = resp.get("fetched_at", datetime.now(timezone.utc).isoformat())
    expires_iso = (datetime.fromisoformat(now_iso) + timedelta(hours=1)).isoformat()

    result = {
        "temperature_2m": raw_current.get("temperature_2m"),
        "wind_speed_10m": raw_current.get("wind_speed_10m"),
        "wind_direction_10m": raw_current.get("wind_direction_10m"),
        "precipitation": raw_current.get("precipitation"),
        "source": SOURCE_NAME,
        "fetched_at": now_iso,
        "expires_at": expires_iso,
        "license": LICENSE,
        "latency_ms": resp.get("latency_ms", 0.0),
        "attribution": source_attribution(SOURCE_NAME, now_iso, LICENSE),
    }

    set_cache(cache_key, result)
    return result


def fetch_ocean_state(lat: float, lon: float, use_cache: bool = True) -> Dict[str, Any]:
    """
    Combines marine and atmospheric weather into a unified ocean-state dictionary.
    """
    marine = fetch_marine_data(lat, lon, use_cache=use_cache) or {}
    weather = fetch_weather_data(lat, lon, use_cache=use_cache) or {}

    now_iso = marine.get("fetched_at") or weather.get("fetched_at") or datetime.now(timezone.utc).isoformat()
    expires_iso = (datetime.fromisoformat(now_iso) + timedelta(hours=1)).isoformat()

    sst = marine.get("sea_surface_temperature")
    if sst is None:
        # Fall back to 2m air temp approximation if SST unavailable
        sst = weather.get("temperature_2m", 25.0)

    return {
        "latitude": lat,
        "longitude": lon,
        "temperature": sst,
        "wave_height": marine.get("wave_height"),
        "wave_period": marine.get("wave_period"),
        "swell_height": marine.get("swell_wave_height"),
        "wind_speed": weather.get("wind_speed_10m"),
        "wind_direction": weather.get("wind_direction_10m"),
        "precipitation": weather.get("precipitation"),
        "source": SOURCE_NAME,
        "fetched_at": now_iso,
        "expires_at": expires_iso,
        "license": LICENSE,
        "attribution": source_attribution(SOURCE_NAME, now_iso, LICENSE),
        "success": bool(marine or weather)
    }

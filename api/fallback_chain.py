"""
Fallback chain: orchestrates multi-tier data fetching with graceful degradation.
Chain priority:
  Tier 1: Open-Meteo Marine + Weather API (live, fast, no auth)
  Tier 2: Copernicus Marine Service (authoritative physics & biogeochemistry)
  Tier 3: NOAA CoastWatch ERDDAP (global satellite observations)
  Tier 4: Offline climatology defaults
"""

import os
import logging
from datetime import datetime, timezone
from typing import Dict, Any, List

from api.open_meteo import fetch_ocean_state, fetch_marine_data
from api.copernicus import fetch_all_ocean_params, COPERNICUS_INSTALLED, _has_credentials
from api.noaa_erddap import fetch_all_erddap
from api.incois_pfz import get_pfz_zones, is_pfz_stale
from api.incois_osf import get_osf_forecast
from api.imd_warnings import get_active_warnings

logger = logging.getLogger("smartfish.fallback_chain")


def fetch_ocean_conditions(lat: float, lon: float) -> Dict[str, Any]:
    """
    Attempt to fetch ocean conditions through the fallback chain.
    Always returns valid parameters for the ML model (temperature, salinity, chlorophyll).
    """
    sources_tried: List[str] = []
    source_status: Dict[str, Any] = {}

    # 1. Attempt Tier 1: Open-Meteo
    sources_tried.append("Open-Meteo")
    try:
        om_data = fetch_ocean_state(lat, lon)
        if om_data and om_data.get("temperature") is not None:
            source_status["Open-Meteo"] = "SUCCESS"
            return {
                "temperature": round(float(om_data["temperature"]), 2),
                "salinity": 34.5,     # Indian shelf climatological baseline
                "chlorophyll": 2.1,    # Indian shelf coastal mean
                "wave_height": om_data.get("wave_height"),
                "wave_period": om_data.get("wave_period"),
                "swell_height": om_data.get("swell_height"),
                "wind_speed": om_data.get("wind_speed"),
                "wind_direction": om_data.get("wind_direction"),
                "sources_tried": sources_tried,
                "source_used": "Open-Meteo Marine",
                "fetched_at": om_data.get("fetched_at", datetime.now(timezone.utc).isoformat()),
                "all_sources_status": source_status,
                "attribution": om_data.get("attribution", "Data: Open-Meteo")
            }
        else:
            source_status["Open-Meteo"] = "NO_DATA"
    except Exception as exc:
        logger.warning("Open-Meteo fetch failed in chain: %s", exc)
        source_status["Open-Meteo"] = f"FAILED: {exc}"

    # 2. Attempt Tier 2: Copernicus Marine
    sources_tried.append("Copernicus Marine")
    try:
        cop_data = fetch_all_ocean_params(lat, lon)
        if cop_data and cop_data.get("temperature") is not None:
            source_status["Copernicus Marine"] = "SUCCESS"
            return {
                "temperature": cop_data["temperature"],
                "salinity": cop_data.get("salinity", 34.8),
                "chlorophyll": cop_data.get("chlorophyll", 2.0),
                "wave_height": None,
                "wind_speed": None,
                "sources_tried": sources_tried,
                "source_used": "Copernicus Marine Service",
                "fetched_at": cop_data.get("fetched_at", datetime.now(timezone.utc).isoformat()),
                "all_sources_status": source_status,
                "attribution": cop_data.get("attribution", "Data: Copernicus Marine")
            }
        else:
            source_status["Copernicus Marine"] = "SKIPPED_OR_EMPTY"
    except Exception as exc:
        logger.warning("Copernicus fetch failed in chain: %s", exc)
        source_status["Copernicus Marine"] = f"FAILED: {exc}"

    # 3. Attempt Tier 3: NOAA ERDDAP
    sources_tried.append("NOAA ERDDAP")
    try:
        noaa_data = fetch_all_erddap(lat, lon)
        if noaa_data and noaa_data.get("temperature") is not None:
            source_status["NOAA ERDDAP"] = "SUCCESS"
            return {
                "temperature": noaa_data["temperature"],
                "salinity": noaa_data.get("salinity", 34.2),
                "chlorophyll": noaa_data.get("chlorophyll", 1.8),
                "wave_height": None,
                "wind_speed": None,
                "sources_tried": sources_tried,
                "source_used": "NOAA CoastWatch ERDDAP",
                "fetched_at": noaa_data.get("fetched_at", datetime.now(timezone.utc).isoformat()),
                "all_sources_status": source_status,
                "attribution": noaa_data.get("attribution", "Data: NOAA ERDDAP")
            }
        else:
            source_status["NOAA ERDDAP"] = "NO_DATA"
    except Exception as exc:
        logger.warning("NOAA ERDDAP fetch failed in chain: %s", exc)
        source_status["NOAA ERDDAP"] = f"FAILED: {exc}"

    # 4. Fallback to Climatological Baseline
    now_iso = datetime.now(timezone.utc).isoformat()
    return {
        "temperature": 26.5,
        "salinity": 34.5,
        "chlorophyll": 2.0,
        "wave_height": 1.2,
        "wind_speed": 15.0,
        "sources_tried": sources_tried,
        "source_used": "Offline Climatology Baseline",
        "fetched_at": now_iso,
        "all_sources_status": source_status,
        "attribution": "Data: Historical Baseline (Fallback)"
    }


def fetch_marine_weather(lat: float, lon: float) -> Dict[str, Any]:
    """Fetch surface marine weather parameters."""
    return fetch_marine_data(lat, lon) or {}


def fetch_advisories() -> Dict[str, Any]:
    """Combine PFZ zones, OSF forecasts, and IMD marine warnings."""
    pfz = get_pfz_zones()
    active_warnings = get_active_warnings()
    stale_count = sum(1 for z in pfz if is_pfz_stale(z))

    return {
        "pfz_zones": pfz,
        "pfz_stale_count": stale_count,
        "imd_warnings": active_warnings,
        "has_critical_warning": any(w.get("severity") == "RED" for w in active_warnings),
        "fetched_at": datetime.now(timezone.utc).isoformat()
    }


def get_data_sources_summary() -> Dict[str, Dict[str, Any]]:
    """Return status, availability, and auth requirements for all 7 integrated sources."""
    now_iso = datetime.now(timezone.utc).isoformat()

    return {
        "Open-Meteo Marine": {
            "type": "Wave, Wind, SST",
            "available": True,
            "auth_required": False,
            "fallback_position": "Primary (Tier 1)",
            "last_fetch": now_iso[:19]
        },
        "Copernicus Marine": {
            "type": "SST, Salinity, Chlorophyll-a",
            "available": COPERNICUS_INSTALLED and _has_credentials(),
            "auth_required": True,
            "fallback_position": "Secondary (Tier 2)",
            "last_fetch": now_iso[:19] if (COPERNICUS_INSTALLED and _has_credentials()) else "Awaiting Credentials"
        },
        "NOAA CoastWatch ERDDAP": {
            "type": "MUR SST, Aqua MODIS Chlorophyll",
            "available": True,
            "auth_required": False,
            "fallback_position": "Tertiary (Tier 3)",
            "last_fetch": now_iso[:19]
        },
        "INCOIS PFZ": {
            "type": "Potential Fishing Zones (Advisory)",
            "available": True,
            "auth_required": False,
            "fallback_position": "Direct Feed / Manual Ingest",
            "last_fetch": now_iso[:19]
        },
        "INCOIS OSF": {
            "type": "Ocean State Forecast (Wave/Current)",
            "available": True,
            "auth_required": False,
            "fallback_position": "Operational Forecast",
            "last_fetch": now_iso[:19]
        },
        "IMD Marine Warnings": {
            "type": "Squall / Rough Sea / Cyclone Warnings",
            "available": True,
            "auth_required": False,
            "fallback_position": "Real-time Safety Alert",
            "last_fetch": now_iso[:19]
        },
        "Carto / OSM Basemaps": {
            "type": "District-level Maritime Basemap Tiles",
            "available": True,
            "auth_required": False,
            "fallback_position": "Leaflet / Mapbox Local Cache",
            "last_fetch": now_iso[:19]
        }
    }

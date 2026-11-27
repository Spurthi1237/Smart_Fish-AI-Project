"""
API package for SmartFish_AI Phase 2.
Exposes interfaces for Open-Meteo, Copernicus Marine, INCOIS PFZ & OSF, IMD Warnings, and NOAA ERDDAP.
"""

from api.api_client import (
    resilient_get,
    get_cached,
    set_cache,
    freshness_label,
    source_attribution
)
from api.open_meteo import (
    fetch_marine_data,
    fetch_weather_data,
    fetch_ocean_state
)
from api.copernicus import (
    fetch_sst,
    fetch_chlorophyll,
    fetch_salinity,
    fetch_all_ocean_params
)
from api.incois_pfz import (
    get_pfz_zones,
    is_pfz_stale,
    SAMPLE_PFZ_DATA
)
from api.incois_osf import (
    fetch_osf_forecast,
    get_osf_forecast,
    format_osf_validity,
    SAMPLE_OSF_DATA
)
from api.imd_warnings import (
    fetch_marine_warnings,
    get_active_warnings,
    is_warning_active,
    format_warning_banner,
    SAMPLE_WARNING_DATA
)
from api.noaa_erddap import (
    fetch_sst_erddap,
    fetch_chlorophyll_erddap,
    fetch_all_erddap
)
from api.fallback_chain import (
    fetch_ocean_conditions,
    fetch_marine_weather,
    fetch_advisories,
    get_data_sources_summary
)

__all__ = [
    "resilient_get",
    "get_cached",
    "set_cache",
    "freshness_label",
    "source_attribution",
    "fetch_marine_data",
    "fetch_weather_data",
    "fetch_ocean_state",
    "fetch_sst",
    "fetch_chlorophyll",
    "fetch_salinity",
    "fetch_all_ocean_params",
    "get_pfz_zones",
    "is_pfz_stale",
    "SAMPLE_PFZ_DATA",
    "fetch_osf_forecast",
    "get_osf_forecast",
    "format_osf_validity",
    "SAMPLE_OSF_DATA",
    "fetch_marine_warnings",
    "get_active_warnings",
    "is_warning_active",
    "format_warning_banner",
    "SAMPLE_WARNING_DATA",
    "fetch_sst_erddap",
    "fetch_chlorophyll_erddap",
    "fetch_all_erddap",
    "fetch_ocean_conditions",
    "fetch_marine_weather",
    "fetch_advisories",
    "get_data_sources_summary",
]

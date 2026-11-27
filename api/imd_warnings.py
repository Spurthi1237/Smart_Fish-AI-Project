"""
A5: IMD (India Meteorological Department) Marine Warnings.
Parses active marine weather warnings, rough sea advisories, and cyclone alerts.
Suppresses warnings older than 12 hours.
"""

import os
import logging
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Any

from api.api_client import get_cached, set_cache, source_attribution

logger = logging.getLogger("smartfish.imd_warnings")

SOURCE_NAME = "IMD Marine Warnings"
LICENSE = "Government of India Open Data"

SAMPLE_WARNING_DATA: List[Dict[str, Any]] = [
    {
        "warning_id": "IMD-WARN-2026-081",
        "severity": "YELLOW",
        "region": "Tamil Nadu & Puducherry Coast",
        "description": "Squally weather with wind speed reaching 40-50 kmph gusting to 60 kmph likely over Southwest Bay of Bengal. Fishermen advised not to venture into deep sea.",
        "issued_at": (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat(),
        "expires_at": (datetime.now(timezone.utc) + timedelta(hours=10)).isoformat(),
        "is_demo": True
    },
    {
        "warning_id": "IMD-WARN-2026-082",
        "severity": "ORANGE",
        "region": "South Gujarat & North Maharashtra Coast",
        "description": "Rough to very rough sea conditions likely. Fishermen are advised to suspend operations in offshore sectors.",
        "issued_at": (datetime.now(timezone.utc) - timedelta(hours=4)).isoformat(),
        "expires_at": (datetime.now(timezone.utc) + timedelta(hours=8)).isoformat(),
        "is_demo": True
    }
]


def is_warning_active(warning: Dict[str, Any]) -> bool:
    """
    Returns True only if warning was issued < 12 hours ago
    and has not reached its expiration timestamp.
    """
    issued_str = warning.get("issued_at")
    if not issued_str:
        return False
    try:
        issued = datetime.fromisoformat(issued_str)
        if issued.tzinfo is None:
            issued = issued.replace(tzinfo=timezone.utc)
        age = datetime.now(timezone.utc) - issued
        if age > timedelta(hours=12):
            return False

        expires_str = warning.get("expires_at")
        if expires_str:
            expires = datetime.fromisoformat(expires_str)
            if expires.tzinfo is None:
                expires = expires.replace(tzinfo=timezone.utc)
            if datetime.now(timezone.utc) > expires:
                return False

        return True
    except Exception:
        return False


def fetch_marine_warnings(use_cache: bool = True) -> List[Dict[str, Any]]:
    """
    Fetch active marine warnings from IMD or cache.
    """
    cache_key = "imd_marine_warnings"
    if use_cache:
        cached = get_cached(cache_key, ttl_hours=3.0)
        if cached:
            return cached

    # In production, parses IMD public bulletin RSS/HTML.
    # For POC / hackathon demo mode, returns active sample warnings.
    active = [w for w in SAMPLE_WARNING_DATA if is_warning_active(w)]
    set_cache(cache_key, active)
    return active


def get_active_warnings(use_cache: bool = True) -> List[Dict[str, Any]]:
    """Safe getter returning only active warnings."""
    warnings = fetch_marine_warnings(use_cache=use_cache)
    return [w for w in warnings if is_warning_active(w)]


def format_warning_banner(warning: Dict[str, Any]) -> str:
    """Return an HTML snippet with color coding based on warning severity."""
    severity = warning.get("severity", "YELLOW").upper()
    bg_color = "#ff4444" if severity == "RED" else ("#ff8800" if severity == "ORANGE" else "#ffbb00")
    text_color = "#ffffff" if severity in ("RED", "ORANGE") else "#111111"

    return (
        f'<div style="background-color: {bg_color}; color: {text_color}; padding: 12px; '
        f'border-radius: 8px; margin-bottom: 10px; font-weight: 500;">'
        f'<strong>⚠️ IMD {severity} WARNING:</strong> {warning.get("region", "Coastal Waters")} — '
        f'{warning.get("description", "")}'
        f'</div>'
    )

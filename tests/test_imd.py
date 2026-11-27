"""
D1: Unit tests for IMD Marine Warnings client.
Validates active warning filtering, 12h freshness suppression, and banner rendering.
"""

from datetime import datetime, timezone, timedelta
from api.imd_warnings import (
    is_warning_active,
    format_warning_banner,
    get_active_warnings
)


def test_warning_active_filtering():
    """Verify that warnings older than 12h or past expiration are filtered out."""
    now = datetime.now(timezone.utc)

    active_warn = {
        "issued_at": (now - timedelta(hours=2)).isoformat(),
        "expires_at": (now + timedelta(hours=8)).isoformat()
    }
    old_warn = {
        "issued_at": (now - timedelta(hours=14)).isoformat(),
        "expires_at": (now + timedelta(hours=2)).isoformat()
    }
    expired_warn = {
        "issued_at": (now - timedelta(hours=4)).isoformat(),
        "expires_at": (now - timedelta(hours=1)).isoformat()
    }

    assert is_warning_active(active_warn) is True
    assert is_warning_active(old_warn) is False
    assert is_warning_active(expired_warn) is False


def test_format_warning_banner_colors():
    """Verify severity color-coding in warning banners."""
    red_banner = format_warning_banner({"severity": "RED", "region": "Goa", "description": "Gale wind"})
    orange_banner = format_warning_banner({"severity": "ORANGE", "region": "Kerala", "description": "High swell"})
    yellow_banner = format_warning_banner({"severity": "YELLOW", "region": "TN", "description": "Squall"})

    assert "#ff4444" in red_banner
    assert "#ff8800" in orange_banner
    assert "#ffbb00" in yellow_banner


def test_get_active_warnings():
    """Verify retrieval returns list of valid active warnings."""
    warnings = get_active_warnings(use_cache=False)
    assert isinstance(warnings, list)
    for w in warnings:
        assert is_warning_active(w) is True


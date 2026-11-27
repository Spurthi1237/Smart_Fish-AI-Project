"""
D5: Freshness tests.
Verifies that stale advisories (>12h) trigger warning flags,
and validates user-facing relative time freshness badges.
"""

from datetime import datetime, timezone, timedelta
from api.api_client import freshness_label
from api.incois_pfz import is_pfz_stale
from api.imd_warnings import is_warning_active


def test_freshness_label_formatting():
    """Verify relative age labels."""
    now = datetime.now(timezone.utc)

    just_now = now.isoformat()
    assert "Live" in freshness_label(just_now)

    one_hour_ago = (now - timedelta(hours=1, minutes=5)).isoformat()
    assert "Fresh (1h ago)" in freshness_label(one_hour_ago)

    fourteen_hours_ago = (now - timedelta(hours=14)).isoformat()
    assert "⚠️ Stale (14h ago)" in freshness_label(fourteen_hours_ago)

    two_days_ago = (now - timedelta(days=2)).isoformat()
    assert "⚠️ Stale (2d" in freshness_label(two_days_ago)


def test_stale_pfz_hides_fresh_guarantee():
    """Verify that PFZ older than 12h is detected as stale."""
    now = datetime.now(timezone.utc)
    stale_record = {"source_timestamp": (now - timedelta(hours=13)).isoformat()}
    assert is_pfz_stale(stale_record) is True


def test_stale_imd_warning_suppression():
    """Verify that warnings older than 12h are suppressed."""
    now = datetime.now(timezone.utc)
    stale_warn = {
        "issued_at": (now - timedelta(hours=12, minutes=30)).isoformat(),
        "expires_at": (now + timedelta(hours=2)).isoformat()
    }
    assert is_warning_active(stale_warn) is False


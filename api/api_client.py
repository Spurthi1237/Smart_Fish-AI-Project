"""
Shared API client infrastructure for SmartFish_AI.
Provides retry with exponential backoff, audit logging, response caching, and source attribution.
"""

import json
import os
import time
import hashlib
import logging
from datetime import datetime, timezone, timedelta

import requests

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE_DIR = os.path.join(BASE_DIR, "data", "cache")
AUDIT_LOG_PATH = os.path.join(CACHE_DIR, "audit_log.jsonl")

# Ensure cache directory exists on import
os.makedirs(CACHE_DIR, exist_ok=True)

logger = logging.getLogger("smartfish.api_client")

# ---------------------------------------------------------------------------
# Retry / backoff settings
# ---------------------------------------------------------------------------

MAX_RETRIES = 3
BACKOFF_DELAYS = [1, 2, 4]  # seconds between retries

# ---------------------------------------------------------------------------
# Audit logging
# ---------------------------------------------------------------------------


def _append_audit(entry: dict) -> None:
    """Append a single JSON-line entry to the audit log.

    Silently ignores write errors so that audit logging never breaks
    caller code.
    """
    try:
        with open(AUDIT_LOG_PATH, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, default=str) + "\n")
    except Exception as exc:  # noqa: BLE001
        logger.warning("Audit log write failed: %s", exc)


# ---------------------------------------------------------------------------
# Resilient HTTP GET
# ---------------------------------------------------------------------------


def resilient_get(
    url: str,
    params: dict | None = None,
    source_name: str = "unknown",
    timeout: int = 10,
) -> dict:
    """Perform an HTTP GET with retry + exponential backoff.

    Returns a standardised envelope dict regardless of success or failure::

        {
            "data": <parsed JSON or None>,
            "source": source_name,
            "fetched_at": "2024-01-15T12:00:00+00:00",
            "latency_ms": 123.4,
            "success": True,
            "error": None
        }
    """
    last_error: str | None = None
    http_status: int | None = None

    for attempt in range(MAX_RETRIES):
        start = time.monotonic()
        try:
            resp = requests.get(url, params=params, timeout=timeout)
            elapsed_ms = (time.monotonic() - start) * 1000
            http_status = resp.status_code
            resp.raise_for_status()
            data = resp.json()

            fetched_at = datetime.now(timezone.utc).isoformat()
            _append_audit(
                {
                    "source": source_name,
                    "url": url,
                    "timestamp": fetched_at,
                    "success": True,
                    "latency_ms": round(elapsed_ms, 2),
                    "http_status": http_status,
                    "error": None,
                }
            )
            return {
                "data": data,
                "source": source_name,
                "fetched_at": fetched_at,
                "latency_ms": round(elapsed_ms, 2),
                "success": True,
                "error": None,
            }

        except Exception as exc:  # noqa: BLE001
            elapsed_ms = (time.monotonic() - start) * 1000
            last_error = str(exc)
            logger.warning(
                "resilient_get attempt %d/%d for %s failed: %s",
                attempt + 1,
                MAX_RETRIES,
                source_name,
                last_error,
            )
            if attempt < MAX_RETRIES - 1:
                time.sleep(BACKOFF_DELAYS[attempt])

    # All retries exhausted
    fetched_at = datetime.now(timezone.utc).isoformat()
    _append_audit(
        {
            "source": source_name,
            "url": url,
            "timestamp": fetched_at,
            "success": False,
            "latency_ms": round(elapsed_ms, 2),
            "http_status": http_status,
            "error": last_error,
        }
    )
    return {
        "data": None,
        "source": source_name,
        "fetched_at": fetched_at,
        "latency_ms": round(elapsed_ms, 2),
        "success": False,
        "error": last_error,
    }


# ---------------------------------------------------------------------------
# Response caching  (JSON files in data/cache/)
# ---------------------------------------------------------------------------


def _cache_path(cache_key: str) -> str:
    """Return the filesystem path for a given cache key.

    The key is hashed to avoid filesystem-unfriendly characters.
    """
    safe_name = hashlib.sha256(cache_key.encode()).hexdigest()
    return os.path.join(CACHE_DIR, f"{safe_name}.json")


def get_cached(cache_key: str, ttl_hours: float = 1.0):
    """Return cached data if it exists and is younger than *ttl_hours*.

    Returns ``None`` when the cache misses or has expired.
    """
    path = _cache_path(cache_key)
    if not os.path.exists(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as fh:
            envelope = json.load(fh)
        cached_at = datetime.fromisoformat(envelope["cached_at"])
        age = datetime.now(timezone.utc) - cached_at
        if age < timedelta(hours=ttl_hours):
            logger.debug("Cache HIT for %s (age %s)", cache_key, age)
            return envelope["data"]
        logger.debug("Cache EXPIRED for %s (age %s)", cache_key, age)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Cache read error for %s: %s", cache_key, exc)
    return None


def set_cache(cache_key: str, data) -> None:
    """Persist *data* to the JSON cache under *cache_key*."""
    path = _cache_path(cache_key)
    try:
        envelope = {
            "cached_at": datetime.now(timezone.utc).isoformat(),
            "data": data,
        }
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(envelope, fh, default=str)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Cache write error for %s: %s", cache_key, exc)


# ---------------------------------------------------------------------------
# Freshness helpers
# ---------------------------------------------------------------------------


def freshness_label(fetched_at_iso: str) -> str:
    """Return a human-readable freshness string.

    Examples::

        "Live (2m ago)"
        "Fresh (1h ago)"
        "⚠️ Stale (13h ago)"
    """
    try:
        fetched_at = datetime.fromisoformat(fetched_at_iso)
        age = datetime.now(timezone.utc) - fetched_at
        total_seconds = age.total_seconds()

        if total_seconds < 0:
            return "Live (just now)"

        minutes = int(total_seconds // 60)
        hours = int(total_seconds // 3600)
        days = int(total_seconds // 86400)

        if total_seconds < 300:  # < 5 min
            return f"Live ({minutes}m ago)" if minutes > 0 else "Live (just now)"
        elif total_seconds < 3600:  # < 1 h
            return f"Fresh ({minutes}m ago)"
        elif total_seconds < 21600:  # < 6 h
            return f"Fresh ({hours}h ago)"
        elif days >= 1:
            return f"⚠️ Stale ({days}d {hours % 24}h ago)"
        else:
            return f"⚠️ Stale ({hours}h ago)"
    except Exception:  # noqa: BLE001
        return "⚠️ Unknown freshness"


# ---------------------------------------------------------------------------
# Source attribution
# ---------------------------------------------------------------------------


def source_attribution(
    source_name: str, fetched_at_iso: str, license_str: str
) -> str:
    """Return a formatted attribution string for display in UI / reports.

    Example::

        "Data: Open-Meteo · CC-BY 4.0 · Fresh (23m ago)"
    """
    freshness = freshness_label(fetched_at_iso)
    return f"Data: {source_name} · {license_str} · {freshness}"

"""
Shared pytest fixtures and test doubles for SmartFish_AI test suite.
"""

import os
import sys
import tempfile
import sqlite3
import pytest
import pandas as pd
from datetime import datetime, timezone, timedelta

# Ensure project root is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from core.observations import init_db


@pytest.fixture
def sample_pfz_zones():
    """Five representative PFZ zones along the Indian coastline."""
    now = datetime.now(timezone.utc)
    return [
        {
            "zone_id": "PFZ-TN-01",
            "region": "Chennai Coast",
            "lat_min": 12.95,
            "lat_max": 13.25,
            "lon_min": 80.20,
            "lon_max": 80.50,
            "species_hint": "Mackerel, Sardine",
            "source_timestamp": now.isoformat(),
            "validity_start": now.isoformat(),
            "validity_end": (now + timedelta(hours=10)).isoformat()
        },
        {
            "zone_id": "PFZ-TN-02",
            "region": "Nagapattinam",
            "lat_min": 10.60,
            "lat_max": 10.90,
            "lon_min": 79.90,
            "lon_max": 80.25,
            "species_hint": "Pomfret, Tuna",
            "source_timestamp": now.isoformat(),
            "validity_start": now.isoformat(),
            "validity_end": (now + timedelta(hours=10)).isoformat()
        },
        {
            "zone_id": "PFZ-KL-01",
            "region": "Kochi Coast",
            "lat_min": 9.80,
            "lat_max": 10.15,
            "lon_min": 75.90,
            "lon_max": 76.30,
            "species_hint": "Sardine",
            "source_timestamp": now.isoformat(),
            "validity_start": now.isoformat(),
            "validity_end": (now + timedelta(hours=10)).isoformat()
        },
        {
            "zone_id": "PFZ-KA-01",
            "region": "Mangalore",
            "lat_min": 12.75,
            "lat_max": 13.05,
            "lon_min": 74.60,
            "lon_max": 74.90,
            "species_hint": "Seer Fish",
            "source_timestamp": now.isoformat(),
            "validity_start": now.isoformat(),
            "validity_end": (now + timedelta(hours=10)).isoformat()
        },
        {
            "zone_id": "PFZ-AP-01",
            "region": "Visakhapatnam",
            "lat_min": 17.50,
            "lat_max": 17.85,
            "lon_min": 83.25,
            "lon_max": 83.65,
            "species_hint": "Ribbon Fish",
            "source_timestamp": now.isoformat(),
            "validity_start": now.isoformat(),
            "validity_end": (now + timedelta(hours=10)).isoformat()
        }
    ]


@pytest.fixture
def sample_predicted_zones():
    """Predicted hotspots with varying degrees of alignment with sample PFZ zones."""
    return pd.DataFrame([
        # Inside Chennai PFZ
        {"latitude": 13.08, "longitude": 80.28, "predicted_probability": 88.5, "temperature": 27.2, "salinity": 34.5, "chlorophyll": 2.8},
        # Inside Nagapattinam PFZ
        {"latitude": 10.75, "longitude": 80.05, "predicted_probability": 82.0, "temperature": 28.0, "salinity": 34.6, "chlorophyll": 2.2},
        # Within 15km of Mangalore PFZ
        {"latitude": 12.70, "longitude": 74.65, "predicted_probability": 76.5, "temperature": 26.5, "salinity": 34.2, "chlorophyll": 2.1},
        # Outside all PFZs (deep sea Bay of Bengal)
        {"latitude": 14.50, "longitude": 85.00, "predicted_probability": 65.0, "temperature": 29.1, "salinity": 33.8, "chlorophyll": 0.9},
        # Outside all PFZs (equatorial waters)
        {"latitude": 5.00, "longitude": 82.00, "predicted_probability": 55.0, "temperature": 29.5, "salinity": 34.0, "chlorophyll": 0.5},
    ])


@pytest.fixture
def tmp_db(tmp_path):
    """Creates a clean isolated SQLite database for testing."""
    db_file = str(tmp_path / "test_observations.db")
    init_db(db_file)
    yield db_file


@pytest.fixture
def mock_open_meteo_marine_response():
    """Mocked JSON envelope from Open-Meteo Marine API."""
    return {
        "current": {
            "wave_height": 1.4,
            "wave_direction": 220,
            "wave_period": 7.2,
            "swell_wave_height": 1.1,
            "swell_wave_period": 9.0,
            "sea_surface_temperature": 28.2
        }
    }


@pytest.fixture
def mock_open_meteo_weather_response():
    """Mocked JSON envelope from Open-Meteo Weather API."""
    return {
        "current": {
            "temperature_2m": 29.1,
            "wind_speed_10m": 16.5,
            "wind_direction_10m": 210,
            "precipitation": 0.0
        }
    }

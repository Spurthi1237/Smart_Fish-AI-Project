"""
D1 & B1: Tests for PFZ + ML Hotspot Prediction Fusion.
Validates spatial agreement metrics, boundary distance calculations,
and fusion visualization payloads.
"""

import pandas as pd
from core.fusion import (
    compute_agreement,
    create_fusion_map_data,
    get_fusion_summary,
    point_to_rect_distance
)


def test_point_to_rect_distance_inside_and_outside():
    """Verify distance computation to bounding box."""
    # Inside box (10.0 to 12.0 lat, 75.0 to 77.0 lon)
    assert point_to_rect_distance(11.0, 76.0, 10.0, 12.0, 75.0, 77.0) == 0.0

    # Outside box
    dist = point_to_rect_distance(13.0, 76.0, 10.0, 12.0, 75.0, 77.0)
    assert dist > 100.0  # ~111 km for 1 degree latitude


def test_compute_agreement_high_alignment(sample_pfz_zones):
    """Verify agreement calculation with predicted zones aligned with PFZ."""
    pred_df = pd.DataFrame([
        {"latitude": 13.05, "longitude": 80.30, "predicted_probability": 85.0},  # Inside Chennai PFZ
        {"latitude": 10.70, "longitude": 80.10, "predicted_probability": 80.0},  # Inside Nagapattinam PFZ
        {"latitude": 9.90, "longitude": 76.10, "predicted_probability": 78.0},   # Inside Kochi PFZ
        {"latitude": 20.00, "longitude": 90.00, "predicted_probability": 50.0},  # Remote
    ])

    agreement = compute_agreement(pred_df, sample_pfz_zones)
    assert agreement["total_predicted"] == 4
    assert agreement["aligned_count"] == 3
    assert agreement["agreement_pct"] == 75.0
    assert "3/4 zones aligned" in agreement["display_text"]


def test_compute_agreement_no_alignment():
    """Verify agreement calculation when no predicted hotspots overlap PFZs."""
    pred_df = pd.DataFrame([
        {"latitude": 0.0, "longitude": 0.0, "predicted_probability": 90.0}
    ])
    pfz = [{
        "zone_id": "P1", "lat_min": 10.0, "lat_max": 11.0,
        "lon_min": 75.0, "lon_max": 76.0, "species_hint": "Tuna"
    }]
    agreement = compute_agreement(pred_df, pfz)
    assert agreement["aligned_count"] == 0
    assert agreement["agreement_pct"] == 0.0


def test_create_fusion_map_data(sample_predicted_zones, sample_pfz_zones):
    """Verify generation of map layer payloads."""
    fusion_map = create_fusion_map_data(sample_predicted_zones, sample_pfz_zones)
    assert "predicted_points" in fusion_map
    assert "pfz_rectangles" in fusion_map
    assert "agreement_score" in fusion_map
    assert len(fusion_map["predicted_points"]) == len(sample_predicted_zones)
    assert len(fusion_map["pfz_rectangles"]) == len(sample_pfz_zones)


def test_fusion_summary_text():
    """Verify text summary for broadcast push."""
    agreement = {
        "aligned_count": 4,
        "total_predicted": 5,
        "agreement_pct": 80.0
    }
    summary = get_fusion_summary(agreement)
    assert "4/5 zones validated" in summary
    assert "80% alignment" in summary


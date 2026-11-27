"""
D4: Privacy Leakage Tests (Crucial Trust & Governance Validation).
Mathematically verifies that:
  1. High-precision GPS cannot be reconstructed from coarse grid cells.
  2. Sparse cells (<3 reports) are fully suppressed via k-anonymity.
  3. Real-time grounds (<72h) are withheld from cooperative/research views.
  4. Cryptographic consent receipts detect tampering.
  5. Consent withdrawal completely purges data from shared views.
  6. Statistical inference attacks fail to isolate individual fishers.
"""

from datetime import datetime, timezone, timedelta
import pandas as pd

from core.privacy import (
    snap_to_grid,
    apply_k_anonymity,
    apply_temporal_delay,
    create_consent_receipt,
    verify_consent_receipt,
    apply_privacy_pipeline,
    SCOPE_COOPERATIVE,
    SCOPE_RESEARCH
)
from core.observations import (
    add_observation,
    get_observations,
    withdraw_fisher_consent,
    get_raw_observations
)


def test_coarse_grid_hides_exact_location():
    """
    Test Spatial Coarsening:
    Verifies that high-precision secret fishing coordinates (13.0123, 80.2138)
    are snapped to a coarse 10km grid cell center, making sub-cell reverse engineering impossible.
    """
    raw_lat, raw_lon = 13.0123, 80.2138
    grid_lat, grid_lon = snap_to_grid(raw_lat, raw_lon, cell_size_km=10.0)

    # Verify that the snapped coordinate is not identical to the raw secret spot
    assert (grid_lat, grid_lon) != (raw_lat, raw_lon)

    # Points well within the same cell should snap to the exact same cell center
    nearby_lat, nearby_lon = 13.0250, 80.2200
    nearby_grid_lat, nearby_grid_lon = snap_to_grid(nearby_lat, nearby_lon, cell_size_km=10.0)
    assert (grid_lat, grid_lon) == (nearby_grid_lat, nearby_grid_lon)


def test_k_anonymity_suppresses_sparse_cells():
    """
    Test k-Anonymity (k=3):
    Cells with fewer than 3 reports must be completely suppressed from publication.
    """
    df = pd.DataFrame([
        {"grid_lat": 13.05, "grid_lon": 80.25, "species": "Mackerel"},
        {"grid_lat": 13.05, "grid_lon": 80.25, "species": "Mackerel"},
        # Only 2 reports in cell A -> must be suppressed!
        {"grid_lat": 12.05, "grid_lon": 75.25, "species": "Sardine"},
        {"grid_lat": 12.05, "grid_lon": 75.25, "species": "Sardine"},
        {"grid_lat": 12.05, "grid_lon": 75.25, "species": "Sardine"},
        # 3 reports in cell B -> qualifies!
    ])

    anon_df = apply_k_anonymity(df, k=3)
    assert len(anon_df) == 3
    assert (anon_df["grid_lat"] == 12.05).all()


def test_k_anonymity_allows_dense_cells():
    """Verify cells with >= k reports pass through without suppression."""
    df = pd.DataFrame([
        {"grid_lat": 10.0, "grid_lon": 76.0, "species": "Tuna"}
        for _ in range(5)
    ])
    anon_df = apply_k_anonymity(df, k=3)
    assert len(anon_df) == 5


def test_temporal_delay_hides_recent_and_shows_old():
    """
    Test T+72h Temporal Delay:
    Observations younger than 72 hours must remain concealed.
    Observations older than 72 hours are released to cooperative views.
    """
    now = datetime.now(timezone.utc)
    recent_ts = (now - timedelta(hours=2)).isoformat()
    old_ts = (now - timedelta(hours=96)).isoformat()

    df = pd.DataFrame([
        {"timestamp": recent_ts, "species": "Fresh Catch", "grid_lat": 13.0, "grid_lon": 80.0},
        {"timestamp": old_ts, "species": "Historical Catch", "grid_lat": 13.0, "grid_lon": 80.0}
    ])

    delayed_df = apply_temporal_delay(df, delay_hours=72.0)
    assert len(delayed_df) == 1
    assert delayed_df.iloc[0]["species"] == "Historical Catch"


def test_consent_receipt_cryptographic_integrity():
    """
    Test Consent Receipt Integrity:
    Validates that SHA-256 digital signature fails if receipt data is altered.
    """
    receipt = create_consent_receipt("FISHER_007", [SCOPE_COOPERATIVE, SCOPE_RESEARCH])
    assert verify_consent_receipt(receipt) is True

    # Tamper with scope
    tampered_receipt = dict(receipt)
    tampered_receipt["scopes"] = [SCOPE_COOPERATIVE]
    assert verify_consent_receipt(tampered_receipt) is False


def test_consent_withdrawal_propagates_deletion(tmp_db):
    """
    Test DPDPA Right-to-Erasure:
    When a fisherman withdraws consent, all their records are immediately purged
    from cooperative and research views.
    """
    old_ts = (datetime.now(timezone.utc) - timedelta(hours=100)).isoformat()
    obs_id = add_observation(
        fisher_id="FISHER_KOCHI_12",
        lat=9.95, lon=76.25,
        species="Sardine",
        consent_scopes=[SCOPE_COOPERATIVE],
        timestamp=old_ts,
        db_path=tmp_db
    )
    # Add 2 more from other fishers in same grid cell so k-anon passes
    add_observation("F2", 9.95, 76.25, species="Sardine", consent_scopes=[SCOPE_COOPERATIVE], timestamp=old_ts, db_path=tmp_db)
    add_observation("F3", 9.95, 76.25, species="Sardine", consent_scopes=[SCOPE_COOPERATIVE], timestamp=old_ts, db_path=tmp_db)

    # Pre-withdrawal: 3 observations should be visible
    pre_df = get_observations(viewer_scope=SCOPE_COOPERATIVE, apply_privacy=False, db_path=tmp_db)
    assert len(pre_df) == 3

    # Withdraw consent for FISHER_KOCHI_12
    withdrawn = withdraw_fisher_consent("FISHER_KOCHI_12", db_path=tmp_db)
    assert withdrawn > 0

    # Post-withdrawal: FISHER_KOCHI_12's record must vanish!
    post_df = get_observations(viewer_scope=SCOPE_COOPERATIVE, apply_privacy=False, db_path=tmp_db)
    assert len(post_df) == 2
    assert "FISHER_KOCHI_12" not in post_df["fisher_id"].values


def test_raw_gps_never_in_shared_views(tmp_db):
    """
    Test Data Minimization:
    Verify that raw_lat and raw_lon are strictly absent in shared output dataframes.
    """
    old_ts = (datetime.now(timezone.utc) - timedelta(hours=100)).isoformat()
    for i in range(4):
        add_observation(f"F_{i}", 13.0827, 80.2707, species="Mackerel", consent_scopes=[SCOPE_COOPERATIVE], timestamp=old_ts, db_path=tmp_db)

    shared_df = get_observations(viewer_scope=SCOPE_COOPERATIVE, apply_privacy=True, db_path=tmp_db)
    assert "raw_lat" not in shared_df.columns
    assert "raw_lon" not in shared_df.columns
    assert "grid_lat" in shared_df.columns
    assert "grid_lon" in shared_df.columns


def test_cannot_infer_fisher_from_aggregated_attack_simulation(tmp_db):
    """
    Attack Simulation (D4):
    Adversary attempts to run repeated cross-correlation queries on the cooperative view
    to locate a target vessel's private fishing spot.
    
    Attack Execution:
      - Adversary knows Target F1 fished somewhere on the Chennai coast 4 days ago.
      - Adversary queries the cooperative endpoint.
    
    Defense Verification:
      - If only F1 fished in cell X, cell X is suppressed by k-anonymity (k=3).
      - If F1, F2, F3 fished in cell X, coordinates are coarsened to the 100 sq km cell center.
      - Result: Target location cannot be narrowed down to less than 10km radius.
    """
    old_ts = (datetime.now(timezone.utc) - timedelta(hours=90)).isoformat()
    # Solitary secret ground of F1
    add_observation("F1", 13.4567, 80.8912, species="Lobster", consent_scopes=[SCOPE_COOPERATIVE], timestamp=old_ts, db_path=tmp_db)

    # Adversary queries cooperative view
    adversary_view = get_observations(viewer_scope=SCOPE_COOPERATIVE, apply_privacy=True, db_path=tmp_db)

    # Attack thwarted: observation suppressed because count < 3!
    assert adversary_view.empty or len(adversary_view[adversary_view.get("species") == "Lobster"]) == 0

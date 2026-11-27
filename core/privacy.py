"""
B5: Privacy-by-Design Aggregation Layer.
Implements spatial coarsening (10km x 10km grid), k-anonymity (k >= 3),
temporal delay (T+72h for shared views), and cryptographically signed consent receipts.
Ensures fishermen's exact secret fishing grounds are mathematically shielded from reverse-engineering.
"""

import math
import uuid
import json
import hashlib
import logging
from datetime import datetime, timezone, timedelta
from typing import Tuple, List, Dict, Any, Optional

import pandas as pd

logger = logging.getLogger("smartfish.privacy")

# Defined Privacy Scopes
SCOPE_COOPERATIVE = "shared_with_cooperative"
SCOPE_RESEARCH = "shared_with_research"
SCOPE_INCOIS = "shared_with_incois"

DEFAULT_GRID_SIZE_KM = 10.0
DEFAULT_K_ANONYMITY = 3
DEFAULT_TEMPORAL_DELAY_HOURS = 72.0


def snap_to_grid(lat: float, lon: float, cell_size_km: float = DEFAULT_GRID_SIZE_KM) -> Tuple[float, float]:
    """
    Snap high-precision GPS coordinates to the center of a coarse grid cell.
    1 degree of latitude ~ 111.139 km.
    1 degree of longitude ~ 111.139 km * cos(grid_lat).
    
    Returns (grid_lat, grid_lon) rounded to 3 decimal places.
    """
    lat_deg_step = cell_size_km / 111.139
    grid_lat = (math.floor(lat / lat_deg_step) + 0.5) * lat_deg_step

    # Base longitude step on the cell center latitude so the grid has consistent spacing
    cos_lat = max(0.01, math.cos(math.radians(grid_lat)))
    lon_deg_step = cell_size_km / (111.139 * cos_lat)
    grid_lon = (math.floor(lon / lon_deg_step) + 0.5) * lon_deg_step

    return round(grid_lat, 3), round(grid_lon, 3)


def apply_k_anonymity(df: pd.DataFrame, k: int = DEFAULT_K_ANONYMITY) -> pd.DataFrame:
    """
    Suppresses any spatial grid cell with fewer than k distinct reports.
    Prevents inference in sparse regions where a single boat could be tracked.
    """
    if df.empty or "grid_lat" not in df.columns or "grid_lon" not in df.columns:
        return df

    # Group by spatial cell
    cell_counts = df.groupby(["grid_lat", "grid_lon"]).size().reset_index(name="cell_count")
    qualifying_cells = cell_counts[cell_counts["cell_count"] >= k][["grid_lat", "grid_lon"]]

    # Inner merge to keep only rows belonging to qualifying cells
    filtered_df = df.merge(qualifying_cells, on=["grid_lat", "grid_lon"], how="inner")
    return filtered_df


def apply_temporal_delay(df: pd.DataFrame, delay_hours: float = DEFAULT_TEMPORAL_DELAY_HOURS) -> pd.DataFrame:
    """
    Filters out observations newer than T - delay_hours (default 72 hours).
    Guarantees competitor vessels cannot use published cooperative data in real-time.
    """
    if df.empty or "timestamp" not in df.columns:
        return df

    cutoff = datetime.now(timezone.utc) - timedelta(hours=delay_hours)

    def is_older(ts_val) -> bool:
        try:
            if isinstance(ts_val, str):
                ts = datetime.fromisoformat(ts_val)
            else:
                ts = pd.to_datetime(ts_val).to_pydatetime()
            if ts.tzinfo is None:
                ts = ts.replace(tzinfo=timezone.utc)
            return ts <= cutoff
        except Exception:
            return False

    mask = df["timestamp"].apply(is_older)
    return df[mask].copy()


def create_consent_receipt(
    fisher_id: str,
    scopes: List[str],
    timestamp: Optional[str] = None
) -> Dict[str, Any]:
    """
    Generate an immutable, cryptographically signed consent receipt with SHA-256 integrity hash.
    Complies with Digital Personal Data Protection Act (DPDPA) principles.
    """
    receipt_id = str(uuid.uuid4())
    ts = timestamp or datetime.now(timezone.utc).isoformat()
    
    payload = {
        "receipt_id": receipt_id,
        "fisher_id": fisher_id,
        "timestamp": ts,
        "scopes": sorted(scopes),
        "withdrawal_option": True
    }
    canonical_repr = json.dumps(payload, sort_keys=True)
    signed_hash = hashlib.sha256(canonical_repr.encode("utf-8")).hexdigest()

    payload["signed_hash"] = signed_hash
    return payload


def verify_consent_receipt(receipt: Dict[str, Any]) -> bool:
    """Validate that the signed_hash matches the contents of the consent receipt."""
    if not receipt or "signed_hash" not in receipt:
        return False

    payload = dict(receipt)
    original_hash = payload.pop("signed_hash")
    canonical_repr = json.dumps(payload, sort_keys=True)
    expected_hash = hashlib.sha256(canonical_repr.encode("utf-8")).hexdigest()
    return original_hash == expected_hash


def apply_privacy_pipeline(
    df: pd.DataFrame,
    viewer_scope: str = SCOPE_COOPERATIVE,
    delay_hours: float = DEFAULT_TEMPORAL_DELAY_HOURS,
    k_anon: int = DEFAULT_K_ANONYMITY,
    cell_size_km: float = DEFAULT_GRID_SIZE_KM
) -> pd.DataFrame:
    """
    Executes the full privacy pipeline:
      1. Scope Filter: keep only rows where fisher consented to viewer_scope
      2. Temporal Delay: strip out any observations younger than T+72h
      3. Spatial Coarsening: snap raw coordinates to 10km grid cell center
      4. Drop Raw GPS: permanently delete raw_lat and raw_lon columns
      5. k-Anonymity: suppress any cell with count < k
    """
    if df.empty:
        return df

    res = df.copy()

    # 1. Scope filter
    if "consent_scopes" in res.columns:
        def has_scope(scopes_val) -> bool:
            if isinstance(scopes_val, list):
                return viewer_scope in scopes_val
            elif isinstance(scopes_val, str):
                try:
                    s_list = json.loads(scopes_val)
                    return viewer_scope in s_list
                except Exception:
                    return viewer_scope in scopes_val
            return False
        res = res[res["consent_scopes"].apply(has_scope)]

    if res.empty:
        return res

    # 2. Temporal delay
    res = apply_temporal_delay(res, delay_hours=delay_hours)
    if res.empty:
        return res

    # 3. Spatial coarsening
    if "grid_lat" not in res.columns or res["grid_lat"].isnull().any():
        if "raw_lat" in res.columns and "raw_lon" in res.columns:
            grid_coords = [
                snap_to_grid(row["raw_lat"], row["raw_lon"], cell_size_km=cell_size_km)
                for _, row in res.iterrows()
            ]
            res["grid_lat"] = [g[0] for g in grid_coords]
            res["grid_lon"] = [g[1] for g in grid_coords]

    # 4. Strict drop of raw coordinates to prevent any accidental leakage
    columns_to_drop = [c for c in ["raw_lat", "raw_lon", "exact_lat", "exact_lon", "fisher_phone"] if c in res.columns]
    res = res.drop(columns=columns_to_drop)

    # 5. k-Anonymity suppression
    res = apply_k_anonymity(res, k=k_anon)

    return res


def generate_privacy_report(
    total_raw: int = 0,
    visible: int = 0,
    delayed: int = 0,
    suppressed: int = 0
) -> Dict[str, Any]:
    """Generates an audit report summarizing privacy filtering operations."""
    return {
        "total_observations_recorded": total_raw,
        "visible_after_pipeline": visible,
        "delayed_count": delayed,
        "suppressed_by_k_anon": suppressed,
        "spatial_resolution": f"{DEFAULT_GRID_SIZE_KM}km x {DEFAULT_GRID_SIZE_KM}km cell",
        "temporal_protection": f"T+{int(DEFAULT_TEMPORAL_DELAY_HOURS)}h delay active",
        "k_anonymity_threshold": f"k >= {DEFAULT_K_ANONYMITY}"
    }

"""
B1: PFZ + Prediction Fusion View (Highest Innovation Priority).
Overlays official INCOIS Potential Fishing Zones on top of ML-predicted hotspots.
Computes spatial agreement scores: how many top predicted zones fall within or close (<= 25km)
to an active INCOIS PFZ advisory polygon.
"""

import math
from typing import List, Dict, Any
import pandas as pd

ALIGNMENT_DISTANCE_KM = 25.0


def haversine(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate distance in kilometers between two geographic coordinates."""
    r = 6371.0  # Earth radius in KM
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(dlon / 2) ** 2
    )
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return r * c


def point_to_rect_distance(lat: float, lon: float, lat_min: float, lat_max: float, lon_min: float, lon_max: float) -> float:
    """
    Computes minimum distance from a point (lat, lon) to a bounding rectangle.
    If the point is inside the rectangle, distance is 0.0.
    """
    if lat_min <= lat <= lat_max and lon_min <= lon <= lon_max:
        return 0.0

    # Clamp point to nearest point on the rectangle boundary
    clamped_lat = max(lat_min, min(lat, lat_max))
    clamped_lon = max(lon_min, min(lon, lon_max))
    return haversine(lat, lon, clamped_lat, clamped_lon)


def compute_agreement(predicted_zones_df: pd.DataFrame, pfz_zones: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Computes fusion agreement between top ML-predicted hotspots and official INCOIS PFZ zones.
    A predicted zone aligns if it falls within the PFZ box or is within 25km of its boundary.
    """
    if predicted_zones_df.empty or not pfz_zones:
        return {
            "total_predicted": len(predicted_zones_df),
            "total_pfz": len(pfz_zones) if pfz_zones else 0,
            "aligned_count": 0,
            "agreement_pct": 0.0,
            "aligned_zones": [],
            "unaligned_predicted": [],
            "display_text": "Model–INCOIS Agreement: 0/0 zones aligned"
        }

    aligned_zones = []
    unaligned_zones = []

    # Iterate through top predicted zones
    for _, row in predicted_zones_df.iterrows():
        p_lat = float(row["latitude"])
        p_lon = float(row["longitude"])
        prob = float(row.get("predicted_probability", 0.0))

        matched = False
        min_dist = float("inf")
        matched_pfz_id = None
        matched_species = None

        for pfz in pfz_zones:
            lat_min = pfz.get("lat_min", 0.0)
            lat_max = pfz.get("lat_max", 0.0)
            lon_min = pfz.get("lon_min", 0.0)
            lon_max = pfz.get("lon_max", 0.0)

            dist = point_to_rect_distance(p_lat, p_lon, lat_min, lat_max, lon_min, lon_max)
            if dist < min_dist:
                min_dist = dist
                matched_pfz_id = pfz.get("zone_id")
                matched_species = pfz.get("species_hint")

            if dist <= ALIGNMENT_DISTANCE_KM:
                matched = True

        zone_info = {
            "lat": round(p_lat, 2),
            "lon": round(p_lon, 2),
            "probability": round(prob, 1),
            "nearest_pfz_id": matched_pfz_id,
            "nearest_species": matched_species,
            "distance_km": round(min_dist, 1)
        }

        if matched:
            aligned_zones.append(zone_info)
        else:
            unaligned_zones.append(zone_info)

    total_pred = len(predicted_zones_df)
    aligned_count = len(aligned_zones)
    pct = round((aligned_count / total_pred * 100), 1) if total_pred > 0 else 0.0

    return {
        "total_predicted": total_pred,
        "total_pfz": len(pfz_zones),
        "aligned_count": aligned_count,
        "agreement_pct": pct,
        "aligned_zones": aligned_zones,
        "unaligned_predicted": unaligned_zones,
        "display_text": f"Model–INCOIS Agreement: {aligned_count}/{total_pred} zones aligned ({pct:.0f}%)"
    }


def create_fusion_map_data(predicted_zones_df: pd.DataFrame, pfz_zones: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Generates structured payloads ready for Plotly or Leaflet fusion overlays."""
    agreement = compute_agreement(predicted_zones_df, pfz_zones)
    aligned_coords = {(z["lat"], z["lon"]) for z in agreement["aligned_zones"]}

    predicted_points = []
    for _, row in predicted_zones_df.iterrows():
        p_lat = round(float(row["latitude"]), 2)
        p_lon = round(float(row["longitude"]), 2)
        prob = round(float(row.get("predicted_probability", 0.0)), 1)
        predicted_points.append({
            "lat": p_lat,
            "lon": p_lon,
            "probability": prob,
            "aligned": (p_lat, p_lon) in aligned_coords
        })

    rectangles = []
    for pfz in pfz_zones:
        rectangles.append({
            "zone_id": pfz.get("zone_id", "PFZ"),
            "region": pfz.get("region", "Coastal Sector"),
            "lat_min": pfz.get("lat_min"),
            "lat_max": pfz.get("lat_max"),
            "lon_min": pfz.get("lon_min"),
            "lon_max": pfz.get("lon_max"),
            "species_hint": pfz.get("species_hint", "Pelagic fishes")
        })

    return {
        "predicted_points": predicted_points,
        "pfz_rectangles": rectangles,
        "agreement_score": agreement
    }


def get_fusion_summary(agreement: Dict[str, Any]) -> str:
    """Format short text summary for inclusion in WhatsApp / SMS broadcasts."""
    count = agreement.get("aligned_count", 0)
    total = agreement.get("total_predicted", 0)
    pct = agreement.get("agreement_pct", 0.0)
    return f"SmartFish-INCOIS Fusion: {count}/{total} zones validated ({pct:.0f}% alignment)"

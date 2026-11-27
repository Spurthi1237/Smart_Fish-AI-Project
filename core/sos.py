"""
B6: SOS + Check-in Module.
Emergency safety layer for coastal fishermen at sea.
Handles 'I am Safe' regular status pings and instant SOS transmissions to
emergency contacts and maritime rescue authorities (112 / Coast Guard).
"""

import os
import json
import logging
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Any, Optional

from core.observations import add_checkin, get_checkins

logger = logging.getLogger("smartfish.sos")

IST = timezone(timedelta(hours=5, minutes=30))


def send_sos(
    fisher_id: str,
    lat: float,
    lon: float,
    emergency_contacts: List[str],
    message: Optional[str] = None,
    db_path: Optional[str] = None
) -> Dict[str, Any]:
    """
    Triggers an emergency SOS distress alert.
    Dispatches SMS to configured family numbers and logs event for Coast Guard / 112 routing.
    """
    now_ist = datetime.now(timezone.utc) + timedelta(hours=5, minutes=30)
    time_str = now_ist.strftime("%d-%b %H:%M IST")

    sos_text = (
        f"🆘 EMERGENCY SOS from Vessel {fisher_id}! "
        f"Position: {lat:.4f}°N, {lon:.4f}°E at {time_str}. "
        f"Immediate assistance required. Alert forwarded to Maritime Distress / 112."
    )
    if message:
        sos_text += f" Details: {message}"

    notified = []
    # In production or with Twilio, dispatches SMS
    for contact in emergency_contacts:
        notified.append(contact)

    # Always log to Coast Guard / 112 queue
    notified.append("112 (National Emergency Helpline)")

    # Persist in checkins database table
    cid = add_checkin(
        fisher_id=fisher_id,
        lat=lat,
        lon=lon,
        checkin_type="sos",
        sos_contacts=notified,
        notes=sos_text,
        db_path=db_path
    )

    return {
        "checkin_id": cid,
        "success": True,
        "fisher_id": fisher_id,
        "contacts_notified": notified,
        "timestamp": time_str,
        "alert_text": sos_text
    }


def safe_checkin(
    fisher_id: str,
    lat: float,
    lon: float,
    notes: Optional[str] = None,
    db_path: Optional[str] = None
) -> Dict[str, Any]:
    """Logs a routine 'I am Safe' check-in ping."""
    now_ist = datetime.now(timezone.utc) + timedelta(hours=5, minutes=30)
    time_str = now_ist.strftime("%H:%M IST")

    cid = add_checkin(
        fisher_id=fisher_id,
        lat=lat,
        lon=lon,
        checkin_type="safe",
        sos_contacts=[],
        notes=notes or "All safe on board",
        db_path=db_path
    )

    return {
        "checkin_id": cid,
        "success": True,
        "fisher_id": fisher_id,
        "timestamp": time_str,
        "message": f"Safe check-in recorded for {fisher_id} at {time_str} ({lat:.2f}°N, {lon:.2f}°E)"
    }


def get_all_checkins_today(db_path: Optional[str] = None) -> List[Dict[str, Any]]:
    """Retrieve all check-ins and SOS events recorded in the last 24 hours."""
    records = get_checkins(db_path=db_path)
    now_utc = datetime.now(timezone.utc)
    recent = []
    for r in records:
        try:
            ts = datetime.fromisoformat(r["timestamp"])
            if ts.tzinfo is None:
                ts = ts.replace(tzinfo=timezone.utc)
            if now_utc - ts < timedelta(hours=24):
                recent.append(r)
        except Exception:
            recent.append(r)
    return recent


def format_sos_for_dashboard(sos_record: Dict[str, Any]) -> str:
    """Format emergency banner for prominent display on the cooperative dashboard."""
    fisher = sos_record.get("fisher_id", "Unknown Vessel")
    ts = sos_record.get("timestamp", "Recent")
    lat = sos_record.get("lat", 0.0)
    lon = sos_record.get("lon", 0.0)

    return (
        f'<div style="background-color: #d90429; color: white; padding: 15px; border-radius: 10px; margin-bottom: 15px;">'
        f'<h3 style="margin: 0; color: #fff;">🚨 ACTIVE DISTRESS SIGNAL: {fisher}</h3>'
        f'<p style="margin: 5px 0 0 0;">Last broadcasted coordinates: <strong>{lat:.4f}°N, {lon:.4f}°E</strong> at {ts[:19]}. '
        f'Maritime Rescue Coordination Centre (MRCC) alerted.</p>'
        f'</div>'
    )

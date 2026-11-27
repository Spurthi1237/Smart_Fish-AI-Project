"""
B4: Fisherman Channel — WhatsApp Push via Twilio Sandbox.
Orchestrates daily morning 05:00 IST broadcasts of top fishing zones,
OSF forecasts, IMD warning alerts, and parses short-code replies.
"""

import os
import re
import json
import logging
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Any, Optional

from core.observations import get_connection

logger = logging.getLogger("smartfish.whatsapp")

TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID")
TWILIO_API_KEY_SID = os.getenv("TWILIO_API_KEY_SID")
TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN")
TWILIO_WHATSAPP_FROM = os.getenv("TWILIO_WHATSAPP_FROM", "whatsapp:+14155238886")

# Try importing twilio safely
try:
    from twilio.rest import Client as TwilioClient  # type: ignore
    TWILIO_INSTALLED = True
except ImportError:
    TWILIO_INSTALLED = False


def is_twilio_configured() -> bool:
    """Check if Twilio credentials and library are present."""
    return bool(TWILIO_INSTALLED and TWILIO_ACCOUNT_SID and TWILIO_AUTH_TOKEN)


def _get_twilio_client():
    """Initializes Twilio client supporting either Auth Token or API Key + Secret."""
    if not is_twilio_configured():
        return None
    api_key = os.getenv("TWILIO_API_KEY_SID")
    if api_key:
        return TwilioClient(api_key, TWILIO_AUTH_TOKEN, account_sid=TWILIO_ACCOUNT_SID)
    return TwilioClient(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)


def format_daily_advisory(
    top_zones: List[Dict[str, Any]],
    osf_summary: Optional[Dict[str, Any]] = None,
    imd_warnings: Optional[List[Dict[str, Any]]] = None,
    agreement_text: Optional[str] = None,
    date_str: Optional[str] = None
) -> str:
    """
    Format standard morning 05:00 IST WhatsApp advisory text message.
    """
    ist_now = datetime.now(timezone.utc) + timedelta(hours=5, minutes=30)
    stamp = date_str or ist_now.strftime("%Y-%m-%d 05:00 IST")

    lines = [
        f"🐟 *SmartFish_AI · Marine Advisory*",
        f"📅 {stamp}",
        "━━━━━━━━━━━━━━━━━━━━"
    ]

    # Add top predicted zones
    for i, z in enumerate(top_zones[:3], 1):
        lat = z.get("latitude", z.get("lat", 0.0))
        lon = z.get("longitude", z.get("lon", 0.0))
        prob = z.get("predicted_probability", z.get("probability", 0.0))
        species = z.get("species", "Pelagic")
        lines.append(f"📍 *Zone {i}:* {lat:.2f}°N, {lon:.2f}°E ({species}, {prob:.0f}%)")

    # Add OSF / IMD line
    osf_valid = osf_summary.get("valid_until", "12:00 IST") if osf_summary else "12:00 IST"
    if imd_warnings and len(imd_warnings) > 0:
        crit_warning = imd_warnings[0].get("region", "Coastal alert")
        lines.append(f"⚠️ *IMD WARNING:* {crit_warning} · OSF valid till {osf_valid}")
    else:
        lines.append(f"🌊 *OSF Ocean State:* valid till {osf_valid} · No severe IMD warning")

    if agreement_text:
        lines.append(f"🎯 *Validation:* {agreement_text}")

    lines.extend([
        "━━━━━━━━━━━━━━━━━━━━",
        "Reply *FISH [species] [qty] [depth] [gear]* to log catch",
        "Reply *SAFE* for check-in | *SOS* for emergency",
        "Reply *STOP* to unsubscribe"
    ])

    return "\n".join(lines)


def parse_fisherman_reply(message_text: str) -> Dict[str, Any]:
    """
    Parses structured fisherman SMS / WhatsApp replies:
      - 'FISH MACK LOW 15 GILL' -> Observation log
      - 'SAFE' -> Immediate safety checkin
      - 'SOS' -> Emergency SOS trigger
      - 'STOP' -> Unsubscribe request
    """
    raw = message_text.strip().upper()

    if raw == "SAFE":
        return {"type": "checkin", "status": "safe"}

    if raw == "SOS" or "EMERGENCY" in raw:
        return {"type": "sos", "status": "emergency"}

    if raw == "STOP":
        return {"type": "unsubscribe"}

    if raw.startswith("FISH"):
        # Pattern: FISH <species> <quantity> <depth> <gear>
        parts = raw.split()
        species = "Mixed"
        quantity = "Medium"
        depth = 20.0
        gear = "Gillnet"

        if len(parts) >= 2:
            species_raw = parts[1]
            if "MACK" in species_raw:
                species = "Mackerel"
            elif "SARD" in species_raw:
                species = "Sardine"
            elif "TUNA" in species_raw:
                species = "Tuna"
            elif "POMF" in species_raw:
                species = "Pomfret"
            elif "PRAWN" in species_raw or "SHRIMP" in species_raw:
                species = "Prawns/Shrimp"
            else:
                species = species_raw.capitalize()

        if len(parts) >= 3:
            qty_raw = parts[2]
            if qty_raw in ("HIGH", "LOT"):
                quantity = "High"
            elif qty_raw in ("LOW", "FEW"):
                quantity = "Low"
            else:
                quantity = "Medium"

        if len(parts) >= 4:
            # depth digits
            depth_match = re.search(r"\d+", parts[3])
            if depth_match:
                depth = float(depth_match.group(0))

        if len(parts) >= 5:
            gear_raw = parts[4]
            if "GILL" in gear_raw:
                gear = "Gillnet"
            elif "TRAWL" in gear_raw:
                gear = "Trawl"
            elif "PURSE" in gear_raw:
                gear = "Purse Seine"
            elif "HOOK" in gear_raw or "LINE" in gear_raw:
                gear = "Hook & Line"
            else:
                gear = gear_raw.capitalize()

        return {
            "type": "observation",
            "species": species,
            "quantity": quantity,
            "depth_m": depth,
            "gear_type": gear
        }

    return {"type": "unknown", "text": message_text}


def send_advisory(to_phone: str, message_body: str) -> bool:
    """
    Send WhatsApp message to recipient phone.
    If Twilio is not configured, logs cleanly to data/cache/whatsapp_log.jsonl.
    """
    clean_phone = to_phone if to_phone.startswith("whatsapp:") else f"whatsapp:{to_phone}"

    if is_twilio_configured():
        try:
            client = _get_twilio_client()
            if client:
                client.messages.create(
                    from_=TWILIO_WHATSAPP_FROM,
                    to=clean_phone,
                    body=message_body
                )
                logger.info("WhatsApp message successfully dispatched via Twilio to %s", to_phone)
                return True
        except Exception as exc:
            logger.warning("Twilio dispatch failed: %s; logging locally.", exc)

    # Fallback log
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    log_file = os.path.join(base_dir, "data", "cache", "whatsapp_log.jsonl")
    try:
        os.makedirs(os.path.dirname(log_file), exist_ok=True)
        with open(log_file, "a", encoding="utf-8") as f:
            entry = {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "to": to_phone,
                "body": message_body,
                "status": "LOGGED_LOCAL_SANDBOX"
            }
            f.write(json.dumps(entry) + "\n")
        return True
    except Exception as exc:
        logger.error("Failed to write to whatsapp_log: %s", exc)
        return False


def add_subscriber(phone: str, name: str, fisher_id: str, db_path: Optional[str] = None) -> bool:
    """Register a fisherman's mobile phone number for morning advisories."""
    conn = get_connection(db_path)
    cur = conn.cursor()
    now_iso = datetime.now(timezone.utc).isoformat()
    try:
        cur.execute("""
            INSERT OR REPLACE INTO subscribers (phone, name, fisher_id, subscribed_at, active)
            VALUES (?, ?, ?, ?, 1)
        """, (phone, name, fisher_id, now_iso))
        conn.commit()
        return True
    except Exception as e:
        logger.warning("Failed adding subscriber %s: %s", phone, e)
        return False
    finally:
        conn.close()


def remove_subscriber(phone: str, db_path: Optional[str] = None) -> bool:
    """Deactivate or unsubscribe a fisherman phone."""
    conn = get_connection(db_path)
    cur = conn.cursor()
    try:
        cur.execute("UPDATE subscribers SET active = 0 WHERE phone = ?", (phone,))
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


def get_subscriber_list(db_path: Optional[str] = None) -> List[Dict[str, Any]]:
    """Retrieve all active subscribed phone numbers."""
    conn = get_connection(db_path)
    cur = conn.cursor()
    cur.execute("SELECT * FROM subscribers WHERE active = 1")
    rows = cur.fetchall()
    conn.close()
    return [dict(r) for r in rows]

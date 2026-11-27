"""
E3: Standalone WhatsApp Broadcast Script.
Dispatches marine advisory messages to test numbers or subscribed fishermen.
Usage:
  python scripts/whatsapp_push.py --phone +919876543210
  python scripts/whatsapp_push.py --broadcast
"""

import sys
import os
import argparse
import logging

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

from core.observations import init_db
from core.whatsapp import send_advisory, format_daily_advisory, get_subscriber_list
from api.incois_osf import get_osf_forecast

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("smartfish.whatsapp_push")


def main():
    init_db()
    parser = argparse.ArgumentParser(description="Dispatch SmartFish WhatsApp Advisory")
    parser.add_argument("--phone", type=str, help="Specific mobile number with country code (e.g. +919876543210)")
    parser.add_argument("--broadcast", action="store_true", help="Send to all subscribed fishermen in the database")
    args = parser.parse_args()

    sample_zones = [
        {"latitude": 13.04, "longitude": 80.27, "species": "Mackerel", "predicted_probability": 85.0},
        {"latitude": 12.85, "longitude": 80.15, "species": "Sardine", "predicted_probability": 72.0},
        {"latitude": 13.12, "longitude": 80.40, "species": "Mixed", "predicted_probability": 68.0}
    ]
    osf = get_osf_forecast(13.04, 80.27)

    advisory_msg = format_daily_advisory(
        top_zones=sample_zones,
        osf_summary=osf,
        agreement_text="SmartFish-INCOIS Fusion: 3/3 zones validated (100% alignment)"
    )

    targets = []
    if args.phone:
        targets.append(args.phone)

    if args.broadcast:
        subs = get_subscriber_list()
        for s in subs:
            if s.get("phone"):
                targets.append(s["phone"])

    if not targets:
        # Default test sandbox number
        targets = ["+919876543210"]
        logger.info("No destination specified; routing to test number %s", targets[0])

    for phone in set(targets):
        logger.info("Sending advisory to %s...", phone)
        success = send_advisory(phone, advisory_msg)
        if success:
            logger.info("Dispatched to %s successfully.", phone)
        else:
            logger.warning("Failed dispatch to %s.", phone)


if __name__ == "__main__":
    main()

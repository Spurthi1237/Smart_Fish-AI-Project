"""
Observation data model and SQLite persistence layer for SmartFish_AI.
Privacy-first: raw GPS is strictly quarantined. Public / cooperative queries
pass through the core.privacy pipeline before leaving this boundary.
"""

import os
import uuid
import json
import sqlite3
import logging
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any

import pandas as pd

from core.privacy import (
    snap_to_grid,
    create_consent_receipt,
    apply_privacy_pipeline,
    SCOPE_COOPERATIVE
)

logger = logging.getLogger("smartfish.observations")

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_DB_PATH = os.path.join(BASE_DIR, "data", "observations.db")


def get_connection(db_path: Optional[str] = None) -> sqlite3.Connection:
    """Return an active connection to the SQLite database."""
    target_path = db_path or DEFAULT_DB_PATH
    os.makedirs(os.path.dirname(target_path), exist_ok=True)
    conn = sqlite3.connect(target_path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: Optional[str] = None) -> None:
    """Initialize SQLite database tables if they do not exist."""
    conn = get_connection(db_path)
    cur = conn.cursor()

    cur.execute("""
    CREATE TABLE IF NOT EXISTS observations (
        id TEXT PRIMARY KEY,
        fisher_id TEXT NOT NULL,
        timestamp TEXT NOT NULL,
        raw_lat REAL NOT NULL,
        raw_lon REAL NOT NULL,
        grid_lat REAL NOT NULL,
        grid_lon REAL NOT NULL,
        species TEXT,
        quantity TEXT,
        depth_m REAL,
        gear_type TEXT,
        notes TEXT,
        consent_receipt_id TEXT,
        consent_scopes TEXT,
        sighting_type TEXT,
        sighting_notes TEXT,
        source TEXT DEFAULT 'manual',
        synced INTEGER DEFAULT 1,
        created_at TEXT NOT NULL
    );
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS consent_receipts (
        id TEXT PRIMARY KEY,
        fisher_id TEXT NOT NULL,
        scopes TEXT NOT NULL,
        signed_hash TEXT NOT NULL,
        created_at TEXT NOT NULL,
        withdrawn INTEGER DEFAULT 0,
        withdrawn_at TEXT
    );
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS checkins (
        id TEXT PRIMARY KEY,
        fisher_id TEXT NOT NULL,
        lat REAL,
        lon REAL,
        timestamp TEXT NOT NULL,
        type TEXT NOT NULL,
        sos_contacts_notified TEXT,
        notes TEXT
    );
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS subscribers (
        phone TEXT PRIMARY KEY,
        name TEXT,
        fisher_id TEXT,
        subscribed_at TEXT,
        active INTEGER DEFAULT 1
    );
    """)

    conn.commit()
    conn.close()


def add_observation(
    fisher_id: str,
    lat: float,
    lon: float,
    species: Optional[str] = None,
    quantity: Optional[str] = None,
    depth_m: Optional[float] = None,
    gear_type: Optional[str] = None,
    notes: Optional[str] = None,
    sighting_type: Optional[str] = None,
    sighting_notes: Optional[str] = None,
    consent_scopes: Optional[List[str]] = None,
    source: str = "manual",
    timestamp: Optional[str] = None,
    db_path: Optional[str] = None
) -> str:
    """
    Records an observation with coarse spatial snapping and creates a consent receipt.
    Returns generated observation UUID.
    """
    scopes = consent_scopes or [SCOPE_COOPERATIVE]
    ts = timestamp or datetime.now(timezone.utc).isoformat()
    now_iso = datetime.now(timezone.utc).isoformat()

    # Generate receipt
    receipt = create_consent_receipt(fisher_id, scopes, timestamp=ts)
    receipt_id = receipt["receipt_id"]

    # Calculate coarse grid coordinate
    grid_lat, grid_lon = snap_to_grid(lat, lon)
    obs_id = str(uuid.uuid4())

    conn = get_connection(db_path)
    cur = conn.cursor()

    # Insert consent receipt
    cur.execute("""
        INSERT INTO consent_receipts (id, fisher_id, scopes, signed_hash, created_at, withdrawn)
        VALUES (?, ?, ?, ?, ?, 0)
    """, (receipt_id, fisher_id, json.dumps(scopes), receipt["signed_hash"], now_iso))

    # Insert observation
    cur.execute("""
        INSERT INTO observations (
            id, fisher_id, timestamp, raw_lat, raw_lon, grid_lat, grid_lon,
            species, quantity, depth_m, gear_type, notes,
            consent_receipt_id, consent_scopes, sighting_type, sighting_notes,
            source, synced, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)
    """, (
        obs_id, fisher_id, ts, lat, lon, grid_lat, grid_lon,
        species, quantity, depth_m, gear_type, notes,
        receipt_id, json.dumps(scopes), sighting_type, sighting_notes,
        source, now_iso
    ))

    conn.commit()
    conn.close()
    return obs_id


def get_observations(
    viewer_scope: Optional[str] = SCOPE_COOPERATIVE,
    apply_privacy: bool = True,
    db_path: Optional[str] = None
) -> pd.DataFrame:
    """
    Retrieve observations. When apply_privacy=True, applies full privacy pipeline:
    drops raw GPS, applies 10km grid snapping, filters out withdrawn consents,
    applies T+72h delay, and enforces k-anonymity.
    """
    conn = get_connection(db_path)
    # Exclude withdrawn consent observations
    query = """
        SELECT o.* 
        FROM observations o
        JOIN consent_receipts c ON o.consent_receipt_id = c.id
        WHERE c.withdrawn = 0
    """
    df = pd.read_sql_query(query, conn)
    conn.close()

    if df.empty:
        return df

    if apply_privacy:
        scope = viewer_scope or SCOPE_COOPERATIVE
        df = apply_privacy_pipeline(df, viewer_scope=scope)

    return df


def get_raw_observations(fisher_id: str, db_path: Optional[str] = None) -> pd.DataFrame:
    """
    Retrieve a fisher's OWN raw observations for their personal view.
    Only permitted for the data owner themselves.
    """
    conn = get_connection(db_path)
    query = "SELECT * FROM observations WHERE fisher_id = ?"
    df = pd.read_sql_query(query, conn, params=(fisher_id,))
    conn.close()
    return df


def withdraw_fisher_consent(fisher_id: str, receipt_id: Optional[str] = None, db_path: Optional[str] = None) -> int:
    """
    Withdraw consent for a receipt or for all receipts of a fisher.
    Immediately hides all associated observations from shared views.
    Returns number of receipts marked withdrawn.
    """
    conn = get_connection(db_path)
    cur = conn.cursor()
    now_iso = datetime.now(timezone.utc).isoformat()

    if receipt_id:
        cur.execute("""
            UPDATE consent_receipts 
            SET withdrawn = 1, withdrawn_at = ? 
            WHERE id = ? AND fisher_id = ?
        """, (now_iso, receipt_id, fisher_id))
    else:
        cur.execute("""
            UPDATE consent_receipts 
            SET withdrawn = 1, withdrawn_at = ? 
            WHERE fisher_id = ?
        """, (now_iso, fisher_id))

    count = cur.rowcount
    conn.commit()
    conn.close()
    return count


def add_checkin(
    fisher_id: str,
    lat: float,
    lon: float,
    checkin_type: str = "safe",
    sos_contacts: Optional[List[str]] = None,
    notes: Optional[str] = None,
    db_path: Optional[str] = None
) -> str:
    """Record a fisherman safety check-in or SOS event."""
    cid = str(uuid.uuid4())
    now_iso = datetime.now(timezone.utc).isoformat()
    conn = get_connection(db_path)
    cur = conn.cursor()

    cur.execute("""
        INSERT INTO checkins (id, fisher_id, lat, lon, timestamp, type, sos_contacts_notified, notes)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (cid, fisher_id, lat, lon, now_iso, checkin_type, json.dumps(sos_contacts or []), notes))

    conn.commit()
    conn.close()
    return cid


def get_checkins(fisher_id: Optional[str] = None, db_path: Optional[str] = None) -> List[Dict[str, Any]]:
    """Retrieve checkin logs, optionally filtered by fisher_id."""
    conn = get_connection(db_path)
    cur = conn.cursor()
    if fisher_id:
        cur.execute("SELECT * FROM checkins WHERE fisher_id = ? ORDER BY timestamp DESC", (fisher_id,))
    else:
        cur.execute("SELECT * FROM checkins ORDER BY timestamp DESC")

    rows = cur.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_observation_stats(db_path: Optional[str] = None) -> Dict[str, Any]:
    """Retrieve statistical aggregates for cooperative managers."""
    conn = get_connection(db_path)
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM observations")
    total = cur.fetchone()[0]

    cur.execute("SELECT COUNT(DISTINCT species) FROM observations WHERE species IS NOT NULL")
    unique_species = cur.fetchone()[0]

    cur.execute("SELECT COUNT(DISTINCT fisher_id) FROM observations")
    active_fishers = cur.fetchone()[0]

    conn.close()
    return {
        "total": total,
        "unique_species": unique_species,
        "active_fishers": active_fishers
    }

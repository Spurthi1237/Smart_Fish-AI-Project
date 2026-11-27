# SmartFish_AI — Phase 2 Proof of Concept
> **"Give value first, ask for data second."**  
> A fisherman-first, privacy-by-design marine intelligence companion fusing INCOIS PFZ advisories, live satellite oceanography, and AI predictive modeling.

[![AquaAirX MATSYA Challenge 2026](https://img.shields.io/badge/Competition-AquaAirX%20MATSYA%202026-blue)](https://matsya.org)
[![Python](https://img.shields.io/badge/Python-3.11%20%7C%203.14-green)](https://www.python.org)
[![Tests](https://img.shields.io/badge/Tests-43%20Passed-brightgreen)](tests/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

---

## 👥 Team & Hackathon Context
* **Institution:** CMR Institute of Technology, Bengaluru
* **Team Members:** Spurthi A, Saharsh S, Srujan Mankar
* **Faculty Mentor:** Shyam Sunder Hegde
* **Hackathon:** AquaAirX MATSYA Challenge 2026 (Phase 2 POC Evaluation)

---

## 🏛️ Strategic Architecture: Two-Tier System

To respect fishermen's data privacy while providing institutional-grade decision support, SmartFish_AI operates as a **two-tier architecture**:

```
 ┌─────────────────────────────────────────────────────────────────────────────────┐
 │ TIER 1 — COASTAL COOPERATIVE / RESEARCH HUB (Streamlit Interactive Dashboard)   │
 │ • Runs on broadband/4G at fisheries departments, cooperatives & research labs.   │
 │ • Provides AI zone modeling, INCOIS PFZ fusion, trip planning & privacy reports.│
 └─────────────────────────┬───────────────────────────────▲───────────────────────┘
                           │ Broadcasts Advisories         │ Anonymized & Delayed
                           ▼ (Daily 05:00 IST)             │ Observations (T+72h)
 ┌─────────────────────────────────────────────────────────┴───────────────────────┐
 │ TIER 2 — FISHERMAN-FACING CHANNEL (Ultra-Lightweight WhatsApp / SMS Pushes)     │
 │ • Zero app install required; operates over standard cellular 2G/3G networks.     │
 │ • Daily actionable cards: Top 3 zones, wave/swell alerts & safety warnings.     │
 │ • Micro-observations via quick short-code replies ("FISH MACK HIGH 15 GILL")   │
 │ • Offline voice observation capture in Tamil, Telugu, Kannada, Malayalam, Hindi │
 └─────────────────────────────────────────────────────────────────────────────────┘
```

---

## 🌟 Key Features Implemented

### 1. Section A — Live Ocean Data & Multi-Tier Fallback Chain
* **A1. Open-Meteo Marine + Weather API:** Live wave height, period, swell, 10m wind speed, direction, and SST (free, no auth, latency ~200–600ms).
* **A2. Copernicus Marine Service:** Physics and biogeochemistry client (`cmems_mod_glo_phy-thetao`, `cmems_obs-oc_glo_bgc-plankton`) with 24h caching.
* **A3. INCOIS PFZ (Potential Fishing Zone):** Live scraper + daily manual JSON ingest fallback for official government advisory polygons.
* **A4. INCOIS Ocean State Forecast (OSF):** Real-time sea conditions, current velocity, and validity timers ("valid until 18:00 IST").
* **A5. IMD Marine Weather Warnings:** Severe squall, rough sea, and cyclone alerts color-coded as RED, ORANGE, and YELLOW banners; automatically suppressed when older than 12 hours.
* **A6. NOAA CoastWatch ERDDAP:** Tertiary fallback for 1km MUR SST and Aqua MODIS chlorophyll-a gridded datasets.
* **A7. Carto / OSM Tiles:** Cached basemaps for Indian coastal regions.

### 2. Section B — Fisherman-First Innovations
* **B1. PFZ + Prediction Fusion View (Highest Innovation Priority):** Overlays INCOIS polygons onto ML Random Forest hotspots. Computes mathematical spatial agreement (e.g., *"Model–INCOIS Agreement: 3/4 zones aligned (75%)"*).
* **B2. Multilingual Voice Observation Capture:** Parses colloquial spoken/transcribed catch reports in **Tamil, Telugu, Kannada, Malayalam, Hindi, and English**. Converts local names (*Bangda, Vanjiram, Mathi, Ayala*) and fathoms to standard meters.
* **B3. Coastal Cooperative View:** Coverage map of anonymized, coarsened cells with uncertainty bounds and active vessel counts.
* **B4. WhatsApp Push Channel:** Twilio sandbox integration formatting daily 05:00 IST advisories and parsing short-code fishing logs.
* **B5. Privacy-by-Design Aggregation Layer:** 10km × 10km spatial grid snapping, $k \ge 3$ anonymity suppression, T+72h temporal delay for shared views, and SHA-256 digital consent receipts.
* **B6. SOS & Safety Check-In:** One-tap "I'm Safe" pings and distress SOS notifications routed to 2 emergency contacts + 112 maritime helplines.
* **B7. Marine Sighting Reports:** Auto-tagging of unusual marine life (whales, dolphins, sea turtles) or hazards (ghost nets, oil slicks) for marine research partners.
* **B8. Upgraded Economic Impact Estimator:** Calculates diesel fuel saved (liters & ₹), transit hours eliminated, and carbon abatement (kg $\text{CO}_2$) vs. random search.
* **B9. Climate & Temporal Scenario Simulator:** Interactive slider modeling SST rise ($\pm 5^\circ\text{C}$) and delayed monsoons to forecast 30-day hotspot shifts.

---

## 🚀 Quick Start Guide

### Prerequisites
* Python 3.10+ (tested on Python 3.11 and 3.14)
* Git

### Local Installation
```bash
# 1. Clone repository
git clone https://github.com/CMRIT-SmartFish/SmartFish_AI.git
cd SmartFish_AI

# 2. Create and activate virtual environment
python -m venv .venv
source .venv/bin/activate       # macOS / Linux
.venv\Scripts\activate          # Windows PowerShell

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure environment (optional)
cp .env.example .env

# 5. Launch dashboard
streamlit run dashboard/app.py
```
Open your browser at `http://localhost:8501`.

---

## 🧪 Testing & Verification

SmartFish_AI includes a comprehensive test suite (40 unit tests + 3 live integration tests):

```bash
# Run all unit, privacy, and fusion tests
pytest tests/ -v -m "not integration"

# Run privacy leakage attack tests specifically
pytest tests/test_privacy.py -v

# Run live network integration tests (hits live Open-Meteo & NOAA servers)
pytest tests/test_integration.py -v -s -m "integration"
```

---

## 🔒 Privacy-by-Design Summary

| Primitive | Mechanism | Protection |
|---|---|---|
| **Coarse Grid** | 10km × 10km cell snapping | Exact GPS coordinates are never stored or shared. |
| **$k$-Anonymity** | Cell count threshold ($k \ge 3$) | Solitary boats cannot be singled out in sparse areas. |
| **Temporal Delay** | T+72h withholding period | Competitor vessels cannot reverse-engineer active fishing grounds. |
| **Consent Receipt** | Cryptographic SHA-256 signature | Fisherman retains sole ownership and can withdraw consent at any time. |

*For complete threat models and attack simulation audits, see [PRIVACY.md](PRIVACY.md).*

---

## 🐳 Containerized Deployment

Run the system anywhere using Docker:

```bash
# Build and run with Docker Compose
docker-compose up --build -d

# Check service health
curl -f http://localhost:8501/_stcore/health
```

---

## 📂 Project Directory Structure

```
Smartfish_AI/
├── api/                     # Multi-tier Ocean Data Ingestion Engine
│   ├── api_client.py        # Resilient HTTP client, backoff, audit log & caching
│   ├── open_meteo.py        # A1: Marine wave, swell & weather
│   ├── copernicus.py        # A2: Copernicus SST, salinity & chlorophyll
│   ├── incois_pfz.py        # A3: INCOIS Potential Fishing Zones
│   ├── incois_osf.py        # A4: Ocean State Forecast
│   ├── imd_warnings.py      # A5: IMD Marine squall/rough sea alerts
│   ├── noaa_erddap.py       # A6: NOAA CoastWatch satellite fallback
│   └── fallback_chain.py    # Multi-tier degradation orchestrator
├── core/                    # Fisherman-First Business Logic
│   ├── privacy.py           # B5: Coarse grid, k-anon, T+72h, SHA-256 receipts
│   ├── observations.py      # SQLite data model & privacy boundary
│   ├── fusion.py            # B1: INCOIS PFZ + ML Prediction fusion scoring
│   ├── voice_capture.py     # B2: Multilingual Indic voice parser
│   ├── whatsapp.py          # B4: Twilio WhatsApp push & short-code parser
│   ├── sos.py               # B6: SOS distress & safe check-in
│   └── economics.py         # B8: Diesel fuel, ROI & carbon savings model
├── dashboard/
│   └── app.py               # Tier 1 Coastal Cooperative Web Dashboard
├── data/
│   ├── ocean_data_clean.csv # Preprocessed oceanographic baseline data
│   └── cache/               # File-based API cache & audit logs
├── models/
│   ├── fish_model.pkl       # Trained Random Forest Classifier
│   └── scaler.pkl           # Feature StandardScaler
├── scripts/
│   ├── daily_refresh.py     # E3: 04:30 IST automated data sync & broadcast
│   └── whatsapp_push.py     # E3: Standalone advisory dispatcher
├── tests/                   # Pytest test suite (43 tests)
├── .env.example             # Configuration template
├── Dockerfile               # Production container definition
├── docker-compose.yml       # Orchestration specification
├── EVIDENCE.md              # Phase 2 Validation & user discovery evidence
├── PRIVACY.md               # Detailed privacy architecture & attack models
└── requirements.txt         # Pinned & attributed Python packages
```

---

## ⚖️ License & Data Attribution
* Code licensed under [MIT License](LICENSE).
* Weather & Marine Forecast: **Open-Meteo** (CC-BY 4.0).
* Potential Fishing Zones (PFZ) & OSF: **INCOIS**, Ministry of Earth Sciences, Govt. of India.
* Marine Weather Warnings: **India Meteorological Department (IMD)**, Govt. of India.
* Satellite Oceanography: **Copernicus Marine Service** (EU CMEMS) & **NOAA CoastWatch ERDDAP**.


# SmartFish_AI — System Architecture & Technical Specifications

## 1. System Overview

SmartFish_AI bridges state-of-the-art satellite oceanography with low-bandwidth coastal fishing operations. It operates across two tightly decoupled tiers:
* **Tier 1:** Coastal Cooperative & Research Hub (Streamlit Web Dashboard)
* **Tier 2:** Fisherman-Facing Mobile Channel (SMS / WhatsApp Push)

---

## 2. End-to-End Component Architecture

```
                    ┌───────────────────────────────────────────────┐
                    │               EXTERNAL DATA SOURCES            │
                    │ • Open-Meteo Marine (Wave/Swell/SST)          │
                    │ • Copernicus Marine Service (Physics/BGC)     │
                    │ • NOAA CoastWatch ERDDAP (MUR SST/Chlorophyll)│
                    │ • INCOIS Potential Fishing Zones (PFZ)        │
                    │ • INCOIS Ocean State Forecast (OSF)           │
                    │ • IMD Severe Marine Weather Alerts            │
                    └───────────────────────┬───────────────────────┘
                                            │
                                            ▼
                    ┌───────────────────────────────────────────────┐
                    │          api/fallback_chain.py                │
                    │ Multi-tier degradation, retry & backoff,      │
                    │ response caching & audit logging              │
                    └───────┬───────────────────────────────┬───────┘
                            │ Ocean Parameters              │ Advisories
                            ▼                               ▼
     ┌──────────────────────────────────────┐     ┌────────────────────────┐
     │          ML PREDICTION ENGINE        │     │  core/fusion.py        │
     │  Scikit-Learn Random Forest Model    │     │  Spatial Agreement     │
     │  Predicts fish aggregation prob %    │     │  Evaluation Engine     │
     └──────────────────────┬───────────────┘     └────────┬───────────────┘
                            │ Hotspots                     │ Aligned Zones
                            └───────────────┬──────────────┘
                                            ▼
            ┌───────────────────────────────────────────────────────────────┐
            │                     TWO-TIER DELIVERY BUS                    │
            └───────┬───────────────────────────────────────────────┬───────┘
                    │                                               │
                    ▼                                               ▼
┌───────────────────────────────────────┐   ┌───────────────────────────────────────┐
│ TIER 1: COASTAL COOPERATIVE HUB       │   │ TIER 2: FISHERMAN WHATSAPP CHANNEL    │
│ • Streamlit Web Dashboard             │   │ • Twilio WhatsApp Sandbox             │
│ • Indian EEZ Hotspot Scatter & Heatmap│   │ • 05:00 IST Morning Advisory Broadcast│
│ • INCOIS PFZ Polygon Overlays         │   │ • Micro-catch reply parser ("FISH...")│
│ • Interactive Trip Planner (Fuel/Dist)│   │ • Voice observation parser (Indic)    │
│ • Climate Scenario Simulator (SST/Mon)│   │ • One-tap "I am Safe" & SOS alerts   │
└───────────────────▲───────────────────┘   └───────────────────┬───────────────────┘
                    │                                           │ Catch / SOS Pings
                    │ Query Aggregated Data                     ▼
                    │ (T+72h, k>=3, 10km grid)      ┌───────────────────────────────┐
                    └───────────────────────────────┤    core/privacy.py            │
                                                    │  Privacy-by-Design Pipeline   │
                                                    │  Snap 10km, k-anon, Receipts  │
                                                    └───────────────┬───────────────┘
                                                                    │ Persist
                                                                    ▼
                                                    ┌───────────────────────────────┐
                                                    │      data/observations.db     │
                                                    │ SQLite Storage (Quarantined)  │
                                                    └───────────────────────────────┘
```

---

## 3. Data Flow Specification

### 3.1 Morning Forecast & Hotspot Generation Pipeline (04:30 – 05:00 IST)
1. **Trigger:** Automated cron trigger executes `scripts/daily_refresh.py`.
2. **Ingestion:** `api/fallback_chain.py` queries Open-Meteo for live sea surface temperature, wave height, and swell. If unreachable, it cascades to Copernicus Marine and NOAA ERDDAP.
3. **Inference:** Current oceanographic conditions (temperature, salinity, chlorophyll) are standardized via `models/scaler.pkl` and fed to `models/fish_model.pkl` (200-estimator Random Forest).
4. **Validation:** `core/fusion.py` matches predicted probability peaks against active INCOIS PFZ bounding polygons within 25km. An agreement score is computed.
5. **Broadcast:** `core/whatsapp.py` formats the top 3 verified zones into a WhatsApp/SMS bulletin and dispatches it to harbor-bound fishermen before 05:00 IST departure.

### 3.2 Micro-Observation & Privacy Aggregation Pipeline
1. **Submission:** A fisherman records catch details via WhatsApp short-code reply (`"FISH MACK HIGH 15 GILL"`), spoken audio, or dashboard form.
2. **Consent Ingestion:** A cryptographically signed SHA-256 consent receipt is generated, locking the fisher's selected permissions (`cooperative`, `research`, `incois`).
3. **Storage:** The observation is written to SQLite (`data/observations.db`) with raw GPS quarantined.
4. **Cooperative Querying:** When a cooperative manager accesses the dashboard:
   * Any observations younger than 72 hours are filtered out.
   * Coordinates are snapped to the 10km $\times$ 10km cell centroid.
   * Raw GPS columns are stripped.
   * Any grid cell with fewer than 3 records is suppressed ($k$-anonymity).
   * Aggregated biomass statistics are rendered.

---

## 4. API Ingestion Matrix

| Data Source | Parameters | Protocol | Fallback Rank | Auth Required | Cache TTL |
|---|---|---|---|---|---|
| **Open-Meteo Marine** | Wave height, period, swell, SST | REST JSON | Tier 1 (Primary) | None (Open) | 1 hour |
| **Open-Meteo Forecast** | 10m Wind speed/dir, air temp, rain | REST JSON | Tier 1 (Primary) | None (Open) | 1 hour |
| **Copernicus Marine** | 3D Ocean physics & chlorophyll | Python SDK / OPeNDAP | Tier 2 | User / Pass | 24 hours |
| **NOAA CoastWatch** | 1km MUR SST, Aqua MODIS Chlorophyll | REST / ERDDAP JSON | Tier 3 | None (Public) | 24 hours |
| **INCOIS PFZ** | Pelagic fish aggregation polygons | Web Ingest / JSON | Direct Source | None (Govt) | 12 hours |
| **INCOIS OSF** | Wave, swell, current velocity | Web Ingest / JSON | Operational | None (Govt) | 6 hours |
| **IMD Marine** | Squall & rough sea warnings | Public Bulletins | Safety Override | None (Govt) | 3 hours |

---

## 5. Security & Governance Model

* **No Secret Location Storage:** Exact coordinates never leave the isolated transaction boundary; all query outputs expose only grid cell centroids.
* **Consent Verification:** Tampering with database records breaks the SHA-256 digest in the consent receipt table.
* **Role-Based Views:**
  * `fisherman`: Views only their personal vessel history and daily recommendations.
  * `cooperative_manager`: Views aggregate, delayed (T+72h) regional trends.
  * `researcher`: Views anonymized biodiversity logs and unusual marine sightings (B7).
* **Fault Tolerance:** Offline climatological baselines ensure the application remains fully functional even during complete maritime internet blackouts.


# SmartFish_AI — Privacy-by-Design Architecture & Threat Model
> **Core Tenet:** "Give value first, ask for data second."  
> **Standard:** Aligned with India's **Digital Personal Data Protection Act (DPDPA) 2023** and global privacy engineering standards.

---

## 1. The Fisherman's Dilemma & Our Privacy Mandate

In coastal fishing communities, a captain's knowledge of secret reefs, thermal fronts, and seasonal fish aggregations is their primary livelihood asset. Conventional fisheries management platforms ask fishermen to upload exact GPS tracks—unintentionally exposing their proprietary grounds to industrial trawlers or competitors.

SmartFish_AI solves this via **zero-leakage mathematical privacy primitives**:

```
                       [ RAW OBSERVATION ]
            (Exact GPS: 13.0412°N, 80.2338°E · Catch · Gear)
                               │
                ┌──────────────┴──────────────┐
                ▼                             ▼
       [ FISHER'S OWN VIEW ]          [ PRIVACY PIPELINE ]
      • Instant Access (T=0)          Gate 1: Per-Purpose Consent Check
      • High-Precision Coordinates    Gate 2: Temporal Delay (T+72h)
      • Private Catch History         Gate 3: Spatial Coarsening (10km Grid)
                                      Gate 4: Drop All Raw GPS Columns
                                      Gate 5: k-Anonymity Filter (k >= 3)
                                              │
                                              ▼
                                    [ PUBLIC / COOPERATIVE VIEW ]
                                   • Anonymized 100 sq km Clusters
                                   • Delayed Historical Trends
                                   • Zero Raw Location Exposure
```

---

## 2. The Four Privacy Primitives

### 2.1 Spatial Coarsening (10km × 10km Grid Snapping)
* High-precision coordinates $(lat, lon)$ are never propagated into shared data pipelines.
* Every location is snapped to the geographic center of a 10km grid cell using spherical Earth projection formulas:
  $$\Delta lat = \frac{10\text{ km}}{111.139\text{ km/deg}} \approx 0.08998^\circ$$
  $$\Delta lon = \frac{10\text{ km}}{111.139\text{ km/deg} \cdot \cos(lat_{grid})}$$
* An observation at `(13.0123°N, 80.2138°E)` is generalized to `(13.002°N, 80.205°E)`. An adversary looking at the cooperative map cannot identify the reef or waypoint within that 100 square kilometer area.

### 2.2 $k$-Anonymity ($k \ge 3$)
* Spatial coarsening alone is vulnerable if an area has very few boats. If only one boat visits a remote offshore zone, reporting that cell—even coarsened—points back to that single vessel.
* **SmartFish Rule:** Any grid cell containing fewer than $k=3$ distinct fisher reports is **completely suppressed** from published views.
* If 2 vessels fish in cell A and 5 vessels fish in cell B, cell A is dropped entirely while cell B is rendered.

### 2.3 Temporal Delay ($T+72\text{ hours}$)
* Pelagic fish shoals (mackerel, sardines) move continuously with surface currents and thermal gradients. A fishing ground location is commercially sensitive for approximately 24 to 48 hours.
* Shared cooperative views enforce a **72-hour historical lag**. Cooperative managers and extension officers see aggregate biomass patterns, but competitors cannot use the platform for real-time fleet stalking.

### 2.4 Cryptographic Consent Receipts
Every observation recorded on SmartFish_AI generates an immutable, tamper-evident digital consent receipt:

```json
{
  "receipt_id": "4f8a12c4-9821-4d1a-b8e2-8921ec56a110",
  "fisher_id": "VESSEL_TN_082",
  "timestamp": "2026-11-10T04:30:00+00:00",
  "scopes": [
    "shared_with_cooperative",
    "shared_with_research"
  ],
  "withdrawal_option": true,
  "signed_hash": "a8f3b29c1d04e578...32-byte-sha256-digest"
}
```

* **Integrity Guarantee:** Any alteration of the consent scope or timestamp invalidates the SHA-256 signature (`verify_consent_receipt()` returns `False`).
* **One-Click Right-to-Erasure:** A fisherman can revoke consent via dashboard or SMS at any time. When revoked, the receipt status is updated to `withdrawn=1` and all corresponding observations are immediately excluded from all derived views.

---

## 3. Adversarial Threat Model & Resistance Matrix

| Threat / Attack Vector | Adversary Goal | SmartFish Defense | Outcome |
|---|---|---|---|
| **Fleet Stalking** | Competitor follows leading captain to their fishing ground in real-time. | $T+72\text{h}$ Temporal Delay | **BLOCKED:** Data is withheld until target fish aggregation has dispersed. |
| **Waypoint Reverse-Engineering** | Industrial boat attempts to discover exact reef coordinates. | 10km Spatial Coarsening | **BLOCKED:** Position is obfuscated within a 100 $\text{km}^2$ boundary. |
| **Outlier Re-identification** | Adversary tracks a solitary boat fishing in a remote northern zone. | $k$-Anonymity ($k \ge 3$) | **BLOCKED:** Sparse cells are eliminated before presentation. |
| **Unauthorized Data Sharing** | Commercial aggregator attempts to scrape research dataset. | Per-Purpose Scope Segregation | **BLOCKED:** Research view only surfaces rows with explicit `shared_with_research` consent. |
| **Data Leakage in Transit/Storage** | Insider queries SQLite database for coordinates. | Raw GPS Drop at API Boundary | **BLOCKED:** Public accessor `get_observations(apply_privacy=True)` strips `raw_lat` and `raw_lon` columns. |

---

## 4. DPDPA 2023 Compliance Mapping

* **Notice & Consent (Section 5 & 6):** Fishermen explicitly toggle granular checkboxes for Cooperative, Research, and INCOIS sharing before submission.
* **Purpose Limitation (Section 7):** Data collected for cooperative biomass tracking cannot be repurposed for enforcement or commercial advertising.
* **Data Minimization (Section 8):** Only coarse cell centroids are retained in queryable shared models; raw GPS coordinates are quarantined.
* **Right to Withdraw Consent (Section 11):** Instant revocation propagates across all views via `withdraw_fisher_consent()`.


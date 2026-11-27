# dashboard/app.py
# =====================================================
# SmartFish AI – Phase 2 Dashboard
# Two-Tier System: Coastal Cooperative / Research Hub
# =====================================================

import sys
import os
from math import radians, cos, sin, sqrt, atan2

# Ensure project root is on the path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import streamlit as st
import pandas as pd
import numpy as np
import joblib
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, timezone, timedelta

# ── Local imports (graceful if modules not yet built) ────────────
try:
    from api.fallback_chain import fetch_ocean_conditions, fetch_advisories, get_data_sources_summary
    from api.open_meteo import fetch_ocean_state
    from api.incois_pfz import get_pfz_zones, is_pfz_stale, SAMPLE_PFZ_DATA
    from api.incois_osf import get_osf_forecast, SAMPLE_OSF_DATA
    from api.imd_warnings import get_active_warnings, format_warning_banner, SAMPLE_WARNING_DATA
    from api.api_client import freshness_label, source_attribution
    API_AVAILABLE = True
except ImportError as e:
    API_AVAILABLE = False
    _api_import_error = str(e)

try:
    from core.privacy import apply_privacy_pipeline, snap_to_grid, generate_privacy_report
    from core.observations import init_db, add_observation, get_observations, get_observation_stats, add_checkin
    from core.fusion import compute_agreement, create_fusion_map_data, get_fusion_summary
    from core.voice_capture import parse_observation_text, format_confirmation, get_supported_languages
    from core.whatsapp import format_daily_advisory
    from core.sos import send_sos, safe_checkin, get_all_checkins_today, format_sos_for_dashboard
    from core.economics import estimate_trip_savings, format_economics_card
    CORE_AVAILABLE = True
except ImportError as e:
    CORE_AVAILABLE = False
    _core_import_error = str(e)


# ── Constants ────────────────────────────────────────
IST = timezone(timedelta(hours=5, minutes=30))
DEFAULT_LAT = float(os.getenv("DEFAULT_LAT", "13.0827"))
DEFAULT_LON = float(os.getenv("DEFAULT_LON", "80.2707"))
DEMO_MODE = os.getenv("DEMO_MODE", "true").lower() == "true"

# Indian EEZ bounding box (approx)
EEZ_LAT_MIN, EEZ_LAT_MAX = 0.0, 25.0
EEZ_LON_MIN, EEZ_LON_MAX = 65.0, 95.0


def haversine(lat1, lon1, lat2, lon2):
    """Calculate great-circle distance in km between two points."""
    R = 6371  # Earth radius in KM
    dlat = radians(lat2 - lat1)
    dlon = radians(lon2 - lon1)
    a = (
        sin(dlat / 2) ** 2
        + cos(radians(lat1))
        * cos(radians(lat2))
        * sin(dlon / 2) ** 2
    )
    c = 2 * atan2(sqrt(a), sqrt(1 - a))
    return R * c


# ── Page Config ──────────────────────────────────────
st.set_page_config(
    page_title="SmartFish AI — Coastal Hub",
    page_icon="🐟",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Initialize DB ────────────────────────────────────
if CORE_AVAILABLE:
    init_db()

# ── Session State ────────────────────────────────────
if "user_role" not in st.session_state:
    st.session_state.user_role = "cooperative_manager"
if "data_mode" not in st.session_state:
    st.session_state.data_mode = "auto"

# ── Theme ────────────────────────────────────────────
st.markdown("""
<style>
.main {
    background: linear-gradient(135deg, #02131f, #062b3d, #0b4f6c);
    color: white;
}
[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #a6e3ff, #d6f4ff);
    padding: 20px;
}
.metric-box {
    background: rgba(255,255,255,0.08);
    padding: 18px;
    border-radius: 18px;
    box-shadow: 0 4px 20px rgba(0,0,0,0.25);
    text-align: center;
}
h1, h2, h3 { color: #8eeeff; }
.source-attr {
    font-size: 11px;
    color: #aaa;
    font-style: italic;
    margin-top: -10px;
}
.stale-banner {
    background: #ff4444;
    color: white;
    padding: 10px 20px;
    border-radius: 8px;
    font-weight: bold;
    text-align: center;
    margin-bottom: 10px;
}
.warning-red { background: #ff4444; color: white; padding: 12px; border-radius: 8px; margin-bottom: 8px; }
.warning-orange { background: #ff8800; color: white; padding: 12px; border-radius: 8px; margin-bottom: 8px; }
.warning-yellow { background: #ffcc00; color: #333; padding: 12px; border-radius: 8px; margin-bottom: 8px; }
.agreement-high { background: #00cc66; color: white; padding: 16px; border-radius: 12px; text-align: center; font-size: 20px; }
.agreement-med { background: #ffaa00; color: white; padding: 16px; border-radius: 12px; text-align: center; font-size: 20px; }
.agreement-low { background: #ff4444; color: white; padding: 16px; border-radius: 12px; text-align: center; font-size: 20px; }
</style>
""", unsafe_allow_html=True)


# ── Paths ────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
data_path = os.path.join(BASE_DIR, "data", "ocean_data_clean.csv")
model_path = os.path.join(BASE_DIR, "models", "fish_model.pkl")
scaler_path = os.path.join(BASE_DIR, "models", "scaler.pkl")


# ── Load Model & Data ───────────────────────────────
@st.cache_resource
def load_model():
    model = joblib.load(model_path)
    scaler = joblib.load(scaler_path)
    return model, scaler

@st.cache_data(ttl=3600)
def load_csv_data():
    df = pd.read_csv(data_path)
    # Fix the empty column if present
    df = df.loc[:, ~df.columns.str.match(r'^Unnamed')]
    df = df.fillna({"temperature": 25, "salinity": 30, "chlorophyll": 2})
    return df

model, scaler = load_model()
csv_df = load_csv_data()


# ═══════════════════════════════════════════════════════
# SIDEBAR
# ═══════════════════════════════════════════════════════

st.sidebar.image("https://img.icons8.com/color/96/fish.png", width=60)
st.sidebar.title("SmartFish AI")
st.sidebar.caption("Coastal Cooperative Hub · Phase 2")

# ── Role Selector ────────────────────────────────────
st.sidebar.subheader("👤 Access Role")
role = st.sidebar.selectbox(
    "Select role",
    ["cooperative_manager", "fisherman", "researcher"],
    format_func=lambda x: {"cooperative_manager": "🏢 Cooperative Manager",
                           "fisherman": "🚣 Fisherman",
                           "researcher": "🔬 Researcher"}[x],
    key="user_role_select"
)
st.session_state.user_role = role

st.sidebar.divider()

# ── Data Source Toggle ───────────────────────────────
st.sidebar.subheader("📡 Data Source")
data_mode = st.sidebar.radio(
    "Input mode",
    ["auto", "manual"],
    format_func=lambda x: "🌍 Auto-fetch from live APIs" if x == "auto" else "✏️ Manual input",
    key="data_mode_radio",
    horizontal=True,
)
st.session_state.data_mode = data_mode

# ── Location Selector ───────────────────────────────
st.sidebar.subheader("📍 Location")
preset_locations = {
    "Chennai Coast": (13.08, 80.27),
    "Mangalore Coast": (12.87, 74.88),
    "Kochi Coast": (9.97, 76.27),
    "Visakhapatnam Coast": (17.69, 83.30),
    "Tuticorin Coast": (8.76, 78.13),
    "Custom": (DEFAULT_LAT, DEFAULT_LON),
}
selected_location = st.sidebar.selectbox("Preset location", list(preset_locations.keys()))
preset_lat, preset_lon = preset_locations[selected_location]

if selected_location == "Custom":
    lat = st.sidebar.number_input("Latitude", value=preset_lat, format="%.4f")
    lon = st.sidebar.number_input("Longitude", value=preset_lon, format="%.4f")
else:
    lat, lon = preset_lat, preset_lon

st.sidebar.divider()

# ── Ocean Conditions (manual mode) ───────────────────
if data_mode == "manual":
    st.sidebar.subheader("🌊 Ocean Conditions")
    temp = st.sidebar.slider("Temperature (°C)", 10.0, 35.0, 24.0)
    sal = st.sidebar.slider("Salinity (PSU)", 28.0, 40.0, 35.0)
    chl = st.sidebar.slider("Chlorophyll (mg/m³)", 0.1, 5.0, 2.0)
    live_ocean = None
    ocean_source = "Manual Input"
    ocean_fetched_at = datetime.now(IST).isoformat()
else:
    # Auto-fetch from live APIs
    live_ocean = None
    if API_AVAILABLE:
        with st.spinner("Fetching live ocean data..."):
            try:
                live_ocean = fetch_ocean_conditions(lat, lon)
            except Exception as e:
                st.sidebar.warning(f"API fetch failed: {e}")

    if live_ocean and live_ocean.get("temperature") is not None:
        temp = live_ocean["temperature"]
        sal = live_ocean.get("salinity", 34.5)
        chl = live_ocean.get("chlorophyll", 2.0)
        ocean_source = live_ocean.get("source_used", "Live API")
        ocean_fetched_at = live_ocean.get("fetched_at", datetime.now(IST).isoformat())
        st.sidebar.success(f"✅ Live data from {ocean_source}")
    else:
        temp, sal, chl = 24.0, 35.0, 2.0
        ocean_source = "Default (API unavailable)"
        ocean_fetched_at = datetime.now(IST).isoformat()
        st.sidebar.warning("⚠️ Using default values")

    st.sidebar.metric("🌡️ Temperature", f"{temp:.1f} °C")
    st.sidebar.metric("🧂 Salinity", f"{sal:.1f} PSU")
    st.sidebar.metric("🌿 Chlorophyll", f"{chl:.2f} mg/m³")

st.sidebar.divider()

# ── Zone Filter ──────────────────────────────────────
st.sidebar.subheader("🎯 Zone Filter")
min_prob = st.sidebar.slider("Minimum zone probability (%)", 0, 100, 50)


# ═══════════════════════════════════════════════════════
# IMD WARNING BANNER (top of page)
# ═══════════════════════════════════════════════════════

if API_AVAILABLE:
    try:
        warnings = get_active_warnings()
    except Exception:
        warnings = []
else:
    warnings = SAMPLE_WARNING_DATA if DEMO_MODE else []

if warnings:
    for w in warnings:
        severity_class = {
            "RED": "warning-red",
            "ORANGE": "warning-orange",
            "YELLOW": "warning-yellow",
        }.get(w.get("severity", "YELLOW"), "warning-yellow")
        st.markdown(
            f'<div class="{severity_class}">⚠️ IMD WARNING: {w.get("description", "Marine warning active")} '
            f'— {w.get("region", "Indian coast")} '
            f'(issued {w.get("issued_at", "recently")})</div>',
            unsafe_allow_html=True,
        )


# ═══════════════════════════════════════════════════════
# HEADER
# ═══════════════════════════════════════════════════════

st.markdown("""
<h1 style='text-align:center;'>🐟 SmartFish AI — Coastal Cooperative Hub</h1>
<p style='text-align:center; font-size:18px;'>
AI-powered marine intelligence · INCOIS PFZ fusion · Privacy-by-design
</p>
""", unsafe_allow_html=True)

if DEMO_MODE:
    st.info("🎯 **Demo Mode** — Using sample data for INCOIS PFZ, OSF, and IMD warnings. "
            "Connect live APIs via `.env` configuration.")


# ═══════════════════════════════════════════════════════
# PREDICTION ENGINE
# ═══════════════════════════════════════════════════════

input_df = pd.DataFrame({
    "temperature": [temp],
    "salinity": [sal],
    "chlorophyll": [chl],
})
scaled = scaler.transform(input_df)
probability = round(model.predict_proba(scaled)[0][1] * 100, 2)


# ── Metrics Row ──────────────────────────────────────
st.subheader("📊 Current Conditions")
col1, col2, col3, col4, col5 = st.columns(5)

with col1:
    st.metric("🐟 Fish Presence", f"{probability:.1f}%")
with col2:
    if probability > 75:
        st.success("🟢 Excellent Zone")
    elif probability > 45:
        st.warning("🟡 Moderate Zone")
    else:
        st.error("🔴 Low Zone")
with col3:
    if temp > 30:
        st.error("🌡️ High Temp Risk")
    elif temp < 15:
        st.warning("🌡️ Low Temp")
    else:
        st.success("🌡️ Temp Stable")
with col4:
    if chl < 0.8:
        st.warning("🌿 Low Food Supply")
    else:
        st.success("🌿 Good Biomass")
with col5:
    st.markdown(f'<p class="source-attr">Source: {ocean_source}<br>{ocean_fetched_at[:19]}</p>',
                unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════
# PREPARE MAP DATA
# ═══════════════════════════════════════════════════════

# Merge live data if available
df = csv_df.copy()
if live_ocean and live_ocean.get("temperature") is not None:
    live_row = pd.DataFrame({
        "latitude": [lat],
        "longitude": [lon],
        "temperature": [temp],
        "salinity": [sal],
        "chlorophyll": [chl],
    })
    df = pd.concat([df, live_row], ignore_index=True)

# Filter to Indian EEZ for default view
eez_df = df[
    (df["latitude"] >= EEZ_LAT_MIN) & (df["latitude"] <= EEZ_LAT_MAX) &
    (df["longitude"] >= EEZ_LON_MIN) & (df["longitude"] <= EEZ_LON_MAX)
].copy()

# If no data in EEZ, use full dataset
map_df = eez_df if len(eez_df) > 20 else df.copy()

features = map_df[["temperature", "salinity", "chlorophyll"]]
scaled_map = scaler.transform(features)
map_df["predicted_probability"] = model.predict_proba(scaled_map)[:, 1] * 100

filtered_df = map_df[map_df["predicted_probability"] >= min_prob].copy()

# Top predicted zones
top_zones = filtered_df.sort_values("predicted_probability", ascending=False).head(10)


# ═══════════════════════════════════════════════════════
# TAB LAYOUT
# ═══════════════════════════════════════════════════════

tab_map, tab_fusion, tab_advisor, tab_trip, tab_obs, tab_safety, tab_econ, tab_sim, tab_data = st.tabs([
    "🗺️ Hotspot Map",
    "🎯 PFZ Fusion",
    "🎣 Advisor",
    "🧭 Trip Planner",
    "🎤 Observations",
    "🆘 Safety",
    "💰 Economics",
    "⏱️ Simulator",
    "📁 Data & Model",
])


# ═══════════════════════════════════════════════════════
# TAB 1: INDIAN EEZ HOTSPOT MAP (C1 reframe)
# ═══════════════════════════════════════════════════════

with tab_map:
    st.subheader("🗺️ Indian EEZ Hotspot Map")
    st.caption("Default view: Indian Exclusive Economic Zone (65°E–95°E, 0°–25°N)")

    # ── PFZ Overlay Toggle (C2) ─────────────────────
    show_pfz = st.toggle("Show INCOIS PFZ Overlay", value=True, key="pfz_toggle_map")

    # Get PFZ zones
    pfz_zones = []
    if show_pfz:
        if API_AVAILABLE:
            try:
                pfz_zones = get_pfz_zones()
            except Exception:
                pfz_zones = SAMPLE_PFZ_DATA if DEMO_MODE else []
        elif DEMO_MODE:
            pfz_zones = SAMPLE_PFZ_DATA if 'SAMPLE_PFZ_DATA' in dir() else []

    # Build map
    fig = go.Figure()

    # Scatter for predicted hotspots
    if not filtered_df.empty:
        fig.add_trace(go.Scattermapbox(
            lat=filtered_df["latitude"],
            lon=filtered_df["longitude"],
            mode="markers",
            marker=dict(
                size=filtered_df["predicted_probability"] / 8,
                color=filtered_df["predicted_probability"],
                colorscale="YlOrRd",
                showscale=True,
                colorbar=dict(title="Probability %"),
                opacity=0.7,
            ),
            text=[
                f"Prob: {p:.1f}%<br>Temp: {t:.1f}°C<br>Sal: {s:.1f}<br>Chl: {c:.2f}"
                for p, t, s, c in zip(
                    filtered_df["predicted_probability"],
                    filtered_df["temperature"],
                    filtered_df["salinity"],
                    filtered_df["chlorophyll"],
                )
            ],
            hoverinfo="text",
            name="ML Predicted Hotspots",
        ))

    # PFZ rectangles overlay
    if pfz_zones:
        for zone in pfz_zones:
            lat_min = zone.get("lat_min", 0)
            lat_max = zone.get("lat_max", 0)
            lon_min = zone.get("lon_min", 0)
            lon_max = zone.get("lon_max", 0)
            species = zone.get("species_hint", "Unknown")
            zone_id = zone.get("zone_id", "PFZ")

            # Draw rectangle as polygon
            fig.add_trace(go.Scattermapbox(
                lat=[lat_min, lat_min, lat_max, lat_max, lat_min],
                lon=[lon_min, lon_max, lon_max, lon_min, lon_min],
                mode="lines",
                line=dict(width=3, color="cyan"),
                name=f"PFZ {zone_id} ({species})",
                fill="toself",
                fillcolor="rgba(0, 255, 255, 0.1)",
                hovertext=f"INCOIS PFZ {zone_id}<br>Species: {species}",
                hoverinfo="text",
            ))

    # User location marker
    fig.add_trace(go.Scattermapbox(
        lat=[lat],
        lon=[lon],
        mode="markers+text",
        marker=dict(size=14, color="lime", symbol="circle"),
        text=["📍 You"],
        textposition="top center",
        name="Your Location",
    ))

    fig.update_layout(
        mapbox_style="open-street-map",
        mapbox_zoom=4,
        mapbox_center={"lat": 12.0, "lon": 80.0},
        height=600,
        margin=dict(l=0, r=0, t=0, b=0),
        legend=dict(yanchor="top", y=0.99, xanchor="left", x=0.01, bgcolor="rgba(0,0,0,0.5)", font=dict(color="white")),
    )

    st.plotly_chart(fig, use_container_width=True)

    # ── Data Source Legend (C4) ──────────────────────
    st.markdown(
        f'<p class="source-attr">'
        f'🔵 ML Predictions: Random Forest on ocean parameters · '
        f'🟦 INCOIS PFZ: {"Live" if API_AVAILABLE and not DEMO_MODE else "Demo data"} · '
        f'Source: {ocean_source} · Fetched: {ocean_fetched_at[:19]}'
        f'</p>',
        unsafe_allow_html=True,
    )

    # ── Heatmap ─────────────────────────────────────
    st.subheader("🌊 Fish Density Heatmap")
    if not filtered_df.empty:
        heat = px.density_mapbox(
            filtered_df,
            lat="latitude",
            lon="longitude",
            z="predicted_probability",
            radius=15,
            zoom=4,
            center={"lat": 12.0, "lon": 80.0},
            mapbox_style="open-street-map",
            height=500,
            color_continuous_scale="YlOrRd",
        )
        st.plotly_chart(heat, use_container_width=True)

    # ── Animated Hotspots ────────────────────────────
    if "time_step" in filtered_df.columns:
        st.subheader("🎥 Animated Hotspot Movement")
        anim = px.density_mapbox(
            filtered_df,
            lat="latitude",
            lon="longitude",
            z="predicted_probability",
            animation_frame="time_step",
            radius=10,
            zoom=4,
            center={"lat": 12.0, "lon": 80.0},
            mapbox_style="open-street-map",
            height=500,
        )
        st.plotly_chart(anim, use_container_width=True)

    # ── Top Zones Table ──────────────────────────────
    st.subheader("🏆 Top Predicted Fishing Zones")
    if not top_zones.empty:
        display_df = top_zones[["latitude", "longitude", "predicted_probability", "temperature", "salinity", "chlorophyll"]].copy()
        display_df.columns = ["Lat", "Lon", "Probability %", "Temp °C", "Salinity PSU", "Chlorophyll"]
        display_df = display_df.round(2)
        st.dataframe(display_df, use_container_width=True, hide_index=True)


# ═══════════════════════════════════════════════════════
# TAB 2: PFZ + PREDICTION FUSION VIEW (B1 — INNOVATION)
# ═══════════════════════════════════════════════════════

with tab_fusion:
    st.subheader("🎯 PFZ + Prediction Fusion View")
    st.caption("Overlay INCOIS PFZ advisory zones on ML-predicted hotspots")

    # Get PFZ zones
    if API_AVAILABLE:
        try:
            pfz_zones_fusion = get_pfz_zones()
        except Exception:
            pfz_zones_fusion = SAMPLE_PFZ_DATA if DEMO_MODE else []
    elif DEMO_MODE and 'SAMPLE_PFZ_DATA' in dir():
        pfz_zones_fusion = SAMPLE_PFZ_DATA
    else:
        pfz_zones_fusion = []

    if not top_zones.empty and pfz_zones_fusion:
        if CORE_AVAILABLE:
            # Compute agreement
            agreement = compute_agreement(top_zones, pfz_zones_fusion)
            fusion_data = create_fusion_map_data(top_zones, pfz_zones_fusion)

            # ── Agreement Score (prominent display) ──
            aligned = agreement["aligned_count"]
            total = agreement["total_predicted"]
            pct = agreement["agreement_pct"]

            if pct >= 60:
                css_class = "agreement-high"
            elif pct >= 30:
                css_class = "agreement-med"
            else:
                css_class = "agreement-low"

            st.markdown(
                f'<div class="{css_class}">'
                f'🎯 {agreement["display_text"]}'
                f'</div>',
                unsafe_allow_html=True,
            )
            st.markdown("")

            # ── Fusion Details ───────────────────────
            c1, c2, c3 = st.columns(3)
            with c1:
                st.metric("ML Predicted Zones", total)
            with c2:
                st.metric("INCOIS PFZ Zones", agreement["total_pfz"])
            with c3:
                st.metric("Agreement %", f"{pct:.0f}%")

            # ── Aligned Zones Detail ─────────────────
            if agreement["aligned_zones"]:
                st.subheader("✅ Aligned Zones")
                aligned_df = pd.DataFrame(agreement["aligned_zones"])
                st.dataframe(aligned_df.round(2), use_container_width=True, hide_index=True)

            # ── Fusion Map ───────────────────────────
            st.subheader("🗺️ Fusion Map")
            fusion_fig = go.Figure()

            # Predicted points
            for pt in fusion_data.get("predicted_points", []):
                color = "lime" if pt["aligned"] else "red"
                fusion_fig.add_trace(go.Scattermapbox(
                    lat=[pt["lat"]],
                    lon=[pt["lon"]],
                    mode="markers",
                    marker=dict(size=12, color=color),
                    name=f"{'✅' if pt['aligned'] else '❌'} {pt['lat']:.2f}°N {pt['lon']:.2f}°E ({pt['probability']:.0f}%)",
                    hovertext=f"Prob: {pt['probability']:.1f}%<br>{'Aligned with PFZ' if pt['aligned'] else 'Not in PFZ'}",
                ))

            # PFZ rectangles
            for rect in fusion_data.get("pfz_rectangles", []):
                fusion_fig.add_trace(go.Scattermapbox(
                    lat=[rect["lat_min"], rect["lat_min"], rect["lat_max"], rect["lat_max"], rect["lat_min"]],
                    lon=[rect["lon_min"], rect["lon_max"], rect["lon_max"], rect["lon_min"], rect["lon_min"]],
                    mode="lines",
                    line=dict(width=3, color="cyan"),
                    fill="toself",
                    fillcolor="rgba(0, 255, 255, 0.15)",
                    name=f"PFZ {rect['zone_id']} ({rect.get('species_hint', '')})",
                ))

            fusion_fig.update_layout(
                mapbox_style="open-street-map",
                mapbox_zoom=5,
                mapbox_center={"lat": 12.0, "lon": 80.0},
                height=550,
                margin=dict(l=0, r=0, t=0, b=0),
            )
            st.plotly_chart(fusion_fig, use_container_width=True)

            # ── Summary for WhatsApp ─────────────────
            st.subheader("📱 Advisory Summary (for WhatsApp push)")
            st.code(get_fusion_summary(agreement), language=None)
        else:
            st.warning("Core modules not loaded. Install all dependencies.")
    else:
        st.info("No PFZ zones or predicted zones available for fusion analysis.")
        if not pfz_zones_fusion:
            st.caption("PFZ data unavailable. Enable DEMO_MODE or connect INCOIS API.")


# ═══════════════════════════════════════════════════════
# TAB 3: SMART FISHING ADVISOR
# ═══════════════════════════════════════════════════════

with tab_advisor:
    st.subheader("🎣 Smart Fishing Advisor")

    if probability > 75:
        st.success("🟢 **Deploy nets now.** High fish aggregation predicted in this zone.")
    elif probability > 45:
        st.warning("🟡 **Moderate fish presence.** Consider scanning nearby zones for better concentration.")
    else:
        st.info("🔴 **Move vessel to alternative zone.** Current conditions unfavorable.")

    # ── OSF Forecast ─────────────────────────────────
    st.subheader("🌊 Ocean State Forecast")
    if API_AVAILABLE:
        try:
            osf = get_osf_forecast(lat, lon)
        except Exception:
            osf = SAMPLE_OSF_DATA[0] if DEMO_MODE else None
    elif DEMO_MODE and 'SAMPLE_OSF_DATA' in dir():
        osf = SAMPLE_OSF_DATA[0] if isinstance(SAMPLE_OSF_DATA, list) else SAMPLE_OSF_DATA
    else:
        osf = None

    if osf:
        c1, c2, c3, c4 = st.columns(4)
        with c1:
            st.metric("🌊 Wave Height", f"{osf.get('wave_height', 'N/A')} m")
        with c2:
            st.metric("💨 Wind Speed", f"{osf.get('wind_speed', 'N/A')} km/h")
        with c3:
            st.metric("🌀 Swell Height", f"{osf.get('swell_height', 'N/A')} m")
        with c4:
            st.metric("🔄 Current", f"{osf.get('current_speed', 'N/A')} m/s")

        valid_until = osf.get("valid_until", "")
        if valid_until:
            st.caption(f"OSF Forecast · valid until {valid_until}")
        st.markdown('<p class="source-attr">Source: INCOIS Ocean State Forecast</p>', unsafe_allow_html=True)
    else:
        st.caption("OSF data unavailable.")

    # ── Sustainability ───────────────────────────────
    st.subheader("🌱 Sustainability Indicator")
    if probability > 80:
        st.warning("⚠️ High fish concentration detected. Recommended: **selective harvest** to avoid overfishing.")
    else:
        st.success("✅ Sustainable catch conditions. No overfishing risk detected.")

    # ── Ocean Risk Alerts ────────────────────────────
    st.subheader("⚠️ Ocean Risk Alerts")
    risks = []
    if temp > 30:
        risks.append("🌡️ **High sea surface temperature** (>30°C) — possible coral stress zone")
    if temp < 15:
        risks.append("🌡️ **Low temperature** (<15°C) — reduced fish activity expected")
    if sal > 37:
        risks.append("🧂 **High salinity** (>37 PSU) — unusual conditions")
    if chl < 0.5:
        risks.append("🌿 **Very low chlorophyll** (<0.5 mg/m³) — low primary productivity")

    if live_ocean and live_ocean.get("wave_height") and live_ocean["wave_height"] > 3.0:
        risks.append(f"🌊 **Rough seas** (wave height: {live_ocean['wave_height']:.1f}m) — exercise caution")

    if risks:
        for r in risks:
            st.warning(r)
    else:
        st.success("✅ No significant ocean risks detected.")


# ═══════════════════════════════════════════════════════
# TAB 4: TRIP PLANNER (C3 — new)
# ═══════════════════════════════════════════════════════

with tab_trip:
    st.subheader("🧭 Trip Planner")
    st.caption("Select your port → get recommended route to the best fishing zone with distance + fuel estimate")

    # ── Port Selection ───────────────────────────────
    ports = {
        "Chennai (Kasimedu)": (13.12, 80.29),
        "Mangalore (Old Port)": (12.86, 74.83),
        "Kochi (Fort Kochi)": (9.97, 76.24),
        "Visakhapatnam (Fishing Harbour)": (17.72, 83.33),
        "Tuticorin (New Port)": (8.76, 78.13),
        "Rameswaram": (9.29, 79.31),
        "Puducherry": (11.93, 79.83),
        "Custom Location": (lat, lon),
    }

    selected_port = st.selectbox("Select departure port", list(ports.keys()))
    port_lat, port_lon = ports[selected_port]

    if selected_port == "Custom Location":
        port_lat = st.number_input("Port Latitude", value=lat, format="%.4f", key="trip_lat")
        port_lon = st.number_input("Port Longitude", value=lon, format="%.4f", key="trip_lon")

    # ── Fuel Parameters ──────────────────────────────
    c1, c2, c3 = st.columns(3)
    with c1:
        boat_speed = st.number_input("Boat speed (knots)", value=8, min_value=1, max_value=30)
    with c2:
        fuel_consumption = st.number_input("Fuel consumption (L/hr)", value=15.0, min_value=1.0, max_value=100.0)
    with c3:
        fuel_price = st.number_input("Fuel price (₹/L)", value=95.0, min_value=50.0, max_value=200.0)

    # ── Route Calculation ────────────────────────────
    if not filtered_df.empty:
        route_df = filtered_df.copy()
        route_df["distance_km"] = route_df.apply(
            lambda row: haversine(port_lat, port_lon, row["latitude"], row["longitude"]),
            axis=1,
        )
        route_df = route_df[route_df["distance_km"] <= 300]

        if not route_df.empty:
            route_df["route_score"] = route_df["predicted_probability"] - route_df["distance_km"] * 0.3
            best = route_df.sort_values("route_score", ascending=False).iloc[0]

            # Travel calculations
            distance_km = best["distance_km"]
            distance_nm = distance_km / 1.852
            travel_hours = distance_nm / boat_speed
            fuel_liters = travel_hours * fuel_consumption
            fuel_cost = fuel_liters * fuel_price

            # Display route
            st.subheader("📍 Recommended Route")
            c1, c2, c3, c4 = st.columns(4)
            with c1:
                st.metric("Distance", f"{distance_km:.1f} km")
            with c2:
                st.metric("Travel Time", f"{travel_hours:.1f} hrs")
            with c3:
                st.metric("Fuel Needed", f"{fuel_liters:.1f} L")
            with c4:
                st.metric("Fuel Cost", f"₹ {fuel_cost:.0f}")

            st.success(
                f"🎯 Best zone: ({best['latitude']:.2f}°N, {best['longitude']:.2f}°E) — "
                f"Probability: {best['predicted_probability']:.1f}%"
            )

            # Route map
            route_fig = go.Figure()
            route_fig.add_trace(go.Scattermapbox(
                lat=[port_lat, best["latitude"]],
                lon=[port_lon, best["longitude"]],
                mode="lines+markers",
                line=dict(width=4, color="lime"),
                marker=dict(size=[14, 14], color=["blue", "red"]),
                text=[f"🚢 {selected_port}", f"🎯 Zone ({best['predicted_probability']:.0f}%)"],
                textposition="top center",
                name="Route",
            ))

            # Show top 3 alternatives
            alternatives = route_df.sort_values("route_score", ascending=False).head(4).iloc[1:]
            for _, alt in alternatives.iterrows():
                route_fig.add_trace(go.Scattermapbox(
                    lat=[alt["latitude"]],
                    lon=[alt["longitude"]],
                    mode="markers",
                    marker=dict(size=10, color="orange"),
                    name=f"Alt: {alt['predicted_probability']:.0f}% ({alt['distance_km']:.0f}km)",
                ))

            route_fig.update_layout(
                mapbox_style="open-street-map",
                mapbox_zoom=6,
                mapbox_center={"lat": (port_lat + best["latitude"]) / 2,
                               "lon": (port_lon + best["longitude"]) / 2},
                height=500,
                margin=dict(l=0, r=0, t=0, b=0),
            )
            st.plotly_chart(route_fig, use_container_width=True)

            # ── Economics for this trip ───────────────
            if CORE_AVAILABLE:
                savings = estimate_trip_savings(
                    probability=best["predicted_probability"],
                    distance_to_zone_km=distance_km,
                    fuel_cost_per_hour=fuel_consumption * fuel_price,
                    fuel_price_per_liter=fuel_price,
                    boat_speed_knots=boat_speed,
                    fuel_consumption_lph=fuel_consumption,
                )
                st.subheader("💰 Trip Economics")
                st.markdown(format_economics_card(savings))
        else:
            st.warning("No fishing zones found within 300km of the selected port.")
    else:
        st.warning("No zones above the minimum probability threshold.")

    st.markdown('<p class="source-attr">Distance: Haversine formula · Fuel: user-configured parameters</p>',
                unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════
# TAB 5: OBSERVATIONS (B2 voice + B3 cooperative + B7 sighting)
# ═══════════════════════════════════════════════════════

with tab_obs:
    current_role = st.session_state.get("user_role", "cooperative_manager")

    if current_role == "fisherman":
        obs_tab1, obs_tab2 = st.tabs(["➕ Add Observation", "🐋 Marine Sightings"])
    elif current_role == "researcher":
        obs_tab1, obs_tab2 = st.tabs(["🏢 Anonymized Research View", "🐋 Marine Sightings"])
    else:  # cooperative_manager
        obs_tab1, obs_tab2 = st.tabs(["🏢 Cooperative View", "🐋 Marine Sightings"])

    # ── Role: Fisherman can add observations ─────────
    if current_role == "fisherman":
        with obs_tab1:
            st.subheader("🎤 Add Observation (Fisherman)")
            st.caption("Submit your catch log. Your exact GPS is immediately coarsened to 10km grid and encrypted.")

        # Voice input section
        st.markdown("**Option 1: Voice Input** (Hindi, Tamil, Telugu, Kannada, Malayalam)")
        voice_text = st.text_area(
            "Speak or type your observation (e.g., 'I caught some mackerel at 10 fathom with gillnet')",
            placeholder="Type or paste transcribed text here...",
            key="voice_input",
        )

        if voice_text and CORE_AVAILABLE:
            parsed = parse_observation_text(voice_text)
            st.subheader("📋 Parsed Observation")
            st.info(format_confirmation(parsed))

            col_confirm, col_edit = st.columns(2)
            with col_confirm:
                if st.button("✅ Confirm & Save", type="primary"):
                    obs_id = add_observation(
                        fisher_id=f"F_{st.session_state.user_role[:3].upper()}",
                        lat=lat, lon=lon,
                        species=parsed.get("species"),
                        quantity=parsed.get("quantity"),
                        depth_m=parsed.get("depth_m"),
                        gear_type=parsed.get("gear_type"),
                        notes=voice_text,
                        sighting_type=None,
                        sighting_notes=None,
                        consent_scopes=["shared_with_cooperative"],
                        source="voice",
                    )
                    st.success(f"✅ Observation saved! ID: {obs_id}")
            with col_edit:
                st.button("✏️ Edit before saving")

        st.divider()

        # Manual input form
        st.markdown("**Option 2: Manual Input**")
        with st.form("observation_form"):
            fc1, fc2 = st.columns(2)
            with fc1:
                obs_species = st.selectbox("Species", [
                    "Mackerel", "Sardine", "Tuna", "Pomfret", "Hilsa",
                    "Prawns/Shrimp", "Crab", "Squid", "Anchovy",
                    "Seer Fish", "Kingfish", "Ribbon Fish", "Other",
                ])
                obs_quantity = st.select_slider("Quantity", ["Low", "Medium", "High"])
                obs_depth = st.number_input("Depth (meters)", 0, 500, 20)

            with fc2:
                obs_gear = st.selectbox("Gear Type", [
                    "Gillnet", "Trawl", "Purse Seine", "Longline",
                    "Hook & Line", "Cast Net", "Other",
                ])
                obs_notes = st.text_input("Notes (optional)")

                # B7: Marine Sighting
                obs_sighting = st.selectbox("Unusual Sighting? (optional)", [
                    "None", "Whale", "Dolphin", "Turtle",
                    "Jellyfish bloom", "Ghost net", "Oil slick", "Other",
                ])

            # Consent toggles (B5)
            st.markdown("**🔒 Data Sharing Consent**")
            cc1, cc2, cc3 = st.columns(3)
            with cc1:
                consent_coop = st.checkbox("Share with cooperative", value=True)
            with cc2:
                consent_research = st.checkbox("Share with research")
            with cc3:
                consent_incois = st.checkbox("Share with INCOIS")

            submitted = st.form_submit_button("📤 Submit Observation", type="primary")

            if submitted and CORE_AVAILABLE:
                scopes = []
                if consent_coop:
                    scopes.append("shared_with_cooperative")
                if consent_research:
                    scopes.append("shared_with_research")
                if consent_incois:
                    scopes.append("shared_with_incois")

                obs_id = add_observation(
                    fisher_id=f"F_{st.session_state.user_role[:3].upper()}",
                    lat=lat, lon=lon,
                    species=obs_species,
                    quantity=obs_quantity,
                    depth_m=obs_depth,
                    gear_type=obs_gear,
                    notes=obs_notes,
                    sighting_type=obs_sighting if obs_sighting != "None" else None,
                    sighting_notes=None,
                    consent_scopes=scopes,
                    source="manual",
                )
                st.success(f"✅ Observation saved with consent receipt! ID: {obs_id}")

    # ── Role-based view ──────────────────────────────
    if current_role != "fisherman":
        with obs_tab1:
            st.subheader(f"🏢 {'Cooperative View' if current_role == 'cooperative_manager' else 'Research View'} — Aggregated Overview")
            st.caption("All data shown is anonymized, delayed (T+72h), and aggregated to 10km grid cells.")

            if CORE_AVAILABLE:
                viewer_scope = "shared_with_cooperative" if current_role == "cooperative_manager" else "shared_with_research"
                obs_df = get_observations(viewer_scope=viewer_scope, apply_privacy=True)

                if obs_df is not None and not obs_df.empty:
                    st.metric("Total Observations (after privacy filter)", len(obs_df))

                    # Coverage map
                    st.subheader("📊 Coverage Map")
                    coverage_fig = px.scatter_mapbox(
                        obs_df,
                        lat="grid_lat",
                        lon="grid_lon",
                        size=[10] * len(obs_df),
                        color="species" if "species" in obs_df.columns else None,
                        zoom=5,
                        center={"lat": 12.0, "lon": 80.0},
                        mapbox_style="open-street-map",
                        height=400,
                    )
                    st.plotly_chart(coverage_fig, use_container_width=True)

                    # Stats
                    stats = get_observation_stats()
                    if stats:
                        sc1, sc2, sc3 = st.columns(3)
                        with sc1:
                            st.metric("Total Observations", stats.get("total", 0))
                        with sc2:
                            st.metric("Unique Species", stats.get("unique_species", 0))
                        with sc3:
                            st.metric("Active Fishers", stats.get("active_fishers", 0))

                    # Privacy report
                    privacy_report = generate_privacy_report()
                    if privacy_report:
                        st.subheader("🔒 Privacy Report")
                        pc1, pc2, pc3 = st.columns(3)
                        with pc1:
                            st.metric("Visible after pipeline", privacy_report.get("visible_after_pipeline", 0))
                        with pc2:
                            st.metric("Suppressed (k-anon)", privacy_report.get("suppressed_by_k_anon", 0))
                        with pc3:
                            st.metric("Delayed (T+72h)", privacy_report.get("delayed_count", 0))
                else:
                    st.info("No approved observations for this view. Switch role to 'Fisherman' to submit a catch observation.")
            else:
                st.warning("Core modules not available.")

    # ── Marine Sightings (B7) ────────────────────────
    with obs_tab2:
        st.subheader("🐋 Marine Sighting Reports")
        st.caption("Unusual marine sightings auto-tagged for research partners.")

        if CORE_AVAILABLE:
            obs_df = get_observations(viewer_scope="shared_with_research", apply_privacy=True)
            if obs_df is not None and not obs_df.empty:
                sightings = obs_df[obs_df.get("sighting_type", pd.Series(dtype=str)).notna() &
                                   (obs_df.get("sighting_type", pd.Series(dtype=str)) != "None")]
                if not sightings.empty:
                    st.dataframe(sightings[["grid_lat", "grid_lon", "sighting_type", "sighting_notes"]],
                                 use_container_width=True, hide_index=True)
                else:
                    st.info("No marine sightings reported yet.")
            else:
                st.info("No observations with sightings data.")
        else:
            st.info("Core modules not available.")


# ═══════════════════════════════════════════════════════
# TAB 6: SOS + CHECK-IN (B6)
# ═══════════════════════════════════════════════════════

with tab_safety:
    st.subheader("🆘 Safety Module")

    safety_col1, safety_col2 = st.columns(2)

    with safety_col1:
        st.markdown("### ✅ I'm Safe — Check-In")
        st.caption("Tap to log your current position as safe.")

        if st.button("✅ I'm Safe", type="primary", use_container_width=True):
            if CORE_AVAILABLE:
                result = safe_checkin(
                    fisher_id=f"F_{st.session_state.user_role[:3].upper()}",
                    lat=lat, lon=lon,
                )
                st.success(f"✅ {result.get('message', 'Check-in recorded')}")
            else:
                st.success("✅ Check-in recorded (demo mode)")

    with safety_col2:
        st.markdown("### 🆘 SOS — Emergency")
        st.caption("Send your location to emergency contacts + 112.")

        emergency_1 = st.text_input("Emergency Contact 1", placeholder="+91XXXXXXXXXX", key="sos_c1")
        emergency_2 = st.text_input("Emergency Contact 2", placeholder="+91XXXXXXXXXX", key="sos_c2")

        if st.button("🆘 SEND SOS", type="primary", use_container_width=True):
            contacts = [c for c in [emergency_1, emergency_2] if c]
            if CORE_AVAILABLE and contacts:
                result = send_sos(
                    fisher_id=f"F_{st.session_state.user_role[:3].upper()}",
                    lat=lat, lon=lon,
                    emergency_contacts=contacts,
                )
                if result.get("success"):
                    st.error(f"🆘 SOS SENT to {', '.join(result.get('contacts_notified', []))} at {result.get('timestamp', '')}")
                else:
                    st.warning("SOS logged locally. SMS delivery requires Twilio configuration.")
            elif not contacts:
                st.warning("Please enter at least one emergency contact number.")
            else:
                st.warning("SOS module not available in current configuration.")

    # ── Today's Check-ins ────────────────────────────
    st.divider()
    st.subheader("📋 Today's Check-ins")
    if CORE_AVAILABLE:
        checkins = get_all_checkins_today()
        if checkins:
            st.dataframe(pd.DataFrame(checkins), use_container_width=True, hide_index=True)
        else:
            st.info("No check-ins recorded today.")
    else:
        st.info("Safety module not available in current configuration.")


# ═══════════════════════════════════════════════════════
# TAB 7: ECONOMIC IMPACT (B8 — upgraded)
# ═══════════════════════════════════════════════════════

with tab_econ:
    st.subheader("💰 Economic Impact Estimator")
    st.caption("Estimate savings from using SmartFish AI predictions vs. random search.")

    ec1, ec2, ec3 = st.columns(3)
    with ec1:
        econ_fuel_cost = st.number_input("Avg fuel cost (₹/hr)", value=350, key="econ_fuel")
        econ_fuel_price = st.number_input("Fuel price (₹/L)", value=95.0, key="econ_price")
    with ec2:
        econ_trip_hours = st.number_input("Avg trip duration (hrs)", value=8, key="econ_hours")
        econ_boat_speed = st.number_input("Boat speed (knots)", value=8, key="econ_speed")
    with ec3:
        econ_fuel_lph = st.number_input("Fuel consumption (L/hr)", value=15.0, key="econ_lph")

    # Get distance to nearest top zone
    if not top_zones.empty:
        nearest = top_zones.iloc[0]
        dist_to_zone = haversine(lat, lon, nearest["latitude"], nearest["longitude"])
    else:
        dist_to_zone = 50.0  # default estimate

    if CORE_AVAILABLE:
        savings = estimate_trip_savings(
            probability=probability,
            distance_to_zone_km=dist_to_zone,
            fuel_cost_per_hour=econ_fuel_cost,
            avg_trip_hours=econ_trip_hours,
            fuel_price_per_liter=econ_fuel_price,
            boat_speed_knots=econ_boat_speed,
            fuel_consumption_lph=econ_fuel_lph,
        )

        st.markdown(format_economics_card(savings))

        # Visual comparison
        compare_fig = go.Figure(data=[
            go.Bar(name="SmartFish Guided", x=["Fuel Cost (₹)", "Search Time (hrs)"],
                   y=[savings["guided_fuel_cost"], savings.get("guided_time_hours", econ_trip_hours * 0.6)],
                   marker_color="lime"),
            go.Bar(name="Random Search", x=["Fuel Cost (₹)", "Search Time (hrs)"],
                   y=[savings["random_search_fuel_cost"], savings.get("random_time_hours", econ_trip_hours)],
                   marker_color="red"),
        ])
        compare_fig.update_layout(barmode="group", height=350, title="Guided vs Random Search Comparison")
        st.plotly_chart(compare_fig, use_container_width=True)
    else:
        # Fallback basic estimator
        expected_catch = probability * 2.5
        revenue = expected_catch * 180
        colA, colB = st.columns(2)
        with colA:
            st.metric("Estimated Catch (kg)", f"{expected_catch:.1f}")
        with colB:
            st.metric("Estimated Revenue", f"₹ {revenue:.0f}")


# ═══════════════════════════════════════════════════════
# TAB 8: SCENARIO SIMULATOR (B9 — upgraded)
# ═══════════════════════════════════════════════════════

with tab_sim:
    st.subheader("⏱️ Ocean Scenario Simulator")
    st.caption("Model the impact of climate scenarios and temporal changes on fishing hotspots.")

    sim_col1, sim_col2 = st.columns(2)

    with sim_col1:
        st.markdown("### 🕐 Time of Day Simulation")
        hour = st.slider("Select hour of day", 0, 23, 12)
        sim_temp = temp + np.sin(hour / 24 * 2 * np.pi) * 1.2
        sim_chl = max(0.1, chl + np.cos(hour / 24 * 2 * np.pi) * 0.25)

        sim_input = pd.DataFrame({"temperature": [sim_temp], "salinity": [sal], "chlorophyll": [sim_chl]})
        sim_scaled = scaler.transform(sim_input)
        sim_prob = round(model.predict_proba(sim_scaled)[0][1] * 100, 2)

        st.metric("Simulated Temperature", f"{sim_temp:.2f} °C")
        st.metric("Simulated Chlorophyll", f"{sim_chl:.2f} mg/m³")
        st.metric("Predicted Probability", f"{sim_prob:.1f}%")

    with sim_col2:
        st.markdown("### 🌡️ Climate Scenario")
        sst_delta = st.slider("SST change (°C)", -3.0, 5.0, 0.0, 0.5, key="sst_delta")
        monsoon_delay = st.slider("Monsoon delay (weeks)", 0, 8, 0, key="monsoon_delay")
        chl_delta = st.slider("Chlorophyll change (mg/m³)", -2.0, 3.0, 0.0, 0.1, key="chl_delta")

        climate_temp = temp + sst_delta
        # Monsoon delay reduces chlorophyll availability
        climate_chl = max(0.1, chl + chl_delta - monsoon_delay * 0.15)

        climate_input = pd.DataFrame({
            "temperature": [climate_temp],
            "salinity": [sal],
            "chlorophyll": [climate_chl],
        })
        climate_scaled = scaler.transform(climate_input)
        climate_prob = round(model.predict_proba(climate_scaled)[0][1] * 100, 2)

        st.metric("Climate Temperature", f"{climate_temp:.2f} °C", delta=f"{sst_delta:+.1f}°C")
        st.metric("Climate Chlorophyll", f"{climate_chl:.2f} mg/m³")
        st.metric("Climate Probability", f"{climate_prob:.1f}%", delta=f"{climate_prob - probability:+.1f}%")

    # ── Projected Hotspot Shift ──────────────────────
    st.subheader("🗺️ Projected Hotspot Shift (30-day scenario)")
    scenario_df = map_df.copy()
    scenario_df["temperature"] = scenario_df["temperature"] + sst_delta
    scenario_df["chlorophyll"] = (scenario_df["chlorophyll"] + chl_delta - monsoon_delay * 0.15).clip(lower=0.1)

    scenario_features = scenario_df[["temperature", "salinity", "chlorophyll"]]
    scenario_scaled = scaler.transform(scenario_features)
    scenario_df["scenario_probability"] = model.predict_proba(scenario_scaled)[:, 1] * 100

    scenario_filtered = scenario_df[scenario_df["scenario_probability"] >= min_prob]

    if not scenario_filtered.empty:
        scenario_fig = px.scatter_mapbox(
            scenario_filtered,
            lat="latitude",
            lon="longitude",
            color="scenario_probability",
            size="scenario_probability",
            zoom=4,
            center={"lat": 12.0, "lon": 80.0},
            hover_data=["temperature", "salinity", "chlorophyll"],
            mapbox_style="open-street-map",
            height=500,
            color_continuous_scale="YlOrRd",
            title=f"Scenario: SST {sst_delta:+.1f}°C, Monsoon delay {monsoon_delay} weeks",
        )
        st.plotly_chart(scenario_fig, use_container_width=True)
    else:
        st.info("No hotspots meet the threshold under this scenario.")


# ═══════════════════════════════════════════════════════
# TAB 9: DATA & MODEL INFO
# ═══════════════════════════════════════════════════════

with tab_data:
    data_tab1, data_tab2, data_tab3 = st.tabs(["📁 Dataset", "🧠 Model", "📡 API Status"])

    with data_tab1:
        st.subheader("📁 Ocean Dataset")
        st.write(f"Total rows: {len(df):,}")
        st.dataframe(df.head(20), use_container_width=True, hide_index=True)

        # Environmental insights
        st.subheader("📊 Environmental Insights")
        insight_col1, insight_col2, insight_col3 = st.columns(3)
        with insight_col1:
            fig_temp = px.histogram(df, x="temperature", nbins=30, title="Temperature Distribution",
                                    color_discrete_sequence=["#00ccff"])
            st.plotly_chart(fig_temp, use_container_width=True)
        with insight_col2:
            fig_sal = px.histogram(df, x="salinity", nbins=30, title="Salinity Distribution",
                                   color_discrete_sequence=["#00ff88"])
            st.plotly_chart(fig_sal, use_container_width=True)
        with insight_col3:
            fig_chl = px.histogram(df, x="chlorophyll", nbins=30, title="Chlorophyll Distribution",
                                   color_discrete_sequence=["#ffaa00"])
            st.plotly_chart(fig_chl, use_container_width=True)

    with data_tab2:
        st.subheader("🧠 AI Model Information")
        st.write("**Model:** Random Forest Classifier")
        st.write("**Features:** Temperature, Salinity, Chlorophyll")
        st.write(f"**Training samples:** {len(csv_df):,}")
        st.write("**Estimators:** 200 trees, max depth 5")
        st.write("**Scaler:** StandardScaler")

        st.subheader("🤖 SmartFish AI Pipeline")
        st.markdown("""
        1. 📡 Ocean data ingestion (7 API sources + fallback chain)
        2. 🧹 Cleaning & preprocessing
        3. 🧠 AI probability prediction (Random Forest)
        4. 🎯 PFZ fusion & agreement scoring
        5. 🗺️ Hotspot mapping & route optimization
        6. 🔒 Privacy pipeline (grid + k-anon + T+72h)
        7. 📱 WhatsApp/SMS advisory push
        8. 🌱 Sustainability recommendation
        """)

    with data_tab3:
        st.subheader("📡 Data Source Status")

        if API_AVAILABLE:
            try:
                sources = get_data_sources_summary()
                if sources:
                    source_data = []
                    for name, info in sources.items():
                        source_data.append({
                            "Source": name,
                            "Status": "✅ Available" if info.get("available") else "❌ Unavailable",
                            "Last Fetch": info.get("last_fetch", "Never"),
                            "Auth Required": "Yes" if info.get("auth_required") else "No",
                            "Fallback Position": info.get("fallback_position", "—"),
                        })
                    st.dataframe(pd.DataFrame(source_data), use_container_width=True, hide_index=True)
            except Exception:
                st.info("API status check unavailable.")
        else:
            st.markdown("""
            | Source | Type | Auth | Status |
            |--------|------|------|--------|
            | Open-Meteo Marine | SST, Wave, Wind | None (free) | 🟡 Module loading |
            | Copernicus Marine | SST, Salinity, Chlorophyll | Username/Password | ⏸️ Needs credentials |
            | INCOIS PFZ | Fishing zone advisories | None | 📋 Demo data |
            | INCOIS OSF | Ocean state forecast | None | 📋 Demo data |
            | IMD Warnings | Marine weather alerts | None | 📋 Demo data |
            | NOAA ERDDAP | SST, Chlorophyll (fallback) | None (free) | 🟡 Module loading |
            """)


# ═══════════════════════════════════════════════════════
# FOOTER
# ═══════════════════════════════════════════════════════

st.divider()
st.markdown("""
<div style='text-align: center; color: #888; font-size: 13px;'>
    SmartFish AI · Phase 2 POC · AquaAirX MATSYA Challenge 2026<br>
    Team: CMR Institute of Technology — Spurthi A, Saharsh S, Srujan Mankar · Mentor: Shyam Sunder Hegde<br>
    <em>Give value first, ask for data second.</em>
</div>
""", unsafe_allow_html=True)

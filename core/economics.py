"""
B8: Economic Impact Estimator — Upgraded.
Calculates direct diesel fuel savings, operational efficiency gains,
revenue upside, and carbon abatement (CO2) from using AI-guided precision hotspots
versus conventional exploratory/random search fishing.
"""

from typing import Dict, Any

DIESEL_CO2_KG_PER_LITER = 2.68  # International Maritime Organization (IMO) factor


def estimate_trip_savings(
    probability: float,
    distance_to_zone_km: float,
    fuel_cost_per_hour: float = 350.0,
    avg_trip_hours: float = 8.0,
    fuel_price_per_liter: float = 95.0,
    boat_speed_knots: float = 8.0,
    fuel_consumption_lph: float = 15.0
) -> Dict[str, Any]:
    """
    Computes comparative economics between SmartFish AI guided navigation and unguided random search:
      - Random search baseline: vessel cruises 2.5x distance searching for thermal fronts / surface signs.
      - Guided navigation: vessel steams directly to verified high-probability aggregation hotspot.
    """
    # Convert boat speed from knots to km/h (1 knot = 1.852 km/h)
    speed_kmh = max(2.0, boat_speed_knots * 1.852)

    # Guided travel time (one-way to zone and return)
    transit_distance_km = distance_to_zone_km * 2.0
    transit_time_hours = transit_distance_km / speed_kmh
    # Active fishing time on target
    fishing_time_hours = max(2.0, avg_trip_hours - transit_time_hours)
    total_guided_hours = transit_time_hours + (fishing_time_hours * 0.7)  # idle/trolling consumption

    # Fuel used in guided trip (L)
    guided_fuel_liters = (transit_time_hours * fuel_consumption_lph) + (fishing_time_hours * fuel_consumption_lph * 0.5)
    guided_fuel_cost = guided_fuel_liters * fuel_price_per_liter

    # Random search baseline assumptions:
    # 2.2x distance searched, engines running at cruise constantly
    random_trip_hours = max(avg_trip_hours, avg_trip_hours * 1.3)
    random_fuel_liters = random_trip_hours * fuel_consumption_lph * 0.95
    random_fuel_cost = random_fuel_liters * fuel_price_per_liter

    # Savings
    fuel_saved_liters = max(0.0, random_fuel_liters - guided_fuel_liters)
    money_saved_inr = max(0.0, random_fuel_cost - guided_fuel_cost)
    time_saved_hours = max(0.0, random_trip_hours - total_guided_hours)
    carbon_saved_kg = fuel_saved_liters * DIESEL_CO2_KG_PER_LITER

    # Catch & Revenue projection based on model probability
    # Base catch expectation for artisanal motorized boat: 120kg to 350kg
    expected_catch_kg = round((probability / 100.0) * 280.0, 1)
    avg_dockside_price_per_kg = 180.0  # INR/kg
    estimated_revenue_inr = round(expected_catch_kg * avg_dockside_price_per_kg, 0)

    # Net margin
    net_guided_profit = estimated_revenue_inr - guided_fuel_cost
    roi = round((money_saved_inr / max(1.0, guided_fuel_cost)) * 100.0, 1)

    return {
        "guided_fuel_cost": round(guided_fuel_cost, 0),
        "random_search_fuel_cost": round(random_fuel_cost, 0),
        "fuel_saved_liters": round(fuel_saved_liters, 1),
        "money_saved": round(money_saved_inr, 0),
        "time_saved_hours": round(time_saved_hours, 1),
        "guided_time_hours": round(total_guided_hours, 1),
        "random_time_hours": round(random_trip_hours, 1),
        "expected_catch_kg": expected_catch_kg,
        "estimated_revenue": estimated_revenue_inr,
        "net_profit": round(net_guided_profit, 0),
        "roi_percentage": roi,
        "carbon_saved_kg": round(carbon_saved_kg, 1)
    }


def format_economics_card(savings: Dict[str, Any]) -> str:
    """Format markdown summary card for Streamlit display."""
    return f"""
#### 💡 Estimated Trip Benefit (SmartFish AI vs Random Scouting)
* ⛽ **Diesel Fuel Saved:** **{savings['fuel_saved_liters']} Liters** (~₹ {savings['money_saved']:,.0f} saved per voyage)
* ⏱️ **Search Time Eliminated:** **{savings['time_saved_hours']} Hours**
* 🐟 **Projected Catch:** **{savings['expected_catch_kg']} kg** (Est. Revenue: ₹ {savings['estimated_revenue']:,.0f})
* 🌿 **Carbon Abatement:** **{savings['carbon_saved_kg']} kg CO₂** avoided
* 📈 **Voyage Efficiency Gain:** **+{savings['roi_percentage']}%** cost reduction
"""

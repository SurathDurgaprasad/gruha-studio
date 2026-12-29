"""Shared fixtures for the facts guard tests (tests/test_guard.py) and the browser parity test."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# The sample flat with every kind of fact filled in, so each check has something to compare against.
def rich_facts() -> dict:
    base = json.loads((ROOT / "sample/neeladri-1204.json").read_text())
    return dict(base, maintenance_inr=3500, rera="P02400001234", possession="December 2027",
                nearby=["Metro station, 1.2 km", "Inorbit Mall, 4 km", "Botanical Garden 3 km",
                        "DPS school, 10 minutes"],
                amenities=base["amenities"] + ["Gymnasium"])


GOOD = ("3 BHK East-facing apartment in Neeladri Residency, Kondapur, Hyderabad. "
        "Price ₹1.42 Cr (₹1,42,00,000), about ₹10,597 per sq ft on carpet area. "
        "Carpet area 1,340 sq ft (124.5 sq m); super built-up area 1,820 sq ft. "
        "3 bedrooms, 3 bathrooms, 2 balconies, 12th floor of 18. "
        "Maintenance ₹3,500/month. Possession December 2027. "
        "Amenities: Swimming pool, Clubhouse, gym, 24x7 security. "
        "Metro station 1.2 km, Inorbit Mall 4 km. "
        "Call Ravi Kumar on +91 98765 43210 or write to ravi@samplerealty.example. TS RERA No. P02400001234.")

# (replace this, with this, problem the guard must report)
MUTATIONS = [
    ("₹1.42 Cr", "₹1.15 Cr", "price ₹1.15 Cr is not in the facts"),
    ("(₹1,42,00,000)", "(₹14.2 L)", "price ₹14.2 L is not in the facts"),
    ("₹1,42,00,000", "₹14,200,000", "₹14,200,000: write rupee amounts with Indian digit grouping, e.g. 1,25,00,000"),
    ("₹1.42 Cr", "₹14.2 million", "₹14.2 million: write prices in lakh or crore, not million or thousand"),
    ("₹3,500/month", "₹0.0035 Cr/month", "₹0.0035 Cr: amounts under 1 crore are written in lakh or rupees"),
    ("₹1.42 Cr", "₹1.42", "price ₹1.42 is not in the facts"),
    ("₹3,500/month", "₹2,500/month", "monthly amount ₹2,500 is not in the facts"),
    ("₹10,597 per sq ft", "₹7,999 per sq ft", "price per sq ft ₹7,999 is not in the facts"),
    ("1,340 sq ft (", "1,440 sq ft (", "area 1,440 sq ft is not in the facts"),
    ("1,820 sq ft.", "1,820 sq m.", "1,820 sq m looks like a sq ft figure written as sq m"),
    ("124.5 sq m", "124.5 sq ft", "124.5 sq ft looks like a sq m figure written as sq ft"),
    ("Carpet area 1,340 sq ft", "Carpet area 1,820 sq ft", "area 1,820 sq ft is not in the facts"),
    ("3 BHK", "4 BHK", "4 BHK is not in the facts"),
    ("3 bathrooms", "2 bathrooms", "2 bathrooms is not in the facts"),
    ("3 bedrooms", "four bedrooms", "four bedrooms is not in the facts"),
    ("12th floor", "15th floor", "15th floor of 18 is not in the facts"),
    ("floor of 18", "floor of 30", "12th floor of 30 is not in the facts"),
    ("East-facing", "North-facing", "North-facing is not in the facts"),
    ("Metro station 1.2 km", "Metro station 0.5 km", "0.5 km is not the distance to metro station in the facts"),
    ("Metro station 1.2 km", "Metro station 4 km", "4 km is not the distance to metro station in the facts"),
    ("December 2027", "March 2026", "date March 2026 is not in the facts"),
    ("P02400001234", "P02400009999", "RERA number P02400009999 is not in the facts"),
    ("43210", "43299", "phone number +91 98765 43299 is not the agent's number"),
    ("ravi@", "sales@", "email sales@samplerealty.example is not the agent's email"),
    ("gym,", "gym, Home theatre, Tennis court,", "'theatre' is not in the facts"),
    ("gym,", "gym, helipad,", "'helipad' is not in the facts"),
]

# Accepted on purpose: equivalent ways of writing a supplied fact.
ACCEPTED = [
    GOOD.replace("₹1.42 Cr", "₹142 L"),
    GOOD.replace("₹1.42 Cr", "Rs. 1.42 crore"),
    GOOD.replace("gym", "Gymnasium"),
    GOOD + " 1,340 sq ft carpet · 1,820 sq ft built-up.",
    GOOD + " Possession Q4 2027.",
    GOOD + " DPS school is 10 minutes away.",
    GOOD + " See https://example.com/listings/neeladri-1204 or wa.me/919876543210.",
]

# Never allowed, or not backed by the facts.
RISKY = ["the best address in Kondapur", "guaranteed returns", "100% vastu", "Vastu-compliant",
         "assured rental income", "No.1 project", "world-class living", "lowest price in the city",
         "a risk-free investment", "Only 5 units left!", "Expect 12% appreciation.", "possession in 2028",
         "see https://other.example/x", "1,820 sq ft carpet area.", "Just 5 minutes from the airport",
         "Hurry, limited period offer", "Q1 2027 handover", "100 units sold"]

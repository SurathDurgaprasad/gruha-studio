"""Fact-checker tests: a known-good text passes; each injected wrong fact is caught."""
import pytest

from restudio.factcheck import check_documents, check_text

DISCLOSURE = "Registration no. SAMPLE-RERA-0000. Prices subject to change."

GOOD = (
    "3 BHK East-facing apartment at Aranya Heights, Neelgiri Nagar, Varunapuri. "
    "Price ₹1.25 Cr (₹1,25,00,000), about ₹8,621 per sq ft on carpet area. "
    "Carpet area 1,450 sq ft (134.7 sq m); built-up area 1,780 sq ft. "
    "3 bedrooms, 3 bathrooms, 2 balconies, 12th floor of 22. "
    "Maintenance ₹4,500/month. Possession December 2027. "
    "Amenities: Swimming pool, Clubhouse, Gymnasium, 24x7 security. "
    "Neelgiri Metro Station 1.2 km, Varunapuri Airport 18 km. "
    "Call Kavya Iyer on +91 90000 00012 or write to kavya.iyer@example.com. "
    + DISCLOSURE
)


def codes(report):
    return sorted({i.code for i in report.errors})


def test_good_text_passes(facts):
    r = check_text(facts, GOOD, doc="good")
    assert r.errors == [], [str(e) for e in r.errors]
    assert r.ok


def test_extracts_claims_for_audit(facts):
    r = check_text(facts, GOOD, doc="good")
    kinds = {c.kind for c in r.claims}
    assert {"price", "area", "count", "floor", "facing", "distance", "possession",
            "registration", "phone", "email", "amenity", "maintenance"} <= kinds


# ---------------- price ----------------
def test_wrong_price_caught(facts):
    r = check_text(facts, GOOD.replace("₹1.25 Cr", "₹1.15 Cr"))
    assert "price_mismatch" in codes(r)


def test_lakh_equivalent_is_accepted(facts):
    r = check_text(facts, GOOD.replace("₹1.25 Cr", "₹125 L"))
    assert r.ok, [str(e) for e in r.errors]


def test_lakh_crore_inconsistency_caught(facts):
    # ₹1.25 Cr is ₹125 L, not ₹12.5 L
    r = check_text(facts, GOOD.replace("(₹1,25,00,000)", "(₹12.5 L)"))
    assert "price_mismatch" in codes(r)


def test_western_grouping_flagged_as_format(facts):
    r = check_text(facts, GOOD.replace("₹1,25,00,000", "₹12,500,000"))
    assert "price_format" in codes(r)


def test_million_flagged_as_format(facts):
    r = check_text(facts, GOOD.replace("₹1.25 Cr", "₹12.5 million"))
    assert "price_format" in codes(r)


def test_sub_crore_in_crore_flagged(facts):
    r = check_text(facts, GOOD.replace("₹4,500/month", "₹0.0045 Cr/month"))
    assert "price_format" in codes(r)


def test_price_without_unit_caught(facts):
    r = check_text(facts, GOOD.replace("₹1.25 Cr", "₹1.25"))
    assert "price_mismatch" in codes(r)


def test_rs_prefix_and_word_units(facts):
    r = check_text(facts, GOOD.replace("₹1.25 Cr", "Rs. 1.25 crore"))
    assert r.ok, [str(e) for e in r.errors]


def test_wrong_maintenance_caught(facts):
    r = check_text(facts, GOOD.replace("₹4,500/month", "₹3,500/month"))
    assert "price_mismatch" in codes(r)


def test_wrong_price_per_sqft_caught(facts):
    r = check_text(facts, GOOD.replace("₹8,621 per sq ft", "₹7,999 per sq ft"))
    assert "price_mismatch" in codes(r)


# ---------------- area & units ----------------
def test_wrong_area_caught(facts):
    r = check_text(facts, GOOD.replace("1,450 sq ft", "1,550 sq ft"))
    assert "area_mismatch" in codes(r)


def test_sqft_value_labelled_sqm_is_unit_mismatch(facts):
    r = check_text(facts, GOOD.replace("1,780 sq ft", "1,780 sq m"))
    assert "unit_mismatch" in codes(r)


def test_sqm_value_labelled_sqft_is_unit_mismatch(facts):
    r = check_text(facts, GOOD.replace("134.7 sq m", "134.7 sq ft"))
    assert "unit_mismatch" in codes(r)


def test_carpet_builtup_swap_caught(facts):
    text = GOOD.replace("Carpet area 1,450 sq ft", "Carpet area 1,780 sq ft")
    r = check_text(facts, text)
    assert "area_mismatch" in codes(r)


# ---------------- counts / floor / facing ----------------
def test_wrong_bhk_caught(facts):
    assert "count_mismatch" in codes(check_text(facts, GOOD.replace("3 BHK", "4 BHK")))


def test_wrong_bathrooms_caught(facts):
    assert "count_mismatch" in codes(check_text(facts, GOOD.replace("3 bathrooms", "2 bathrooms")))


def test_word_number_bedrooms_caught(facts):
    assert "count_mismatch" in codes(check_text(facts, GOOD.replace("3 bedrooms", "four bedrooms")))


def test_wrong_floor_caught(facts):
    assert "floor_mismatch" in codes(check_text(facts, GOOD.replace("12th floor", "15th floor")))


def test_wrong_total_floors_caught(facts):
    assert "floor_mismatch" in codes(check_text(facts, GOOD.replace("floor of 22", "floor of 30")))


def test_wrong_facing_caught(facts):
    assert "facing_mismatch" in codes(check_text(facts, GOOD.replace("East-facing", "North-facing")))


# ---------------- location / dates / ids / contact ----------------
def test_wrong_distance_caught(facts):
    assert "distance_mismatch" in codes(check_text(facts, GOOD.replace("Station 1.2 km", "Station 0.5 km")))


def test_distance_attributed_to_wrong_landmark(facts):
    # 18 km is real, but not for the metro station
    assert "distance_mismatch" in codes(check_text(facts, GOOD.replace("Station 1.2 km", "Station 18 km")))


def test_wrong_possession_caught(facts):
    assert "possession_mismatch" in codes(check_text(facts, GOOD.replace("December 2027", "March 2026")))


def test_wrong_registration_caught(facts):
    r = check_text(facts, GOOD.replace("SAMPLE-RERA-0000", "SAMPLE-RERA-1234"))
    assert "registration_mismatch" in codes(r)


def test_wrong_phone_caught(facts):
    assert "contact_mismatch" in codes(check_text(facts, GOOD.replace("00012", "00099")))


def test_wrong_email_caught(facts):
    assert "contact_mismatch" in codes(check_text(facts, GOOD.replace("kavya.iyer@", "sales@")))


# ---------------- amenities & claims ----------------
def test_unlisted_amenity_caught(facts):
    r = check_text(facts, GOOD.replace("Gymnasium,", "Gymnasium, Home theatre, Tennis court,"))
    assert "unlisted_amenity" in codes(r)
    flagged = " ".join(i.snippet.lower() for i in r.errors)
    assert "theatre" in flagged and "tennis" in flagged


def test_amenity_synonym_accepted(facts):
    r = check_text(facts, GOOD.replace("Gymnasium", "gym"))
    assert r.ok, [str(e) for e in r.errors]


@pytest.mark.parametrize("phrase", [
    "the best address in Varunapuri", "guaranteed returns", "100% vastu",
    "Vastu-compliant", "assured rental income", "No.1 project", "world-class living",
    "lowest price in the city", "a risk-free investment",
])
def test_risky_claims_caught(facts, phrase):
    r = check_text(facts, GOOD + " " + phrase + ".")
    assert "risky_claim" in codes(r), phrase


def test_approved_claim_allowed(facts):
    facts.approved_claims.append("Vastu-compliant")
    r = check_text(facts, GOOD + " Vastu-compliant layout.")
    assert r.ok, [str(e) for e in r.errors]


# ---------------- disclosures ----------------
def test_missing_registration_disclosure(facts):
    r = check_text(facts, GOOD.replace("Registration no. SAMPLE-RERA-0000.", ""))
    assert "missing_disclosure" in codes(r)


def test_missing_price_disclaimer(facts):
    r = check_text(facts, GOOD.replace("Prices subject to change.", ""))
    assert "missing_disclosure" in codes(r)


# ---------------- unverified numbers ----------------
def test_unverified_number_caught(facts):
    r = check_text(facts, GOOD + " Only 5 units left!")
    assert "unverified_number" in codes(r)


def test_percentage_caught(facts):
    r = check_text(facts, GOOD + " Expect 12% appreciation.")
    assert "unverified_number" in codes(r) or "risky_claim" in codes(r)


# ---------------- multi-document ----------------
def test_check_documents_aggregates_and_names_doc(facts):
    rep = check_documents(facts, {"a": GOOD, "b": GOOD.replace("3 BHK", "2 BHK")})
    assert not rep.ok
    assert {i.doc for i in rep.errors} == {"b"}
    d = rep.to_dict()
    assert d["ok"] is False and d["documents_checked"] == 2
    assert d["error_count"] == len(rep.errors)


def test_area_label_after_number(facts):
    text = GOOD + " 1,450 sq ft carpet · 1,780 sq ft built-up."
    r = check_text(facts, text)
    assert r.ok, [str(e) for e in r.errors]


def test_area_label_after_number_swapped_caught(facts):
    text = GOOD + " 1,780 sq ft carpet area."
    assert "area_mismatch" in codes(check_text(facts, text))


def test_landmark_name_wrapped_across_lines(facts):
    text = GOOD + " Lotus Valley\nSchool 2.5 km, Sanjeevani Hospital 3 km."
    r = check_text(facts, text)
    assert r.ok, [str(e) for e in r.errors]

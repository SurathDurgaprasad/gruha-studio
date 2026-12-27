import json

import pytest

from restudio.facts import Facts, FactsError, load_facts
from conftest import SAMPLE


def test_load_yaml_sample():
    f = load_facts(SAMPLE)
    assert f.bhk == 3
    assert f.price_inr == 12_500_000
    assert f.registration_number == "SAMPLE-RERA-0000"
    assert "Swimming pool" in f.amenities
    assert f.landmarks[0].name == "Neelgiri Metro Station"
    assert f.landmarks[0].distance_km == 1.2


def test_load_json_equivalent(tmp_path, raw_facts):
    p = tmp_path / "facts.json"
    p.write_text(json.dumps(raw_facts), encoding="utf-8")
    assert load_facts(p).carpet_area_sqft == 1450


def test_missing_required_field_rejected(raw_facts):
    bad = dict(raw_facts)
    del bad["registration_number"]
    with pytest.raises(FactsError, match="registration_number"):
        Facts.from_dict(bad)


def test_built_up_smaller_than_carpet_rejected(raw_facts):
    bad = dict(raw_facts, built_up_area_sqft=1000)
    with pytest.raises(FactsError, match="built_up"):
        Facts.from_dict(bad)


def test_floor_above_total_rejected(raw_facts):
    bad = dict(raw_facts, floor=30)
    with pytest.raises(FactsError, match="floor"):
        Facts.from_dict(bad)


def test_possession_parsed(facts):
    assert facts.possession_year == 2027
    assert facts.possession_month == 12
    assert facts.possession_label == "December 2027"


def test_fake_contact_only(raw_facts):
    bad = dict(raw_facts, agent=dict(raw_facts["agent"], email="someone@gmail.com"))
    with pytest.raises(FactsError, match="example"):
        Facts.from_dict(bad)

import json
import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from realestate_studio.approval import NotApproved, approve, require_approval  # noqa: E402
from realestate_studio.guard import check_line, guard_pack  # noqa: E402
from realestate_studio.model import Property, check_facts  # noqa: E402
from realestate_studio.pipeline import draft, publish  # noqa: E402
from realestate_studio.writer import ClaudeWriter, TemplateWriter  # noqa: E402

SAMPLE = ROOT / "sample" / "neeladri-1204.json"
PHOTOS = ROOT / "sample" / "photos"


@pytest.fixture
def prop():
    return Property.load(SAMPLE)


def test_template_pack_passes_guard(prop):
    pack = TemplateWriter().write(prop)
    assert guard_pack(pack, prop) == []
    assert pack["headline"]["text"] == "3 BHK apartment for sale in Kondapur, Hyderabad"


@pytest.mark.parametrize("line", [
    "TS RERA No. P02400001234 approved project",
    "Just 5 minutes from the metro station",
    "Gated community with tennis court",
    "Guaranteed returns of 12% a year",
    "Price ₹1.25 Cr",
    "Vastu compliant home",
])
def test_guard_rejects_unsupported_claims(prop, line):
    assert check_line(line, prop)


def test_guard_accepts_supplied_facts(prop):
    assert check_line("Corner flat with cross ventilation, 1,340 sq ft carpet, ₹1.42 Cr", prop) == []
    assert check_line("Swimming pool and gym in the clubhouse", prop) == []


def test_missing_rera_blocks_approval(prop, tmp_path):
    prop.rera = ""
    assert {m["field"] for m in check_facts(prop)["publish"]} == {"rera"}
    with pytest.raises(NotApproved):
        approve(tmp_path, prop, "Ravi")


def test_missing_required_fact_blocks_draft(prop, tmp_path):
    prop.price_inr = None
    r = draft(prop, tmp_path)
    assert not r["ok"] and r["issues"]["required"][0]["field"] == "price_inr"


def test_bad_facts_are_errors(prop):
    prop.floor, prop.total_floors = 20, 18
    assert any(m["field"] == "floor" for m in check_facts(prop)["errors"])


def test_changed_facts_reset_approval(prop, tmp_path):
    draft(prop, tmp_path)
    approve(tmp_path, prop, "Ravi")
    require_approval(tmp_path, prop)
    prop.price_inr = 13900000
    with pytest.raises(NotApproved):
        require_approval(tmp_path, prop)
    draft(prop, tmp_path)
    assert not (tmp_path / "approval.json").exists()


def test_publish_needs_approval_then_writes_pack(prop, tmp_path):
    draft(prop, tmp_path)
    with pytest.raises(NotApproved):
        publish(prop, PHOTOS, tmp_path, with_video=False)
    approve(tmp_path, prop, "Ravi")
    m = publish(prop, PHOTOS, tmp_path, with_video=False)
    pub = tmp_path / "publish"
    assert (pub / "brochure.pdf").read_bytes()[:5] == b"%PDF-"
    html = (pub / "listing" / "index.html").read_text()
    assert "₹1.42 Cr" in html and "Approved by Ravi" in html
    assert (pub / "listing" / "img" / "exterior.jpg").exists()
    assert "whatsapp-message.txt" in m["files"]


def test_unknown_field_is_rejected():
    with pytest.raises(ValueError):
        Property.from_dict({"locality": "Kondapur", "sea_view": True})


def test_claude_writer_falls_back_without_sdk(prop, monkeypatch):
    monkeypatch.setitem(sys.modules, "anthropic", None)
    pack = ClaudeWriter().write(prop)
    assert pack["meta"]["writer"] == "template" and "writer_note" in pack["meta"]


def test_claude_output_still_goes_through_guard(prop, tmp_path, monkeypatch):
    ai = {"description": [{"text": "Bright 3 BHK on the 12th floor with a lake view and HMDA approval.", "facts": ["bhk"]},
                          {"text": "It has 1,340 sq ft of carpet area.", "facts": ["carpet_sqft"]}],
          "social": {"instagram": [], "facebook": [], "linkedin": []},
          "whatsapp": {"short": [], "broadcast": []}, "reel_voiceover": []}

    class Resp:
        stop_reason = "end_turn"; model = "fake"
        content = [types.SimpleNamespace(type="text", text=json.dumps(ai))]

    class Client:
        def __init__(self): self.beta = types.SimpleNamespace(messages=types.SimpleNamespace(create=lambda **k: Resp()))

    monkeypatch.setitem(sys.modules, "anthropic", types.SimpleNamespace(Anthropic=Client))
    r = draft(prop, tmp_path, writer="claude")
    texts = [l["text"] for l in r["pack"]["description"]]
    assert texts == ["It has 1,340 sq ft of carpet area."]
    assert any("lake" in " ".join(x["problems"]) for x in r["rejected"])

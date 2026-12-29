"""Facts guard: a known-good text passes; each injected wrong fact is caught with a clear reason.

Ported from the laptop build's fact-checker tests (tests/test_factcheck.py there), adapted to this
studio's property model: free-text possession and nearby places, the agent's own words as the facts.
"""
import json
import sys

import pytest

from guard_cases import ACCEPTED, GOOD, MUTATIONS, RISKY, ROOT, rich_facts

sys.path.insert(0, str(ROOT))
from realestate_studio.approval import approve  # noqa: E402
from realestate_studio.guard import (FactsCheckFailed, check_documents, check_line, guard_pack,  # noqa: E402
                                     html_visible_text)
from realestate_studio.model import Property  # noqa: E402
from realestate_studio.pipeline import draft, publish  # noqa: E402
from realestate_studio.writer import TemplateWriter  # noqa: E402


@pytest.fixture
def rich():
    return Property.from_dict(rich_facts())


def test_good_text_passes(rich):
    assert check_line(GOOD, rich) == []


@pytest.mark.parametrize("old,new,problem", MUTATIONS, ids=[m[1] for m in MUTATIONS])
def test_wrong_fact_is_caught(rich, old, new, problem):
    assert old in GOOD
    assert problem in check_line(GOOD.replace(old, new), rich)


@pytest.mark.parametrize("text", ACCEPTED)
def test_equivalent_forms_accepted(rich, text):
    assert check_line(text, rich) == []


@pytest.mark.parametrize("text", RISKY)
def test_risky_or_unsupported_claims_caught(rich, text):
    assert check_line(text, rich)


def test_agents_own_words_count_as_facts(rich):
    rich.highlights.append("Private terrace of 200 sq ft, 15% lower maintenance than nearby towers")
    assert check_line("Comes with a 200 sq ft terrace.", rich) == []
    assert check_line("15% lower maintenance than nearby towers.", rich) == []
    assert check_line("Comes with a 300 sq ft terrace.", rich)


def test_rent_price_may_be_written_per_month():
    p = Property.from_dict(dict(rich_facts(), listing_type="Rent", price_inr=65000))
    assert check_line("Rent ₹65,000 per month, maintenance ₹3,500 a month.", p) == []
    assert check_line("Rent ₹60,000 per month.", p) == ["monthly amount ₹60,000 is not in the facts"]


def test_plot_areas_in_sq_yd_sq_ft_and_sq_m():
    p = Property.from_dict(dict(rich_facts(), property_type="Plot", bhk=None, carpet_sqft=None,
                                super_builtup_sqft=None, plot_sqyd=240, price_inr=9500000))
    assert check_line("Plot of 240 sq yd (2,160 sq ft, 200.7 sq m) at ₹95 L.", p) == []
    assert "area 260 sq yd is not in the facts" in check_line("Plot of 260 sq yd.", p)
    assert "price ₹96 L is not in the facts" in check_line("Plot at ₹96 L.", p)


def test_house_rounding_of_crore_prices_is_accepted():
    p = Property.from_dict(dict(rich_facts(), price_inr=11250000))
    assert check_line("Price ₹1.13 Cr.", p) == []
    assert check_line("Price ₹1.1 Cr.", p) == ["price ₹1.1 Cr is not in the facts"]


def test_rera_word_needs_a_rera_number(rich):
    assert check_line("RERA No. P02400001234", rich) == []
    rich.rera = "Not applicable"
    assert check_line("RERA No. P02400001234", rich)


@pytest.mark.parametrize("variant", ["base", "rent", "plot", "rich"])
def test_template_copy_always_passes(variant):
    base = json.loads((ROOT / "sample/neeladri-1204.json").read_text())
    facts = {"base": base, "rich": rich_facts(),
             "rent": dict(base, listing_type="Rent", price_inr=65000, price_note="", project_name="", facing="", floor=None),
             "plot": dict(base, property_type="Plot", bhk=None, carpet_sqft=None, super_builtup_sqft=None, plot_sqyd=240,
                          highlights=[], photos=[], bathrooms=None, balconies=None, price_inr=9500000)}[variant]
    p = Property.from_dict(facts)
    assert guard_pack(TemplateWriter().write(p), p) == []


def test_html_visible_text_reads_what_a_buyer_sees():
    html = ('<html><head><title>3 BHK</title><style>.x{width:999px}</style></head><body>'
            '<div><b>1,340 sq ft</b>Carpet area</div><img alt="Helipad on the roof" src="a.jpg">'
            '<script>var n = 12345;</script><p>Price&nbsp;&#8377;1.42 Cr</p></body></html>')
    text = html_visible_text(html)
    assert text.splitlines() == ["3 BHK", "1,340 sq ft Carpet area", "Helipad on the roof", "Price ₹1.42 Cr"]


def test_check_documents_names_the_document_and_line(rich):
    found = check_documents({"a.txt": "3 BHK flat\nPrice ₹1.42 Cr", "b.txt": "4 BHK flat"}, rich)
    assert found == [{"where": "b.txt", "text": "4 BHK flat", "problems": ["4 BHK is not in the facts"]}]


def test_published_files_are_checked_again(tmp_path, monkeypatch):
    """A template change that adds an unsupported claim to the listing page stops the publish."""
    import realestate_studio.listing as listing
    p = Property.load(ROOT / "sample/neeladri-1204.json")
    draft(p, tmp_path)
    approve(tmp_path, p, "Ravi")
    real = listing.render_listing
    monkeypatch.setattr(listing, "render_listing",
                        lambda *a, **k: real(*a, **k).replace("</main>", "<p>Best price in Kondapur, hurry!</p></main>"))
    with pytest.raises(FactsCheckFailed, match="hurry"):
        publish(p, ROOT / "sample/photos", tmp_path, with_video=False)
    assert not (tmp_path / "publish").exists()


def test_brochure_pdf_text_passes_the_guard(tmp_path):
    pypdf = pytest.importorskip("pypdf")
    from realestate_studio.brochure import build_brochure
    from realestate_studio.listing import approval_stamp
    p = Property.load(ROOT / "sample/neeladri-1204.json")
    r = draft(p, tmp_path)
    rec = approve(tmp_path, p, "Ravi")
    pdf = build_brochure(p, r["pack"], ROOT / "sample/photos", tmp_path / "b.pdf", approved=rec)
    text = "\n".join(page.extract_text() for page in pypdf.PdfReader(str(pdf)).pages)
    assert "₹1.42 Cr" in text and "Approved by Ravi" in text
    assert check_documents({"brochure.pdf": text}, p, ignore=(approval_stamp(p, rec),)) == []


def test_verify_rechecks_a_published_folder(tmp_path):
    from realestate_studio.cli import main
    from realestate_studio.pipeline import verify
    p = Property.load(ROOT / "sample/neeladri-1204.json")
    draft(p, tmp_path)
    approve(tmp_path, p, "Ravi")
    publish(p, ROOT / "sample/photos", tmp_path, with_video=False)
    assert verify(p, tmp_path) == []
    p.price_inr, p.carpet_sqft = 13900000, 1300
    found = verify(p, tmp_path)
    assert {x["where"] for x in found} >= {"listing/index.html", "whatsapp-message.txt"}
    assert any("price ₹1.42 Cr is not in the facts" in x["problems"] for x in found)
    changed = tmp_path / "changed.json"
    changed.write_text(json.dumps(p.to_dict()))
    with pytest.raises(SystemExit) as e:
        main(["verify", "--property", str(changed), "--out", str(tmp_path)])
    assert "not supported" in str(e.value.code)

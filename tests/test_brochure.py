import pytest

from restudio.brochure import build_brochure_pdf, pdf_text, render_brochure_html
from restudio.copywriting import TemplateCopyProvider
from restudio.factcheck import check_text, html_visible_text
from restudio.images import generate_photos


@pytest.fixture(scope="module")
def built(raw_facts, tmp_path_factory):
    from restudio.facts import Facts
    f = Facts.from_dict(dict(raw_facts))
    d = tmp_path_factory.mktemp("brochure")
    photos = generate_photos(f, d)
    html = render_brochure_html(f, photos, TemplateCopyProvider().generate(f))
    (d / "brochure.html").write_text(html, encoding="utf-8")
    return d, html


def test_brochure_has_three_pages(built):
    _, html = built
    assert html.count('class="page') == 3


def test_brochure_text_passes_facts_check(facts, built):
    _, html = built
    r = check_text(facts, html_visible_text(html), "brochure")
    assert r.ok, [str(e) for e in r.errors]


def test_brochure_wrong_facts_injected_caught(facts, built):
    _, html = built
    facts.carpet_area_sqft = 1500
    facts.built_up_area_sqft = 1800
    r = check_text(facts, html_visible_text(html), "brochure")
    assert "area_mismatch" in {e.code for e in r.errors}


@pytest.mark.slow
def test_pdf_render_2_to_4_pages_and_text_verified(facts, built):
    d, _ = built
    pdf = build_brochure_pdf(d / "brochure.html", d / "brochure.pdf")
    from pypdf import PdfReader
    n = len(PdfReader(str(pdf)).pages)
    assert 2 <= n <= 4
    text = pdf_text(pdf)
    assert "SAMPLE-RERA-0000" in text
    assert "subject to change" in text.lower()
    r = check_text(facts, text, "brochure.pdf")
    assert r.ok, [str(e) for e in r.errors]

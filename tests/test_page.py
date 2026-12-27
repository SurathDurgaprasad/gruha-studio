import re

import pytest

from restudio.copywriting import TemplateCopyProvider
from restudio.factcheck import check_text, html_visible_text
from restudio.images import generate_photos
from restudio.page import render_listing_page


@pytest.fixture(scope="module")
def page_dir(tmp_path_factory):
    return tmp_path_factory.mktemp("page")


@pytest.fixture(scope="module")
def photos(raw_facts, page_dir):
    from restudio.facts import Facts
    return generate_photos(Facts.from_dict(dict(raw_facts)), page_dir)


@pytest.fixture
def tmp_path(page_dir):
    return page_dir


@pytest.fixture
def page_html(facts, photos, page_dir):
    copy = TemplateCopyProvider().generate(facts)
    html = render_listing_page(facts, photos, copy)
    (page_dir / "index.html").write_text(html, encoding="utf-8")
    return html


def test_gallery_has_every_photo(facts, page_html):
    for p in facts.photos:
        assert f'src="photos/{p.id}.jpg"' in page_html
    assert 'id="gallery"' in page_html


def test_key_facts_table(page_html):
    table = re.search(r'<table[^>]*id="key-facts".*?</table>', page_html, re.S).group(0)
    for label in ["Price", "Carpet area", "Built-up area", "Floor", "Facing", "Bedrooms",
                  "Bathrooms", "Maintenance", "Possession", "Registration no."]:
        assert f">{label}<" in table, label


def test_amenities_listed(facts, page_html):
    sec = re.search(r'id="amenities".*?</section>', page_html, re.S).group(0)
    for a in facts.amenities:
        assert a.replace("'", "&#39;") in sec or a in sec


def test_map_placeholder_without_api_key(facts, page_html):
    sec = re.search(r'id="location".*?</section>', page_html, re.S).group(0)
    assert "<svg" in sec
    for lm in facts.landmarks:
        assert lm.name in sec
    assert "maps.googleapis" not in page_html and "api_key" not in page_html.lower()


def test_enquiry_form_is_demo_only(page_html):
    assert "mailto:" not in page_html
    form = re.search(r"<form[^>]*>", page_html).group(0)
    assert "action=" not in form
    assert 'id="demo-notice"' in page_html
    assert "nothing was sent" in page_html.lower()


def test_no_external_network_resources(page_html):
    assert not re.search(r'(?:src|href)="(?:https?:)?//', page_html)


def test_page_visible_text_passes_facts_check(facts, page_html):
    text = html_visible_text(page_html)
    r = check_text(facts, text, "page")
    assert r.ok, [str(e) for e in r.errors]


def test_page_with_wrong_facts_injected_is_caught(facts, page_html):
    text = html_visible_text(page_html)
    facts.price_inr = 11_000_000  # stale/wrong facts file vs generated page
    r = check_text(facts, text, "page")
    assert "price_mismatch" in {e.code for e in r.errors}


@pytest.mark.slow
def test_enquiry_submit_shows_demo_notice_in_browser(page_html, tmp_path):
    from restudio.browser import chromium_launch_kwargs
    from playwright.sync_api import sync_playwright

    url = (tmp_path / "index.html").as_uri()
    with sync_playwright() as p:
        b = p.chromium.launch(**chromium_launch_kwargs())
        pg = b.new_page(viewport={"width": 390, "height": 844})
        requests = []
        pg.on("request", lambda r: requests.append(r.url))
        pg.goto(url)
        assert not pg.is_visible("#demo-notice")
        pg.fill("#enq-name", "Test Visitor")
        pg.fill("#enq-phone", "9000000000")
        pg.click("#enq-submit")
        assert pg.is_visible("#demo-notice")
        assert pg.url == url
        pg.click("#gallery .thumbs button:nth-child(2)")
        assert "living" in pg.get_attribute("#gallery-main", "src")
        pg.screenshot(path=str(tmp_path / "mobile.png"), full_page=True)
        b.close()
    assert all(u.startswith("file:") for u in requests), requests

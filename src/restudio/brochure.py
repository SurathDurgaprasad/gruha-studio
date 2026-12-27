"""Brochure: A4 HTML (3 pages) printed to PDF with Playwright Chromium."""
from __future__ import annotations

from pathlib import Path

from jinja2 import Environment, PackageLoader, select_autoescape

from .browser import chromium_launch_kwargs
from .copywriting import CopyBundle, disclosure_line, key_numbers
from .facts import Facts
from .page import facts_rows

_env = Environment(loader=PackageLoader("restudio", "templates"), autoescape=select_autoescape(["html", "j2"]))


def render_brochure_html(f: Facts, photos: list[dict], copy: CopyBundle) -> str:
    return _env.get_template("brochure.html.j2").render(
        f=f, k=key_numbers(f), photos=photos, rows=facts_rows(f),
        description=copy["portal"][1].split(" Registration no.")[0],
        disclosure=disclosure_line(f), floors=list(range(f.total_floors, 0, -1)),
    )


def build_brochure_pdf(html_path: str | Path, pdf_path: str | Path) -> Path:
    from playwright.sync_api import sync_playwright

    html_path, pdf_path = Path(html_path).resolve(), Path(pdf_path)
    with sync_playwright() as p:
        browser = p.chromium.launch(**chromium_launch_kwargs())
        try:
            page = browser.new_page()
            page.goto(html_path.as_uri(), wait_until="load")
            page.pdf(path=str(pdf_path), format="A4", print_background=True, prefer_css_page_size=True)
        finally:
            browser.close()
    return pdf_path


def pdf_text(pdf_path: str | Path) -> str:
    from pypdf import PdfReader

    return "\n".join((pg.extract_text() or "") for pg in PdfReader(str(pdf_path)).pages)

"""A4 brochure PDF (3 pages) drawn with ReportLab."""
from __future__ import annotations

import io
import re
from pathlib import Path

from PIL import Image
from reportlab.graphics import renderPDF
from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing
from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph

from .model import Property

FONTS = Path(__file__).parent / "fonts"
TEAL, ROSE, INK, SAND, MUTED = HexColor("#0f5257"), HexColor("#d6336c"), HexColor("#15232a"), HexColor("#efe5d4"), HexColor("#53636a")
MINT = HexColor("#bfe0da")
W, H = A4
M = 40


def _fonts():
    if "Serif" in pdfmetrics.getRegisteredFontNames():
        return
    pdfmetrics.registerFont(TTFont("Serif", str(FONTS / "YoungSerif-Regular.ttf")))
    for w, n in ((400, "Sans"), (600, "Sans-Semi"), (700, "Sans-Bold")):
        pdfmetrics.registerFont(TTFont(n, str(FONTS / f"Figtree-{w}.ttf")))


def _img(path: Path, w: float, h: float):
    """Centre-crop an image to the box's aspect ratio."""
    im = Image.open(path).convert("RGB")
    tw, th = im.size
    r = w / h
    if tw / th > r:
        nw = int(th * r); im = im.crop(((tw - nw) // 2, 0, (tw - nw) // 2 + nw, th))
    else:
        nh = int(tw / r); im = im.crop((0, (th - nh) // 2, tw, (th - nh) // 2 + nh))
    im.thumbnail((int(w * 2.5), int(h * 2.5)))
    buf = io.BytesIO(); im.save(buf, "JPEG", quality=85); buf.seek(0)
    return ImageReader(buf)


def _para(c, text, x, y_top, width, style):
    p = Paragraph(text, style)
    _, h = p.wrap(width, 1000)
    p.drawOn(c, x, y_top - h)
    return y_top - h


def _qr(c, data: str, x: float, y: float, size: float) -> None:
    """Draw a QR code with ReportLab's own encoder (no extra package), as vectors."""
    w = QrCodeWidget(data, barLevel="M", barBorder=1, barFillColor=INK)
    x0, y0, x1, y1 = w.getBounds()
    d = Drawing(size, size, transform=[size / (x1 - x0), 0, 0, size / (y1 - y0), -x0 * size / (x1 - x0), -y0 * size / (y1 - y0)])
    d.add(w)
    renderPDF.draw(d, c, x, y)


def _esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def build_brochure(p: Property, pack: dict, photos_dir: Path, out: Path, approved: dict | None = None) -> Path:
    _fonts()
    body = ParagraphStyle("b", fontName="Sans", fontSize=10.5, leading=15.5, textColor=INK)
    li = ParagraphStyle("li", parent=body, leftIndent=10, bulletIndent=0, spaceAfter=3)
    h2 = ParagraphStyle("h2", fontName="Serif", fontSize=19, leading=22, textColor=TEAL, spaceAfter=6)
    head = pack["headline"]["text"]
    kf = {k["label"]: k["text"] for k in pack["key_facts"]}
    photos = [ph for ph in p.photos if (photos_dir / ph.file).exists()]
    who = p.agent.name + (f", {p.agent.agency}" if p.agent.agency else "")
    phone = p.agent.whatsapp or p.agent.phone

    c = canvas.Canvas(str(out), pagesize=A4)
    c.setTitle(head); c.setAuthor(who); c.setSubject("Property brochure")

    # Page 1: cover
    ph_h = H * 0.6
    if photos:
        c.drawImage(_img(photos_dir / photos[0].file, W, ph_h), 0, H - ph_h, W, ph_h)
    c.setFillColor(TEAL); c.rect(0, 0, W, H - ph_h, fill=1, stroke=0)
    y = H - ph_h - 36
    y = _para(c, _esc(head), M, y, W - 2 * M, ParagraphStyle("h1", fontName="Serif", fontSize=30, leading=33, textColor=white))
    if pack.get("subhead"):
        y = _para(c, _esc(pack["subhead"]["text"]), M, y - 8, W - 2 * M,
                  ParagraphStyle("s", fontName="Sans", fontSize=12.5, leading=16, textColor=MINT))
    price = kf.get("Price", "")
    main, _, note = price.partition(" (")
    c.setFillColor(white); c.setFont("Sans-Bold", 34); c.drawString(M, y - 46, main)
    if note:
        c.setFont("Sans-Semi", 12.5); c.setFillColor(MINT); c.drawString(M + c.stringWidth(main, "Sans-Bold", 34) + 10, y - 46, note.rstrip(")"))
    cols = [(l, kf[l]) for l in ("Bedrooms", "Carpet area", "Floor", "Possession") if l in kf]
    cw = (W - 2 * M) / max(1, len(cols))
    for i, (label, val) in enumerate(cols):
        x = M + i * cw
        c.setFillColor(white); c.setFont("Sans-Bold", 14); c.drawString(x, 92, val)
        c.setFillColor(MINT); c.setFont("Sans", 10); c.drawString(x, 77, label)
    c.setStrokeColor(HexColor("#2b6b6f")); c.line(M, 58, W - M, 58)
    c.setFillColor(MINT); c.setFont("Sans", 9.5); c.drawString(M, 40, f"{who}  |  {phone}")
    c.setFillColor(ROSE); c.rect(W - M - 64, 36, 64, 14, fill=1, stroke=0)
    c.setFillColor(white); c.setFont("Sans-Bold", 8); c.drawCentredString(W - M - 32, 40, "For " + p.listing_type.lower())
    c.showPage()

    # Page 2: about + details
    c.setFillColor(INK)
    colw = (W - 2 * M - 28) / 2
    y = H - M
    y = _para(c, "About this home", M, y, colw, h2)
    for l in pack["description"]:
        y = _para(c, _esc(l["text"]), M, y - 2, colw, body) - 4
    if pack["highlights"]:
        y = _para(c, "What the owner points out", M, y - 14, colw, h2)
        for l in pack["highlights"]:
            y = _para(c, _esc(l["text"]), M, y, colw, ParagraphStyle("x", parent=li, bulletText="•"))
    yl = y
    x2 = M + colw + 28
    y = _para(c, "Details", x2, H - M, colw, h2) - 4
    for k in pack["key_facts"]:
        c.setFont("Sans", 9.5); c.setFillColor(MUTED); c.drawString(x2, y - 11, k["label"])
        yy = _para(c, _esc(k["text"]), x2 + 92, y, colw - 92, ParagraphStyle("v", parent=body, fontName="Sans-Semi", fontSize=10))
        y = min(y - 18, yy - 4)
        c.setStrokeColor(HexColor("#d9e2e1")); c.line(x2, y + 2, x2 + colw, y + 2)
    if pack["amenities"]:
        y = _para(c, "In the project", x2, y - 16, colw, h2)
        for l in pack["amenities"]:
            y = _para(c, _esc(l["text"]), x2, y, colw, ParagraphStyle("x", parent=li, bulletText="•"))
    if pack["nearby"]:
        y = _para(c, "Nearby", x2, y - 16, colw, h2)
        for l in pack["nearby"]:
            y = _para(c, _esc(l["text"]), x2, y, colw, ParagraphStyle("x", parent=li, bulletText="•"))
    bottom = min(yl, y) - 24
    pics = photos[1:3]
    if pics and bottom > 200:
        pw = (W - 2 * M - 12) / len(pics)
        ph_h = min(bottom - M - 14, pw / 1.25)
        for i, ph in enumerate(pics):
            c.drawImage(_img(photos_dir / ph.file, pw, ph_h), M + i * (pw + 12), bottom - ph_h, pw, ph_h)
            c.setFillColor(MUTED); c.setFont("Sans", 8.5); c.drawString(M + i * (pw + 12), bottom - ph_h - 12, ph.caption)
    c.showPage()

    # Page 3: photos + contact
    c.setFillColor(SAND); c.rect(0, 0, W, H, fill=1, stroke=0)
    rest = photos[3:7] if len(photos) > 3 else photos[1:5]
    rows = max(1, (len(rest) + 1) // 2)
    gw, gh = (W - 2 * M - 12) / 2, min((W - 2 * M - 12) / 2 / 1.3, (H - M - 250 - 30 * (rows - 1)) / rows)
    for i, ph in enumerate(rest):
        x = M + (i % 2) * (gw + 12); yy = H - M - gh - (i // 2) * (gh + 30)
        c.drawImage(_img(photos_dir / ph.file, gw, gh), x, yy, gw, gh)
        c.setFillColor(MUTED); c.setFont("Sans", 8.5); c.drawString(x, yy - 12, ph.caption)
    c.setFillColor(TEAL); c.rect(0, 0, W, 210, fill=1, stroke=0)
    c.setFillColor(white); c.setFont("Serif", 22); c.drawString(M, 160, "Book a site visit")
    c.setFont("Sans-Semi", 13); c.drawString(M, 134, who)
    c.setFont("Sans-Bold", 20); c.drawString(M, 106, phone)
    if p.agent.email:
        c.setFillColor(MINT); c.setFont("Sans", 11); c.drawString(M, 86, p.agent.email)
    digits = re.sub(r"\D", "", phone)
    qrs = [("WhatsApp", f"https://wa.me/{digits}")]
    if p.listing_url:
        qrs.append(("Listing page", p.listing_url))
    for i, (label, url) in enumerate(qrs):
        x = W - M - 96 - i * 116
        c.setFillColor(white); c.rect(x - 4, 66, 104, 104, fill=1, stroke=0)
        _qr(c, url, x, 70, 96)
        c.setFillColor(MINT); c.setFont("Sans", 9); c.drawCentredString(x + 48, 52, label)
    c.setFillColor(MINT); c.setFont("Sans", 7.5)
    stamp = (f"Details supplied by {who}. Approved by {approved['approved_by']} on {approved['approved_at'][:10]}."
             if approved else "Details supplied by the agent.")
    c.drawString(M, 24, stamp + " Photos and floor plan are for illustration.")
    c.showPage()
    c.save()
    return out

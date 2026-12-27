"""Procedural placeholder 'photos' (Pillow). Clearly labelled as placeholders.

Each scene is drawn on a 1920x1920 square, then centre-cropped to a 1600x1066 landscape
(page / brochure) and a 1080x1920 portrait (reel)."""
from __future__ import annotations

import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from .facts import Facts, Photo

S = 1920
INK = (29, 59, 63)
PLASTER = (232, 236, 231)
MARIGOLD = (213, 154, 30)
SKY = (143, 176, 188)
LEAF = (78, 120, 84)
WOOD = (156, 110, 72)

DEFAULT_PHOTOS = [
    Photo("exterior", "exterior", "Tower facade"),
    Photo("living", "living", "Living room"),
    Photo("bedroom", "bedroom", "Bedroom"),
    Photo("kitchen", "kitchen", "Kitchen"),
]

_FONT_CANDIDATES = ["C:/Windows/Fonts/bahnschrift.ttf", "C:/Windows/Fonts/segoeui.ttf",
                    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "DejaVuSans.ttf"]


def font(size: int) -> ImageFont.ImageFont:
    for c in _FONT_CANDIDATES:
        try:
            return ImageFont.truetype(c, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


def _vgrad(d: ImageDraw.ImageDraw, box, top, bottom):
    x0, y0, x1, y1 = box
    h = max(1, y1 - y0)
    for i in range(h):
        t = i / h
        c = tuple(int(top[k] + (bottom[k] - top[k]) * t) for k in range(3))
        d.line([(x0, y0 + i), (x1, y0 + i)], fill=c)


def _mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


# ---- scenes ---------------------------------------------------------------------------
def _exterior(d, rnd, f: Facts):
    _vgrad(d, (0, 0, S, S), (36, 52, 84), (236, 168, 112))
    d.ellipse((1380, 1180, 1560, 1360), fill=(250, 214, 150))
    # neighbour blocks
    for x, w, h in [(0, 420, 700), (1500, 420, 820), (300, 300, 520)]:
        d.rectangle((x, S - 260 - h, x + w, S), fill=_mix(INK, (36, 52, 84), 0.5))
    # main tower: one band per floor, the listed floor lit in marigold
    floors = max(4, f.total_floors)
    x0, x1, top, base = 620, 1300, 240, S - 220
    fh = (base - top) / floors
    d.rectangle((x0, top, x1, base), fill=INK)
    for i in range(floors):
        y = base - (i + 1) * fh
        lit = (i + 1) == f.floor
        for c in range(8):
            wx = x0 + 30 + c * ((x1 - x0 - 60) / 8)
            col = MARIGOLD if lit else (_mix(INK, (250, 214, 150), 0.55) if rnd.random() < 0.35 else _mix(INK, SKY, 0.35))
            d.rectangle((wx + 6, y + fh * 0.22, wx + (x1 - x0 - 60) / 8 - 6, y + fh * 0.8), fill=col)
    d.rectangle((0, S - 220, S, S), fill=(40, 46, 44))
    for x in range(0, S, 160):
        d.ellipse((x - 60, S - 330, x + 90, S - 180), fill=LEAF)


def _room(d, rnd, wall, floor_col):
    d.rectangle((0, 0, S, S), fill=wall)
    d.polygon([(0, 1320), (S, 1320), (S, S), (0, S)], fill=floor_col)
    for i in range(0, S, 140):
        d.line([(i, 1320), (i - 300, S)], fill=_mix(floor_col, (0, 0, 0), 0.12), width=3)


def _window(d, box):
    x0, y0, x1, y1 = box
    _vgrad(d, box, (176, 205, 214), (236, 226, 196))
    d.rectangle(box, outline=(250, 250, 248), width=18)
    d.line([((x0 + x1) // 2, y0), ((x0 + x1) // 2, y1)], fill=(250, 250, 248), width=14)


def _living(d, rnd, f):
    _room(d, rnd, PLASTER, WOOD)
    _window(d, (980, 260, 1700, 1120))
    d.rounded_rectangle((180, 980, 1060, 1340), 50, fill=INK)
    d.rounded_rectangle((220, 860, 1020, 1060), 60, fill=_mix(INK, PLASTER, 0.25))
    for x in (300, 520, 740):
        d.rounded_rectangle((x, 900, x + 180, 1040), 30, fill=MARIGOLD if x == 520 else SKY)
    d.ellipse((1150, 1380, 1650, 1560), fill=_mix(WOOD, (0, 0, 0), 0.25))
    d.rectangle((1500, 760, 1560, 1320), fill=LEAF)
    d.ellipse((1380, 560, 1680, 860), fill=LEAF)


def _bedroom(d, rnd, f):
    _room(d, rnd, (220, 226, 222), _mix(WOOD, PLASTER, 0.3))
    _window(d, (200, 280, 760, 1000))
    d.rectangle((820, 700, 1760, 980), fill=INK)  # headboard
    d.rounded_rectangle((780, 960, 1800, 1480), 40, fill=(246, 246, 242))
    d.rounded_rectangle((860, 900, 1220, 1060), 40, fill=SKY)
    d.rounded_rectangle((1360, 900, 1720, 1060), 40, fill=SKY)
    d.rectangle((780, 1200, 1800, 1480), fill=MARIGOLD)


def _kitchen(d, rnd, f):
    _room(d, rnd, (238, 238, 232), (90, 96, 98))
    d.rectangle((0, 300, S, 720), fill=INK)
    for x in range(40, S, 300):
        d.rectangle((x, 330, x + 260, 690), outline=_mix(INK, PLASTER, 0.3), width=6)
    d.rectangle((0, 900, S, 1000), fill=(210, 206, 196))
    d.rectangle((0, 1000, S, 1400), fill=_mix(INK, PLASTER, 0.2))
    for x in range(40, S, 300):
        d.rectangle((x, 1030, x + 260, 1370), outline=_mix(INK, PLASTER, 0.45), width=6)
    d.rectangle((700, 820, 1000, 900), fill=(60, 60, 60))
    for x in (1300, 1420, 1540):
        d.line([(x, 0), (x, 300)], fill=(60, 60, 60), width=6)
        d.ellipse((x - 50, 290, x + 50, 360), fill=MARIGOLD)


def _balcony(d, rnd, f):
    _vgrad(d, (0, 0, S, 1200), (150, 190, 205), (226, 232, 214))
    for _ in range(40):
        x, y, r = rnd.randint(0, S), rnd.randint(700, 1250), rnd.randint(80, 220)
        d.ellipse((x - r, y - r, x + r, y + r), fill=_mix(LEAF, (40, 80, 50), rnd.random()))
    d.rectangle((0, 1250, S, S), fill=(198, 190, 176))
    d.rectangle((0, 1180, S, 1210), fill=INK)
    for x in range(0, S, 90):
        d.rectangle((x, 1180, x + 18, 1560), fill=INK)
    for x in (260, 1500):
        d.rectangle((x, 1500, x + 220, 1760), fill=_mix(WOOD, (0, 0, 0), 0.2))
        d.ellipse((x - 60, 1250, x + 280, 1560), fill=LEAF)


def _pool(d, rnd, f):
    _vgrad(d, (0, 0, S, 900), (120, 170, 200), (230, 232, 220))
    d.rectangle((900, 300, 1800, 900), fill=PLASTER)
    d.rectangle((900, 300, 1800, 380), fill=INK)
    for x in range(960, 1760, 160):
        d.rectangle((x, 460, x + 110, 820), fill=_mix(SKY, INK, 0.4))
    d.rectangle((0, 900, S, S), fill=(214, 206, 190))
    d.polygon([(120, 1100), (1800, 1100), (1900, 1800), (20, 1800)], fill=(64, 156, 178))
    for y in range(1150, 1780, 70):
        d.arc((200, y, 1700, y + 60), 0, 180, fill=(140, 210, 222), width=6)
    for x in (300, 700):
        d.rectangle((x, 960, x + 260, 1040), fill=MARIGOLD)


SCENES = {"exterior": _exterior, "living": _living, "bedroom": _bedroom, "kitchen": _kitchen,
          "balcony": _balcony, "pool": _pool, "amenities": _pool}


def _label(img: Image.Image, text: str) -> Image.Image:
    d = ImageDraw.Draw(img)
    w, h = img.size
    fz = max(26, w // 46)
    ft = font(fz)
    msg = f"Placeholder image  |  {text}"
    tw = d.textlength(msg, font=ft)
    pad = fz // 2
    y = h - fz * 3
    d.rounded_rectangle((pad * 2, y, pad * 4 + tw, y + fz + pad * 2), radius=fz // 2, fill=(20, 32, 34))
    d.text((pad * 3, y + pad - 2), msg, font=ft, fill=(240, 240, 236))
    return img


def generate_photos(facts: Facts, out_dir: str | Path) -> list[dict]:
    out = Path(out_dir)
    (out / "photos").mkdir(parents=True, exist_ok=True)
    photos = facts.photos or DEFAULT_PHOTOS
    result = []
    for idx, p in enumerate(photos):
        rnd = random.Random(f"{facts.listing_id}-{p.id}-{idx}")
        base = Image.new("RGB", (S, S), PLASTER)
        SCENES.get(p.kind, _living)(ImageDraw.Draw(base), rnd, facts)
        base = base.filter(ImageFilter.SMOOTH)
        land_h = int(S * 1066 / 1600)
        land = base.crop((0, (S - land_h) // 2, S, (S - land_h) // 2 + land_h)).resize((1600, 1066), Image.LANCZOS)
        port = base.crop(((S - 1080) // 2, 0, (S - 1080) // 2 + 1080, S))
        land_name, port_name = f"photos/{p.id}.jpg", f"photos/{p.id}_portrait.jpg"
        _label(land, p.caption).save(out / land_name, quality=84)
        _label(port, p.caption).save(out / port_name, quality=84)
        result.append({"id": p.id, "caption": p.caption, "kind": p.kind,
                       "landscape": land_name, "portrait": port_name})
    return result

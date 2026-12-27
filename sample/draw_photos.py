"""Draw placeholder 'photos' for the fictional sample property (flat illustrations, no real place).

python3 sample/draw_photos.py sample/photos
"""
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONT = Path(__file__).resolve().parent.parent / "realestate_studio" / "fonts" / "Figtree-600.ttf"

W, H = 1600, 1066
random.seed(7)


def grad(top, bottom, w=W, h=H):
    im = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(im)
    for y in range(h):
        t = y / (h - 1)
        d.line([(0, y), (w, y)], fill=tuple(int(a + (b - a) * t) for a, b in zip(top, bottom)))
    return im


def soft_shadow(im, box, r=40, off=(0, 18), alpha=70):
    sh = Image.new("L", im.size, 0)
    ImageDraw.Draw(sh).rounded_rectangle([box[0] + off[0], box[1] + off[1], box[2] + off[0], box[3] + off[1]], 12, fill=alpha)
    sh = sh.filter(ImageFilter.GaussianBlur(r))
    im.paste((20, 30, 35), (0, 0), sh)


def exterior():
    im = grad((246, 214, 170), (178, 214, 226))
    d = ImageDraw.Draw(im)
    d.ellipse([1180, 120, 1330, 270], fill=(255, 236, 200))
    for x0, hgt, col in [(80, 520, (190, 196, 200)), (1290, 600, (176, 186, 192)), (1420, 430, (196, 200, 204))]:
        d.rectangle([x0, H - 180 - hgt, x0 + 170, H - 180], fill=col)
    # main tower
    x0, x1, top = 520, 1080, 110
    soft_shadow(im, (x0, top, x1, H - 180))
    d.rectangle([x0, top, x1, H - 180], fill=(236, 232, 224))
    d.rectangle([x0, top, x0 + 40, H - 180], fill=(214, 207, 196))
    floors = 18
    fh = (H - 180 - top - 40) / floors
    for f in range(floors):
        y = top + 30 + f * fh
        for c in range(4):
            wx = x0 + 70 + c * 125
            lit = random.random() < 0.35
            d.rectangle([wx, y + 8, wx + 90, y + fh - 10], fill=(255, 214, 150) if lit else (122, 160, 176))
        d.rectangle([x0 + 10, y + fh - 8, x1 - 10, y + fh - 2], fill=(200, 192, 180))
    # highlight the 12th floor (counting from the ground)
    y = top + 30 + (floors - 12) * fh
    d.rectangle([x0 - 6, y + 2, x1 + 6, y + fh], outline=(214, 51, 108), width=6)
    # ground, trees
    d.rectangle([0, H - 180, W, H], fill=(120, 150, 110))
    d.rectangle([0, H - 120, W, H], fill=(90, 92, 96))
    for tx in (160, 380, 1180, 1460):
        d.rectangle([tx - 8, H - 260, tx + 8, H - 170], fill=(96, 70, 52))
        d.ellipse([tx - 70, H - 380, tx + 70, H - 230], fill=(64, 120, 80))
    return im


def room(wall, floor_col):
    im = grad(wall, tuple(max(0, c - 18) for c in wall))
    d = ImageDraw.Draw(im)
    d.polygon([(0, H), (0, 760), (W, 760), (W, H)], fill=floor_col)
    for i in range(0, W, 160):
        d.line([(i, 760), (i - 260, H)], fill=tuple(c - 12 for c in floor_col), width=3)
    return im, d


def living():
    im, d = room((238, 233, 224), (196, 164, 128))
    d.rectangle([980, 150, 1500, 640], fill=(170, 206, 224))       # big window
    d.rectangle([1230, 150, 1250, 640], fill=(238, 233, 224))
    d.rectangle([960, 130, 1520, 150], fill=(220, 214, 204))
    d.rectangle([1050, 420, 1450, 640], fill=(140, 170, 160))     # distant greenery band
    soft_shadow(im, (160, 560, 820, 820))
    d.rounded_rectangle([160, 560, 820, 800], 30, fill=(15, 82, 87))   # sofa
    d.rounded_rectangle([140, 640, 840, 820], 30, fill=(12, 68, 72))
    for cx in (260, 420):
        d.rounded_rectangle([cx, 590, cx + 120, 680], 20, fill=(214, 51, 108))
    d.ellipse([360, 860, 760, 960], fill=(233, 220, 198))           # rug
    d.rounded_rectangle([440, 790, 680, 860], 14, fill=(122, 86, 60))  # coffee table
    d.rectangle([880, 300, 900, 760], fill=(80, 80, 80)); d.ellipse([820, 230, 960, 320], fill=(250, 226, 180))
    return im


def kitchen():
    im, d = room((241, 238, 232), (210, 200, 186))
    d.rectangle([120, 220, 1480, 420], fill=(15, 82, 87))           # upper cabinets
    for x in range(120, 1480, 170):
        d.line([(x, 220), (x, 420)], fill=(10, 64, 68), width=4)
    d.rectangle([120, 420, 1480, 560], fill=(228, 222, 212))       # backsplash
    for x in range(120, 1480, 40):
        d.line([(x, 420), (x, 560)], fill=(214, 206, 196), width=2)
    soft_shadow(im, (120, 560, 1480, 880))
    d.rectangle([100, 560, 1500, 600], fill=(60, 64, 66))           # counter
    d.rectangle([120, 600, 1480, 880], fill=(233, 220, 198))
    for x in range(120, 1480, 170):
        d.line([(x, 600), (x, 880)], fill=(206, 190, 166), width=4)
        d.rectangle([x + 70, 640, x + 100, 650], fill=(120, 120, 120))
    d.rectangle([620, 480, 860, 560], fill=(170, 170, 170)); d.rectangle([660, 300, 820, 420], fill=(80, 80, 84))
    d.ellipse([1120, 500, 1200, 560], fill=(214, 51, 108))
    return im


def bedroom():
    im, d = room((228, 236, 236), (186, 156, 122))
    d.rectangle([180, 160, 640, 620], fill=(176, 210, 226)); d.rectangle([400, 160, 420, 620], fill=(228, 236, 236))
    soft_shadow(im, (720, 520, 1440, 900))
    d.rounded_rectangle([700, 360, 1460, 560], 24, fill=(122, 86, 60))    # headboard
    d.rounded_rectangle([720, 540, 1440, 880], 24, fill=(246, 244, 240))  # bed
    d.rounded_rectangle([720, 700, 1440, 880], 24, fill=(15, 82, 87))
    for px in (760, 1100):
        d.rounded_rectangle([px, 560, px + 300, 640], 30, fill=(233, 220, 198))
    d.rectangle([1480, 600, 1580, 760], fill=(122, 86, 60)); d.ellipse([1490, 520, 1570, 600], fill=(250, 226, 180))
    return im


def balcony():
    im = grad((250, 196, 150), (196, 220, 232))
    d = ImageDraw.Draw(im)
    for i, (x, h) in enumerate([(0, 300), (180, 420), (420, 260), (650, 520), (900, 340), (1120, 460), (1360, 300)]):
        d.rectangle([x, 620 - h, x + 200, 620], fill=(150 + i * 6, 164 + i * 4, 176))
    d.rectangle([0, 600, W, 700], fill=(110, 150, 110))
    d.rectangle([0, 700, W, H], fill=(206, 196, 182))             # balcony floor
    d.rectangle([0, 520, W, 540], fill=(60, 64, 66))               # rail
    for x in range(0, W, 60):
        d.rectangle([x, 540, x + 8, 700], fill=(60, 64, 66))
    soft_shadow(im, (1180, 720, 1460, 980))
    d.ellipse([1180, 760, 1440, 840], fill=(122, 86, 60)); d.rectangle([1300, 800, 1320, 960], fill=(90, 64, 46))
    for cx in (1120, 1500):
        d.rounded_rectangle([cx - 60, 780, cx + 60, 960], 20, fill=(15, 82, 87))
    for px in (120, 300):
        d.rectangle([px, 820, px + 110, 960], fill=(184, 98, 64)); d.ellipse([px - 40, 700, px + 150, 840], fill=(64, 120, 80))
    return im


def floorplan():
    im = Image.new("RGB", (W, H), (250, 250, 248))
    d = ImageDraw.Draw(im)
    for x in range(0, W, 40):
        d.line([(x, 0), (x, H)], fill=(236, 240, 240))
    for y in range(0, H, 40):
        d.line([(0, y), (W, y)], fill=(236, 240, 240))
    ink, wall = (21, 35, 42), 10
    fnt = ImageFont.truetype(str(FONT), 30)
    small = ImageFont.truetype(str(FONT), 24)
    rooms = [((200, 140, 760, 560), "Living and dining"), ((760, 140, 1120, 420), "Kitchen"),
             ((1120, 140, 1420, 420), "Utility"), ((200, 560, 620, 940), "Bedroom 1"),
             ((620, 560, 1000, 940), "Bedroom 2"), ((1000, 420, 1420, 940), "Bedroom 3"),
             ((760, 420, 1000, 560), "Bath")]
    for (x0, y0, x1, y1), name in rooms:
        d.rectangle([x0, y0, x1, y1], outline=ink, width=wall)
        d.text((x0 + 24, y0 + 20), name, fill=ink, font=fnt)
    d.rectangle([60, 140, 200, 560], outline=ink, width=4); d.text((72, 160), "Balcony", fill=ink, font=small)
    d.text((200, 980), "Illustrative layout for the sample listing, not to scale", fill=(110, 120, 124), font=small)
    return im


def main(out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    for name, fn in [("exterior", exterior), ("living-room", living), ("kitchen", kitchen),
                     ("master-bedroom", bedroom), ("balcony", balcony), ("floor-plan", floorplan)]:
        fn().save(out / f"{name}.jpg", quality=88)
        print("wrote", out / f"{name}.jpg")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "sample/photos")

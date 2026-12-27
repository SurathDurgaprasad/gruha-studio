"""Static listing web page (Jinja2 template, no external resources)."""
from __future__ import annotations

import math

from jinja2 import Environment, PackageLoader, select_autoescape

from .copywriting import CopyBundle, disclosure_line, key_numbers
from .facts import Facts

_env = Environment(loader=PackageLoader("restudio", "templates"), autoescape=select_autoescape(["html", "j2"]))


def map_points(f: Facts, size: int = 560) -> list[dict]:
    """Schematic (not to scale) positions for landmarks around the property at the centre."""
    c = size / 2
    max_d = max(lm.distance_km for lm in f.landmarks) or 1
    pts = []
    n = len(f.landmarks)
    for i, lm in enumerate(sorted(f.landmarks, key=lambda l: l.distance_km)):
        ang = -math.pi / 2 + i * (2 * math.pi / n) + 0.35
        r = 70 + (c - 110) * math.sqrt(lm.distance_km / max_d)
        x, y = c + r * math.cos(ang), c + r * math.sin(ang)
        pts.append({"name": lm.name, "km": f"{lm.distance_km:g}", "x": round(x, 1), "y": round(y, 1),
                    "anchor": "start" if x >= c else "end", "dx": 14 if x >= c else -14})
    return pts


def facts_rows(f: Facts) -> list[tuple[str, str]]:
    k = key_numbers(f)
    rows = [
        ("Price", f"{k['price']} ({k['price_full']})"),
        ("Carpet area", f"{k['carpet']} ({k['carpet_sqm']})"),
        ("Built-up area", f"{k['built']} ({k['built_sqm']})"),
        ("Configuration", f"{f.bhk} BHK {f.property_type.lower()}"),
        ("Bedrooms", f"{f.bedrooms} bedrooms"),
        ("Bathrooms", f"{f.bathrooms} bathrooms"),
        ("Balconies", f"{f.balconies} balconies"),
        ("Floor", k["floor"]),
        ("Facing", f"{f.facing}-facing"),
        ("Furnishing", f.furnishing),
        ("Parking", f.parking),
        ("Maintenance", k["maintenance"]),
        ("Possession", f.possession_label),
        ("Developer", f.builder),
        ("Registration no.", f.registration_number),
    ]
    return [(a, b) for a, b in rows if b]


def render_listing_page(f: Facts, photos: list[dict], copy: CopyBundle) -> str:
    k = key_numbers(f)
    tpl = _env.get_template("listing.html.j2")
    return tpl.render(
        f=f, k=k, photos=photos, rows=facts_rows(f), points=map_points(f),
        description=copy["portal"][0].split(" Registration no.")[0],
        disclosure=disclosure_line(f), floors=list(range(f.total_floors, 0, -1)),
    )

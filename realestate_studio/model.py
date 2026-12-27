"""Property facts: the only source of truth for every word the studio writes."""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field, asdict
from pathlib import Path

PROPERTY_TYPES = ["Apartment", "Villa", "Independent house", "Plot", "Commercial office"]
LISTING_TYPES = ["Sale", "Rent"]

# key -> (label, level). level: "required" blocks the draft, "publish" blocks publishing,
# "recommended" is a warning shown to the agent.
FIELDS: dict[str, tuple[str, str]] = {
    "listing_type": ("Sale or rent", "required"),
    "property_type": ("Property type", "required"),
    "locality": ("Locality", "required"),
    "city": ("City", "required"),
    "price_inr": ("Price (₹)", "required"),
    "agent.name": ("Agent name", "required"),
    "agent.phone": ("Agent phone", "required"),
    "rera": ("RERA registration number, or 'Not applicable'", "publish"),
    "bhk": ("Bedrooms (BHK)", "recommended"),
    "carpet_sqft": ("Carpet area (sq ft)", "recommended"),
    "possession": ("Possession status", "recommended"),
    "facing": ("Facing", "recommended"),
    "parking": ("Parking", "recommended"),
    "nearby": ("Nearby places, with distances", "recommended"),
    "maintenance_inr": ("Monthly maintenance (₹)", "recommended"),
    "photos": ("Photos", "recommended"),
}


@dataclass
class Photo:
    file: str
    caption: str = ""


@dataclass
class Agent:
    name: str = ""
    phone: str = ""
    whatsapp: str = ""
    agency: str = ""
    email: str = ""


@dataclass
class Property:
    listing_type: str = "Sale"
    property_type: str = "Apartment"
    project_name: str = ""
    locality: str = ""
    city: str = ""
    price_inr: int | None = None
    price_note: str = ""            # e.g. "Negotiable", "Plus registration"
    bhk: int | None = None
    bathrooms: int | None = None
    balconies: int | None = None
    carpet_sqft: int | None = None
    super_builtup_sqft: int | None = None
    plot_sqyd: int | None = None
    floor: int | None = None
    total_floors: int | None = None
    facing: str = ""
    furnishing: str = ""
    parking: str = ""
    possession: str = ""
    age_years: int | None = None
    maintenance_inr: int | None = None
    rera: str = ""
    amenities: list[str] = field(default_factory=list)
    highlights: list[str] = field(default_factory=list)   # agent's own words
    nearby: list[str] = field(default_factory=list)       # agent's own words, e.g. "Metro station, 1.2 km"
    photos: list[Photo] = field(default_factory=list)
    agent: Agent = field(default_factory=Agent)
    listing_url: str = ""

    @classmethod
    def from_dict(cls, d: dict) -> "Property":
        d = dict(d)
        d["photos"] = [Photo(**p) if isinstance(p, dict) else Photo(file=str(p)) for p in d.get("photos", [])]
        d["agent"] = Agent(**d.get("agent", {}))
        known = set(cls.__dataclass_fields__)
        unknown = set(d) - known
        if unknown:
            raise ValueError(f"Unknown fields: {', '.join(sorted(unknown))}")
        for k in ("price_inr", "bhk", "bathrooms", "balconies", "carpet_sqft", "super_builtup_sqft",
                  "plot_sqyd", "floor", "total_floors", "age_years", "maintenance_inr"):
            v = d.get(k)
            if v in ("", None):
                d[k] = None
            else:
                try:
                    d[k] = int(str(v).replace(",", ""))
                except ValueError:
                    raise ValueError(f"{k} must be a whole number, got {v!r}") from None
        for k in ("amenities", "highlights", "nearby"):
            v = d.get(k) or []
            d[k] = [s.strip() for s in (v.splitlines() if isinstance(v, str) else v) if str(s).strip()]
        return cls(**d)

    @classmethod
    def load(cls, path: str | Path) -> "Property":
        return cls.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))

    def to_dict(self) -> dict:
        return asdict(self)

    def get(self, key: str):
        obj = self
        for part in key.split("."):
            obj = getattr(obj, part)
        return obj

    def fingerprint(self) -> str:
        """Hash of the facts, so an approval is reset when any fact changes."""
        blob = json.dumps(self.to_dict(), sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(blob.encode()).hexdigest()[:16]


def check_facts(p: Property) -> dict[str, list[dict]]:
    """Missing or inconsistent facts, grouped by how much they block."""
    out = {"required": [], "publish": [], "recommended": [], "errors": []}
    for key, (label, level) in FIELDS.items():
        v = p.get(key)
        if v in (None, "", []):
            out[level].append({"field": key, "label": label})
    if p.listing_type not in LISTING_TYPES:
        out["errors"].append({"field": "listing_type", "label": f"Must be one of {LISTING_TYPES}"})
    if p.property_type not in PROPERTY_TYPES:
        out["errors"].append({"field": "property_type", "label": f"Must be one of {PROPERTY_TYPES}"})
    if p.price_inr is not None and p.price_inr <= 0:
        out["errors"].append({"field": "price_inr", "label": "Price must be more than zero"})
    if p.carpet_sqft and p.super_builtup_sqft and p.carpet_sqft > p.super_builtup_sqft:
        out["errors"].append({"field": "carpet_sqft", "label": "Carpet area is larger than super built-up area"})
    if p.floor is not None and p.total_floors is not None and p.floor > p.total_floors:
        out["errors"].append({"field": "floor", "label": "Floor is above the building's total floors"})
    if p.property_type == "Plot":
        for k in ("bhk", "carpet_sqft"):
            out["recommended"] = [m for m in out["recommended"] if m["field"] != k]
        if not p.plot_sqyd:
            out["recommended"].append({"field": "plot_sqyd", "label": "Plot area (sq yd)"})
    return out

"""Property facts model: load + validate a YAML/JSON facts file."""
from __future__ import annotations

import calendar
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from .formatting import sqft_to_sqm


class FactsError(ValueError):
    pass


REQUIRED = [
    "project", "builder", "locality", "city", "property_type", "bhk", "bedrooms",
    "bathrooms", "carpet_area_sqft", "built_up_area_sqft", "floor", "total_floors",
    "facing", "price_inr", "maintenance_inr_per_month", "possession",
    "registration_number", "amenities", "landmarks", "agent",
]

FACINGS = {"north", "south", "east", "west", "north-east", "north-west", "south-east", "south-west"}


@dataclass
class Landmark:
    name: str
    distance_km: float


@dataclass
class Agent:
    name: str
    phone: str
    email: str
    agency: str = ""


@dataclass
class Photo:
    id: str
    kind: str
    caption: str


@dataclass
class Facts:
    project: str
    builder: str
    locality: str
    city: str
    property_type: str
    bhk: int
    bedrooms: int
    bathrooms: int
    carpet_area_sqft: float
    built_up_area_sqft: float
    floor: int
    total_floors: int
    facing: str
    price_inr: int
    maintenance_inr_per_month: int
    possession: str
    registration_number: str
    amenities: list[str]
    landmarks: list[Landmark]
    agent: Agent
    listing_id: str = ""
    balconies: int = 0
    furnishing: str = ""
    parking: str = ""
    highlights: list[str] = field(default_factory=list)
    approved_claims: list[str] = field(default_factory=list)
    photos: list[Photo] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    # ---- construction -------------------------------------------------
    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Facts":
        missing = [k for k in REQUIRED if d.get(k) in (None, "", [])]
        if missing:
            raise FactsError(f"missing required field(s): {', '.join(missing)}")
        try:
            agent = Agent(**d["agent"])
            landmarks = [Landmark(name=str(l["name"]), distance_km=float(l["distance_km"])) for l in d["landmarks"]]
            photos = [Photo(**p) for p in d.get("photos") or []]
            f = cls(
                project=str(d["project"]), builder=str(d["builder"]), locality=str(d["locality"]),
                city=str(d["city"]), property_type=str(d["property_type"]), bhk=int(d["bhk"]),
                bedrooms=int(d["bedrooms"]), bathrooms=int(d["bathrooms"]),
                carpet_area_sqft=float(d["carpet_area_sqft"]), built_up_area_sqft=float(d["built_up_area_sqft"]),
                floor=int(d["floor"]), total_floors=int(d["total_floors"]), facing=str(d["facing"]),
                price_inr=int(d["price_inr"]), maintenance_inr_per_month=int(d["maintenance_inr_per_month"]),
                possession=str(d["possession"]), registration_number=str(d["registration_number"]),
                amenities=[str(a) for a in d["amenities"]], landmarks=landmarks, agent=agent,
                listing_id=str(d.get("listing_id", "")), balconies=int(d.get("balconies", 0)),
                furnishing=str(d.get("furnishing", "")), parking=str(d.get("parking", "")),
                highlights=[str(h) for h in d.get("highlights") or []],
                approved_claims=[str(c) for c in d.get("approved_claims") or []],
                photos=photos, raw=d,
            )
        except (KeyError, TypeError, ValueError) as e:  # pragma: no cover - defensive
            raise FactsError(f"invalid facts: {e}") from e
        f._validate()
        return f

    def _validate(self) -> None:
        if self.built_up_area_sqft < self.carpet_area_sqft:
            raise FactsError("built_up_area_sqft must be >= carpet_area_sqft")
        if not (0 <= self.floor <= self.total_floors):
            raise FactsError("floor must be between 0 and total_floors")
        if self.facing.lower() not in FACINGS:
            raise FactsError(f"facing must be one of {sorted(FACINGS)}")
        if not re.fullmatch(r"\d{4}-\d{2}", self.possession):
            raise FactsError("possession must be YYYY-MM")
        if not 1 <= self.possession_month <= 12:
            raise FactsError("possession month out of range")
        if not self.agent.email.lower().endswith(("@example.com", "@example.org", "@example.net")):
            raise FactsError("agent email must be a fake example.com/.org/.net address")
        if not re.fullmatch(r"\+91 90000 000\d{2}", self.agent.phone):
            raise FactsError("agent phone must be a fake number like +91 90000 000XX")
        if self.price_inr <= 0 or self.maintenance_inr_per_month < 0:
            raise FactsError("price must be positive")

    # ---- derived ------------------------------------------------------
    @property
    def possession_year(self) -> int:
        return int(self.possession[:4])

    @property
    def possession_month(self) -> int:
        return int(self.possession[5:7])

    @property
    def possession_label(self) -> str:
        return f"{calendar.month_name[self.possession_month]} {self.possession_year}"

    @property
    def price_per_sqft(self) -> int:
        return int(round(self.price_inr / self.carpet_area_sqft))

    @property
    def carpet_area_sqm(self) -> float:
        return sqft_to_sqm(self.carpet_area_sqft)

    @property
    def built_up_area_sqm(self) -> float:
        return sqft_to_sqm(self.built_up_area_sqft)

    def to_dict(self) -> dict[str, Any]:
        return dict(self.raw)


def load_facts(path: str | Path) -> Facts:
    p = Path(path)
    text = p.read_text(encoding="utf-8")
    if p.suffix.lower() == ".json":
        data = json.loads(text)
    else:
        data = yaml.safe_load(text)
    if not isinstance(data, dict):
        raise FactsError("facts file must contain a mapping")
    return Facts.from_dict(data)

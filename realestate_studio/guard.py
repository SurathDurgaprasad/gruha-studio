"""Facts guard: rejects any line that states a number or a claim the agent did not supply.

It is deliberately strict. A line that fails is dropped from the draft and listed for the agent,
so a model (or a template bug) can never slip an invented RERA number, approval, amenity or price
into published copy.
"""
from __future__ import annotations

import re

from .fmt import number_forms
from .model import Property

NUM_RE = re.compile(r"\d[\d,]*(?:\.\d+)?")

# Claims that need a supplied fact behind them. key: phrase in copy -> words that must appear in facts.
CLAIM_WORDS = [
    "rera", "hmda", "dtcp", "ghmc", "approved", "approval", "vastu", "gated", "oc ", "occupancy certificate",
    "guaranteed", "assured", "returns", "appreciation", "investment", "rental yield", "loan", "bank",
    "pool", "swimming", "gym", "clubhouse", "club house", "garden", "park", "lift", "elevator",
    "security", "cctv", "power backup", "generator", "jogging", "tennis", "badminton", "play area",
    "metro", "school", "hospital", "airport", "mall", "it park", "hitec", "hi-tech", "lake", "view",
    "furnished", "modular", "wardrobe", "corner", "duplex", "penthouse", "terrace", "servant", "pooja",
    "east", "west", "north", "south", "new", "brand new", "ready to move", "under construction",
]
# Words never allowed, because no fact can support them in an ad.
BANNED = ["guaranteed returns", "assured returns", "best price", "lowest price", "100%", "no.1", "number one",
          "limited period", "hurry", "last few", "only few left"]


def allowed_numbers(p: Property) -> set[str]:
    allowed: set[str] = set()
    d = p.to_dict()

    def walk(v):
        if isinstance(v, bool):
            return
        if isinstance(v, int):
            allowed.update(number_forms(v))
        elif isinstance(v, str):
            for m in NUM_RE.findall(v):
                allowed.add(m.replace(",", ""))
        elif isinstance(v, dict):
            for x in v.values():
                walk(x)
        elif isinstance(v, list):
            for x in v:
                walk(x)

    walk(d)
    if p.price_inr and p.carpet_sqft:
        allowed.update(number_forms(round(p.price_inr / p.carpet_sqft)))   # derived: price per sq ft (carpet)
    if p.floor is not None:
        allowed.update({f"{p.floor}th", f"{p.floor}st", f"{p.floor}nd", f"{p.floor}rd"})
    return allowed


def fact_text(p: Property) -> str:
    d = p.to_dict()
    d.pop("photos", None)
    parts: list[str] = []

    def walk(v):
        if isinstance(v, str):
            parts.append(v)
        elif isinstance(v, dict):
            for x in v.values():
                walk(x)
        elif isinstance(v, list):
            for x in v:
                walk(x)

    walk(d)
    parts += [ph.caption for ph in p.photos]
    return " ".join(parts).lower() + " "


def check_line(text: str, p: Property, allowed: set[str] | None = None, facts: str | None = None) -> list[str]:
    """Return the problems in one line of copy (empty list = the line is supported by the facts)."""
    allowed = allowed if allowed is not None else allowed_numbers(p)
    facts = facts if facts is not None else fact_text(p)
    low = " " + text.lower() + " "
    problems = []
    for m in NUM_RE.findall(text):
        n = m.replace(",", "")
        if n not in allowed and n.rstrip("0").rstrip(".") not in allowed:
            problems.append(f"number {m} is not in the facts")
    for w in BANNED:
        if w in low:
            problems.append(f"'{w}' is not allowed in property ads")
    for w in CLAIM_WORDS:
        if re.search(r"(?<![a-z])" + re.escape(w.strip()) + r"(?![a-z])", low) and w.strip() not in facts:
            problems.append(f"'{w.strip()}' is not in the facts")
    return problems


def guard_pack(pack: dict, p: Property) -> list[dict]:
    """Check every text line in a pack in place. Failing lines are removed and returned."""
    allowed, facts = allowed_numbers(p), fact_text(p)
    rejected = []

    def scrub(node, path):
        if isinstance(node, dict) and "text" in node and isinstance(node["text"], str):
            probs = check_line(node["text"], p, allowed, facts)
            if probs:
                rejected.append({"where": path, "text": node["text"], "problems": probs})
                return None
            return node
        if isinstance(node, dict):
            out = {}
            for k, v in node.items():
                if k in ("meta", "timing"):
                    out[k] = v
                    continue
                r = scrub(v, f"{path}.{k}" if path else k)
                if r is not None:
                    out[k] = r
            return out
        if isinstance(node, list):
            return [r for i, x in enumerate(node) if (r := scrub(x, f"{path}[{i}]")) is not None]
        return node

    cleaned = scrub(pack, "")
    pack.clear()
    pack.update(cleaned)
    return rejected

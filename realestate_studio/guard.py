"""Facts guard: rejects any line that states a number or a claim the agent did not supply.

It is deliberately strict. A line that fails is dropped from the draft and listed for the agent,
so a model (or a template bug) can never slip an invented RERA number, approval, amenity or price
into published copy.

Each line is read left to right. Extractors for contacts, links, RERA numbers, dates, rupee amounts,
percentages, areas, floors, room counts, distances and facing each mark the characters they have
understood and check the value against the facts: a price must be the price (or the monthly rent or
maintenance where the text says "a month"), a carpet area must be the carpet area, a sq m figure must
be a real conversion, 4 BHK or "four bedrooms" must be the BHK, and a distance written next to a
nearby place must be that place's distance. A value the agent wrote word for word in their own text
(highlights, nearby, captions and so on) is accepted too. A final sweep flags any number still
unexplained. Amenities are checked against a vocabulary with synonyms (gym / gymnasium), claim words
need the agent's own words behind them, and some phrases are never allowed in a property ad.

web/writer.js holds a line-for-line browser copy (checkLine); tests/test_js_parity.py keeps the two
giving the same problems.
"""
from __future__ import annotations

import re
from html.parser import HTMLParser

from .fmt import CRORE, LAKH, in_units, number_forms
from .model import Property

NUM = r"\d[\d,]*(?:\.\d+)?"
NUM_RE = re.compile(NUM)
SQFT_PER_SQM = 10.7639
SQFT_PER_SQYD = 9.0

# Claims that need the agent's own words behind them: the phrase must appear somewhere in the facts.
CLAIM_WORDS = [
    "rera", "hmda", "dtcp", "ghmc", "approved", "approval", "vastu", "gated", "oc", "occupancy certificate",
    "guaranteed", "assured", "returns", "appreciation", "investment", "rental yield", "rental income", "loan",
    "bank", "park", "metro", "school", "hospital", "airport", "mall", "it park", "hitec", "hi-tech", "lake",
    "view", "furnished", "modular", "wardrobe", "corner", "duplex", "penthouse", "terrace", "servant", "pooja",
    "east", "west", "north", "south", "new", "brand new", "ready to move", "under construction",
    "best", "finest", "greatest", "unbeatable", "unmatched", "unparalleled", "world-class", "world class",
    "luxury", "luxurious", "premium", "prime location", "dream home",
]

# Phrases never allowed, because no fact can support them in an ad (returns, rankings, pressure).
BANNED = [
    r"(?:guarantee[ds]?|assured|fixed|high|huge|double|great)\s+(?:rental\s+)?(?:returns?|income|appreciation)",
    r"\breturns?\s+on\s+investment", r"\bdouble\s+your\s+money", r"\brisk[- ]free", r"\bsure[- ]shot",
    r"\b100\s?%", r"\bno\.?\s?1\b", r"#\s?1\b", r"\bnumber\s+one\b", r"\b(?:best|lowest)\s+price",
    r"\bcheapest\b", r"\blimited\s+period\b", r"\bhurry\b", r"\blast\s+few\b",
    r"\bonly\s+(?:a\s+)?few\s+(?:left|units)\b", r"\bselling\s+fast\b", r"\bonce[- ]in[- ]a[- ]lifetime\b",
]
BANNED_RE = re.compile("|".join(f"(?:{b})" for b in BANNED), re.I)

# canonical amenity -> the ways copy may mention it. An amenity counts as supplied when any of its
# forms appears in the facts, so "gym" is fine when the facts say "Gymnasium".
AMENITIES: dict[str, str] = {
    "swimming pool": r"swimming\s+pool|(?<!car\s)\bpool\b|infinity\s+pool|lap\s+pool",
    "clubhouse": r"\bclub\s?-?house",
    "gym": r"\bgym(?:nasium)?s?\b|fitness\s+(?:centre|center|studio)",
    "play area": r"\bplay\s?(?:area|ground)s?\b|\btot\s?lot",
    "jogging track": r"(?:jogging|running|walking)\s+track",
    "security": r"\bsecurity\b|\bguarded\b",
    "cctv": r"\bcctv\b|\bsurveillance\b",
    "power backup": r"power\s+back-?\s?up|\bdg\s+(?:back-?\s?up|set)|\bgenerator",
    "rainwater harvesting": r"rain\s?water\s+harvesting",
    "theatre": r"\btheat(?:re|er)s?\b|\bcinema\b",
    "amphitheatre": r"amphitheat(?:re|er)",
    "tennis court": r"\btennis\b",
    "badminton court": r"\bbadminton\b",
    "squash court": r"\bsquash\b",
    "basketball court": r"\bbasketball\b",
    "cricket": r"\bcricket\b",
    "spa": r"\bspa\b|\bsauna\b|steam\s+room",
    "jacuzzi": r"\bjacuzzi\b|hot\s+tub",
    "golf": r"\bgolf\b|putting\s+green",
    "lift": r"\blifts?\b|\belevators?\b",
    "ev charging": r"\bev\s+charging|electric\s+vehicle\s+charging",
    "co-working": r"\bco-?working\b",
    "library": r"\blibrary\b",
    "yoga": r"\byoga\b|meditation\s+(?:deck|zone|room|area)",
    "party hall": r"party\s+hall|\bbanquet|multi-?purpose\s+hall|community\s+hall",
    "indoor games": r"indoor\s+games|\bgames?\s+room",
    "skating rink": r"\bskating\b",
    "concierge": r"\bconcierge\b",
    "helipad": r"\bhelipad\b",
    "garden": r"\bgardens?\b|\blandscaped\b",
    "intercom": r"\bintercom\b",
    "piped gas": r"piped\s+gas",
}
AMENITY_RES = {k: re.compile(v, re.I) for k, v in AMENITIES.items()}

WORD_NUMBERS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
                "nine": 9, "ten": 10}
MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
TRIM = r"^[\s,;:()\-–—]+|[\s,;:()\-–—]+$"

EMAIL_RE = re.compile(r"[A-Za-z0-9_.+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+")
LINK_RE = re.compile(r"(?:https?://|\bwww\.|\bwa\.me/)[^\s<>\"')]*[^\s<>\"').,;:!?]", re.I)
PHONE_RE = re.compile(r"(?:\+|\b)(?:91[\s-]?)?\d{5}[\s-]?\d{5}\b")
ROUND_CLOCK_RE = re.compile(r"\b24\s?[x/×]\s?7\b", re.I)
RERA_RE = re.compile(r"\brera\b[^a-z0-9]{0,3}(?:(?:reg(?:istration|d)?|no|number|id)\.?[^a-z0-9]{0,3})*"
                     r"((?=[a-z0-9/-]*\d)[a-z0-9][a-z0-9/-]{3,})", re.I)
MONTH_YEAR_RE = re.compile(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?,?\s+(20\d{2})\b", re.I)
ISO_MONTH_RE = re.compile(r"\b(20\d{2})-(0[1-9]|1[0-2])(?:-\d{2})?\b")
QUARTER_RE = re.compile(r"\bq([1-4])\s*(?:fy\s*)?(20\d{2})\b", re.I)
POSSESSION_YEAR_RE = re.compile(r"possession[^.\n]{0,25}?\b(20\d{2})\b", re.I)
YEAR_RE = re.compile(r"\b20\d{2}\b")
PRICE_SYM_RE = re.compile(
    rf"(?:₹|\bRs\.?|\bINR)\s?({NUM})(?:\s?(crores?|cr|lakhs?|lacs?|lac|l|k|thousand|million|mn|m)\b\.?)?", re.I)
PRICE_WORD_RE = re.compile(rf"({NUM})\s?(crores?|cr|lakhs?|lacs?|lac)\b\.?", re.I)
INDIAN_GROUP_RE = re.compile(r"^\d{1,2}(?:,\d{2})*,\d{3}(?:\.\d+)?$")
PERCENT_RE = re.compile(rf"({NUM})\s?(?:%|per\s?cent\b)", re.I)
AREA_RE = re.compile(
    rf"({NUM})\s?(sq\.?\s?(?:ft|feet)\b\.?|sqft|sft|square\s+f(?:ee|oo)t|sq\.?\s?(?:yd|yards?)\b\.?|sqyds?"
    r"|square\s+yards?|gaj|sq\.?\s?m(?:tr|etres?|eters?)?\b\.?|sqm|m²|square\s+met(?:re|er)s?)", re.I)
AREA_LABEL_AFTER_RE = re.compile(r"^[ \t]*(?:of\s+)?(carpet|built[- ]?up|super|saleable|plot)", re.I)
FLOOR_OF_RE = re.compile(r"\b(\d+)(?:st|nd|rd|th)?\s*floor\s*(?:of|out\s+of|/)\s*(\d+)", re.I)
FLOOR_RE = re.compile(r"\b(\d+)(?:st|nd|rd|th)\s+floor\b|\bfloor[:\s]+(\d+)\b", re.I)
TOTAL_FLOORS_RE = re.compile(r"\b(\d+)[- ](?:stor(?:e)?y|floor)s?\s+(?:tower|building|block)\b|\b(\d+)\s+floors\b",
                             re.I)
COUNT_RE = re.compile(r"\b(\d+|one|two|three|four|five|six|seven|eight|nine|ten)\s?(?:-\s?)?"
                      r"(bhk|bed(?:room)?s?|bath(?:room)?s?|balcon(?:y|ies)|toilets?|washrooms?)\b", re.I)
DIST_RE = re.compile(rf"({NUM})\s?(km|kms|kilomet(?:re|er)s?|met(?:re|er)s?|m|mins?|minutes?)\b", re.I)
FACING_RE = re.compile(r"\b(north|south|east|west)(?:[- ]?(east|west))?[- ]facing\b"
                       r"|\bfacing[:\s]+(north|south|east|west)(?:[- ]?(east|west))?\b", re.I)
MONTHLY_RE = re.compile(r"\s*(?:/-\s*)?(?:/|per|a|an|every)?\s*(?:month\b|mo\b|monthly\b)")
PER_AREA_RE = re.compile(r"\s*(?:/|per)\s*(?:sq|sft|square)")
BOUNDARY_RE = re.compile(r"[;|\n•]|\.\s")


def _num(s: str) -> float:
    return float(s.replace(",", ""))


def _norm(s: str) -> str:
    """Lower case, no spaces, no digit-group commas: '1,200 Sq ft' -> '1200sqft'."""
    return re.sub(r"\s+", "", re.sub(r"(?<=\d),(?=\d)", "", s.lower()))


def _show(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().rstrip(".,")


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
    return allowed


def fact_parts(p: Property) -> list[str]:
    """Every string the agent typed (photo file names left out), in field order."""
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
    return parts + [ph.caption for ph in p.photos]


def fact_text(p: Property) -> str:
    return " ".join(fact_parts(p)).lower() + " "


def _unit_mult(u: str) -> float:
    if u in ("million", "mn", "m"):
        return 1e6
    if u in ("k", "thousand"):
        return 1e3
    if u.startswith("cr"):
        return CRORE
    if u.startswith("la") or u == "l":
        return LAKH
    return 1


def _amounts(text: str) -> list[float]:
    """Rupee amounts written in the agent's own words (a deposit in the price note, say)."""
    out = []
    for rx in (PRICE_SYM_RE, PRICE_WORD_RE):
        for m in rx.finditer(text):
            out.append(_num(m.group(1)) * _unit_mult((m.group(2) or "").lower().rstrip(".")))
    return out


def _dist_value(m: re.Match) -> tuple[str, float]:
    unit, v = m.group(2).lower(), _num(m.group(1))
    if unit.startswith("min"):
        return "min", v
    if unit.startswith("k"):
        return "km", v
    return "km", v / 1000


def _distances(entries: list[str]) -> list[dict]:
    """Distances the agent gave, with the place each one belongs to: 'Metro station, 1.2 km'."""
    out = []
    for entry in entries:
        ms = list(DIST_RE.finditer(entry))
        for i, m in enumerate(ms):
            name = re.sub(TRIM, "", entry[(ms[i - 1].end() if i else 0):m.start()])
            if not name:
                name = re.sub(TRIM, "", entry[m.end():(ms[i + 1].start() if i + 1 < len(ms) else len(entry))])
                name = re.sub(r"^(?:away\s+from|from|to)\s+", "", name, flags=re.I)
            name = name.lower() if len(re.sub(r"[^a-z]", "", name.lower())) >= 3 else ""
            kind, value = _dist_value(m)
            out.append({"name": name, "kind": kind, "value": value})
    return out


def facts_context(p: Property) -> dict:
    """Everything the guard compares against, worked out once per property."""
    parts = fact_parts(p)
    ft = " ".join(parts).lower() + " "
    dates = {(int(m.group(2)), MONTHS.index(m.group(1).lower()[:3]) + 1) for m in MONTH_YEAR_RE.finditer(ft)}
    dates |= {(int(m.group(1)), int(m.group(2))) for m in ISO_MONTH_RE.finditer(ft)}
    areas = {"carpet": p.carpet_sqft, "built_up": p.super_builtup_sqft,
             "plot": p.plot_sqyd * SQFT_PER_SQYD if p.plot_sqyd else None}
    digits = [re.sub(r"\D", "", x) for x in (p.agent.phone, p.agent.whatsapp)]
    rera = p.rera.strip().lower() not in ("", "not applicable")
    return {
        "allowed": allowed_numbers(p), "facts": ft + ("rera " if rera else ""),
        "said": "|" + "|".join(_norm(x) for x in parts) + "|",
        "amenities": {k for k, rx in AMENITY_RES.items() if rx.search(ft)},
        "dates": dates, "possession_years": {int(y) for y in YEAR_RE.findall(p.possession)},
        "amounts": _amounts(ft),
        "per_area": [p.price_inr / a for a in (p.carpet_sqft, p.super_builtup_sqft, p.plot_sqyd) if p.price_inr and a],
        "areas": {k: v for k, v in areas.items() if v},
        "distances": _distances(p.nearby + p.highlights + p.amenities),
        "phones": {d[-10:] for d in digits if d},
    }


class _Line:
    def __init__(self, text: str, p: Property, ctx: dict):
        self.text, self.p, self.c = text, p, ctx
        self.mask = [False] * len(text)
        self.problems: list[str] = []

    def free(self, m: re.Match) -> bool:
        return not any(self.mask[m.start():m.end()])

    def take(self, rx: re.Pattern) -> list[re.Match]:
        """Matches whose characters no earlier extractor has used; each one is marked as used."""
        out = []
        for m in rx.finditer(self.text):
            if self.free(m):
                for i in range(m.start(), m.end()):
                    self.mask[i] = True
                out.append(m)
        return out

    def bad(self, msg: str) -> None:
        if msg not in self.problems:
            self.problems.append(msg)

    def said(self, s: str) -> bool:
        """True if the agent wrote this phrase in their own facts (spaces and commas ignored)."""
        n = _norm(s)
        return bool(n) and re.search(r"(?<![\d.])" + re.escape(n) + r"(?!\d)", self.c["said"]) is not None

    def before(self, pos: int, width: int = 50) -> str:
        return BOUNDARY_RE.split(self.text[max(0, pos - width):pos])[-1].lower()

    # -- extractors, in order ------------------------------------------------------------------
    def contacts(self):
        a = self.p.agent
        for m in self.take(EMAIL_RE):
            if not a.email or m.group(0).lower() != a.email.lower():
                self.bad(f"email {m.group(0)} is not the agent's email")
        for m in self.take(LINK_RE):
            url = m.group(0)
            wa = re.match(r"(?:https?://)?wa\.me/(\d+)", url, re.I)
            if not (wa and wa.group(1)[-10:] in self.c["phones"]) and url.lower().rstrip("/") not in self.c["facts"]:
                self.bad(f"link {url} is not in the facts")
        for m in self.take(PHONE_RE):
            if re.sub(r"\D", "", m.group(0))[-10:] not in self.c["phones"]:
                self.bad(f"phone number {_show(m.group(0))} is not the agent's number")
        self.take(ROUND_CLOCK_RE)   # "24x7" is not a pair of facts

    def rera(self):
        for m in self.take(RERA_RE):
            token = m.group(1)
            if token.upper() != self.p.rera.strip().upper() and not self.said(token):
                self.bad(f"RERA number {token} is not in the facts")

    def dates(self):
        c = self.c
        for m in self.take(MONTH_YEAR_RE):
            if (int(m.group(2)), MONTHS.index(m.group(1).lower()[:3]) + 1) not in c["dates"]:
                self.bad(f"date {_show(m.group(0))} is not in the facts")
        for m in self.take(ISO_MONTH_RE):
            if (int(m.group(1)), int(m.group(2))) not in c["dates"]:
                self.bad(f"date {m.group(0)} is not in the facts")
        for m in self.take(QUARTER_RE):
            q, yr = int(m.group(1)), int(m.group(2))
            if not any(y == yr and 3 * q - 2 <= mo <= 3 * q for y, mo in c["dates"]) and not self.said(m.group(0)):
                self.bad(f"date {m.group(0)} is not in the facts")
        for m in POSSESSION_YEAR_RE.finditer(self.text):
            s, e = m.end() - 4, m.end()
            if any(self.mask[s:e]):
                continue
            for i in range(s, e):
                self.mask[i] = True
            if int(m.group(1)) not in c["possession_years"]:
                self.bad(f"possession in {m.group(1)} is not in the facts")

    def prices(self):
        p, c = self.p, self.c
        for m in self.take(PRICE_SYM_RE) + self.take(PRICE_WORD_RE):
            num_txt, u = m.group(1), (m.group(2) or "").lower().rstrip(".")
            shown = _show(m.group(0))
            if "," in num_txt and not INDIAN_GROUP_RE.match(num_txt):
                self.bad(f"{shown}: write rupee amounts with Indian digit grouping, e.g. 1,25,00,000")
            mult = _unit_mult(u)
            if mult in (1e6, 1e3):
                self.bad(f"{shown}: write prices in lakh or crore, not million or thousand")
            if mult == CRORE and _num(num_txt) < 1:
                self.bad(f"{shown}: amounts under 1 crore are written in lakh or rupees")
            value = _num(num_txt) * mult
            after = self.text[m.end():m.end() + 25].lower()
            if PER_AREA_RE.match(after):
                label, cands = "price per sq ft", c["per_area"]
                ok = any(abs(value - x) <= 1 for x in cands)
            else:
                if MONTHLY_RE.match(after) or "maintenance" in self.before(m.start()) or "maintenance" in after:
                    label = "monthly amount"
                    cands = [x for x in (p.maintenance_inr, p.price_inr if p.listing_type == "Rent" else None) if x]
                else:
                    label, cands = "price", [p.price_inr] if p.price_inr else []
                cands = cands + c["amounts"]
                house = num_txt.replace(",", "")
                house = house.rstrip("0").rstrip(".") if "." in house else house
                ok = any(abs(value - x) <= max(0.5, x * 0.001) for x in cands) or (
                    mult in (CRORE, LAKH) and any(x >= mult and in_units(int(x + 0.5), int(mult)) == house for x in cands))
            if not ok:
                self.bad(f"{label} {shown} is not in the facts")

    def percents(self):
        for m in self.take(PERCENT_RE):
            if not self.said(m.group(0)):
                self.bad(f"{_show(m.group(0))} is not in the facts")

    def areas(self):
        factor = {"sq ft": 1.0, "sq yd": 1 / SQFT_PER_SQYD, "sq m": 1 / SQFT_PER_SQM}
        facts = self.c["areas"]

        def close(a: float, b: float) -> bool:
            return abs(a - b) <= max(0.6, b * 0.005)

        for m in self.take(AREA_RE):
            word = re.sub(r"[\s.]", "", m.group(2).lower())
            unit = "sq ft" if re.search(r"ft|feet|foot", word) else "sq yd" if re.search(r"yd|yard|gaj", word) else "sq m"
            value = _num(m.group(1))
            pre = self.before(m.start(), 45)
            pos = {"carpet": pre.rfind("carpet"),
                   "built_up": max(pre.rfind("built"), pre.rfind("super"), pre.rfind("saleable")),
                   "plot": max(pre.rfind("plot"), pre.rfind("land"))}
            label = None
            for k, v in pos.items():
                if v >= 0 and (label is None or v > pos[label]):
                    label = k
            post = AREA_LABEL_AFTER_RE.match(self.text[m.end():m.end() + 24])
            if post:
                w = post.group(1).lower()
                label = "carpet" if w == "carpet" else "plot" if w == "plot" else "built_up"
            same = {k: v * factor[unit] for k, v in facts.items()}
            if label in same and close(value, same[label]):
                continue
            if label is None and any(close(value, v) for v in same.values()):
                continue
            if self.said(m.group(0)):
                continue
            other = next((u for u in factor if u != unit and any(close(value, v * factor[u]) for v in facts.values())),
                         None)
            if other:
                self.bad(f"{_show(m.group(0))} looks like a {other} figure written as {unit}")
            else:
                self.bad(f"area {_show(m.group(0))} is not in the facts")

    def floors(self):
        p = self.p
        for m in self.take(FLOOR_OF_RE):
            if not (int(m.group(1)) == p.floor and int(m.group(2)) == p.total_floors) and not self.said(m.group(0)):
                self.bad(f"{_show(m.group(0))} is not in the facts")
        for m in self.take(FLOOR_RE):
            if int(m.group(1) or m.group(2)) != p.floor and not self.said(m.group(0)):
                self.bad(f"{_show(m.group(0))} is not in the facts")
        for m in self.take(TOTAL_FLOORS_RE):
            if int(m.group(1) or m.group(2)) != p.total_floors and not self.said(m.group(0)):
                self.bad(f"{_show(m.group(0))} is not in the facts")

    def counts(self):
        p = self.p
        for m in self.take(COUNT_RE):
            raw, what = m.group(1).lower(), m.group(2).lower()
            n = int(raw) if raw.isdigit() else WORD_NUMBERS[raw]
            if what == "bhk" or what.startswith("bed"):
                want = p.bhk
            elif what.startswith(("bath", "toilet", "washroom")):
                want = p.bathrooms
            else:
                want = p.balconies
            if n != want and not self.said(m.group(0)):
                self.bad(f"{_show(m.group(0))} is not in the facts")

    def distances(self):
        facts = self.c["distances"]
        low = self.text.lower()
        for m in self.take(DIST_RE):
            kind, value = _dist_value(m)
            tol = 0.05 if kind == "km" else 0.5
            lo, hi = max(0, m.start() - 70), min(len(low), m.end() + 30)
            best, best_gap = None, 10 ** 9
            for d in facts:
                if not d["name"] or d["kind"] != kind:
                    continue
                for hit in re.finditer(r"\s+".join(map(re.escape, d["name"].split())), low[lo:hi]):
                    s, e = lo + hit.start(), lo + hit.end()
                    gap = (m.start() - e) if e <= m.start() else (s - m.end()) + 5
                    seg = low[min(e, m.start()):max(s, m.end())]
                    if 0 <= gap < best_gap and not BOUNDARY_RE.search(seg):
                        best, best_gap = d["name"], gap
            if best is not None:
                if not any(d["name"] == best and d["kind"] == kind and abs(d["value"] - value) <= tol for d in facts):
                    self.bad(f"{_show(m.group(0))} is not the distance to {best} in the facts")
            elif not any(d["kind"] == kind and abs(d["value"] - value) <= tol for d in facts) and not self.said(m.group(0)):
                self.bad(f"{_show(m.group(0))} is not in the facts")

    def facing(self):
        want = re.sub(r"[^a-z]", "", self.p.facing.lower())
        for m in self.take(FACING_RE):
            a, b = (m.group(1), m.group(2)) if m.group(1) else (m.group(3), m.group(4))
            if (a + (b or "")).lower() != want and not self.said(m.group(0)):
                self.bad(f"{_show(m.group(0))} is not in the facts")

    def amenities(self):
        seen: list[tuple[int, int]] = []
        for key, rx in AMENITY_RES.items():
            for m in rx.finditer(self.text):
                if any(s <= m.start() < e for s, e in seen):
                    continue
                seen.append((m.start(), m.end()))
                if key not in self.c["amenities"]:
                    self.bad(f"'{m.group(0).lower()}' is not in the facts")

    def claims(self):
        low = " " + self.text.lower() + " "
        for m in BANNED_RE.finditer(self.text):
            self.bad(f"'{m.group(0).lower()}' is not allowed in property ads")
        for w in CLAIM_WORDS:
            if re.search(r"(?<![a-z])" + re.escape(w) + r"(?![a-z])", low) and w not in self.c["facts"]:
                self.bad(f"'{w}' is not in the facts")

    def leftovers(self):
        allowed = self.c["allowed"]
        for m in NUM_RE.finditer(self.text):
            if not self.free(m):
                continue
            n = m.group(0).replace(",", "")
            if n not in allowed and not ("." in n and n.rstrip("0").rstrip(".") in allowed):
                self.bad(f"number {m.group(0)} is not in the facts")

    def run(self) -> list[str]:
        for step in (self.contacts, self.rera, self.dates, self.prices, self.percents, self.areas,
                     self.floors, self.counts, self.distances, self.facing, self.amenities, self.claims,
                     self.leftovers):
            step()
        return self.problems


def check_line(text: str, p: Property, ctx: dict | None = None) -> list[str]:
    """Return the problems in one line of copy (empty list = the line is supported by the facts)."""
    return _Line(text, p, ctx if ctx is not None else facts_context(p)).run()


def guard_pack(pack: dict, p: Property) -> list[dict]:
    """Check every text line in a pack in place. Failing lines are removed and returned."""
    ctx = facts_context(p)
    rejected = []

    def scrub(node, path):
        if isinstance(node, dict) and "text" in node and isinstance(node["text"], str):
            probs = check_line(node["text"], p, ctx)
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


# ---- final check of the finished documents ----------------------------------------------------
class FactsCheckFailed(ValueError):
    """A finished document says something the facts don't support."""


class _VisibleText(HTMLParser):
    BLOCK = {"p", "div", "li", "tr", "td", "th", "h1", "h2", "h3", "h4", "h5", "h6", "section", "article",
             "header", "footer", "br", "dt", "dd", "figcaption", "label", "button", "option", "aside", "nav",
             "main", "table", "ul", "ol", "dl", "figure", "title"}
    INLINE = {"span", "b", "strong", "em", "i", "small", "a"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "template", "noscript"):
            self.skip += 1
        self.parts.append("\n" if tag in self.BLOCK else " " if tag in self.INLINE else "")
        for k, v in attrs:
            if k in ("alt", "title", "placeholder", "aria-label") and v and not self.skip:
                self.parts.append(f"\n{v}\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "template", "noscript"):
            self.skip = max(0, self.skip - 1)
        self.parts.append("\n" if tag in self.BLOCK else " " if tag in self.INLINE else "")

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


def html_visible_text(html: str) -> str:
    """The text a reader sees (plus alt, title and aria-label text), one block per line."""
    v = _VisibleText()
    v.feed(html)
    lines = [" ".join(line.split()) for line in "".join(v.parts).splitlines()]
    return "\n".join(line for line in lines if line)


def check_documents(docs: dict[str, str], p: Property, ignore: tuple[str, ...] = ()) -> list[dict]:
    """Check every line of finished documents (listing page text, exported captions). `ignore` holds
    lines the studio itself writes that are not property claims, such as the approval stamp."""
    ctx = facts_context(p)
    found = []
    for name, text in docs.items():
        for line in text.splitlines():
            for s in ignore:
                line = line.replace(s, " ")
            if line.strip() and (probs := check_line(line, p, ctx)):
                found.append({"where": name, "text": line.strip(), "problems": probs})
    return found

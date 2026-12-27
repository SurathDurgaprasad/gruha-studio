"""FACTS CHECK: extract every number, unit, amenity and claim from generated text and
verify it against the facts file.

Each extractor consumes ("masks") the characters it understood; a final sweep flags any
number that is still unexplained.  Every finding is an *error*: generation fails on any.
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from html.parser import HTMLParser
from typing import Any, Iterable

from .facts import Facts
from .formatting import CRORE, LAKH, SQFT_PER_SQM, parse_number

WORD_NUMBERS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    "seven": 7, "eight": 8, "nine": 9, "ten": 10, "single": 1, "double": 2,
}
MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], start=1)}

# canonical amenity -> regex of the ways copy may mention it
AMENITY_VOCAB: dict[str, str] = {
    "swimming pool": r"swimming\s+pool|(?<!car\s)\bpool\b|infinity\s+pool|lap\s+pool",
    "clubhouse": r"club\s?-?house",
    "gym": r"\bgym(?:nasium)?\b|fitness\s+(?:centre|center|studio)",
    "play area": r"(?:children'?s?|kids'?)\s+play\s+area|\bplay\s?area\b|playground|tot\s?lot",
    "jogging track": r"jogging\s+track|running\s+track|walking\s+track",
    "security": r"24\s?[x/]\s?7\s+security|cctv|gated\s+security|security\s+guards?",
    "power backup": r"power\s+back-?\s?up|dg\s+back-?up|generator\s+back-?up",
    "rainwater harvesting": r"rain\s?water\s+harvesting",
    "theatre": r"(?:home|mini|private)\s+theat(?:re|er)|\btheat(?:re|er)\b|\bcinema\b",
    "amphitheatre": r"amphitheat(?:re|er)",
    "tennis court": r"tennis",
    "badminton court": r"badminton",
    "squash court": r"squash",
    "basketball court": r"basketball",
    "cricket": r"cricket\s+(?:pitch|net|ground)s?|box\s+cricket",
    "spa": r"\bspa\b|sauna|steam\s+room",
    "jacuzzi": r"jacuzzi|hot\s+tub",
    "golf": r"\bgolf\b|putting\s+green",
    "lift": r"\blifts?\b|elevators?",
    "ev charging": r"\bev\s+charging|electric\s+vehicle\s+charging",
    "co-working": r"co-?working",
    "library": r"\blibrary\b",
    "yoga deck": r"\byoga\b|meditation\s+(?:deck|zone|room)",
    "party hall": r"party\s+hall|banquet|multipurpose\s+hall",
    "indoor games": r"indoor\s+games|games\s+room",
    "skating rink": r"skating",
    "concierge": r"concierge",
    "helipad": r"helipad",
    "garden": r"\bgardens?\b|landscaped",
    "intercom": r"intercom",
    "piped gas": r"piped\s+gas|png\s+connection",
    "servant room": r"servant'?s?\s+room|maid'?s?\s+room",
}
_AMENITY_RES = {k: re.compile(v, re.I) for k, v in AMENITY_VOCAB.items()}

RISKY_PATTERNS = [
    r"\bbest\b", r"\bfinest\b", r"\bgreatest\b", r"\bcheapest\b", r"\blowest\s+price\b",
    r"\bunbeatable\b", r"\bunmatched\b", r"\bunparalleled\b", r"\bworld[- ]class\b",
    r"\bno\.?\s?1\b", r"#\s?1\b", r"\bnumber\s+one\b", r"\bguarantee[ds]?\b", r"\bassured\b",
    r"\b(?:high|huge|double|fixed|great)\s+returns?\b", r"\breturns?\s+on\s+investment\b",
    r"\brisk[- ]free\b", r"\bsure[- ]shot\b", r"\b100\s?%", r"\bvastu\b", r"\bappreciation\b",
    r"\bluxur(?:y|ious)\b", r"\bonce[- ]in[- ]a[- ]lifetime\b", r"\bselling\s+fast\b",
    r"\blast\s+few\s+units\b", r"\bdouble\s+your\s+money\b", r"\brental\s+income\b",
    r"\bprime\s+location\b", r"\bdream\s+home\b",
]
_RISKY_RE = re.compile("|".join(f"(?:{p})" for p in RISKY_PATTERNS), re.I)

PRICE_DISCLAIMER_RE = re.compile(r"prices?\s+(?:are\s+)?subject\s+to\s+change", re.I)

_NUM = r"\d[\d,]*(?:\.\d+)?"
_PRICE_SYM_RE = re.compile(
    rf"(?:₹|\bRs\.?|\bINR)\s?({_NUM})(?:\s?(crores?|cr|lakhs?|lacs?|lac|l|k|thousand|million|mn|m)\b\.?)?", re.I)
_PRICE_WORD_RE = re.compile(rf"({_NUM})\s?(crores?|cr|lakhs?|lacs?|lac)\b\.?", re.I)
_AREA_RE = re.compile(
    rf"({_NUM})\s?(sq\.?\s?ft\.?|sqft|sft|square\s+f(?:ee|oo)t|sq\.?\s?m(?:tr|etres?|eters?)?\b\.?|sqm|m²|square\s+met(?:re|er)s?)",
    re.I)
_DIST_RE = re.compile(rf"({_NUM})\s?(km|kms|kilomet(?:re|er)s?|met(?:re|er)s?|m|mins?|minutes?)\b", re.I)
_COUNT_RE = re.compile(
    r"\b(\d+|one|two|three|four|five|six|seven|eight|nine|ten|single|double)\s?(?:-\s?)?"
    r"(bhk|bed(?:room)?s?|bath(?:room)?s?|balcon(?:y|ies)|toilets?|washrooms?)\b", re.I)
_FLOOR_OF_RE = re.compile(r"\b(\d+)(?:st|nd|rd|th)?\s*floor\s*(?:of|out\s+of|/)\s*(\d+)", re.I)
_FLOOR_RE = re.compile(r"\b(\d+)(?:st|nd|rd|th)\s+floor\b|\bfloor[:\s]+(\d+)\b", re.I)
_TOTAL_FLOORS_RE = re.compile(r"\b(\d+)[- ](?:stor(?:e)?y|floor)s?\s+(?:tower|building|block)\b|\b(\d+)\s+floors\b", re.I)
_FACING_RE = re.compile(
    r"\b(north|south|east|west)(?:[- ]?(east|west))?[- ]facing\b|\bfacing[:\s]+(north|south|east|west)(?:[- ]?(east|west))?\b",
    re.I)
_MONTH_YEAR_RE = re.compile(
    r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?,?\s+(20\d{2})\b", re.I)
_ISO_MONTH_RE = re.compile(r"\b(20\d{2})-(\d{2})\b")
_QUARTER_RE = re.compile(r"\bQ([1-4])\s*(?:FY\s*)?(20\d{2})\b", re.I)
_POSSESSION_YEAR_RE = re.compile(r"possession[^.\n]{0,25}?\b(20\d{2})\b", re.I)
_EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_PHONE_RE = re.compile(r"(?:\+|\b)(?:91[\s-]?)?\d{5}[\s-]?\d{5}\b")
_REG_RE = re.compile(r"\b[A-Z0-9/-]*RERA[A-Z0-9/-]*\d[A-Z0-9/-]*\b|\bRERA\s*(?:No\.?|Reg(?:istration)?\.?(?:\s*No\.?)?)?[:#\s]*([A-Z0-9][A-Z0-9/-]{3,})", re.I)
_LEFTOVER_NUM_RE = re.compile(r"\d+(?:[.,]\d+)*")
_INDIAN_GROUP_RE = re.compile(r"^\d{1,2}(?:,\d{2})*,\d{3}(?:\.\d+)?$")
_BOUNDARY_RE = re.compile(r"[;|\n•]|\.\s")


@dataclass
class Claim:
    kind: str
    text: str
    doc: str
    value: Any = None


@dataclass
class Issue:
    code: str
    doc: str
    message: str
    snippet: str
    severity: str = "error"

    def __str__(self) -> str:
        return f"[{self.doc}] {self.code}: {self.message} -> '{self.snippet}'"


@dataclass
class FactCheckReport:
    errors: list[Issue] = field(default_factory=list)
    claims: list[Claim] = field(default_factory=list)
    documents: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors

    def extend(self, other: "FactCheckReport") -> None:
        self.errors += other.errors
        self.claims += other.claims
        self.documents += other.documents

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "documents_checked": len(self.documents),
            "documents": self.documents,
            "error_count": len(self.errors),
            "claim_count": len(self.claims),
            "errors": [asdict(e) for e in self.errors],
            "claims_by_kind": _count_by(c.kind for c in self.claims),
        }

    def summary(self) -> str:
        if self.ok:
            return f"FACTS CHECK PASSED: {len(self.claims)} claims verified across {len(self.documents)} documents."
        lines = [f"FACTS CHECK FAILED: {len(self.errors)} error(s)"]
        lines += [f"  - {e}" for e in self.errors]
        return "\n".join(lines)


def _count_by(items: Iterable[str]) -> dict[str, int]:
    out: dict[str, int] = {}
    for i in items:
        out[i] = out.get(i, 0) + 1
    return dict(sorted(out.items()))


# --------------------------------------------------------------------------------------
class _Checker:
    def __init__(self, facts: Facts, text: str, doc: str):
        self.f = facts
        self.text = text
        self.doc = doc
        self.mask = [False] * len(text)
        self.report = FactCheckReport(documents=[doc])

    # -- helpers ----------------------------------------------------------
    def snippet(self, start: int, end: int, pad: int = 30) -> str:
        s = self.text[max(0, start - pad): min(len(self.text), end + pad)]
        return " ".join(s.split())

    def free(self, m: re.Match) -> bool:
        return not any(self.mask[m.start():m.end()])

    def consume(self, m: re.Match) -> None:
        for i in range(m.start(), m.end()):
            self.mask[i] = True

    def claim(self, kind: str, m: re.Match, value: Any = None) -> None:
        self.report.claims.append(Claim(kind, m.group(0), self.doc, value))

    def err(self, code: str, msg: str, m: re.Match | None = None, snippet: str | None = None) -> None:
        snip = snippet if snippet is not None else (self.snippet(m.start(), m.end()) if m else "")
        self.report.errors.append(Issue(code, self.doc, msg, snip))

    def before(self, pos: int, width: int = 50) -> str:
        seg = self.text[max(0, pos - width): pos]
        parts = _BOUNDARY_RE.split(seg)
        return parts[-1].lower() if parts else ""

    def iter_free(self, regex: re.Pattern):
        for m in regex.finditer(self.text):
            if self.free(m):
                yield m

    # -- extractors ---------------------------------------------------------
    def emails(self):
        for m in self.iter_free(_EMAIL_RE):
            self.consume(m)
            self.claim("email", m)
            if m.group(0).lower() != self.f.agent.email.lower():
                self.err("contact_mismatch", f"email should be {self.f.agent.email}", m)

    def phones(self):
        want = re.sub(r"\D", "", self.f.agent.phone)
        for m in self.iter_free(_PHONE_RE):
            self.consume(m)
            self.claim("phone", m)
            got = re.sub(r"\D", "", m.group(0))
            if not (got == want or "91" + got == want):
                self.err("contact_mismatch", f"phone should be {self.f.agent.phone}", m)

    def registrations(self):
        for m in self.iter_free(_REG_RE):
            token = (m.group(1) or m.group(0)).strip()
            self.consume(m)
            self.claim("registration", m, token)
            if self.f.registration_number not in m.group(0):
                self.err("registration_mismatch", f"registration number should be {self.f.registration_number}", m)

    def dates(self):
        f = self.f
        for m in self.iter_free(_MONTH_YEAR_RE):
            self.consume(m)
            mon = MONTHS[m.group(1).lower()[:3]]
            yr = int(m.group(2))
            self.claim("possession", m, f"{yr}-{mon:02d}")
            if (yr, mon) != (f.possession_year, f.possession_month):
                self.err("possession_mismatch", f"date should be {f.possession_label}", m)
        for m in self.iter_free(_ISO_MONTH_RE):
            self.consume(m)
            self.claim("possession", m, m.group(0))
            if m.group(0) != f.possession:
                self.err("possession_mismatch", f"date should be {f.possession}", m)
        for m in self.iter_free(_QUARTER_RE):
            self.consume(m)
            q, yr = int(m.group(1)), int(m.group(2))
            self.claim("possession", m, f"Q{q} {yr}")
            if yr != f.possession_year or not (3 * q - 2 <= f.possession_month <= 3 * q):
                self.err("possession_mismatch", f"quarter should contain {f.possession_label}", m)
        for m in _POSSESSION_YEAR_RE.finditer(self.text):
            if any(self.mask[m.start(1):m.end(1)]):
                continue
            for i in range(m.start(1), m.end(1)):
                self.mask[i] = True
            self.claim("possession", m, m.group(1))
            if int(m.group(1)) != f.possession_year:
                self.err("possession_mismatch", f"possession year should be {f.possession_year}", m)

    def prices(self):
        f = self.f
        matches = [(m, True) for m in self.iter_free(_PRICE_SYM_RE)]
        for m, _ in matches:
            self.consume(m)
        matches += [(m, False) for m in self.iter_free(_PRICE_WORD_RE)]
        for m, _ in matches:
            self.consume(m)
            num_txt, unit = m.group(1), (m.group(2) or "")
            u = unit.lower().rstrip(".")
            # --- formatting rules
            if "," in num_txt and not _INDIAN_GROUP_RE.match(num_txt):
                self.err("price_format", "use Indian digit grouping (e.g. 1,25,00,000)", m)
            if u in ("million", "mn", "m", "k", "thousand"):
                self.err("price_format", "express prices in lakh / crore, not million / thousand", m)
                mult = {"million": 1e6, "mn": 1e6, "m": 1e6, "k": 1e3, "thousand": 1e3}[u]
            elif u.startswith("cr"):
                mult = CRORE
                if parse_number(num_txt) < 1:
                    self.err("price_format", "amounts below 1 crore should be written in lakh or rupees", m)
            elif u.startswith("la") or u == "l":
                mult = LAKH
            else:
                mult = 1
            value = parse_number(num_txt) * mult
            # --- which fact is this price about?
            after = self.text[m.end(): m.end() + 25].lower()
            pre = self.before(m.start())
            if re.match(r"\s*(?:/|per|a|every)?\s*(?:month|mo\b|monthly)", after) or "maintenance" in pre:
                kind, want, tol = "maintenance", f.maintenance_inr_per_month, 0.5
            elif re.match(r"\s*(?:/|per)\s*(?:sq|sft|square)", after):
                kind, want, tol = "price_per_sqft", f.price_per_sqft, 1.0
            else:
                kind, want, tol = "price", f.price_inr, f.price_inr * 0.001
            self.claim(kind, m, value)
            if abs(value - want) > tol:
                self.err("price_mismatch", f"{kind.replace('_', ' ')} should be {want:,.0f} INR, text says {value:,.0f}", m)

    def areas(self):
        f = self.f
        sqft = {"carpet": f.carpet_area_sqft, "built_up": f.built_up_area_sqft}
        sqm = {k: v / SQFT_PER_SQM for k, v in sqft.items()}
        for m in self.iter_free(_AREA_RE):
            self.consume(m)
            value = parse_number(m.group(1))
            is_sqm = bool(re.search(r"m(?:tr|etre|eter|²)?s?\.?$|sqm", m.group(2).lower().replace(" ", ""))) \
                and "ft" not in m.group(2).lower() and "feet" not in m.group(2).lower() and "foot" not in m.group(2).lower()
            same, other = (sqm, sqft) if is_sqm else (sqft, sqm)
            pre = self.before(m.start(), 45)
            label = None
            positions = {"carpet": pre.rfind("carpet"),
                         "built_up": max(pre.rfind("built"), pre.rfind("super"), pre.rfind("saleable"))}
            if max(positions.values()) >= 0:
                label = max(positions, key=positions.get)
            # a label written straight after the unit ("1,450 sq ft carpet") wins
            post = re.match(r"[ 	]*(carpet|built[- ]?up|super|saleable)", self.text[m.end(): m.end() + 20], re.I)
            if post:
                label = "carpet" if post.group(1).lower() == "carpet" else "built_up"

            def close(a: float, b: float) -> bool:
                return abs(a - b) <= max(0.6, b * 0.005)

            self.claim("area", m, {"value": value, "unit": "sq m" if is_sqm else "sq ft", "label": label})
            if label and close(value, same[label]):
                continue
            if not label and any(close(value, v) for v in same.values()):
                continue
            if any(close(value, v) for v in other.values()):
                self.err("unit_mismatch", f"{value:g} is a {'sq ft' if is_sqm else 'sq m'} figure but is labelled {'sq m' if is_sqm else 'sq ft'}", m)
                continue
            want = same[label] if label else None
            unit = "sq m" if is_sqm else "sq ft"
            self.err("area_mismatch", f"{(label or 'area').replace('_', '-')} should be "
                     f"{(f'{want:.1f}' if want else ' / '.join(f'{v:.1f}' for v in same.values()))} {unit}", m)

    def distances(self):
        f = self.f
        names = [(lm, re.compile(r"\s+".join(map(re.escape, lm.name.lower().split())))) for lm in f.landmarks]
        lower = self.text.lower()
        for m in self.iter_free(_DIST_RE):
            unit = m.group(2).lower()
            self.consume(m)
            value = parse_number(m.group(1))
            if unit.startswith("min"):
                self.claim("distance", m, {"minutes": value})
                self.err("distance_mismatch", "travel times are not in the facts file; state distances in km", m)
                continue
            if unit.startswith("m") and not unit.startswith("min"):
                value = value / 1000.0
            self.claim("distance", m, value)
            # nearest landmark mentioned in the same segment (look back 70 chars, forward 30)
            lo, hi = max(0, m.start() - 70), min(len(lower), m.end() + 30)
            best, best_gap = None, 10 ** 9
            for lm, nm in names:
                for hit in nm.finditer(lower[lo:hi]):
                    s, e = lo + hit.start(), lo + hit.end()
                    gap = (m.start() - e) if e <= m.start() else (s - m.end()) + 5
                    seg = lower[min(e, m.start()):max(s, m.end())]
                    if gap >= 0 and gap < best_gap and not _BOUNDARY_RE.search(seg):
                        best, best_gap = lm, gap
            if best is not None:
                if abs(best.distance_km - value) > 0.05:
                    self.err("distance_mismatch", f"{best.name} is {best.distance_km:g} km away", m)
            elif not any(abs(lm.distance_km - value) <= 0.05 for lm in f.landmarks):
                self.err("distance_mismatch", f"{value:g} km does not match any landmark distance", m)

    def counts(self):
        f = self.f
        for m in self.iter_free(_COUNT_RE):
            self.consume(m)
            raw = m.group(1).lower()
            n = WORD_NUMBERS.get(raw) if not raw.isdigit() else int(raw)
            what = m.group(2).lower()
            if what == "bhk":
                key, want = "BHK", f.bhk
            elif what.startswith("bed"):
                key, want = "bedrooms", f.bedrooms
            elif what.startswith(("bath", "toilet", "washroom")):
                key, want = "bathrooms", f.bathrooms
            else:
                key, want = "balconies", f.balconies
            self.claim("count", m, {key: n})
            if n != want:
                self.err("count_mismatch", f"{key} should be {want}", m)

    def floors(self):
        f = self.f
        for m in self.iter_free(_FLOOR_OF_RE):
            self.consume(m)
            fl, tot = int(m.group(1)), int(m.group(2))
            self.claim("floor", m, {"floor": fl, "total": tot})
            if fl != f.floor or tot != f.total_floors:
                self.err("floor_mismatch", f"should be floor {f.floor} of {f.total_floors}", m)
        for m in self.iter_free(_FLOOR_RE):
            self.consume(m)
            fl = int(m.group(1) or m.group(2))
            self.claim("floor", m, {"floor": fl})
            if fl != f.floor:
                self.err("floor_mismatch", f"unit is on floor {f.floor}", m)
        for m in self.iter_free(_TOTAL_FLOORS_RE):
            self.consume(m)
            tot = int(m.group(1) or m.group(2))
            self.claim("floor", m, {"total": tot})
            if tot != f.total_floors:
                self.err("floor_mismatch", f"tower has {f.total_floors} floors", m)

    def facing(self):
        want = self.f.facing.lower().replace(" ", "-")
        for m in self.iter_free(_FACING_RE):
            self.consume(m)
            a, b = (m.group(1), m.group(2)) if m.group(1) else (m.group(3), m.group(4))
            got = a.lower() + (f"-{b.lower()}" if b else "")
            self.claim("facing", m, got)
            if got != want:
                self.err("facing_mismatch", f"unit faces {self.f.facing}", m)

    def amenities(self):
        listed_text = " ".join(self.f.amenities + self.f.highlights).lower()
        listed = {k for k, rx in _AMENITY_RES.items() if rx.search(listed_text)}
        seen_spans: list[tuple[int, int]] = []
        for key, rx in _AMENITY_RES.items():
            for m in rx.finditer(self.text):
                if any(s <= m.start() < e for s, e in seen_spans):
                    continue
                seen_spans.append((m.start(), m.end()))
                self.claim("amenity", m, key)
                if key not in listed:
                    self.err("unlisted_amenity", f"'{m.group(0)}' is not in the facts amenities", m, snippet=m.group(0))

    def risky(self):
        approved = [c.lower() for c in self.f.approved_claims]
        for m in _RISKY_RE.finditer(self.text):
            phrase = m.group(0).lower()
            if any(phrase in a for a in approved):
                self.claim("approved_claim", m)
                continue
            self.claim("risky_claim", m)
            self.err("risky_claim", f"superlative / risky claim '{m.group(0)}' is not an approved claim", m)

    def disclosures(self):
        if self.f.registration_number not in self.text:
            self.err("missing_disclosure", f"registration number {self.f.registration_number} not shown", snippet="")
        if not PRICE_DISCLAIMER_RE.search(self.text):
            self.err("missing_disclosure", "'Prices subject to change' disclaimer missing", snippet="")

    def leftovers(self):
        allowed = allowed_numbers(self.f)
        for m in _LEFTOVER_NUM_RE.finditer(self.text):
            if not self.free(m):
                continue
            # skip digits glued to letters (e.g. ids already in facts are allowed below)
            try:
                v = parse_number(m.group(0))
            except ValueError:  # pragma: no cover
                continue
            self.claim("number", m, v)
            if not any(abs(v - a) < 1e-6 for a in allowed):
                self.err("unverified_number", f"number {m.group(0)} is not backed by the facts file", m)

    def run(self) -> FactCheckReport:
        for step in (self.emails, self.phones, self.registrations, self.dates, self.prices,
                     self.areas, self.floors, self.counts, self.distances, self.facing,
                     self.amenities, self.risky, self.disclosures, self.leftovers):
            step()
        return self.report


def _numbers_in(obj: Any) -> Iterable[float]:
    if isinstance(obj, bool):
        return
    if isinstance(obj, (int, float)):
        yield float(obj)
    elif isinstance(obj, str):
        for t in re.findall(r"\d+(?:\.\d+)?", obj):
            yield float(t)
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from _numbers_in(v)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            yield from _numbers_in(v)


def allowed_numbers(f: Facts) -> set[float]:
    nums = set(_numbers_in(f.raw))
    nums |= {float(f.price_per_sqft), f.carpet_area_sqm, f.built_up_area_sqm,
             float(f.possession_year), float(f.possession_month)}
    return nums


def check_text(facts: Facts, text: str, doc: str = "text") -> FactCheckReport:
    return _Checker(facts, text, doc).run()


def check_documents(facts: Facts, docs: dict[str, str]) -> FactCheckReport:
    rep = FactCheckReport()
    for name, text in docs.items():
        rep.extend(check_text(facts, text, name))
    return rep


# ---- HTML -> visible text -------------------------------------------------------------
class _TextExtractor(HTMLParser):
    BLOCK = {"p", "div", "li", "tr", "td", "th", "h1", "h2", "h3", "h4", "h5", "h6", "section",
             "article", "header", "footer", "br", "dt", "dd", "figcaption", "label", "button",
             "option", "aside", "nav", "main", "table", "ul", "ol", "dl", "figure"}
    INLINE_SEP = {"span", "b", "strong", "em", "i", "text", "tspan", "a"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "template", "noscript"):
            self.skip += 1
        if tag in self.BLOCK:
            self.parts.append("\n")
        for k, v in attrs:
            if k in ("alt", "title", "placeholder", "aria-label") and v and not self.skip:
                self.parts.append(f"\n{v}\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "template", "noscript"):
            self.skip = max(0, self.skip - 1)
        if tag in self.BLOCK:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


def html_visible_text(html: str) -> str:
    p = _TextExtractor()
    p.feed(html)
    text = "".join(p.parts)
    lines = [" ".join(line.split()) for line in text.splitlines()]
    return "\n".join(line for line in lines if line)

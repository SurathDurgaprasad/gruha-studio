"""Indian-style number / price / area formatting helpers (single source of truth)."""
from __future__ import annotations

SQFT_PER_SQM = 10.7639
CRORE = 10_000_000
LAKH = 100_000

UNIT_MULTIPLIERS = {
    "cr": CRORE, "crore": CRORE, "crores": CRORE,
    "l": LAKH, "lakh": LAKH, "lakhs": LAKH, "lac": LAKH, "lacs": LAKH,
    "k": 1_000, "thousand": 1_000,
    "million": 1_000_000, "mn": 1_000_000, "m": 1_000_000,
    None: 1, "": 1,
}


def _trim(x: float) -> str:
    s = f"{x:.2f}".rstrip("0").rstrip(".")
    return s


def indian_grouping(n: int) -> str:
    s = str(int(round(n)))
    neg = s.startswith("-")
    s = s.lstrip("-")
    if len(s) <= 3:
        out = s
    else:
        head, tail = s[:-3], s[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        out = ",".join(parts + [tail])
    return ("-" if neg else "") + out


def format_inr_full(n: int) -> str:
    return "₹" + indian_grouping(n)


def format_inr_short(n: int) -> str:
    """₹1.25 Cr / ₹85 L / ₹4,500 (crore at or above 1 Cr, lakh at or above 1 L)."""
    if n >= CRORE:
        return f"₹{_trim(n / CRORE)} Cr"
    if n >= LAKH:
        return f"₹{_trim(n / LAKH)} L"
    return format_inr_full(n)


def format_inr_lakh(n: int) -> str:
    return f"₹{_trim(n / LAKH)} L"


def sqft_to_sqm(sqft: float) -> float:
    return round(sqft / SQFT_PER_SQM, 1)


def format_sqft(n: float) -> str:
    return f"{indian_grouping(n)} sq ft"


def format_sqm(sqft: float) -> str:
    return f"{sqft_to_sqm(sqft)} sq m"


def parse_number(text: str) -> float:
    return float(text.replace(",", ""))


def parse_inr_amount(number_text: str, unit: str | None) -> float:
    key = unit.lower().rstrip(".") if unit else None
    return parse_number(number_text) * UNIT_MULTIPLIERS[key]


def ordinal(n: int) -> str:
    if 10 <= n % 100 <= 20:
        suf = "th"
    else:
        suf = {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suf}"

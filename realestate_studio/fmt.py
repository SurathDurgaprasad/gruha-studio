"""Indian number formatting used by every writer, so the facts guard can recognise each figure."""
from __future__ import annotations


def inr_grouped(n: int) -> str:
    """1420000 -> '14,20,000' (Indian digit grouping)."""
    s = str(int(n))
    if len(s) <= 3:
        return s
    head, tail = s[:-3], s[-3:]
    parts = []
    while len(head) > 2:
        parts.insert(0, head[-2:])
        head = head[:-2]
    if head:
        parts.insert(0, head)
    return ",".join(parts + [tail])


CRORE, LAKH = 1_00_00_000, 1_00_000


def in_units(n: int, unit: int) -> str:
    """n / unit to at most 2 decimals, half rounded up, with integer maths so the browser copy
    (web/writer.js) gives the same text: in_units(11250000, CRORE) -> '1.13'."""
    r = (int(n) * 100) % unit
    q = (int(n) * 100 - r) // unit + (1 if 2 * r >= unit else 0)
    whole, frac = divmod(q, 100)
    return f"{whole}.{frac:02d}".rstrip("0").rstrip(".")


def inr_short(n: int) -> str:
    """14200000 -> '₹1.42 Cr', 4500000 -> '₹45 L', 35000 -> '₹35,000'."""
    if n >= CRORE:
        return f"₹{in_units(n, CRORE)} Cr"
    if n >= LAKH:
        return f"₹{in_units(n, LAKH)} L"
    return f"₹{inr_grouped(n)}"


def number_forms(n: int) -> set[str]:
    """Every way the writers may print a fact's number (commas removed)."""
    forms = {str(n), inr_grouped(n).replace(",", "")}
    short = inr_short(n).replace("₹", "").replace(" Cr", "").replace(" L", "").replace(",", "")
    forms.add(short)
    return forms

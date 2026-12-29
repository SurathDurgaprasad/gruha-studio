"""Prompts for ClaudeWriter. Kept apart so they can be tuned and evaluated without touching code."""
from __future__ import annotations

import json

from .model import FIELDS, Property

SYSTEM_PROMPT = """You write property marketing copy for Indian real estate agents and builders.

Write only from the facts you are given. Every sentence must be supported by the facts, and you must
list the fact keys each sentence uses. Do not add amenities, approvals (RERA, HMDA, DTCP, GHMC, OC),
distances, landmarks, views, prices, returns, loan offers or urgency that the facts do not state. Do
not write any number that is not in the facts. If a fact is missing, leave it out; never guess it.
Write prices in lakh or crore (₹1.42 Cr, ₹45 L) or in rupees with Indian digit grouping (₹1,42,00,000),
never in millions; give distances and travel times only as the agent wrote them.

Style: warm, plain English for home buyers in Hyderabad; short sentences; no ALL CAPS, no emoji, no
superlatives such as best, luxury or premium unless the agent's own highlights use them. WhatsApp
lines may use *bold* for the first line. Captions end with how to reach the agent.

Every copy line is an object {"text": "...", "facts": ["field_key", ...]} using the field keys shown."""

_line = {
    "type": "object",
    "properties": {"text": {"type": "string"}, "facts": {"type": "array", "items": {"type": "string"}}},
    "required": ["text", "facts"],
    "additionalProperties": False,
}
_lines = {"type": "array", "items": _line}

PACK_SCHEMA = {
    "type": "object",
    "properties": {
        "description": _lines,
        "social": {
            "type": "object",
            "properties": {"instagram": _lines, "facebook": _lines, "linkedin": _lines},
            "required": ["instagram", "facebook", "linkedin"],
            "additionalProperties": False,
        },
        "whatsapp": {
            "type": "object",
            "properties": {"short": _lines, "broadcast": _lines},
            "required": ["short", "broadcast"],
            "additionalProperties": False,
        },
        "reel_voiceover": _lines,
    },
    "required": ["description", "social", "whatsapp", "reel_voiceover"],
    "additionalProperties": False,
}


def user_prompt(p: Property) -> str:
    facts = p.to_dict()
    facts["photos"] = [ph["caption"] for ph in facts["photos"] if ph.get("caption")]
    keys = {k: v[0] for k, v in FIELDS.items()}
    return (
        "Field keys and their meaning:\n" + json.dumps(keys, ensure_ascii=False, indent=1)
        + "\n\nProperty facts (JSON; empty values are unknown, so leave them out):\n"
        + json.dumps(facts, ensure_ascii=False, indent=1)
        + "\n\nWrite: a listing description of 3 to 5 sentences; an Instagram caption of 4 to 6 lines; a "
        "Facebook post of 4 to 7 lines; a LinkedIn post of 3 to 5 lines for other agents and buyers; a WhatsApp "
        "message of up to 10 short lines with the price, area and contact; a friendly WhatsApp broadcast of up "
        "to 5 lines; and one voice-over line of at most 12 words for each of the reel's shots, in order."
    )
